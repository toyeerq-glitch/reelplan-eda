"""在固定种子的微型算例上交叉核对四种策略、动作回放与独立穷举。"""

import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import random
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from reelplan.oracle import oracle
from reelplan.replay import replay
from reelplan.solver import solve


STRATEGIES = ("input", "greedy", "multistart", "joint")
SOLVER_BUDGET = 200_000
ORACLE_BUDGET = 2_000_000


def generate(seed):
    """单个种子决定一份完整输入。生成过程不询问求解器、回放器或穷举器。"""
    rng = random.Random(seed)
    family = ("single", "packed", "mixed")[seed % 3]
    free = 3 if family == "single" else rng.randint(1, 3)
    parts = "ABCDE"[:5 if family == "single" else rng.randint(2, 5)]
    locked_width = 0 if family == "single" else rng.choice((0, 1, 1, 2))
    slots = free + locked_width
    fixed = []
    occupied = set()
    feeders = {}
    if locked_width:
        start = rng.randint(1, free + 1)
        occupied.update(range(start, start + locked_width))
        fixed.append(dict(slot=start, part="L", locked=True))
        feeders["L"] = dict(width=locked_width, code="TR-L")

    borders = []
    if family != "single":
        borders = [i for i in range(1, slots)
                   if not {i, i + 1} <= occupied and rng.random() < 0.3]
    for part in parts:
        width = 1 if family == "single" or part == "A" else rng.choice((1, 1, 1, 2, 2, 3))
        spec = dict(width=width, code="TR-" + part)
        if family != "single" and part != "A" and slots > 1 and rng.random() < 0.6:
            spec["starts"] = sorted(rng.sample(range(1, slots + 1), rng.randint(1, slots - 1)))
        feeders[part] = spec

    def pack():
        # 先造合法预装或一单的用料示例。不假设其他工单需要保留这些位置。
        used = occupied.copy()
        packed = []
        for part in rng.sample(parts, len(parts)):
            spec = feeders[part]
            width = spec["width"]
            options = []
            for start in spec.get("starts", range(1, slots + 1)):
                end = start + width - 1
                if end > slots or any(start <= b < end for b in borders):
                    continue
                if used.isdisjoint(range(start, end + 1)):
                    options.append(start)
            if options:
                start = rng.choice(options)
                used.update(range(start, start + width))
                packed.append(dict(slot=start, part=part))
        return packed

    preloaded = pack()[:rng.randint(0, free)]
    jobs = []
    for index in range(4 if family == "single" else rng.randint(1, 4)):
        if family == "packed":
            pool = [item["part"] for item in pack()]
        else:
            pool = list(parts)  # mixed 直接抽取，保留无解样本
        needed = rng.sample(pool, rng.randint(1, min(3, len(pool))))
        if fixed and rng.random() < 0.6:
            needed.append("L")
        jobs.append(dict(id=f"J{index + 1}", needs={p: rng.randint(1, 50) for p in needed}))
    machine = dict(slots=slots, breaks=borders, feeders=feeders, initial=fixed + preloaded)
    return family, dict(schema="reelplan.problem.v1", machine=machine, jobs=jobs)


def compare(problem, expected, strategy):
    errors = []
    instance = deepcopy(problem)
    plan = solve(instance, strategy=strategy, budget=SOLVER_BUDGET)
    if instance != problem:
        errors.append("求解器改写了输入")
    if plan.get("schema") != "reelplan.plan.v1" or plan.get("strategy") != strategy:
        errors.append("动作单版本或策略标记不符")
    status = plan["status"]
    record = dict(status=status, loads=None, lower_bound=plan.get("lower_bound"), replay=None)
    optimum = expected["loads"]
    if status in ("optimal", "feasible"):
        verdict = replay(deepcopy(problem), plan)
        record["replay"] = verdict["code"]
        if not verdict["ok"]:
            errors.append("回放失败")
            record["failure"] = verdict
        else:
            loads = verdict["totals"]["loads"]
            order = [step["job"] for step in plan["steps"]]
            record.update(loads=loads, order=order)
            ids = [job["id"] for job in problem["jobs"]]
            if strategy == "input" and order != ids:
                errors.append("原序策略更改了工单顺序")
            if strategy == "greedy" and order[0] != ids[0]:
                errors.append("固定起点贪心没有从第一单开始")
            if optimum is None or loads < optimum:
                errors.append("可行成本与穷举结果矛盾")
            if status == "optimal" and loads != optimum:
                errors.append("所称最优值与穷举不符")
            if optimum is not None and (type(record["lower_bound"]) is not int
                                        or not 0 <= record["lower_bound"] <= optimum):
                errors.append("下界缺失、无效或超过穷举最优值")
    elif status in ("infeasible", "unknown"):
        if plan["steps"] != [] or plan["totals"] is not None or not plan.get("reason"):
            errors.append("非可执行结果的动作、汇总或说明不符")
        if status == "infeasible" and expected["status"] != "infeasible":
            errors.append("错误宣称无解")
        if status == "unknown":
            errors.append("微型样本的策略未决")
    else:
        errors.append("无法识别的状态")
    if strategy == "joint" and (status != expected["status"] or record["loads"] != optimum):
        errors.append("联合排程状态或装入数与穷举不符")
    if errors:
        record["plan"] = plan
    return record, errors


def check(seed):
    family, problem = generate(seed)
    expected = oracle(deepcopy(problem), budget=ORACLE_BUDGET)
    errors = []
    if expected["status"] == "unknown":
        errors.append("微型样本的穷举未决")
    methods = {}
    for strategy in STRATEGIES:
        try:
            record, problems = compare(problem, expected, strategy)
        except Exception as exc:
            # 保留失败样本并继续跑其余策略。主程序对任何失败都返回非零状态。
            record, problems = {"status": "error"}, [f"{type(exc).__name__} {exc}"]
        methods[strategy] = record
        errors.extend(f"{strategy} {message}" for message in problems)
    return dict(seed=seed, family=family, problem=problem, oracle=expected,
                strategies=methods, errors=errors)


def summarize(rows):
    coverage = Counter()
    replays = 0
    for row in rows:
        config = row["problem"]["machine"]
        feeders = config["feeders"].values()
        coverage["multiple_slots"] += any(f["width"] > 1 for f in feeders)
        coverage["breaks"] += bool(config["breaks"])
        coverage["starts"] += any("starts" in f for f in feeders)
        coverage["locked"] += any(p.get("locked") for p in config["initial"])
        coverage["movable_initial"] += any(not p.get("locked") for p in config["initial"])
        replays += sum(r.get("replay") == "ok" for r in row["strategies"].values())
    return {
        "seed": rows[0]["seed"], "cases": len(rows),
        "solver_budget": SOLVER_BUDGET, "oracle_budget": ORACLE_BUDGET,
        "oracle": Counter(row["oracle"]["status"] for row in rows),
        "strategies": {name: Counter(row["strategies"][name]["status"] for row in rows)
                       for name in STRATEGIES},
        "coverage": coverage, "replayed_ok": replays,
        "failed_seeds": [row["seed"] for row in rows if row["errors"]],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261228, help="起始种子，每例递增 1")
    parser.add_argument("--cases", type=int, default=100, help="算例数量，默认 100")
    parser.add_argument("--output", type=Path, help="将逐例输入和结果写入 JSON 文件")
    args = parser.parse_args(argv)
    if args.cases < 1:
        parser.error("--cases 应为正整数")
    rows = [check(args.seed + i) for i in range(args.cases)]
    summary = summarize(rows)
    if args.output:
        report = dict(schema="reelplan.crosscheck.v1", summary=summary, cases=rows)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    for row in rows:
        if row["errors"]:
            print(json.dumps(row, ensure_ascii=False), file=sys.stderr)
    return int(bool(summary["failed_seeds"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
