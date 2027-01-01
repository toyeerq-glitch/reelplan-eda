"""End-to-end test using temporary EDU copies, never an existing project.

The separate test actor is the only writer. The production ZIP excludes this file.
Run from a built checkout with the corresponding extension installed.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from smoke import connect, call, require

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "edge/agent"), str(ROOT / "tools")]
import live_tutor as lt
import package_mcp as pack
from lesson_bridge import save_pair, VERSION, BRIDGE, live_reader, measures


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def exercise(n, temp, cmd, cli, session, binding, manifest, plugin):
    originals = temp / f"task{n}"
    subprocess.run(["node", lt.EXT / "out/skill/bin/agent.cjs", "--task", str(n),
                    "--out", originals], check=True, capture_output=True, timeout=90)
    meta = lt.load(originals / "result.json")
    require(meta["version"] == VERSION and meta["status"] == "WORK_PENDING", "Task version")
    sources = meta["lesson"]["sources"]
    work = shutil.copytree(originals / "EDA", temp / f"edit{n}")
    require(lt.fingerprints(work) == sources, "Task copy mismatch")
    lt.check_format(work, cmd)
    steps, records = [], {}
    correction = None
    first_session = None
    for reopen in (False, True):
        with lt.opened(cmd, work, manifest, plugin) as (sid, pcb, invoke, editor):
            require(first_session != sid, "Reopen must use a different session")
            if not reopen:
                first_session = sid
            save_pair(binding, cli, sid, n)
            stages = lt.STATES[n][-1:] if reopen else lt.STATES[n][:-1]
            for stage, _, status in stages:
                op = {"before": "check", "reopened": "recheck"}.get(stage, "compare")
                if stage in ("wrong-layer", "after"):
                    edit = lt.learner(invoke, n, VERSION, pcb, temp, stage, correction)
                    correction = edit.get("correction")
                result = await call(session, op, status, lesson=n)
                row = records[stage] = live_reader(cli, sid, n)
                require(result["source"] == "live" and result["evidence"] == measures(row, n),
                        "Tool and independent read differ")
                if op == "compare":
                    require(row["snapshot"] == edit["steps"][-1]["summary"]["snapshot"]
                            and result["changes"] and not result["sameSnapshot"], "Missing delta")
                require(result["freshReads"] == (2 if stage in ("after", "reopened") else 1),
                        "Unexpected read count")
                steps.append(dict(stage=stage, tool=op, result=result))
                print(f"EDU-0{n} {stage} {status} · reads={result['freshReads']}", flush=True)
                if stage == "wrong-layer":
                    hint = await call(session, "check", "HINT", lesson=n, feedback="hint")
                    require("evidence" not in hint and all(k not in hint["message"] for k in
                            ("L3", "第三层", "MOVE_LAYER")), "Spoiler in hint")
                    steps.append(dict(stage="hint", tool="check", result=hint))
                if stage == "after":
                    same = await call(session, "recheck", "SAME_SESSION", lesson=n)
                    steps.append(dict(stage="same-session", tool="recheck", result=same))
        lt.check_format(work, cmd)
    lt.w.check_observations(n, records)
    require(lt.fingerprints(originals / "EDA") == sources and lt.fingerprints(work) != sources,
            "Unexpected write target")
    return {"lesson": n, "editor": editor, "steps": steps,
            "originalUnchanged": True, "differentSession": True,
            "reopenSnapshotMatched": True, "checkedAgainstDirectRead": True}


async def run(args):
    cli = args.eda or shutil.which("lceda-pro")
    cmd = lt.eda_command(cli)
    manifest = lt.load(lt.EXT / "extension.json")
    require(manifest["version"] == VERSION, "Wrong extension version")
    plugin = lt.EXT / "out" / f"{manifest['name']}-v{VERSION}.eext"
    require(sha(plugin) == sha(ROOT / f"docs/edgedesk/EdgeDesk-{VERSION}.eext"),
            "Build differs from the published extension")
    pack.verify(pack.members())
    report = {"bridge": BRIDGE, "plugin": VERSION, "transport": "stdio",
              "sdk": importlib.metadata.version("mcp"), "packageSHA256": sha(pack.BUNDLE),
              "actor": "scripted learner on disposable offline copies",
              "modelInvoked": False, "hardwareTested": False, "courses": []}
    with tempfile.TemporaryDirectory(prefix="edgedesk-mcp-") as folder:
        temp = Path(folder)
        with zipfile.ZipFile(pack.BUNDLE) as z:
            z.extractall(temp)
        binding = temp / "local.json"
        async with connect(temp / pack.PREFIX / "server.py", binding, cli) as (session, protocol):
            report["protocol"] = protocol
            await call(session, "check", "UNPAIRED", True, lesson=6)
            for n in (6, 2, 4):
                report["courses"].append(await exercise(
                    n, temp, cmd, cli, session, binding, manifest, plugin))
            binding.unlink()
            await call(session, "check", "UNPAIRED", True, lesson=4)
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("All three courses passed. Temporary projects closed.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--eda", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="New file for sanitized results")
    asyncio.run(run(parser.parse_args()))
