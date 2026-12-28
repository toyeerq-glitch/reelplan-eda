"""枚举小机台的全部合法布局，用动态规划复核联合排程，再删改动作验证回放。"""

import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import random
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if __name__ == "__main__":
    sys.dont_write_bytecode = True

from reelplan.replay import replay
from reelplan.solver import solve


KINDS = ("load", "unload", "keep", "after")
BUDGET = 200_000


def layouts(machine):
    """直接展开物理槽号，保留每一盘不上机的选项。预装锁定在选好初态后筛选。"""
    slots = machine["slots"]
    states = [(frozenset(), set())]
    for part, feeder in machine["feeders"].items():
        added = []
        for start in feeder.get("starts", range(1, slots + 1)):
            span = set(range(start, start + feeder["width"]))
            if max(span) > slots or any({k, k + 1} <= span for k in machine["breaks"]):
                continue
            for on, occupied in states:
                if occupied.isdisjoint(span):
                    added.append((on | {(part, start)}, occupied | span))
        states.extend(added)
    return [on for on, _ in states]


def generate(rng):
    """每个种子固定一例。槽数与料号数合计最多 9，未分区全单槽也至多 501 种布局。"""
    slots = rng.randint(2, 5)
    parts = "ABCDEF"[:rng.randint(3, min(6, 9 - slots))]
    breaks = [k for k in range(1, slots) if rng.random() < 0.2]
    feeders = {}
    for part in parts:
        spec = {"width": rng.choice((1, 1, 1, 2, 2, 3)), "code": "TR-" + part}
        if rng.random() < 0.5:
            spec["starts"] = sorted(rng.sample(range(1, slots + 1), rng.randint(1, slots)))
        feeders[part] = spec
    machine = dict(slots=slots, breaks=breaks, feeders=feeders)
    states = layouts(machine)
    initial = rng.choice(states)
    locked = {pair for pair in sorted(initial) if rng.random() < 1 / 3}
    machine["initial"] = [dict(part=p, slot=s, locked=(p, s) in locked) for p, s in sorted(initial)]
    legal = [on for on in states if locked <= on]

    jobs = []
    nonempty = [on for on in legal if on]
    for number in range(1, rng.randint(2, 6) + 1):
        # 大部分工单从合法布局抽取，另一些从完整料号池抽取，保留无解情形。
        pool = list(parts)
        if nonempty and rng.random() < 0.88:
            pool = sorted(p for p, _ in rng.choice(nonempty))
        needed = rng.sample(pool, rng.randint(1, len(pool)))
        jobs.append(dict(id=f"J{number}", needs=dict.fromkeys(needed, 1)))
    problem = dict(schema="reelplan.problem.v1", machine=machine, jobs=jobs)
    return problem, initial, legal


def minimum(jobs, initial, legal):
    """状态为已完成工单的位掩码和整机布局，允许闲置盘、提前装入以及主动移位。"""
    needs = [set(job["needs"]) for job in jobs]
    goal = (1 << len(jobs)) - 1
    cover = {}
    for on in legal:
        parts = {p for p, _ in on}
        mask = sum(1 << i for i, required in enumerate(needs) if required <= parts)
        if mask:
            cover[on] = mask
    costs = [{} for _ in range(goal + 1)]
    costs[0][initial] = 0
    for done in range(goal):
        for before, cost in costs[done].items():
            for after, mask in cover.items():
                # 无先后约束或耗尽，当前能做的工单都可免费做完。跳过无进展的中间
                # 布局不会增加成本，因为 |C-A| <= |B-A| + |C-B|。
                next_done = done | mask
                if next_done == done:
                    continue
                best = costs[next_done]
                # 先卸下差集再装入差集，两端均合法且锁定不变。移位恰好计一次。
                total = cost + len(after - before)
                if after not in best or total < best[after]:
                    best[after] = total
    return min(costs[goal].values(), default=None)


def check(seed, stats, evidence):
    rng = random.Random(seed)
    problem, initial, legal = generate(rng)
    evidence["problem"] = problem
    machine = problem["machine"]
    coverage = stats["coverage"]
    coverage["breaks"] += bool(machine["breaks"])
    coverage["locked"] += any(row["locked"] for row in machine["initial"])
    coverage["movable_initial"] += any(not row["locked"] for row in machine["initial"])
    coverage["multiple_slots"] += any(f["width"] > 1 for f in machine["feeders"].values())
    coverage["starts"] += any("starts" in f for f in machine["feeders"].values())
    stats["max_layouts"] = max(stats["max_layouts"], len(legal))

    expected = minimum(problem["jobs"], initial, legal)
    evidence["minimum_loads"] = expected
    status = "infeasible" if expected is None else "optimal"
    stats["oracle"][status] += 1
    plan = solve(deepcopy(problem), strategy="joint", budget=BUDGET)
    evidence["plan"] = plan
    if plan["status"] != status:
        raise ValueError("排程状态与布局穷举不一致")
    if expected is None:
        if plan["steps"] or plan["totals"] is not None:
            raise ValueError("无解时仍有动作或汇总")
        return
    if plan["totals"]["loads"] != expected or plan["lower_bound"] != expected:
        raise ValueError("装入次数或已证下界与布局穷举不一致")
    verdict = replay(problem, plan)
    if not verdict["ok"] or verdict["totals"]["loads"] != expected:
        evidence["replay"] = verdict
        raise ValueError("原动作单回放失败或重算次数不符")
    stats["replayed_ok"] += 1

    # 每种非空列表各抽一条，每次从原版开始删，避免前一次错误掩盖下一次。
    for kind in KINDS:
        entries = [(i, j) for i, step in enumerate(plan["steps"]) for j in range(len(step[kind]))]
        if not entries:
            continue
        i, j = rng.choice(entries)
        changed = deepcopy(plan)
        removed = changed["steps"][i][kind].pop(j)
        evidence["deletion"] = dict(step=i + 1, kind=kind, index=j, removed=removed)
        verdict = replay(problem, changed)
        if verdict["ok"] or verdict["step"] != i + 1 or verdict["job"] != plan["steps"][i]["job"]:
            evidence["replay"] = verdict
            raise ValueError("删项后未被拒绝或未定位到首个出错步骤和工单")
        stats["deletions_rejected"][kind] += 1
        del evidence["deletion"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=92213, help="起始种子，每例递增 1")
    parser.add_argument("--cases", type=int, default=100, help="算例数量，默认 100")
    args = parser.parse_args(argv)
    if args.cases < 1:
        parser.error("--cases 应为正整数")
    stats = dict(seed=args.seed, cases=args.cases, passed=0, solver_budget=BUDGET,
                 oracle=Counter(optimal=0, infeasible=0), max_layouts=0, coverage=Counter(),
                 replayed_ok=0, deletions_rejected=dict.fromkeys(KINDS, 0), first_failure=None)
    for seed in range(args.seed, args.seed + args.cases):
        evidence = {"seed": seed}
        try:
            check(seed, stats, evidence)
        except Exception as exc:
            stats["first_failure"] = dict(error=f"{type(exc).__name__} {exc}", **evidence)
            break
        stats["passed"] += 1
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return int(stats["first_failure"] is not None)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
