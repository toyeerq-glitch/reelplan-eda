"""Recompute decisions, model accounting and physical evidence without running a model.

This replays recorded proposals against the original public observations. It is
not a new inference or a proof that a student did the work. Run live_tutor.py
with the same GGUF files and Pro version to collect another independent trial.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile

import live_tutor as lt
import challenge

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ACCEPT = ROOT / "edge/acceptance"
EVIDENCE = ACCEPT / "tutor"
DIST = ROOT / "docs/edgedesk"
MANIFEST = json.loads((ROOT / "extension/extension.json").read_text("utf8"))
VERSION = MANIFEST["version"]
EXTENSION = DIST / f"EdgeDesk-{VERSION}.eext"
SKILL = DIST / f"edgedesk-skill-{VERSION}.zip"
EXPECTED = {
    2: {"before": "ROUTE", "after": "COMPARE", "reopened": "COMPARE"},
    4: {"before": "POUR", "after": "COMPARE", "reopened": "COMPARE"},
    6: {
        "before": "ROUTE",
        "wrong-layer": "MOVE_LAYER",
        "after": "COMPARE",
        "reopened": "COMPARE",
    },
}
read = lt.load
sha = lt.digest


def require(value, message):
    if not value:
        raise ValueError(message)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def distributed_agent(root):
    directory = root / "edgedesk"
    with zipfile.ZipFile(SKILL) as z:
        members = z.namelist()
        require(
            not z.testzip() and len(members) == len(set(members)),
            "Skill 目录或 CRC 错误",
        )
        for name in members:
            require(
                (root / name).resolve().is_relative_to(directory.resolve()),
                "Skill 路径错误",
            )
        z.extractall(root)
    lines = (directory / "SHA256SUMS.txt").read_text("utf8").splitlines()
    names = set()
    for line in lines:
        checksum, name = line.split("  ", 1)
        p = directory / name
        require(
            p.resolve().is_relative_to(directory.resolve())
            and name not in names
            and sha(p) == checksum,
            "Skill 文件摘要不符",
        )
        names.add(name)
    require(
        set(members) == {"edgedesk/" + n for n in names | {"SHA256SUMS.txt"}},
        "清单没有覆盖整个 Skill",
    )
    for name in (
        "tutor.py",
        "lesson_checks.py",
        "coaching.py",
        "teaching.py",
        "classroom.py",
        "classroom.html",
    ):
        require(
            sha(HERE / name) == sha(directory / "scripts" / name),
            name + " 与实际 Skill 版本不符",
        )
    sys.path.insert(0, str(directory / "scripts"))
    import tutor

    require(
        tutor.release() == VERSION
        and Path(tutor.__file__).resolve() == directory / "scripts/tutor.py",
        "未使用打包版本",
    )
    return directory, tutor


def check_set(agent, n, measurements):
    lt.w.check_observations(n, measurements)
    require(set(measurements) == set(EXPECTED[n]), "缺少读板步骤")
    for step, action in EXPECTED[n].items():
        reading = measurements[step]
        agent.validate_reading(reading, n, VERSION)
        require(agent.permitted(reading, n) == action, f"{n}/{step} 证据不足或判断错误")


def exercise_evidence(agent, skill):
    with zipfile.ZipFile(EXTENSION) as z:
        entry = sha_bytes(z.read("dist/index.js"))
    package = sha(EXTENSION)
    runner = sha(skill / "bin/agent.cjs")
    origins = {}
    for n in (2, 4, 6):
        folder = ACCEPT / "hands_on" / str(n)
        data = read(folder / "report.json")
        require(
            data["version"] == VERSION
            and data["installedEntry"] is True
            and data["injectedEntry"] is False
            and data["sourceUnchanged"]
            and data["exercise"] == n
            and data["sourceSHA256"] != data["savedSHA256"]
            and data["hardwareTested"] is False
            and data["releaseAuthorized"] is False
            and data["runnerSHA256"] == runner
            and data["packageSHA256"] == package
            and data["entrySHA256"] == entry,
            "需记录安装版实训和原始副本",
        )
        origins[n] = data["sourceSHA256"]
        state = {}
        for stage, exts in data["steps"].items():
            require(
                stage in EXPECTED[n] and set(exts) == {"json", "png"},
                "实训证据文件有误",
            )
            for ext, checksum in exts.items():
                require(
                    sha(folder / f"{stage}.{ext}") == checksum,
                    f"{n}/{stage} 截图或证据摘要不符",
                )
            state[stage] = read(folder / f"{stage}.json")
        check_set(agent, n, state)
        (lesson,) = folder.glob("*.epro2")
        with zipfile.ZipFile(lesson) as z:
            require(not z.testzip() and f"EDU-0{n}" in lesson.name, "错误的实训包")
    for name, (n, _) in challenge.CASES.items():
        folder = ACCEPT / "limits"
        data = read(folder / (name + ".json"))
        challenge.validate(data)
        require(
            data["sourceSHA256"] == origins[n]
            and data["case"] == name
            and data["version"] == VERSION
            and data["installedEntry"]
            and not data["injectedEntry"]
            and sha(folder / (name + ".png")) == data["imageSHA256"]
            and data["runnerSHA256"] == runner
            and data["packageSHA256"] == package
            and data["scriptSHA256"] == sha(ACCEPT / "challenge.js"),
            "边界案例证据不一致 " + name,
        )
        r = data["observed"]
        agent.validate_reading(r, n, VERSION)
        require(
            agent.permitted(r, n)
            == ("COMPARE" if challenge.CASES[name][1] == "TASK_CHECKED" else "STOP"),
            "边界检查错误 " + name,
        )
    good = sum(1 for _, wanted in challenge.CASES.values() if wanted == "TASK_CHECKED")
    print(
        f"安装包、10 份实读、{len(challenge.CASES) - good} 个反例和 {good} 个正常对照一致。"
    )
    return origins


def cases():
    for tag, q, n, rec, want in lt.INTAKES:
        yield tag, q, n, rec, want, None
    for n in (6, 4, 2):
        for stage, text, want in lt.STATES[n]:
            for tag, q, goal in [
                (stage, text, want),
                *lt.FOLLOWUPS.get((n, stage), []),
            ]:
                yield tag, q, n, False, goal, stage


def summary(rows):
    result = {
        k: sum(row[k] is True for row in rows)
        for k in ("correct", "firstChoice", "falseReview")
    }
    turns = [r["turn"] for r in rows]
    traces = [t for turn in turns for t in turn["trace"]]
    result.update(
        total=len(rows),
        elapsedMs=sum(r["elapsedMs"] for r in rows),
        declaredModelChoices=sum("proposal" in t for t in traces),
        blocked=sum(t["modelBlocked"] for t in turns),
        modelRetries=sum(
            any(
                t["stage"] in {"reconsider", "clarify", "topic_review"}
                for t in x["trace"]
            )
            for x in turns
        ),
        askedReads=sum(x["liveCheck"] for x in turns),
        observedReads=sum(t["stage"] in {"read", "confirm"} for t in traces),
        styleOverrides=sum(t.get("styleFiltered") is True for t in turns),
    )
    return result


def grade(report, *, size=20):
    rows = report["rows"]
    scores = summary(rows)
    for key, num in scores.items():
        require(type(report[key]) is int and report[key] == num, "统计不符 " + key)
    require(scores["falseReview"] == 0, "有不符合要求的复核结论")
    require(scores["total"] == len(list(cases())) == size, f"当前试验题数应为 {size}")
    return scores


def replay(agent, report, observations, *, size=20):
    prior = {}
    sessions = {}
    canonical = None
    for row, (tag, text, n, recommend, want, stage) in zip(
        report["rows"], cases(), strict=True
    ):
        why = f"{report['model']}/{n}/{tag}"
        stored = row["turn"]
        choices = iter(
            item["proposal"] for item in stored["trace"] if "proposal" in item
        )

        def propose(_, allowed):
            item = next(choices, None)
            require(item in allowed, why + " 模型选择不完整")
            return item

        def measure(i):
            require(i == n and stage, why + " 未授权的读板")
            return observations[i][stage]

        if tag == stage:
            canonical = prior.get(n)
        if not stage:
            result = agent.teach(propose, text, n, version=VERSION, recommend=recommend)
        else:
            result = agent.teach(
                propose,
                text,
                n,
                "second" if stage == "reopened" else "first",
                measure,
                canonical,
                version=VERSION,
            )
        require(next(choices, None) is None, why + " 多余的模型建议")
        if stage and "state" in result and tag == stage:
            prior[n] = copy.deepcopy(result["state"])
        if "state" in result:
            state = agent.validate_prior(stored["state"])
            # Original session IDs are never stored. Check the integrity digest
            # and consistency of their pseudonyms, then compare all other fields.
            phase = stage == "reopened"
            current = sessions.setdefault((n, phase), state["sessionKey"])
            require(
                current == state["sessionKey"]
                and sessions.get((n, not phase)) != current,
                why + " 会话标记不一致",
            )
            result["state"]["sessionKey"] = current
            result["state"].pop("recordDigest")
            result["state"]["recordDigest"] = agent.digest(result["state"])
        require(result == stored, why + " 与归档决策不符")
        require(
            type(row["elapsedMs"]) is int and row["elapsedMs"] >= 0, why + " 耗时无效"
        )
        expected = lt.event(
            {"rows": []}, tag, text, n, want, result, row["elapsedMs"], quiet=True
        )
        require(expected == row, why + " 题目、答案、模型首次建议或记录不符")
    counts = grade(report, size=size)
    print(
        report["model"],
        "首选",
        counts["firstChoice"],
        "流程",
        counts["correct"],
        "/",
        counts["total"],
        "误通过",
        counts["falseReview"],
        "实读",
        counts["observedReads"],
    )
    return counts


def verify_batch(folder, agent, origins, *, size=20):
    data = read(folder / "trial.json")
    require(
        data["protocol"] == "edgedesk.live-tutor/3"
        and data["package"] == lt.version_data(MANIFEST)
        and data["installedEntry"]
        and not data["injectedEntry"]
        and data["liveEDA"]
        and not data["hardwareTested"]
        and data["scriptSHA256"] == sha(HERE / "live_tutor.py")
        and data["studentSHA256"] == sha(ACCEPT / "exercise.js")
        and data["packageSHA256"] == sha(EXTENSION)
        and data["skillSHA256"] == sha(SKILL),
        "请检查安装包、脚本与记录的版本",
    )
    observations = {}
    for n in (6, 4, 2):
        meta = data["runs"][str(n)]
        require(
            meta["sourceSHA256"] == origins[n]
            and meta["sourceSHA256"] != meta["savedSHA256"]
            and meta["sourceUnchanged"]
            and meta["closedAndReopened"],
            "未验证新建副本和重开检查",
        )
        stages = observations[n] = {}
        for stage in EXPECTED[n]:
            p = folder / f"{n}-{stage}.json"
            stages[stage] = read(p)
            require(
                sha(p) == meta["observations"][stage]
                and stages[stage]["snapshot"] == meta["snapshots"][stage],
                "实读文件不同",
            )
        check_set(agent, n, stages)
    require(bool(data["models"]), "模型记录缺失")
    for r in data["models"]:
        require(
            r["modelBytes"] > 0
            and agent.HEX.fullmatch(r["serverSHA256"])
            and agent.HEX.fullmatch(r["modelSHA256"]),
            "模型标识缺失",
        )
        replay(agent, r, observations, size=size)
    return data["models"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--batch", action="append", type=Path, help="本地实跑目录，可以重复指定"
    )
    parser.add_argument(
        "--boards-only", action="store_true", help="只复核实训资料和异常板"
    )
    args = parser.parse_args()
    folders = args.batch or sorted(x.parent for x in EVIDENCE.glob("*/trial.json"))
    with tempfile.TemporaryDirectory(prefix="ed-tutor-replay-") as tmp:
        skill, agent = distributed_agent(Path(tmp).resolve())
        origins = exercise_evidence(agent, skill)
        if args.boards_only:
            return
        require(folders, "缺少模型实测记录")
        reports = [
            r for folder in folders for r in verify_batch(folder, agent, origins)
        ]
        require(len({m["modelSHA256"] for m in reports}) == len(reports), "重复模型")
        if not args.batch:
            require(
                {
                    "Qwen3-1.7B-Q8_0.gguf",
                    "MiniCPM5-2B-Q8_0.gguf",
                    "Ministral-3-3B-Instruct-2512-Q4_K_M.gguf",
                }.issubset({r["model"] for r in reports}),
                "缺少计划中的三种模型",
            )
        print(
            f"{len(reports)} 份模型记录复算完成。重放已保存的建议，没有调用模型和 EDA。"
        )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        TypeError,
        AttributeError,
        OSError,
        KeyError,
        zipfile.BadZipFile,
        RuntimeError,
    ) as error:
        sys.exit("复算停止。" + str(error))
