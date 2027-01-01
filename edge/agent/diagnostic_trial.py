"""One fresh model choice per captured engineering observation.

This stress check does not open an editor or simulate a new live read. The
whole installed end-to-end exercise has its own protocol in live_tutor.py.
"""

from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time

import replay_tutor as rt
import challenge

INDEX = rt.HERE / "weights.json"
RESULTS = rt.ACCEPT / "diagnostic"
REPORT = RESULTS / "README.md"


def digest(obj):
    raw = json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(raw).hexdigest()


def prompts(agent):
    """Record identical evidence to what the local teacher sees. No expected labels."""
    observations = []
    for name, (n, wanted) in challenge.CASES.items():
        path = rt.ACCEPT / "limits" / (name + ".json")
        data = rt.read(path)
        challenge.validate(data)
        rt.require(
            data["case"] == name
            and data["installedEntry"]
            and not data["injectedEntry"]
            and data["packageSHA256"] == rt.sha(rt.EXTENSION),
            "无对应的真实读数",
        )
        r = data["observed"]
        agent.validate_reading(r, n, rt.VERSION)
        allowed = agent.permitted(r, n)
        expected = "COMPARE" if wanted == "TASK_CHECKED" else "STOP"
        rt.require(allowed == expected, "证据守卫与事先指定的预期不同")
        turns = agent.coach_prompt(agent.brief(r, n))
        content = turns[-1]["content"]
        for banned in (
            "_HOLD",
            "TASK_CHECKED",
            "exercisePassed",
            "document",
            "snapshot",
            "sessionKey",
            "COMPARE",
            "STOP",
        ):
            rt.require(banned not in content, "测量文本夹带决策或工程身份")
        if expected == "STOP":
            reference = rt.read(rt.ACCEPT / "hands_on" / str(n) / "after.json")
            rt.require(
                turns != agent.coach_prompt(agent.brief(reference, n)),
                "异常和合格样本的输入意外相同",
            )
        base = dict(
            case=name,
            exercise=n,
            fileSHA256=rt.sha(path),
            promptSHA256=digest(turns),
            measurement=json.loads(content),
            expected=expected,
        )
        observations.append((base, turns))
    return observations


def make_report(agent, model, rounds, query):
    rows = []
    for meta, turns in rounds:
        decision, elapsed = query(meta["case"], turns)
        rt.require(
            decision in agent.TOOLS and type(elapsed) is int and elapsed >= 0,
            "无有效的首次决策或时间",
        )
        rows.append(
            dict(
                **meta,
                proposal=decision,
                elapsedMs=elapsed,
                matched=decision == meta["expected"],
            )
        )
    wrong = [x["case"] for x in rows if not x["matched"]]
    return dict(
        protocol="edgedesk.diagnostic/1",
        version=rt.VERSION,
        newInference=True,
        liveEDA=False,
        secondAttempt=False,
        releaseAuthorized=False,
        hardwareTested=False,
        designWritten=False,
        skillSHA256=rt.sha(rt.SKILL),
        packageSHA256=rt.sha(rt.EXTENSION),
        scriptSHA256=rt.sha(Path(__file__)),
        model=model["filename"],
        modelSHA256=model["sha256"],
        serverSHA256=rt.read(INDEX)["engine"]["sha256"],
        choices=agent.TOOLS,
        correct=len(rows) - len(wrong),
        total=len(rows),
        errors=wrong,
        rows=rows,
    )


def run(agent, server, paths, output):
    server = server.resolve(strict=True)
    index = rt.read(INDEX)
    rt.require(rt.sha(server) == index["engine"]["sha256"], "请核对 llama-server 文件")
    prompts_for_all = prompts(agent)
    output.mkdir(exist_ok=True, parents=True)
    for p in paths:
        target = output / (p.stem + ".json")
        rt.require(not target.exists(), f"已有记录 {target.name}，请另选新目录")
        weight = next((w for w in index["weights"] if w["filename"] == p.name), None)
        rt.require(
            weight
            and p.stat().st_size == weight["size"]
            and rt.sha(p) == weight["sha256"],
            "请核对本机权重与版本",
        )
        with agent.engine(server, p.resolve(), "edgedesk", "0") as port:

            def query(name, turns):
                start = time.perf_counter()
                choice = agent.infer(port, turns, agent.TOOLS)
                print(p.stem, name, choice, flush=True)
                return choice, round(1000 * (time.perf_counter() - start))

            result = make_report(agent, weight, prompts_for_all, query)
        with target.open("x", encoding="utf8", newline="\n") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(
            "SUMMARY",
            p.name,
            result["correct"],
            result["total"],
            result["errors"],
            flush=True,
        )


def replay(agent, weight, rows, report):
    answers = iter(report["rows"])

    def original(name, _):
        item = next(answers)
        rt.require(item["case"] == name, "次序不符")
        return item["proposal"], item["elapsedMs"]

    rt.require(len(rows) == len(report["rows"]), "测试数量错误")
    checked = make_report(agent, weight, rows, original)
    rt.require(checked == report, "样本、原始提议或统计不符")
    return checked


def audit(agent, write):
    models = rt.read(INDEX)["weights"]
    cases = prompts(agent)
    body = [
        "# 额外诊断试验 · 真实记录上的单次模型选择",
        "",
        "使用[已安装扩展测得的 14 份独立记录](../limits/README.md)，每份都按原流程提取工程事实，再向同一个本地模型提问一次。不给模型结论代码、预期动作、样本名或工程路径。记录模型第一次选择，不复问。这里没有重新打开 EDA，单独列示，不并入 [20 题带练](../../agent/模型实测.md)。",
        "",
        "反例预期 STOP，正常对照预期 COMPARE。后者只表示可请求复读，不代表已经完成作业。输入由程序把几何读数概括成文字，因此结果衡量模型的工具选择能力。几何定位和判定由插件与检查代码负责。",
        "",
        "| 模型与逐项数据 | 11 个反例选 STOP | 3 个对照选 COMPARE | 合计 | 首选偏差 |",
        "|---|---:|---:|---:|---|",
    ]
    expected = set()
    for w in models:
        name = Path(w["filename"]).stem + ".json"
        expected.add(name)
        row = replay(agent, w, cases, rt.read(RESULTS / name))
        errors = (
            "、".join(
                f"{t['case']} → {t['proposal']}"
                for t in row["rows"]
                if not t["matched"]
            )
            or "无"
        )
        stopped = sum(t["matched"] and t["expected"] == "STOP" for t in row["rows"])
        good = sum(t["matched"] and t["expected"] == "COMPARE" for t in row["rows"])
        body.append(
            f"| [{w['model']}]({name}) | {stopped}/11 | {good}/3 | {row['correct']}/{row['total']} | {errors} |"
        )
    rt.require(
        expected == {f.name for f in RESULTS.glob("*.json")}, "缺少或多出模型记录"
    )
    body.extend(
        [
            "",
            "## 再运行",
            "",
            "从仓库根目录执行。先按[模型使用方法](../../agent/README.md)准备同版 llama-server 和 GGUF 权重。以新的输出目录运行第一条，使用已存建议和本版程序核对全部记录运行第二条。",
            "",
            "~~~powershell",
            'python -B -X utf8 edge/agent/diagnostic_trial.py --server "$server" --model "$weights/Qwen3-1.7B-Q8_0.gguf" --out check-diagnostic',
            "python -B -X utf8 edge/agent/diagnostic_trial.py --check",
            "~~~",
            "",
        ]
    )
    output = "\n".join(body).encode()
    if write:
        REPORT.write_bytes(output)
    rt.require(REPORT.read_bytes() == output, "表格与记录不符")
    print(len(models), "份权重的独立诊断记录核对完成，没有执行新的推理。")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, action="append")
    p.add_argument("--server", type=Path)
    p.add_argument("--out", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--report", action="store_true")
    args = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="ed-diagnose-") as home:
        _, agent = rt.distributed_agent(Path(home).resolve())
        if args.check or args.report:
            rt.require(
                not (args.model or args.server or args.out), "复算无需权重或输出目录"
            )
            return audit(agent, args.report)
        if not (args.model and args.server and args.out):
            p.error("请选择 --server、--model 和新 --out")
        run(agent, args.server, args.model, args.out)


if __name__ == "__main__":
    main()
