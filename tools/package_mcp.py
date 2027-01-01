"""Build the optional stdio bridge using only reviewed teaching assets."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "edge/edgedesk_mcp"
sys.path.insert(0, str(SRC))
from lesson_bridge import BASE, ALTERNATIVES, BRIDGE, VERSION

BUNDLE = ROOT / "docs/downloads" / f"EdgeDesk-MCP-{BRIDGE}.zip"
SKILL = ROOT / "docs/edgedesk" / f"edgedesk-skill-{VERSION}.zip"
PREFIX = "EdgeDesk-MCP/"
FILES = ("server.py", "pair.py", "lesson_bridge.py", "smoke.py", "setup_local.py",
         "requirements.txt", "README.md")
SKILL_FILES = ("bin/edge-help.js", "bin/edge-exercise.js", "scripts/tutor.py",
               "scripts/lesson_checks.py", "scripts/teaching.py", "scripts/edgedesk.py",
               "scripts/coaching.py", "scripts/local_ai.py")


def launch(action):
    # The launcher runs from its own folder, even if opened from another drive.
    return ("@echo off\r\nsetlocal\r\nchcp 65001 >nul\r\npushd \"%~dp0\" || exit /b 1\r\n"
            + action + "\r\nset RESULT=%errorlevel%\r\npopd\r\npause\r\nexit /b %RESULT%\r\n").encode("ascii")


def members():
    data = {name: (SRC / name).read_bytes() for name in FILES}
    data["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    data["1-安装并自检.cmd"] = launch("python -B -X utf8 setup_local.py")
    data["2-选择练习.cmd"] = launch(r'".venv\Scripts\python.exe" -B -X utf8 pair.py')
    data["3-解除配对.cmd"] = launch(r'".venv\Scripts\python.exe" -B -X utf8 pair.py --disconnect')
    with zipfile.ZipFile(SKILL) as src:
        manifest = {name: sha for sha, name in (s.split("  ", 1)
                    for s in src.read("edgedesk/SHA256SUMS.txt").decode("utf8").splitlines())}
        for name in SKILL_FILES:
            item = src.read("edgedesk/" + name)
            if hashlib.sha256(item).hexdigest() != manifest[name]:
                raise ValueError("Skill component mismatch: " + name)
            data["skill/" + name] = item
    for n in BASE:
        for stage in BASE[n]:
            name = f"hands_on/{n}/{stage}.json"
            data["records/" + name] = (ROOT / "edge/acceptance" / name).read_bytes()
        for stage in ALTERNATIVES[n]:
            name = f"limits/{stage}.json"
            data["records/" + name] = (ROOT / "edge/acceptance" / name).read_bytes()
    data["SHA256SUMS.txt"] = "".join(
        f"{hashlib.sha256(data[name]).hexdigest()}  {name}\n" for name in sorted(data)
    ).encode("utf8")
    return {PREFIX + name: body for name, body in sorted(data.items())}


def verify(data):
    with zipfile.ZipFile(BUNDLE) as z:
        if sorted(z.namelist()) != sorted(data) or z.testzip():
            raise ValueError("Unexpected package contents")
        for name, value in data.items():
            if z.read(name) != value:
                raise ValueError("Rebuild MCP package: " + name)
    print(BUNDLE.name, len(data), "files", hashlib.sha256(BUNDLE.read_bytes()).hexdigest())


def audit_report():
    from lesson_bridge import examples, measures

    report = json.loads((ROOT / "edge/acceptance/mcp/verification.json").read_text("utf8"))
    if (report["packageSHA256"] != hashlib.sha256(BUNDLE.read_bytes()).hexdigest() or
            report["bridge"] != BRIDGE or report["plugin"] != VERSION or
            report["transport"] != "stdio" or report["modelInvoked"] is not False or
            report["hardwareTested"] is not False or
            sorted(c["lesson"] for c in report["courses"]) != [2, 4, 6]):
        raise ValueError("MCP evidence does not match this distribution")
    for course in report["courses"]:
        n = course["lesson"]
        if not all(course[k] is True for k in (
                "originalUnchanged", "differentSession", "reopenSnapshotMatched",
                "checkedAgainstDirectRead")):
            raise ValueError("Incomplete live test")
        expected = [("before", "check", "POUR" if n == 4 else "ROUTE")]
        if n == 6:
            expected += [("wrong-layer", "compare", "MOVE_LAYER"), ("hint", "check", "HINT")]
        expected += [("after", "compare", "REOPEN"), ("same-session", "recheck", "SAME_SESSION"),
                     ("reopened", "recheck", "REVIEW_OK")]
        if [(s["stage"], s["tool"], s["result"]["status"]) for s in course["steps"]] != expected:
            raise ValueError("Unexpected course outcome")
        for step in course["steps"]:
            result, stage = step["result"], step["stage"]
            if (result["source"] != "live" or result["lesson"] != n or
                    result["freshReads"] != (2 if stage in ("after", "same-session", "reopened") else 1)
                    or result["trainingOnly"] is not True or not all(result[k] is False for k in
                    ("designWritten", "hardwareTested", "releaseAuthorized"))):
                raise ValueError("Unexpected evidence origin")
            if stage in BASE[n]:
                if result["evidence"] != measures(examples(n, stage), n):
                    raise ValueError(f"Readings differ from workshop evidence: {n}/{stage}")
            elif "evidence" in result:
                raise ValueError("Unexpected disclosure")
    print("MCP · 三份工程的实测摘要与分发包和课程读数一致")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = members()
    if not args.check:
        with zipfile.ZipFile(BUNDLE, "w") as z:
            for name, value in data.items():
                z.writestr(zipfile.ZipInfo(name), value, zipfile.ZIP_DEFLATED, compresslevel=9)
    verify(data)
    if args.check:
        audit_report()
