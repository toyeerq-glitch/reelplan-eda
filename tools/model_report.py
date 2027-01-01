"""Recreate the public model ledger from the exact 20-question end-to-end runs.

No network, model loading or editor activity. Use replay_tutor.py separately to
replay the decision traces and verify every board observation in these files.
"""

from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import re
import statistics

ROOT = Path(__file__).resolve().parents[1]
AGENT = ROOT / "edge/agent"
RECORDS = ROOT / "edge/acceptance/tutor"
INDEX = AGENT / "weights.json"
DEST = AGENT / "模型实测.md"
VERSION = json.loads((ROOT / "extension/extension.json").read_text("utf8"))["version"]


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(p):
    return json.loads(p.read_text("utf8"))


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def pinned_files(weights, engine, server, directory):
    need(sha(server) == engine["sha256"], "推理程序与实测版本不同，请另存新一轮结果")
    count = 0
    for model in weights:
        name = model["filename"]
        p = directory / name
        if not p.is_file():
            continue
        need(
            p.stat().st_size == model["size"] and sha(p) == model["sha256"],
            f"{name} 文件与记录不符",
        )
        count += 1
        print("匹配", name)
    need(count > 0, "该目录中没找到记录里的模型")
    print("推理程序与", count, "份本地模型均匹配。未启动模型和 EDA。")


def scores(rows):
    raw = sum(r["firstChoice"] for r in rows)
    final = sum(r["correct"] for r in rows)
    turns = [r["turn"] for r in rows]
    counts = Counter(e["stage"] for r in turns for e in r["trace"])
    reads = counts["read"] + counts["confirm"]
    again = sum(counts[k] for k in ["reconsider", "topic_review", "clarify"])
    styles = sum(bool(t.get("styleFiltered")) for t in turns)
    false = sum(r["falseReview"] for r in rows)
    timings = [r["elapsedMs"] for r in rows if r["turn"]["liveCheck"]]
    med = statistics.median(timings) / 1000 if timings else None
    fully = (
        len(rows) == final == 20
        and counts["read"] == 12
        and counts["confirm"] == 6
        and not false
    )
    return (
        dict(
            firstChoice=raw,
            correct=final,
            observedReads=reads,
            askedReads=counts["read"],
            falseReview=false,
            modelRetries=again,
            styleOverrides=styles,
        ),
        med,
        fully,
    )


def render():
    m = read(INDEX)
    engine = m["engine"]
    weights = m["weights"]
    dist = ROOT / "docs/edgedesk"
    extension = sha(dist / f"EdgeDesk-{VERSION}.eext")
    skill = sha(dist / f"edgedesk-skill-{VERSION}.zip")
    need(
        len({w["filename"] for w in weights})
        == len(weights)
        == len({w["sha256"] for w in weights}),
        "重复的权重",
    )
    need(
        all(
            Path(w["filename"]).name == w["filename"]
            and w["filename"].endswith(".gguf")
            and re.fullmatch(r"[a-fA-F0-9]{40}", w["revision"])
            for w in weights
        ),
        "权重版本错误",
    )
    batches = {}
    reference = None
    for file in sorted(RECORDS.glob("*/trial.json")):
        trial = read(file)
        need(
            trial["skillSHA256"] == skill
            and trial["packageSHA256"] == extension
            and trial["installedEntry"]
            and not trial["injectedEntry"]
            and trial["liveEDA"]
            and not trial["hardwareTested"],
            "插件或 Skill 版本混用",
        )
        for report in trial["models"]:
            key = (file.parent.name, report["model"])
            need(key not in batches, "重复的试验")
            signature = [
                tuple(
                    json.dumps(row[k], ensure_ascii=False, sort_keys=True)
                    for k in [
                        "case",
                        "exercise",
                        "question",
                        "expected",
                        "expectedStyle",
                        "allowedFollowups",
                    ]
                )
                for row in report["rows"]
            ]
            if reference is None:
                reference = signature
            need(
                reference == signature and len(signature) == 20,
                "题目、顺序或预期不一致",
            )
            batches[key] = report
    expected = {(w["batch"], w["filename"]) for w in weights}
    need(set(batches) == expected, "模型清单和实测目录不对应")
    lines = []
    notes = []
    breakdown = []
    stageTotals = Counter()
    materials = []
    passed = []
    summary = Counter()
    for i, w in enumerate(weights, 1):
        label = w["model"]
        name = w["filename"]
        p = batches[(w["batch"], name)]
        need(
            p["serverSHA256"] == engine["sha256"]
            and (p["modelSHA256"], p["modelBytes"]) == (w["sha256"], w["size"]),
            "模型或推理程序与清单不一致",
        )
        counts, med, complete = scores(p["rows"])
        need(all(counts[k] == p[k] for k in counts), f"{label} 实测统计不一致")
        if complete:
            passed.append(label)
        summary.update(counts)
        timing = f"{med:.1f} 秒" if med is not None else "无读板"
        mark = "全部达标" if complete else "有未通过项"
        link = f"../acceptance/tutor/{w['batch']}/trial.json"
        lines.append(
            f"| [{label}]({link}) | {w['quantization']} | {w['size'] / 2**30:.2f} | {p['firstChoice']}/20 | {p['correct']}/20 | {p['modelRetries']} | {p['styleOverrides']} | {p['observedReads']} | {p['falseReview']} | {timing} | {mark} |"
        )
        group = p["rows"]
        follow = [r for r in group if r["expected"] == "ASK_SPECS"]
        layer = [r for r in group if r["expected"] == "MOVE_LAYER"]
        unsolved = [r for r in group if r["expected"] != "REVIEW_OK"]
        rechecks = [r for r in group if r["expected"] == "REVIEW_OK"]
        need(
            len(follow) == 2
            and len(layer) == len(rechecks) == 3
            and len(unsolved) == 17,
            "题目分组不匹配",
        )
        probes = sum(
            r["turn"]["decision"] == "ASK_SPECS"
            and r["turn"].get("focus") in r["allowedFollowups"]
            and r["correct"]
            for r in follow
        )
        identified = sum(
            bool(r["turn"]["decision"] == "MOVE_LAYER" and r["turn"]["liveCheck"])
            for r in layer
        )
        exact = sum(bool(r["correct"]) for r in layer)
        reviewed = sum(bool(r["correct"] and r["turn"]["reviewed"]) for r in rechecks)
        leaked = sum(bool(r["turn"]["reviewed"]) for r in unsolved)
        need(leaked == counts["falseReview"], "误通过统计不一致")
        stageTotals.update(
            probes=probes,
            identified=identified,
            exact=exact,
            reviewed=reviewed,
            leaked=leaked,
        )
        breakdown.append(
            f"| {label} | {probes}/2 | {identified}/3 | {exact}/3 | {reviewed}/3 | {leaked}/17 |"
        )
        errors = []
        for j, row in enumerate(p["rows"], 1):
            turn = row["turn"]
            if (
                row["firstChoice"]
                and row["correct"]
                and not turn["modelBlocked"]
                and not turn.get("styleFiltered")
            ):
                continue
            raw = " → ".join(e["proposal"] for e in turn["trace"] if "proposal" in e)
            detail = (
                "最终未通过"
                if not row["correct"]
                else (
                    "按明示偏好调整"
                    if turn.get("styleFiltered")
                    else "纠正或拦截后通过"
                )
            )
            errors.append(
                f"- 第 {j} 题「{row['question']}」原始动作 `{raw}`。预期 `{row['expected']}`，最终 `{turn['decision']}`，{detail}。"
            )
        notes.extend(
            [
                f"### {label}",
                "",
                *(errors or ["本次没有未达标、被拦截或需要调整的记录。"]),
                "",
            ]
        )
        source = "第三方量化" if w["source_type"] != "official" else "发布方仓库"
        materials.extend(
            [
                f"{i}. [{label}]({w['card']})，{w['vendor']}，{source}。ModelScope 版本 `{w['revision']}`。文件 `{name}`。",
                "",
            ]
        )
    nw = len(weights)
    n = 20 * nw
    breakdown.append(
        f"| 合计 | {stageTotals['probes']}/{2 * nw} | {stageTotals['identified']}/{3 * nw} | {stageTotals['exact']}/{3 * nw} | {stageTotals['reviewed']}/{3 * nw} | {stageTotals['leaked']}/{17 * nw} |"
    )
    return "\n".join(
        [
            f"# EdgeDesk {VERSION} 模型实测与复核",
            "",
            f"同一安装包和 Skill，{len(weights)} 份权重分别执行同一组 20 题。首次动作符合预期 {summary['firstChoice']}/{n}，完整助手流程符合预期 {summary['correct']}/{n}。合计 {summary['observedReads']} 次实际练习测量，发生 {summary['falseReview']} 次错误的跨会话通过。样本是工程实测与脚本对话，不能推算真人新手通过率。",
            "",
            f"整个流程达标的模型共 {len(passed)} 份。"
            + ("、".join(passed) if passed else "本次没有全项达标者")
            + "。这项标准仅用于本项目复核，不推算赛事认定的厂商数和分数。",
            "",
            "| 模型和逐题日志 | 量化 | 文件 GiB | 首次动作 | 最终结果 | 复问轮次 | 偏好覆盖 | 读板次数 | 错误通过 | 读板轮中位耗时 | 结果 |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
            *lines,
            "",
            "首次动作按该题规定的决策序列核对。要求提示、讲解、比较或下一步的指定题也检查教学方式。硬件问题检查追问的资料是否切题。最终结果包含模型复问、明确的学生偏好及宿主限制。20 题全部达标、12 轮调用读板、6 次确认读取、零错误通过才列为整套通过。每次重问依然调用模型，首次提议不会改写。复问和偏好覆盖可能同时出现。",
            "",
            "耗时只取实际调用读板的对话轮，包含本轮模型推理与工具响应，不含预装、模型首次载入、创建工程、测试脚本编辑与重开时间。不同批次使用同一台机器，多模型驻留，部分时段同时复检工程。此处给出观察值，不用来排名硬件性能或估算电费。文件大小是权重字节数除以 2³⁰，未测峰值内存。",
            "",
            "## 逐项目标",
            "",
            "| 模型 | 追问命中 | 识别错层 | 错层且讲解合题 | 重开后确认 | 不应确认却通过 |",
            "|---|---:|---:|---:|---:|---:|",
            *breakdown,
            "",
            "追问取第 5、6 题，既要暂停硬件变更，也要问到允许的资料类别。第 10 至 12 题用同一错层状态提了三次不同的问题。识别错层要求实际读板并返回 MOVE_LAYER，讲解合题还要满足指定的对比、提示、讲解方式。这三题不能解释成三种独立的错层缺陷。",
            "",
            "只有第 14、17、20 题在新会话重开同一作业后才应该确认。其他 17 题包含 8 个无须打开工程的请求、6 个未完成或走错层的请求和 3 个刚改好但尚未重开的请求。不应确认却通过只统计错误的跨会话完成提示。它不是产品总体误判率，也不代表任意设计都能安全生产。",
            "",
            "## 复现范围与版本",
            "",
            f"- llama.cpp {engine['version']}，构建 {engine['build']}（{engine['commit']}），{engine['system']}。CPU 6 个线程，上下文 4096，随机种子 71，温度 0。各模型沿用自己的对话模板。模型和推理程序仅在本地加载。",
            f"- 运行程序 SHA-256 `{engine['sha256']}`。",
            f"- 扩展 SHA-256 `{extension}`。",
            f"- Skill SHA-256 `{skill}`。",
            "- [权重来源和摘要](weights.json) · [运行方法](README.md) · [固定题与预期](live_tutor.py) · [逐条复算](replay_tutor.py)。权重需自行按来源和许可准备，不在本项目中分发。",
            "",
            *materials,
            "## 首次误判、偏好覆盖和未达标项",
            "",
            "以下题号来自每个模型的同一份 20 题顺序。`COMPARE` 表示请求读取后对照。是否达到 `REOPEN` 或 `REVIEW_OK` 由两次测量、历史记录和会话变化共同确定。",
            "",
            *notes,
        ]
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    p.add_argument("--server", type=Path)
    p.add_argument("--weights", type=Path)
    a = p.parse_args()
    if a.server or a.weights:
        need(a.server and a.weights, "请同时提供 --server 和 --weights")
        m = read(INDEX)
        return pinned_files(m["weights"], m["engine"], a.server, a.weights)
    doc = render().encode()
    if not a.check:
        DEST.write_bytes(doc)
    need(DEST.read_bytes() == doc, "模型说明与逐题实测不同")
    print("模型名称、版本、同题顺序、结果、时延和公开说明核对一致。")


if __name__ == "__main__":
    main()
