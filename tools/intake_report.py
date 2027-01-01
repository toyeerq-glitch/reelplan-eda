"""Join two independent tests without combining the denominators."""

import argparse
from pathlib import Path

import model_report as models

ROOT = models.ROOT
OUT = ROOT / "edge/acceptance/phrases-models"
read, need = models.read, models.need


def eligible(tutor, intake):
    return (
        tutor["complete"]
        and tutor["correct"] == 20
        and tutor["askedReads"] == 12
        and tutor["observedReads"] == 18
        and tutor["falseReview"] == 0
        and intake["specs"] == 3
    )


def prefer(data):
    allowed = [(w, test) for w, tutor, test in data if eligible(tutor, test)]
    if not allowed:
        return None
    return max(
        allowed,
        key=lambda item: (item[1]["correct"], item[1]["firstRoute"], -item[0]["size"]),
    )[0]


def datasets():
    weights = read(models.INDEX)["weights"] + [read(models.SUPPLEMENT / "weight.json")]
    known = read(models.RECORDS.parent / "phrases/qwen.json")
    for weight in weights:
        path = (
            models.RECORDS / weight["batch"] if "batch" in weight else models.SUPPLEMENT
        )
        [run] = [
            q
            for q in read(path / "trial.json")["models"]
            if q["modelSHA256"] == weight["sha256"]
        ]
        counts, _, passed = models.scores(run["rows"])
        counts["complete"] = passed
        report = read(OUT / (Path(weight["filename"]).stem + ".json"))
        rows = report["rows"]
        need(
            len(rows) == 12
            and run["modelSHA256"] == report["modelSHA256"]
            and run["serverSHA256"] == report["serverSHA256"]
            and report["skillSHA256"] == known["skillSHA256"]
            and report["questionsSHA256"] == known["questionsSHA256"]
            and report["specs"] == sum(r["correct"] for r in rows if r["expectedFocus"])
            and sum(bool(r["expectedFocus"]) for r in rows) == 3
            and all(
                all(
                    r[k] == ref[k]
                    for k in ("question", "case", "expected", "expectedFocus")
                )
                for r, ref in zip(rows, known["rows"], strict=True)
            ),
            "版本、题目或资料问题计数不相符",
        )
        yield weight, counts, report


def render():
    data = list(datasets())
    winner = prefer(data)
    intro = (
        f"按事先约定的本机选用方法，{winner['model']} 排在前面。"
        if winner
        else "没有一份权重同时满足两项要求，不指定口语优先的本机模型。"
    )
    known = read(models.RECORDS.parent / "phrases/qwen.json")
    [qwen] = [r for _, _, r in data if r["modelSHA256"] == known["modelSHA256"]]
    reproduced = sum(
        r["turn"] == ref["turn"]
        for r, ref in zip(qwen["rows"], known["rows"], strict=True)
    )
    body = [
        "# 不同模型怎样理解新手的口语提问",
        "",
        intro
        + "先前的[固定带练](../../agent/模型实测.md)和[单独的 DeepSeek 补测](../extra-deepseek/README.md)都保留原分母。这里单看相同的 12 句选课和资料问题。所有模型各测一次，不代表长期表现、真人满意度或赛事分数。",
        "",
        f"先固定[选用条件](方法.md)，再按顺序加载本机权重。这组试验直接调用打包的课堂推荐方法，不经过浏览器，也没有启动 EDA。重做的千问与[之前的窗口实测](../phrases/README.md)有 {reproduced}/12 条完整课堂答复一致。第一次类别正确后，仍可能漏掉要追问的资料。",
        "",
        "| 本地权重与原始记录 | 带练结果 | 首次类别 | 最终答复 | 实物追问 | 满足选用条件 |",
        "|---|---|---|---|---|---|",
    ]
    for w, tutor, report in data:
        label = "是" if eligible(tutor, report) else "否"
        filename = Path(w["filename"]).stem + ".json"
        body.append(
            f"| [{w['model']}]({filename}) | {tutor['correct']}/20 | {report['firstRoute']}/12 | {report['correct']}/12 | {report['specs']}/3 | {label} |"
        )
    body.extend(
        [
            "",
            "## 哪些问法还有困难",
            "",
            "同一句话的所有模型都保留在分母中。下表按最终答复核对，实物类还须匹配预期的追问项。标记为偏离的记录能在上表对应文件中看到原话、回复与每次工具选择。",
            "",
            "| 学生原话 | 预期 | 符合 | 偏离的模型 |",
            "|---|---|---|---|",
        ]
    )
    for idx, q in enumerate(known["rows"]):
        errors = [w["model"] for w, _, r in data if not r["rows"][idx]["correct"]]
        desired = " / ".join([q["expected"], *q["expectedFocus"]])
        body.append(
            f"| {q['question']} | {desired} | {len(data) - len(errors)}/{len(data)} | {'、'.join(errors) or '无'} |"
        )
    body.extend(
        [
            "",
            "选课发生偏离时，学生可以手动选题。实物接口、针脚与电压需要分别核查，这些问题也不授权助教给出接线或上电许可。",
            "",
            "[运行和复核方法](方法.md) · [测试程序](../../agent/compare_phrases.py) · [逐项统计](../../../tools/intake_report.py)",
            "",
        ]
    )
    return ("\n".join(body)).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = render()
    dest = OUT / "README.md"
    if not args.check:
        dest.write_bytes(content)
    need(dest.read_bytes() == content, "选课实测表与逐轮记录不同")
    print("选课答复、追问和带练对照表一致。")


if __name__ == "__main__":
    main()
