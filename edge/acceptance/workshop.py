"""Reproduce three hands-on exercises in new, throw-away Pro CLI projects.

Run 'npm --prefix extension run build' first. Only our own generated project
copies are mutated by exercise.js. The product API remains read-only. By
default the exact .eext entry is loaded with namespaced registrations so
an existing installation is not touched. --installed requires this version
to have already been installed; it never installs or changes a plugin.
"""

import argparse
import base64
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "hardware"))
import verify as v

EXT = ROOT / "extension"
OUT = EXT / "out"
RUN = OUT / "skill/bin/agent.cjs"


def activation(entry):
    return (
        (HERE / "preview.js").read_text("utf8")
        + "\nconst registered = await (async (eda)=>{\n"
        + entry
        + "\nreturn await edaEsbuildExportName.activate();\n})(inPreview(eda));\n"
        + "if(registered.version!==version || !registered.tools.includes('exercise')) "
        + "throw Error('Exercise not registered');\n"
    )


def build_script(n, version, entry, reload):
    prefix = "preview." if entry else ""
    return (
        f"const count={n},version={json.dumps(version)},readOnly={json.dumps(reload)};\n"
        + (activation(entry) if entry else "")
        + (
            "const checkTask=p=>eda.sys_MessageBus.rpcCall('"
            + prefix
            + "edgedesk.exercise.v1',p,90000);\n"
            if entry
            else "const checkTask=p=>external.edgedesk.exercise(p);\n"
        )
        + (HERE / "exercise.js").read_text("utf8")
    )


def check_observations(n, rows):
    first = rows["before"]
    after = rows["after"]
    again = rows["reopened"]
    v.need(first["ratlines"] == {2: 1, 4: 4, 6: 1}[n], "Initial ratline count changed")
    v.need(len({row["document"] for row in rows.values()}) == 1, "PCB identity changed")
    v.need(
        first["snapshot"] != after["snapshot"] == again["snapshot"],
        "Save/reopen mismatch",
    )
    for row in rows.values():
        v.need(
            row["stack"]["rightCopy"] and row["padsMatched"] == 58, "Changed endpoints"
        )
        v.need(
            row["trainingOnly"] and not row["hardwareTested"], "Not a teaching result"
        )
        v.need(
            not row["releaseAuthorized"] and not row["designWritten"],
            "Unexpected write",
        )
    for row in (after, again):
        v.need(
            row["exercisePassed"] and row["reason"] == "TASK_CHECKED", "Recheck failed"
        )
        v.need(
            row["ratlines"] == row["pcbDrcGroups"] == 0,
            "Outstanding DRC or flying lines",
        )
        if n == 4:
            planes = {
                (p["layer"], p["net"], p["filled"]) for p in row["stack"]["planes"]
            }
            v.need(
                planes == {(2, "GND", True), (3, "3V3", True)}, "Plane fill mismatch"
            )
        else:
            v.need(
                row["stack"]["layersUsed"] == [1 if n == 2 else 3],
                "Unexpected trace layer",
            )
    if n == 6:
        bad = rows["wrong-layer"]
        v.need(
            bad["reason"] == "LAYER_HOLD" and not bad["exercisePassed"],
            "Missed wrong layer",
        )
        v.need(
            bad["ratlines"] == bad["pcbDrcGroups"] == 0,
            "Not a clean DRC counterexample",
        )
        v.need(bad["stack"]["layersUsed"] == [1, 3], "Did not reproduce L1 error")


def reproduce(out, n, package, cmd, installed):
    case = out / str(n)
    case.mkdir()
    with zipfile.ZipFile(package) as z:
        version = json.loads(z.read("extension.json"))["version"]
        js = z.read("dist/index.js").decode("utf8")
    info = dict(
        version=version,
        exercise=n,
        installedEntry=installed,
        injectedEntry=not installed,
        entrySHA256=hashlib.sha256(js.encode()).hexdigest(),
        runnerSHA256=v.digest(RUN),
        packageSHA256=v.digest(package),
        edits="Pro CLI API, isolated generated copy",
        hardwareTested=False,
        releaseAuthorized=False,
    )
    rows = {}
    with tempfile.TemporaryDirectory(prefix="edge-study-") as tmp:
        root = Path(tmp).resolve()
        before = root / "pristine"
        subprocess.run(
            ["node", RUN, "--task", str(n), "--out", before],
            capture_output=True,
            timeout=90,
            check=True,
        )
        result = v.load(before / "result.json")
        v.need(
            result["version"] == version and result["status"] == "WORK_PENDING",
            "Wrong Skill",
        )
        sources = result["lesson"]["sources"]
        info["sourceSHA256"] = sources
        work = root / "work"
        shutil.copytree(before / "EDA", work)
        v.need(v.fingerprints(work) == sources, "Copy different from source")
        v.check_format(work, cmd)
        for reload in (False, True):
            script = root / ("reopen.js" if reload else "test.js")
            script.write_text(
                build_script(n, version, "" if installed else js, reload), "utf8"
            )
            run = v.session(work, cmd, script)
            v.need(run["mode"].lower() == "offline", "Expected offline session")
            info["editor"] = run["version"]
            for step in run["steps"]:
                state = step["state"]
                v.need(
                    state in ("before", "wrong-layer", "after", "reopened")
                    and state not in rows,
                    "Unexpected step",
                )
                row = rows[state] = step["summary"]
                png = base64.b64decode(step["screenshot"], validate=True)
                v.need(png.startswith(b"\x89PNG\r\n"), "Unexpected editor image")
                (case / (state + ".png")).write_bytes(png)
                v.save(case / (state + ".json"), row)
                print(
                    n,
                    state,
                    row["reason"],
                    row["ratlines"],
                    row["pcbDrcGroups"],
                    flush=True,
                )
            v.check_format(work, cmd)
        check_observations(n, rows)
        info["savedSHA256"] = v.fingerprints(work)
        v.need(info["savedSHA256"] != sources, "Missing edit")
        v.need(v.fingerprints(before / "EDA") == sources, "Original was modified")
        info["sourceUnchanged"] = True
        saved = next((work / "pcb").glob("*.epcb2"))
        check = root / "workcheck"
        step = subprocess.run(
            ["node", RUN, "--task", str(n), "--pcb", saved, "--out", check],
            capture_output=True,
            timeout=90,
        )
        v.need(
            step.returncode == 0,
            "Saved file rejected: " + step.stderr.decode("utf8", "replace")[:180],
        )
        recheck = v.load(check / "result.json")
        v.need(
            recheck["status"] == "RECHECK_IN_EDA"
            and not recheck["check"]["exercisePassed"],
            "File checker must not certify the board",
        )
        info["fileCheck"] = recheck["status"]
        info["steps"] = {
            name: {ext: v.digest(case / (name + "." + ext)) for ext in ("png", "json")}
            for name in rows
        }
        v.save(case / "report.json", info)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="New folder")
    parser.add_argument("--task", choices=(2, 4, 6), type=int)
    parser.add_argument("--installed", action="store_true")
    parser.add_argument("--eda")
    a = parser.parse_args()
    m = v.load(EXT / "extension.json")
    pkg = OUT / (m["name"] + "-v" + m["version"] + ".eext")
    v.need(RUN.is_file() and pkg.is_file(), "Build the extension first")
    cmd = v.eda_command(a.eda)
    a.out.mkdir(exist_ok=False)
    for n in [a.task] if a.task else [6, 4, 2]:
        reproduce(a.out, n, pkg, cmd, a.installed)


if __name__ == "__main__":
    main()
