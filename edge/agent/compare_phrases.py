"""Repeat twelve already published practice questions via the same packaged Classroom.

No browser, editor, student files, remote endpoint, writes to PCB, or API credentials.
The questions have already been used with Qwen. They do not constitute a blind test.
"""

import argparse
import json
import tempfile
from pathlib import Path
from time import perf_counter

import check_phrases as questions
import replay_tutor as rt

HERE = Path(__file__).resolve().parent
RESULT = rt.ACCEPT / "phrases-models"
EXTRA = rt.ACCEPT / "extra-deepseek"
need = rt.require


def index():
    main = rt.read(questions.WEIGHTS)["weights"]
    all_weights = [*main, rt.read(EXTRA / "weight.json")]
    names = {m["filename"]: m for m in all_weights}
    need(
        len(names) == len(all_weights) == len({w["sha256"] for w in all_weights}),
        "重复模型",
    )
    return names


def generate(agent, classroom, weight, infer, elapsed=None):
    cases, _, server = questions.config()
    rows = []
    for tag, q, expected, *focus in cases:
        calls = []

        def ask(messages, allowed, calls=calls):
            fingerprint = agent.digest([messages, allowed])
            choice = infer(fingerprint, messages, allowed)
            need(choice in allowed, "超出动作范围")
            calls.append({"inputSHA256": fingerprint, "choice": choice})
            return choice

        # Recreate the Classroom for each input. No earlier conversation or session.
        app = classroom.Classroom(None, ask, rt.VERSION, weight["filename"])
        start = perf_counter()
        turn = app.handle({"action": "recommend", "question": q})
        ms = round(1000 * (perf_counter() - start)) if elapsed is None else elapsed()
        need(type(ms) is int and ms >= 0, "缺少耗时")
        need(
            not app.prior
            and not app.choices
            and turn["trainingOnly"]
            and not any(
                turn[k]
                for k in (
                    "reviewed",
                    "liveCheck",
                    "designWritten",
                    "hardwareTested",
                    "releaseAuthorized",
                )
            )
            and calls
            and [r["choice"] for r in calls]
            == [row["proposal"] for row in turn["trace"]]
            and all(
                r["stage"] in {"lesson", "topic_review", "followup"}
                for r in turn["trace"]
            ),
            "选课时不应读板、保留工程或伪造提议",
        )
        rows.append(
            {
                "case": tag,
                "question": q,
                "expected": expected,
                "expectedFocus": focus,
                "firstRoute": calls[0]["choice"] == expected,
                "correct": turn["decision"] == expected
                and (not focus or focus == [turn.get("focus")]),
                "turn": turn,
                "elapsedMs": ms,
                "calls": calls,
            }
        )
    return {
        "protocol": "edgedesk.compare-recommendation/1",
        "version": rt.VERSION,
        "model": weight["filename"],
        "modelSHA256": weight["sha256"],
        "serverSHA256": server["sha256"],
        "skillSHA256": rt.sha(rt.SKILL),
        "questionsSHA256": rt.sha(questions.CASES),
        "runnerSHA256": rt.sha(Path(__file__)),
        "interaction": "packaged Classroom.handle / recommend",
        "liveEDA": False,
        "hardwareTested": False,
        "total": len(rows),
        "firstRoute": sum(r["firstRoute"] for r in rows),
        "correct": sum(r["correct"] for r in rows),
        "specs": sum(r["correct"] for r in rows if r["expectedFocus"]),
        "rows": rows,
    }


def verify(agent, classroom, weight, value):
    pending = iter(k for row in value["rows"] for k in row["calls"])
    times = iter(row["elapsedMs"] for row in value["rows"])

    def replay(prompt_id, _messages, _choices):
        call = next(pending, None)
        need(call and call["inputSHA256"] == prompt_id, "问题或备选动作不一致")
        return call["choice"]

    report = generate(agent, classroom, weight, replay, lambda: next(times, None))
    need(next(pending, None) is None and report == value, "逐轮重放不一致")
    return report


def name_of(w):
    return Path(w["filename"]).stem + ".json"


def run(agent, classroom, engine, models, out):
    weights = index()
    need(
        engine.name.lower() == "llama-server.exe"
        and rt.sha(engine) == questions.config()[2]["sha256"],
        "推理程序不匹配",
    )
    out.mkdir(parents=True, exist_ok=False)
    for path in models:
        w = weights.get(path.name)
        need(
            w and path.stat().st_size == w["size"] and rt.sha(path) == w["sha256"],
            "权重与清单不同",
        )
        destination = out / name_of(w)
        need(not destination.exists(), "请勿重复权重")
        with agent.engine(engine, path, "edgedesk", "0") as port:

            def predict(_prompt_id, messages, choices, port=port):
                return agent.infer(port, messages, choices)

            value = generate(agent, classroom, w, predict)
        verify(agent, classroom, w, value)
        with destination.open("x", encoding="utf8", newline="\n") as file:
            file.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
        print(
            w["model"],
            "first",
            value["firstRoute"],
            "final",
            value["correct"],
            "focus",
            value["specs"],
            "miss",
            [r["case"] for r in value["rows"] if not r["correct"]],
            flush=True,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--server", type=Path)
    p.add_argument("--model", action="append", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--check", type=Path, metavar="FOLDER")
    a = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="ed-topics-") as home:
        directory, agent = rt.distributed_agent(Path(home).resolve())
        import classroom

        need(
            Path(classroom.__file__).resolve() == directory / "scripts/classroom.py",
            "课堂版本错误",
        )
        if a.check:
            need(not (a.server or a.model or a.out), "复验不应加载模型")
            all_weights = index()
            files = {name_of(m) for m in all_weights.values()}
            need(
                files == {f.name for f in a.check.glob("*.json")}, "缺少或多出模型记录"
            )
            for m in all_weights.values():
                verify(agent, classroom, m, rt.read(a.check / name_of(m)))
            print(len(files), "份记录逐轮复验完成。未重新推理，没有启动专业版。")
            return
        if not (a.server and a.model and a.out):
            p.error("请指定 --check，或提供 --server、--model 和新 --out")
        run(agent, classroom, a.server, a.model, a.out)


if __name__ == "__main__":
    main()
