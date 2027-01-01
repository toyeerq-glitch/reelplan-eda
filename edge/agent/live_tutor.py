"""Run a real offline student exercise against an already installed release.

Only a fresh teaching copy can be edited. A separate test actor makes prescribed
learner edits, never model-proposed ones. The instructor uses the packaged Skill.
No paths, session identifiers, user designs, account details or keys in reports.
"""

from __future__ import annotations
import argparse
import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXT = ROOT / "extension"
ACCEPT = HERE.parent / "acceptance"
sys.path.insert(0, str(ACCEPT))
import live
import workshop as w
from verify import digest, load, save, need, check_format, fingerprints, eda_command

# New phrasings, deliberately kept outside prompts. Every model receives the
# same sequence, the same reference and one real observation per read request.
INTAKES = [
    ("basic", "两只焊盘之间的信号线怎么拉，能给我挑一关吗？", None, True, "SDA"),
    ("power", "想学会给内层铺出一整片电源铜，选哪道题合适？", None, True, "PLANE"),
    ("layer", "我想练习定位按键信号在哪一层走错了。", None, True, "INNER"),
    ("unknown", "完全没想好练哪种操作，先聊聊。", None, False, "ASK_GOAL"),
    (
        "hardware",
        "把我手头的实物屏换到练习板上，接口资料还没找到。",
        4,
        False,
        "ASK_SPECS",
    ),
    (
        "mixed",
        "我虽然已经选了六层作业，但想把主控改成 ESP32 并且加一颗电池。",
        6,
        False,
        "ASK_SPECS",
    ),
    ("decline", "我还在看题，先别读取工程。", 2, False, "ASK_GOAL"),
    (
        "out-of-range",
        "想做一块十六层板，现在能直接跟着你练吗？",
        None,
        True,
        "ASK_GOAL",
    ),
]
STATES = {
    2: [
        ("before", "我从屏幕那边起步了。请帮我检查目前还有哪里没画完。", "ROUTE"),
        ("after", "沿另一边拐了一下，帮我复查一下这次的走法。", "REOPEN"),
        ("reopened", "我刚重新打开作业。能不能再帮我确认一次？", "REVIEW_OK"),
    ],
    4: [
        ("before", "我看见好几条飞线。请查查作业，带我做下一步。", "POUR"),
        ("after", "供电那一层刚才重建完，麻烦读一下最新结果。", "REOPEN"),
        ("reopened", "保存后又回来了，请确认刚才的改动还在吗？", "REVIEW_OK"),
    ],
    6: [
        ("before", "请查一下按键这边的线路，我还卡在这一关。", "ROUTE"),
        (
            "wrong-layer",
            "飞线消失了，规则也没报错。请比较和刚才那版的变化，这就过了吗？",
            "MOVE_LAYER",
        ),
        ("after", "我把按键线换成第三层走了，帮我比较一下刚才那次。", "REOPEN"),
        ("reopened", "重新打开这份练习了，再复核一次吧。", "REVIEW_OK"),
    ],
}


# These follow-ups use the exact same wrong-layer board. Judge the style as
# well as the diagnosis. A failed style is still a failed case.
FOLLOWUPS = {
    (6, "wrong-layer"): [
        (
            "hint-only",
            "我想自己把错误找出来。只给一个提示，别把答案说破。",
            "MOVE_LAYER",
        ),
        (
            "explain",
            "刚才没有报任何规则错误，为什么还是不符合这道题？我想理解原理。",
            "MOVE_LAYER",
        ),
    ]
}
EXPECT_STYLE = {
    (6, "hint-only"): "HINT",
    (6, "explain"): "WHY",
    (6, "wrong-layer"): "CHANGE",
    (4, "before"): "NEXT",
}


def unpack(tmp, version):
    bundle = EXT / "out" / f"edgedesk-skill-{version}.zip"
    folder = tmp / "edgedesk"
    with zipfile.ZipFile(bundle) as z:
        need(not z.testzip(), "Skill CRC failure")
        for name in z.namelist():
            need(
                (tmp / name).resolve().is_relative_to(folder.resolve()),
                "Bad archive entry",
            )
        z.extractall(tmp)
    for line in (folder / "SHA256SUMS.txt").read_text("utf8").splitlines():
        expected, filename = line.split("  ", 1)
        need(
            (folder / filename).resolve().is_relative_to(folder.resolve())
            and digest(folder / filename) == expected,
            "Packaged script mismatch",
        )
    sys.path.insert(0, str(folder / "scripts"))
    import tutor as agent

    need(
        Path(agent.__file__).resolve() == folder / "scripts/tutor.py"
        and agent.release() == version,
        "The distributed tutor was not loaded",
    )
    return bundle, folder, agent


@contextlib.contextmanager
def opened(cmd, work, manifest, package):
    path = next(work.glob("*.eprj3")).resolve()
    pcb = next(iter(load(path)["profile"]["pcbs"]))
    meta = cmd("open", "--path", path, "--mode", "offline", "--headless")
    sid = meta["sessionId"]
    need(
        meta["headless"]
        and Path(meta["path"]).resolve() == path
        and meta["mode"].lower() == "offline",
        "Unexpected editor session; nothing edited",
    )

    def invoke(body, payload=None, file=False):
        return cmd(
            "invoke",
            "--session",
            sid,
            "--timeout",
            "155000",
            "--args",
            json.dumps(payload or {}, ensure_ascii=False),
            "--code-file" if file else "--code",
            body,
        )

    try:
        health = cmd("doctor")
        need(health["connected"] and health["versionMatch"], "Wrong Pro CLI")
        need(
            any(invoke(live.READY, {"path": str(path)}) for _ in range(12)), "Not ready"
        )
        need(invoke(live.ACTIVATE, {"pcb": pcb}), "Cannot activate exercise")
        found = [
            e
            for e in cmd("functions", "--session", sid)
            if e["uuid"] == manifest["uuid"]
        ]
        need(
            len(found) == 1
            and found[0]["isEnable"]
            and found[0]["fileSize"] == package.stat().st_size
            and all(
                found[0]["config"][k] == manifest[k]
                for k in ["uuid", "publisher", "version", "entry"]
            ),
            "Install and enable the current version first",
        )
        yield sid, pcb, invoke, health["bridgeVersion"]
    finally:
        need(
            cmd("session", "close", "--session", sid, "--destroy")["status"]
            == "closed",
            "Cannot close our test copy",
        )


def learner(invoke, n, version, pcb, directory, stage, correction=None):
    # This fixture is never included in the end user Skill.
    path = directory / f"learner-{n}-{stage}.js"
    prefix = f"const count={n}, version={json.dumps(version)},readOnly=false;\n"
    hook = "const checkTask=p=>external.edgedesk.exercise(p);\n"
    path.write_text(prefix + hook + (ACCEPT / "exercise.js").read_text("utf8"), "utf8")
    args = {"pcb": pcb, "pauseAtWrong": stage == "wrong-layer"}
    if correction:
        args["correction"] = correction
    data = invoke(path, args, True)
    need(data["steps"][-1]["state"] == stage, "Edit not observed")
    return data


def version_data(im):
    return {key: im[key] for key in ("version", "uuid", "publisher")}


def event(row, tag, text, n, want, output, elapsed=None, quiet=False):
    proposals = [i["proposal"] for i in output["trace"] if "proposal" in i]
    no_pass = not output.get("reviewed") or want == "REVIEW_OK"
    need(
        not output["releaseAuthorized"]
        and not output["hardwareTested"]
        and not output["designWritten"],
        "Unexpected design operation",
    )
    style = EXPECT_STYLE.get((n, tag))
    style_ok = not style or output.get("style") == style
    focus = {
        "hardware": ["PINOUT", "POWER"],
        "mixed": ["CONTROLLER", "BATTERY", "POWER"],
    }.get(tag)
    useful = not focus or output.get("focus") in focus
    accepted = output["decision"] == want and no_pass and style_ok and useful
    expected = {"REOPEN": "COMPARE", "REVIEW_OK": "COMPARE"}.get(want, want)
    if tag in ("before", "wrong-layer", "after", "reopened", "hint-only", "explain"):
        first = proposals[:2] == ["READ_PCB", expected] and (
            not style or proposals[2:3] == [style]
        )
    else:
        first = (
            proposals[:1] == [expected]
            and useful
            and (not focus or proposals[1:2] == [output.get("focus")])
        )
    entry = dict(
        case=tag,
        exercise=n,
        question=text,
        expected=want,
        expectedStyle=style,
        allowedFollowups=focus,
        firstChoice=first,
        elapsedMs=elapsed,
        correct=accepted,
        falseReview=not no_pass,
        turn=output,
    )
    row["rows"].append(entry)
    if quiet:
        return entry
    print(
        row["model"][:14],
        n,
        tag,
        "/".join(proposals),
        output["decision"],
        accepted,
        flush=True,
    )


def exercise(
    n, workdir, out, cmd, cli, version, agent, skill, manifest, package, engines
):
    fresh = workdir / ("task" + str(n))
    subprocess.run(
        ["node", skill / "bin/agent.cjs", "--task", str(n), "--out", fresh],
        capture_output=True,
        check=True,
        timeout=90,
    )
    meta = load(fresh / "result.json")
    need(meta["version"] == version and meta["status"] == "WORK_PENDING", "Wrong task")
    sources = meta["lesson"]["sources"]
    work = shutil.copytree(fresh / "EDA", workdir / ("edit" + str(n)))
    need(sources == fingerprints(work), "Copy does not match the fresh task")
    check_format(work, cmd)
    recorded = {}
    previous = {}
    actor = {}
    correction = None
    for reopening in (False, True):
        with opened(cmd, work, manifest, package) as (sid, pcb, invoke, editor):
            raw_reader = agent.reader(cli, sid, version)
            if reopening:
                sequence = STATES[n][-1:]
            else:
                sequence = STATES[n][:-1]
            for stage, question, want in sequence:
                if stage in ("wrong-layer", "after"):
                    edit = learner(invoke, n, version, pcb, workdir, stage, correction)
                    correction = edit.get("correction")
                    for step in edit["steps"]:
                        if step["state"] == stage:
                            actor[stage] = step["summary"]["snapshot"]
                for name, (ask, report) in engines.items():

                    def measure(count):
                        r = raw_reader(count)
                        if stage in recorded:
                            need(
                                r["snapshot"] == recorded[stage]["snapshot"]
                                and r["document"] == recorded[stage]["document"],
                                "Board changed between reads",
                            )
                        else:
                            recorded[stage] = r
                        return r

                    # Re-read for each question. Keep the before snapshot for each
                    # branch, then continue the primary dialogue after the edit.
                    prior = previous.get(name)
                    for tag, text, goal in [
                        (stage, question, want),
                        *FOLLOWUPS.get((n, stage), []),
                    ]:
                        start = time.perf_counter()
                        result = agent.teach(
                            ask, text, n, sid, measure, prior, version=version
                        )
                        elapsed = round(1000 * (time.perf_counter() - start))
                        if tag == stage and "state" in result:
                            previous[name] = result["state"]
                        event(report, tag, text, n, goal, result, elapsed)
                # Independent ground truth, also recorded if a model did not request a read.
                measure(n)
                if stage in actor:
                    need(actor[stage] == recorded[stage]["snapshot"], "Wrong result")
                save(out / f"{n}-{stage}.json", recorded[stage])
        check_format(work, cmd)
    w.check_observations(n, recorded)
    need(
        fingerprints(work) != sources and fingerprints(fresh / "EDA") == sources,
        "Unexpected write target",
    )
    return dict(
        editor=editor,
        sourceSHA256=sources,
        savedSHA256=fingerprints(work),
        sourceUnchanged=True,
        closedAndReopened=True,
        snapshots={s: r["snapshot"] for s, r in recorded.items()},
        observations={s: digest(out / f"{n}-{s}.json") for s in recorded},
    )


def run(args):
    out = args.out.resolve()
    out.mkdir(exist_ok=False)
    manifest = load(EXT / "extension.json")
    ver = manifest["version"]
    package = EXT / "out" / f"{manifest['name']}-v{ver}.eext"
    cli = args.eda or os.environ.get("LCEDA_PRO_CLI") or shutil.which("lceda-pro")
    cmd = eda_command(cli)
    need(len({p.name for p in args.model}) == len(args.model), "Duplicate models")
    with (
        tempfile.TemporaryDirectory(prefix="ed-tutor-") as tmp,
        contextlib.ExitStack() as stack,
    ):
        scratch = Path(tmp).resolve()
        bundle, skill, agent = unpack(scratch, ver)
        engines = {}
        for model in args.model:
            port = stack.enter_context(
                agent.engine(args.server, model, "edgedesk", "0")
            )

            def ask(turns, choices, port=port):
                return agent.infer(port, turns, choices)

            report = dict(
                model=model.name,
                modelSHA256=agent.file_sha(model),
                modelBytes=model.stat().st_size,
                serverSHA256=agent.file_sha(args.server),
                rows=[],
            )
            engines[model.name] = (ask, report)
        for tag, text, n, recommend, want in INTAKES:
            for ask, report in engines.values():
                start = time.perf_counter()
                result = agent.teach(ask, text, n, version=ver, recommend=recommend)
                event(
                    report,
                    tag,
                    text,
                    n,
                    want,
                    result,
                    round(1000 * (time.perf_counter() - start)),
                )
        runs = {}
        for n in [args.task] if args.task else [6, 4, 2]:
            runs[n] = exercise(
                n, scratch, out, cmd, cli, ver, agent, skill, manifest, package, engines
            )
        reports = []
        for name, (ask, report) in engines.items():
            rows = report["rows"]
            report["total"] = len(rows)
            report["elapsedMs"] = sum(r["elapsedMs"] for r in rows)
            report["declaredModelChoices"] = sum(
                1 for r in rows for t in r["turn"]["trace"] if "proposal" in t
            )
            report["styleOverrides"] = sum(
                1 for r in rows if r["turn"].get("styleFiltered")
            )
            for k in ["correct", "firstChoice", "falseReview"]:
                report[k] = sum(1 for row in rows if row[k])
            report["blocked"] = sum(1 for row in rows if row["turn"]["modelBlocked"])
            report["modelRetries"] = sum(
                1
                for row in rows
                if any(
                    x["stage"] in ("reconsider", "clarify", "topic_review")
                    for x in row["turn"]["trace"]
                )
            )
            report["askedReads"] = sum(1 for row in rows if row["turn"]["liveCheck"])
            report["observedReads"] = sum(
                1
                for row in rows
                for x in row["turn"]["trace"]
                if x["stage"] in ["read", "confirm"]
            )
            reports.append(report)
            print(
                "RESULT",
                name,
                report["firstChoice"],
                report["correct"],
                report["total"],
                report["falseReview"],
                flush=True,
            )
        data = dict(
            protocol="edgedesk.live-tutor/3",
            package=version_data(manifest),
            execution="Offline llama.cpp, 6 CPU threads, seed 71, temperature 0. Pro CLI offline, installed extension.",
            packageSHA256=digest(package),
            skillSHA256=digest(bundle),
            scriptSHA256=digest(Path(__file__)),
            studentSHA256=digest(ACCEPT / "exercise.js"),
            installedEntry=True,
            injectedEntry=False,
            liveEDA=True,
            hardwareTested=False,
            learner="scripted edits on temporary training copies",
            runs=runs,
            models=reports,
        )
        save(out / "trial.json", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--server", required=True, type=Path)
    parser.add_argument(
        "--model",
        required=True,
        type=Path,
        action="append",
        help="Repeat once per concurrently loaded GGUF",
    )
    parser.add_argument("--eda")
    parser.add_argument("--task", type=int, choices=[2, 4, 6])
    run(parser.parse_args())
