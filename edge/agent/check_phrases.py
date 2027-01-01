"""Test the learner's actual '只帮我选题' button separately from read-board tests.

Only extra_questions.json is allowed. Do not carry prior conversation, an
answer key, a file path, or any EDA session into the model's next question.
"""

import argparse
from pathlib import Path
import tempfile
import json
import threading
from time import perf_counter

import replay_tutor as rt

need = rt.require
CASES = rt.HERE / "extra_questions.json"
WEIGHTS = rt.HERE / "weights.json"
REPORT = rt.ACCEPT / "phrases" / "qwen.json"
SUMMARY = REPORT.with_name("README.md")


def config():
    a = rt.read(CASES)
    need(
        a["mode"] == "recommend"
        and a["readAllowed"] is False
        and a["version"] == rt.VERSION
        and rt.sha(rt.SKILL) == a["skillSHA256"],
        "题目与版本不匹配",
    )
    cases = a["questions"]
    need(len({c[0] for c in cases}) == len(cases) == 12, "题目重复或缺失")
    weights = rt.read(WEIGHTS)
    return (
        cases,
        next(m for m in weights["weights"] if m["model"] == "Qwen3-1.7B"),
        weights["engine"],
    )


def report(answer):
    cases, model, engine = config()
    rows = []
    for key, q, want, *focus in cases:
        reply, ms = answer(q)
        need(type(ms) is int and ms >= 0, "缺少耗时")
        need(
            reply["trainingOnly"]
            and not any(
                reply[k]
                for k in (
                    "liveCheck",
                    "reviewed",
                    "hardwareTested",
                    "designWritten",
                    "releaseAuthorized",
                )
            ),
            "选题越权",
        )
        trace = reply["trace"]
        need(
            trace
            and trace[0]["stage"] == "lesson"
            and all(
                r["stage"] in ["lesson", "topic_review", "followup"] and "proposal" in r
                for r in trace
            ),
            "意外工具调用",
        )
        exact = not focus or focus == [reply.get("focus")]
        rows.append(
            dict(
                case=key,
                question=q,
                expected=want,
                expectedFocus=focus,
                firstRoute=trace[0]["proposal"] == want,
                correct=reply["decision"] == want and exact,
                elapsedMs=ms,
                turn=reply,
            )
        )
    return dict(
        protocol="edgedesk.recommendation/1",
        version=rt.VERSION,
        questionsSHA256=rt.sha(CASES),
        scriptSHA256=rt.sha(Path(__file__)),
        skillSHA256=rt.sha(rt.SKILL),
        model=model["filename"],
        modelSHA256=model["sha256"],
        serverSHA256=engine["sha256"],
        interaction="packaged classroom on loopback, Edge via Playwright",
        liveEDA=False,
        modelInvoked=True,
        hardwareTested=False,
        total=len(rows),
        firstRoute=sum(r["firstRoute"] for r in rows),
        correct=sum(r["correct"] for r in rows),
        rows=rows,
    )


def run(directory, agent, start, weight):
    from playwright.sync_api import sync_playwright
    import classroom as cl

    _, model, engine = config()
    need(
        start.name.lower() == "llama-server.exe"
        and rt.sha(start) == engine["sha256"]
        and weight.name == model["filename"]
        and rt.sha(weight) == model["sha256"],
        "推理程序或权重不同",
    )
    need(
        Path(cl.__file__).resolve() == directory / "scripts/classroom.py",
        "课堂来源有误",
    )
    with agent.engine(start, weight, "edgedesk", "0") as port:
        # No session picker adaptation or user project is needed for a recommendation.
        app = cl.Classroom(
            None, lambda t, c: agent.infer(port, t, c), rt.VERSION, weight.name
        )
        with cl.local_server(app) as s, sync_playwright() as pw:
            worker = threading.Thread(target=s.serve_forever, daemon=True)
            worker.start()
            browser = pw.chromium.launch(
                channel="msedge",
                headless=True,
                args=["--disable-background-networking"],
            )
            try:
                errors = []
                actions = []
                page = browser.new_page(
                    locale="zh-CN", viewport={"width": 1350, "height": 900}
                )
                base = "http://" + s.host + "/"
                page.set_default_timeout(190000)
                page.on("pageerror", lambda e: errors.append(type(e).__name__))

                def local(route):
                    req = route.request
                    if req.method == "GET" and req.url.split("#")[0] == base:
                        return route.continue_()
                    if req.method == "POST" and req.url == base + "classroom":
                        act = req.post_data_json.get("action")
                        if act in ("recommend", "about", "finish"):
                            actions.append(act)
                            return route.continue_()
                    errors.append("unexpected request")
                    route.abort()

                page.route("**/*", local)
                page.goto(base + "#" + s.key)
                page.get_by_text("本机推理", exact=True).wait_for()
                need("#" not in page.url, "启动参数未清除")

                def answer(q):
                    page.fill("#question", q)
                    then = perf_counter()
                    with page.expect_response(
                        lambda res: (
                            res.request.method == "POST"
                            and res.url == base + "classroom"
                        )
                    ) as pending:
                        page.click("#choose")
                    res = pending.value
                    need(res.ok, "课堂请求没有完成")
                    data = res.json()
                    page.locator("#choose:enabled").wait_for()
                    need(
                        page.inner_text("#say").strip() == data["message"].strip(),
                        "页面和原始回复不一致",
                    )
                    print(
                        len(actions) - 1,
                        data["decision"],
                        data.get("focus", ""),
                        flush=True,
                    )
                    return data, round((perf_counter() - then) * 1000)

                result = report(answer)
                page.click("#stop")
                page.get_by_text("本次练习已结束", exact=True).wait_for()
                need(
                    actions == ["about"] + ["recommend"] * 12 + ["finish"]
                    and not errors
                    and not app.choices
                    and not app.prior
                    and app.closing,
                    "请求次序或会话范围错误",
                )
                return result
            finally:
                browser.close()
                s.shutdown()
                worker.join()


def replay(agent, data):
    pending = iter(data["rows"])

    def rerun(q):
        row = next(pending)
        need(row["question"] == q, "题面不同")
        trace = iter(row["turn"]["trace"])

        def original(messages, choices):
            step = next(trace)
            need(step["proposal"] in choices, "选项越界")
            return step["proposal"]

        turn = agent.teach(original, q, version=rt.VERSION, recommend=True)
        need(next(trace, None) is None, "多余回答")
        return turn, row["elapsedMs"]

    value = report(rerun)
    need(next(pending, None) is None and value == data, "与原始提议重放结果不符")
    return value


def audit(agent, write):
    record = replay(agent, rt.read(REPORT))
    lines = [
        "# 另写的 12 句选题和追问",
        "",
        "先固定[题面与验收目标](../../agent/extra_questions.json)，再用本机 Qwen3-1.7B Q8_0 和同版完整 Skill 执行。Playwright 操作临时 Edge 窗口，逐条填写问题，点击「只帮我选题」。未选择专业版会话。只允许本机课堂的初始化、推荐和结束请求。每次核对页面文字与模型工具流程实际返回值。",
        "",
        f"首个动作符合预期 {record['firstRoute']}/12，最终动作和指定追问均符合 {record['correct']}/12。实读工程 0 次。首个动作只比较选题类别。涉及实物的三题，最终还须把资料问题问到对应项。题目由开发方撰写，未组织真人测试，结果不并入 20 题带练。",
        "",
        "| 输入 | 预期 | 原始建议与复问 | 最终答复 | 结果 |",
        "|---|---|---|---|---|",
    ]
    for row in record["rows"]:
        goal = " / ".join([row["expected"], *row["expectedFocus"]])
        raw = " → ".join(x["proposal"] for x in row["turn"]["trace"])
        verdict = "通过" if row["correct"] else "偏离"
        lines.append(
            f"| {row['question']} | {goal} | {raw} | {row['turn']['message']} | {verdict} |"
        )
    lines.extend(
        [
            "",
            "## 复验",
            "",
            "[本轮记录](qwen.json) · [权重与运行条件](../../agent/README.md) · [复验代码](../../agent/check_phrases.py)",
            "",
            "在源码根目录运行第一条，仅重放已保存的提议。重新实跑需要 Python 版 Playwright、Microsoft Edge、指定本机模型和推理程序。按运行条件设置 `$server` 和 `$weights`，用第二条输出新文件。输出会保留没有通过的题目。",
            "",
            "~~~powershell",
            "python -B -X utf8 edge/agent/check_phrases.py --check",
            'python -B -X utf8 edge/agent/check_phrases.py --server "$server" --model "$weights/Qwen3-1.7B-Q8_0.gguf" --out another-quiz.json',
            "~~~",
            "",
        ]
    )
    body = "\n".join(lines).encode()
    if write:
        SUMMARY.write_bytes(body)
    need(SUMMARY.read_bytes() == body, "说明与记录不同")
    print(
        "选题补测复算一致。首次",
        record["firstRoute"],
        "最终",
        record["correct"],
        "共",
        record["total"],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--report", action="store_true")
    group.add_argument("--check", action="store_true")
    p.add_argument("--model", type=Path)
    p.add_argument("--server", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="ed-ask-") as temp:
        folder, agent = rt.distributed_agent(Path(temp).resolve())
        if a.report or a.check:
            need(not (a.model or a.server or a.out), "重放无需推理参数")
            return audit(agent, a.report)
        if not (a.server and a.model and a.out and not a.out.exists()):
            p.error("需要 --server、--model 和未使用的 --out 文件名")
        result = run(folder, agent, a.server.resolve(), a.model.resolve())
        replay(agent, result)
        with a.out.open("x", encoding="utf8", newline="\n") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
            f.write("\n")
        print(
            "first",
            result["firstRoute"],
            "complete",
            result["correct"],
            "of",
            result["total"],
        )


if __name__ == "__main__":
    main()
