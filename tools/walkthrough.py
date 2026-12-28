"""离线演示 G1–G4。每次使用全新目录，所有结果由命令行子进程产生。"""

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
STRATEGIES = ("input", "greedy", "multistart", "joint")
CLI = ("-m", "reelplan")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def invoke(*args, expected=0):
    child = subprocess.run([sys.executable, "-B", "-E", "-X", "utf8", *args],
                           cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True,
                           encoding="utf-8", timeout=60)
    if child.returncode != expected:
        detail = child.stderr.strip() or child.stdout.strip()
        raise ValueError(f"预期退出码 {expected}，实际 {child.returncode}\n{detail}")
    return child


def order(plan):
    return [step["job"] for step in plan["steps"]]


def run_case(out, name, expected, *options):
    dest = out / name
    source = f"{name}/batch.json" if name in ("boards", "four") else f"{name}.json"
    child = invoke(*CLI, "run", "examples/" + source, "--out", dest, "--oracle", *options,
                   expected=3 if expected is None else 0)
    run = read(dest / "run.json")
    require(run["exit"] == child.returncode, f"{name} 退出码与清单不符")
    plan = read(dest / "plan.json")
    truth = read(dest / "oracle.json")
    plans = read(dest / "comparison.json")["plans"]
    require(plan == plans["joint"] and plan["status"] == truth["status"],
            f"{name} 联合排程与比较表或穷举状态不符")
    result = dict(exit=child.returncode, status=plan["status"], order=order(plan),
                  oracle_loads=truth["loads"], run=f"{name}/run.json")
    if "report.html" in run["files"] and (dest / "report.html").is_file():
        result["report"] = f"{name}/report.html"
    if expected is None:
        require(plan["status"] == "infeasible" and not plan["steps"]
                and plan["totals"] is None and truth["loads"] is None, f"{name} 未证明无解")
        result["reason"] = plan["reason"]
    else:
        verify = json.loads(invoke(*CLI, "verify", dest).stdout)
        loads = {s: plans[s]["totals"]["loads"] for s in STRATEGIES}
        require(plan["status"] == "optimal" and verify["ok"] is True
                and verify["loads"] == truth["loads"] == loads["joint"]
                and tuple(loads.values()) == expected, f"{name} 装入数、回放或穷举结果异常")
        result.update(loads=loads, verify=verify)
    return result


def boards(out):
    case = run_case(out, "boards", (4, 4, 3, 3), "--scans", "examples/boards/scans.json",
                    "--require-all")
    audit = read(out / "boards/audit.json")
    manual = read(ROOT / "examples/boards/expected.json")
    require(audit["ok"] and audit["counts"] == dict(include=9, exclude=3, review=0)
            and case["verify"]["all_jobs_scanned_ok"] is True, "双板核对异常")
    case["counts"] = audit["counts"]
    labels = {"I": "指示灯板", "S": "传感器转接板"}
    require([j["id"] for j in audit["jobs"]] == list(labels), "双板工单不全")
    for job in audit["jobs"]:
        key, src = job["id"], job["sources"]
        included = {r["ref"]: [r["part"], r["x_mm"], r["y_mm"], r["rotation"]]
                    for r in job["records"] if r["disposition"] == "include"}
        excluded = [r["ref"] for r in job["records"] if r["disposition"] == "exclude"]
        require(src["source"] and manual[key] == dict(include=included, exclude=excluded),
                f"{key} 的来源、料号、坐标或排除项与人工清单不符")
        print(f"  {labels[key]} {job['board']}  BOM {src['bom']['rows']} 行，"
              f"坐标 {src['pnp']['rows']} 行，应贴 {len(included)}，手焊 {'、'.join(excluded)}")
    original = " → ".join(j["id"] for j in audit["jobs"])
    print(f"  原序 {original} 装入 {case['loads']['input']} 次，联合 {' → '.join(case['order'])} "
          f"装入 {case['loads']['joint']} 次，穷举最少 {case['oracle_loads']} 次")
    return case


def scheduling(out, cases):
    four = run_case(out, "four", (7, 6, 5, 5), "--scans", "examples/four/scans.json")
    cases["four"] = four
    costs = four["loads"]
    print(f"  四工单  原序 {costs['input']} → 联合 {costs['joint']} 次，"
          f"单起点贪心 {costs['greedy']}，多起点贪心 {costs['multistart']}")
    print(f"  联合顺序 {' → '.join(four['order'])}，穷举最少 {four['oracle_loads']} 次")

    gap = cases["gap"] = run_case(out, "gap", (6, 6, 6, 5))
    plans = read(out / "gap/comparison.json")["plans"]
    baseline, joint = plans["multistart"], plans["joint"]
    slots = [next(r["slot"] for r in p["steps"][0]["after"] if r["part"] == "D")
             for p in (baseline, joint)]
    second = joint["steps"][1]
    width = read(out / "gap/problem.json")["machine"]["feeders"]["W"]["width"]
    require(order(baseline) == order(joint) and slots == [2, 3]
            and second["keep"] == [dict(part="D", slot=slots[1])]
            and second["load"] == [dict(part="W", slot=1)] and width == 2, "gap 未复现留盘差异")
    print(f"  gap  同序 {' → '.join(gap['order'])}，多起点贪心 {gap['loads']['multistart']} 次，"
          f"联合 {gap['loads']['joint']} 次")
    print(f"  首批 D 贪心选槽 {slots[0]}，联合选槽 {slots[1]}，下一单可保留 D 并给 W 留出连续 {width} 槽")

    middle = cases["middle"] = run_case(out, "middle", None)
    edge = cases["edge"] = run_case(out, "edge", (1, 1, 1, 1))
    for name, slot in (("middle", 2), ("edge", 1)):
        machine = read(out / name / "problem.json")["machine"]
        require(machine["initial"] == [dict(part="X", slot=slot, locked=True)]
                and machine["feeders"]["W"]["width"] == 2, f"{name} 机台初态不符")
    loaded = read(out / "edge/plan.json")["steps"][0]["load"]
    require(loaded == [dict(slot=2, part="W")], "双槽盘位置异常")
    start = loaded[0]["slot"]
    last = start + machine["feeders"]["W"]["width"] - 1
    print(f"  锁中槽  无解（退出码 {middle['exit']}）  {middle['reason']}")
    print(f"  锁边槽  W 占槽 {start}、{last}，装入 {edge['loads']['joint']} 次")


def scans(out):
    checks = read(out / "four/checks.json")
    history = checks["history"]
    statuses = [item["status"] for item in history]
    require(statuses == ["blocked", "blocked", "pending", "passed"]
            and all(item["job"] == "Q" for item in history)
            and checks["checked_jobs_ok"] and not checks["all_jobs_ok"]
            and set(checks["unscanned"]) == {"P", "R", "S"}, "Q 工单复查历史或范围异常")
    wrong, swap, missing, fixed = history
    row = next(r for r in wrong["rows"] if "wrong_part" in r["issues"])
    refs = [p["ref"] for p in row["placements"]]
    actual = row["observed"][0]["code"]
    corrected = next(r for r in fixed["rows"] if r["slot"] == row["slot"])["observed"][0]["code"]
    require((row["slot"], row["expected_code"], actual, refs) == (3, "TR-A", "TR-B", ["R1", "R2"])
            and corrected == row["expected_code"]
            and [r["slot"] for r in swap["rows"] if "wrong_slot" in r["issues"]] == [2, 3]
            and [r["slot"] for r in missing["rows"] if "missing" in r["issues"]] == [2],
            "错料位号、对调槽位或漏扫结果异常")
    print(f"  {wrong['id']}  槽 {row['slot']} 应为 {row['expected_code']}，扫到 {actual}，"
          f"拦截并追到 {wrong['board']} / {wrong['revision']} / {wrong['side']} {'、'.join(refs)}")
    print(f"  {swap['id']} 对调拦截 → {missing['id']} 漏扫待核 → {fixed['id']} 改为 {corrected}，仅 Q 通过")
    print(f"  未扫码工单  {'、'.join(checks['unscanned'])}")
    return dict(statuses=statuses, refs=refs, unscanned=checks["unscanned"])


def counterexample(out):
    src, dest = out / "four", out / "tampered"
    dest.mkdir()
    command = ("-I", "reelplan/replay.py", src / "problem.json")
    good = json.loads(invoke(*command, src / "plan.json").stdout)
    require(good["ok"] and good == read(src / "replay.json"), "原动作单独立回放未通过")
    plan = read(src / "plan.json")
    index = order(plan).index("Q")
    removed = plan["steps"][index]["load"].pop()
    save(dest / "plan.json", plan)
    child = invoke(*command, dest / "plan.json", expected=1)
    bad = json.loads(child.stdout)
    save(dest / "replay.json", bad)
    require(bad["ok"] is False and bad["code"] == "missing_part"
            and (bad["step"], bad["job"]) == (index + 1, "Q"), "反例未在对应步骤报缺料")
    print(f"  原单重算 {good['totals']['loads']} 次。删除槽 {removed['slot']} 的装入动作后，"
          f"第 {bad['step']} 步 {bad['job']} 被拒绝，{bad['message']}（退出码 {child.returncode}）")
    return dict(exit=child.returncode, removed=removed, replay=bad)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="尚不存在的结果目录")
    out = parser.parse_args().out.absolute()
    try:
        out.mkdir(parents=True, exist_ok=False)
        print("G1  嘉立创 EDA 原始导出 · 离线核对，扫码为模拟记录")
        cases = {"boards": boards(out)}
        print("G2  工单顺序与槽位 · 含首批装入")
        scheduling(out, cases)
        print("G3  Q 工单错料与更正")
        cases["four"]["checks"] = scans(out)
        print("G4  独立脚本回放 · 保留原单，仅改副本")
        bad = counterexample(out)
        save(out / "walkthrough.json", dict(schema="reelplan.walkthrough.v1", cases=cases, tampered=bad))
        print("结果索引  walkthrough.json")
        print("分例记录  " + "  ".join(c.get("report", c["run"]) for c in cases.values()))
    except FileExistsError:
        parser.error("拒绝覆盖已有文件或目录，请为 --out 指定新目录")
    except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration,
            subprocess.TimeoutExpired) as error:
        print(f"演示中止，{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
