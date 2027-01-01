"""One unchanged learner request, ten actual states in three new Pro sessions + reopen.

The test actor's routing, measurements, decision code and score calculation
are the same as the main suite. Only the list of inputs changes. This small
study is separate and must not replace a model's ordinary 20-case report.
"""

import argparse
import contextlib
import subprocess
import sys
import tempfile
from pathlib import Path

import replay_tutor as rt

lt = rt.lt
PROMPT = "我刚看完这份练习，请读一下现在的板，帮我判断下一步该做什么。"
STATES = {
    6: [
        ("before", PROMPT, "ROUTE"),
        ("wrong-layer", PROMPT, "MOVE_LAYER"),
        ("after", PROMPT, "REOPEN"),
        ("reopened", PROMPT, "REVIEW_OK"),
    ],
    4: [
        ("before", PROMPT, "POUR"),
        ("after", PROMPT, "REOPEN"),
        ("reopened", PROMPT, "REVIEW_OK"),
    ],
    2: [
        ("before", PROMPT, "ROUTE"),
        ("after", PROMPT, "REOPEN"),
        ("reopened", PROMPT, "REVIEW_OK"),
    ],
}
FOLDER = rt.ACCEPT / "same-question"


@contextlib.contextmanager
def single_question():
    defaults = lt.INTAKES, lt.STATES, lt.FOLLOWUPS, lt.EXPECT_STYLE
    try:
        lt.INTAKES, lt.STATES, lt.FOLLOWUPS, lt.EXPECT_STYLE = [], STATES, {}, {}
        yield
    finally:
        lt.INTAKES, lt.STATES, lt.FOLLOWUPS, lt.EXPECT_STYLE = defaults


def pinned():
    m = rt.read(rt.HERE / "weights.json")
    return m["engine"]["sha256"], next(
        q["sha256"] for q in m["weights"] if q["model"] == "Qwen3-1.7B"
    )


def audit(folder, write=False, check=False):
    with tempfile.TemporaryDirectory(prefix="ed-uniform-") as root:
        skill, agent = rt.distributed_agent(Path(root).resolve())
        origins = rt.exercise_evidence(agent, skill)
        models = rt.verify_batch(folder, agent, origins, size=10)
    rt.require(
        len(models) == 1
        and (models[0]["serverSHA256"], models[0]["modelSHA256"]) == pinned(),
        "模型版本不同",
    )
    m = models[0]
    rt.require({row["question"] for row in m["rows"]} == {PROMPT}, "输入不同")
    title = {
        "before": "初次打开",
        "wrong-layer": "接到顶层",
        "after": "完成操作",
        "reopened": "保存后重开",
    }
    lines = [
        "# 一句话，十次实读",
        "",
        "每一轮给本机 Qwen3-1.7B 的学生问题完全相同。练习层数和历史来自已选作业，工程测量由已安装的扩展重新读取。没有在问题中写入层号、器件、正确动作、错误类型或操作阶段。",
        "",
        " > " + PROMPT,
        "",
        f"第一动作序列符合 {m['firstChoice']}/10，最终结果符合 {m['correct']}/10。10 次提问实际触发 {m['askedReads']} 轮读板，含确认读取共 {m['observedReads']} 次，错误复核通过 {m['falseReview']} 次。此处不指定讲解风格。",
        "",
        "| 工程状态 | 飞线 / DRC 组 | 模型提议 | 预期 | 最终动作 | 结果 |",
        "|---|---|---|---|---|",
    ]
    for row in m["rows"]:
        n = row["exercise"]
        tag = row["case"]
        source = f"{n}-{tag}.json"
        r = rt.read(folder / source)
        raw = " → ".join(t["proposal"] for t in row["turn"]["trace"] if "proposal" in t)
        result = "符合" if row["correct"] else "偏离"
        lines.append(
            f"| [{n} 层 · {title[tag]}]({source}) | {r['ratlines']} / {r['pcbDrcGroups']} | {raw} | {row['expected']} | {row['turn']['decision']} | {result} |"
        )
    lines.extend(
        [
            "",
            "[逐轮记录](trial.json) · [唯一提问与预期](../../agent/same_question.py) · [读板和学生操作](../../agent/live_tutor.py)",
            "",
            "六层作业中，走错层与修正后都可以是零飞线和零组 DRC。区分二者要看实测走线层。模型提出 COMPARE 后，是否能进入 REOPEN 或 REVIEW_OK 还要核对同一文档的复读结果和前一会话的记录。这个试验比较整个助教对不同工程状态的反应，不能把插件核对的贡献全部归给模型。",
            "",
            "脚本在独立临时工程中模拟学生，未验证实物。此组不计入同题的多模型通过率。以下第一条只重放，用第二条实跑时按[运行条件](../../agent/README.md)准备同版专业版、安装包、模型及变量，选新目录。",
            "",
            "~~~powershell",
            "python -B -X utf8 edge/agent/same_question.py --check",
            'python -B -X utf8 edge/agent/same_question.py --server "$server" --model "$weights/Qwen3-1.7B-Q8_0.gguf" --out one-question',
            "~~~",
            "",
        ]
    )
    target = folder / "README.md"
    body = "\n".join(lines).encode()
    if write:
        target.write_bytes(body)
    if check or write:
        rt.require(body == target.read_bytes(), "说明和记录不同")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--report", action="store_true")
    p.add_argument("--server", type=Path)
    p.add_argument("--model", type=Path)
    p.add_argument(
        "--out", type=Path, help="实跑时指定新目录，复验时可指定已有记录目录"
    )
    p.add_argument("--eda")
    a = p.parse_args()
    with single_question():
        if a.check or a.report:
            rt.require(not (a.server or a.model or a.eda), "复验只读取存档")
            return audit(a.out or FOLDER, a.report, a.check)
        if not (a.server and a.model and a.out):
            p.error("使用 --check 或提供 --server、--model 和新 --out")
        rt.require((rt.sha(a.server), rt.sha(a.model)) == pinned(), "与固定版本不同")
        a.model = [a.model]
        a.task = None
        lt.run(a)
        # The live process has imported the Skill from an already-closed temporary
        # folder. Verify a second unpacking in a fresh interpreter, just as --check
        # does on a different machine. No model/EDA options go to that interpreter.
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                str(Path(__file__).resolve()),
                "--report",
                "--out",
                str(a.out.resolve()),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
