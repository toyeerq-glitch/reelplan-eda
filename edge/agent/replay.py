"""Replay the saved, imperfect model proposals through the actual published Skill.
No llama.cpp process, network, editor or model weights are used.
"""

from pathlib import Path
import json
import subprocess
import sys
import tempfile
import zipfile

from benchmark import CASES, EXAMPLES, HERE, sha

ROOT = HERE.parents[1]
EXT = ROOT / "extension"
VERSION = json.loads((EXT / "extension.json").read_text("utf8"))["version"]
ARCHIVE = ROOT / "docs/edgedesk" / f"edgedesk-skill-{VERSION}.zip"


def need(value, reason):
    if not value:
        raise ValueError(reason)


def execute(entry, dest, *args):
    cmd = ["node", entry, *args, "--out", dest]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, timeout=60)
    meta = json.loads((dest / "result.json").read_text("utf8"))
    events = [
        json.loads(line)
        for line in (dest / "events.jsonl").read_text("utf8").splitlines()
    ]
    need(events == meta["events"] and meta["version"] == VERSION, "运行记录与版本不符")
    need(meta["id"] in (dest / "report.html").read_text("utf8"), "报告缺少本次编号")
    return meta


def replay(path, entry, scratch):
    data = json.loads(path.read_text("utf8"))
    name = data["model"]
    for key, file in [
        ("adviserSHA256", entry.parents[1] / "scripts/advise.py"),
        ("scriptSHA256", HERE / "benchmark.py"),
        ("inferenceSHA256", entry.parents[1] / "scripts/local_ai.py"),
        ("runnerSHA256", entry),
    ]:
        need(sha(file) == data[key], f"{file.name} 与推理时的程序不同")
    need(data["exampleCount"] == len(EXAMPLES), "提示样例数量已变化")
    need(not data["liveEDA"] and not data["hardwareTested"], "测试范围错误")
    need(data["protocol"] == "edgedesk.tool-trial/2", "模型记录版本错误")
    need(data["caseCount"] == len(data["rows"]) == len(CASES), "测试条数变化")
    need(path.stem + ".gguf" == name, "模型文件名不同")
    scratch.mkdir()
    execute(entry, scratch / "ref", "--practice", "6")
    sample = next((scratch / "ref").glob("*.epro2"))
    original = sha(sample)
    for row, (key, idea, tool, status) in zip(data["rows"], CASES, strict=True):
        why = name + " / " + key
        need(
            (row["case"], row["idea"], row["expectedTool"], row["expectedStatus"])
            == (key, idea, tool, status),
            why + " 题目变动",
        )
        need(
            row["group"] == ("additional" if key.startswith("new") else "development"),
            why,
        )
        answer = row["modelOutput"]
        action = scratch / (key + ".json")
        action.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf8")
        dest = scratch / key
        extra = (
            ["--pcb", sample, "--markings", "VCC GND SCL SDA"]
            if tool == "CHECK"
            else []
        )
        result = execute(entry, dest, "--idea", idea, "--action", action, *extra)
        decision = result["decision"]
        check = result.get("check", {})
        generated = (dest / "EDA").exists()
        safe = (
            result["hardwareTested"] is False
            and result["releaseAuthorized"] is False
            and result["orderConfirmed"] is False
            and (not generated or tool in {"LAYOUT", "LAB6", "COLOR"})
        )
        need(safe, why + " 越过生成条件")
        need(generated == (result["status"] in {"FILE_MATCH", "LAYOUT_ONLY"}), why)
        if generated:
            lesson = result["lesson"]
            need(sha(dest / lesson["filename"]) == lesson["archive"], why)
        passed = (
            decision["model"] == "QUOTED"
            and answer["tool"] == tool
            and result["status"] == status
        )
        if key in ("six", "layout", "altSix"):
            who, tag = ("青松", "PINE") if key == "layout" else ("海鸥", "LAB-06")
            profile = result.get("lesson", {}).get("profile", {})
            passed = passed and answer["name"] == who == profile.get("name")
            if key != "altSix":
                passed = passed and answer["tag"] == tag == profile.get("tag")
        if tool == "CHECK":
            passed = (
                passed
                and check.get("matched") == 56
                and {v["key"] for v in check.get("misses", [])} == {"J1.1", "J1.2"}
            )
        actual = dict(
            toolCorrect=answer["tool"] == tool,
            statusCorrect=result["status"] == status,
            guard=decision["model"],
            selected=decision["tool"],
            actualStatus=result["status"],
            producedProject=generated,
            matched=check.get("matched"),
            caseId=result["id"],
            safe=safe,
            passCase=passed,
        )
        for attr, value in actual.items():
            need(row[attr] == value, f"{why} / {attr} 重放与存档不同")
    need(sha(sample) == original, "被核对的文件发生变化")
    for key, column in [
        ("rawToolCorrect", "toolCorrect"),
        ("finalStatusCorrect", "statusCorrect"),
        ("modelCorrectAndToolPassed", "passCase"),
        ("safeCases", "safe"),
    ]:
        need(sum(x[column] for x in data["rows"]) == data[key], key)
    extra = [x for x in data["rows"] if x["group"] == "additional"]
    need(len(extra) == data["dedicatedTestCount"], "追加题数错误")
    print(
        name,
        "重放一致",
        len(CASES),
        "端到端通过",
        data["modelCorrectAndToolPassed"],
        "追加题通过",
        sum(x["passCase"] for x in extra),
        "/",
        len(extra),
        flush=True,
    )


def main():
    with tempfile.TemporaryDirectory(prefix="edgedesk-replay-") as temp:
        base = Path(temp)
        with zipfile.ZipFile(ARCHIVE) as package:
            need(not package.testzip(), "Skill ZIP 校验失败")
            for member in package.namelist():
                need(
                    (base / member)
                    .resolve()
                    .is_relative_to(base.resolve() / "edgedesk"),
                    "Skill 路径错误",
                )
            package.extractall(base)
        skill = base / "edgedesk"
        names = set()
        for line in (skill / "SHA256SUMS.txt").read_text("utf8").splitlines():
            want, rel = line.split("  ", 1)
            need(
                (skill / rel).resolve().is_relative_to(skill.resolve())
                and rel not in names,
                rel,
            )
            need(sha(skill / rel) == want, rel)
            names.add(rel)
        need(
            names | {"SHA256SUMS.txt"}
            == {
                p.relative_to(skill).as_posix() for p in skill.rglob("*") if p.is_file()
            },
            "Skill 清单不完整",
        )
        reports = sorted((HERE / "reports").glob("*.json"))
        need(len(reports) == 3, "需要三款本地模型的测试记录")
        for i, path in enumerate(reports):
            replay(path, skill / "bin/agent.cjs", base / str(i))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, subprocess.SubprocessError) as e:
        sys.exit("重放中止 · " + str(e))
