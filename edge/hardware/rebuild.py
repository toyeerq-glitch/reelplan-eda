"""Regenerate and reopen the template(s) in a *new* folder. CLI flags in README."""

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import verify
from docio import copy_ground_plane, parse, write
from finish import enrich
from routes import design


def local_checks(node, root, source, work):
    def run(key, *args):
        return json.loads(node(key, "--dir", root, "--json", *args))

    audit = work / "nets.json"
    node("netlist", "--dir", root, "--design", source, "--audit", audit)
    verify.need(verify.load(audit)["mechanical"]["ok"], "Mechanical netlist mismatch")
    match = run("netcheck", "--design", source)
    verify.need(match["match"] and not match["summary"]["unconnected"], "Not connected")
    spec = ["--design", source]
    stages = {
        "validate": run("validate"),
        "erc": run("erc", *spec, "--strict"),
        "layout": run("lint-layout", "--strict"),
        "padcheck": run("padcheck", "--strict"),
        "drc": run("drc", *spec, "--strict", "--routed"),
    }
    for key, report in stages.items():
        verify.need(not report["warnings"] and not report["errors"], key + " failed")
    drc = stages["drc"]
    verify.need(
        drc["mode"] == "routed" and not drc["skipped"], "Routing checks incomplete"
    )
    return {
        "netcheck": match["summary"],
        "counts": drc["counts"],
        "passed": list(stages),
        "layoutScore": stages["layout"]["score"],
        "routingScore": drc["score"],
    }


def layout_only(path):
    file = next(path.rglob("*.epcb2"))
    docs = parse(file)
    docs[-1] = [
        (h, b)
        for h, b in docs[-1]
        if h["type"] not in ("LINE", "POUR", "POURED", "VIA")
    ]
    write(file, docs)


def build(key, out, skill, cmd):
    def node(name, *args):
        p = subprocess.run(
            ["node", skill / "scripts" / (name + ".js"), *map(str, args)],
            capture_output=True,
            check=False,
            timeout=180,
        )
        if p.returncode:
            raise RuntimeError((p.stdout + p.stderr).decode("utf-8", "replace")[-1300:])
        return p.stdout.decode("utf-8-sig")

    with tempfile.TemporaryDirectory(prefix="edgegen-") as scratch:
        scratch = Path(scratch).resolve()
        routed = out / "templates" / key
        draft = out / "layouts" / key
        report = out / "evidence" / key
        src = scratch / "design.json"
        verify.save(src, design(key))
        args = ["--design", src, "--dir", routed]
        node("build", *args, "--plan")
        node("build", *args, "--report", scratch / "check.json")
        enrich(routed, key)
        tmp = scratch / "for_fill"
        shutil.copytree(routed, tmp)
        verify.session(tmp, cmd, "fill.js")
        copy_ground_plane(routed, tmp)
        checks = local_checks(node, routed, src, scratch)
        print(key, checks["counts"], flush=True)
        audit = verify.audit(next(routed.glob("*.eprj3")), key, report, cmd)
        verify.save(report / "independent.json", checks)
        print(key, audit["status"], audit["pads"], audit["ratlines"], flush=True)
        shutil.copytree(routed, draft)
        layout_only(draft)
        layout = verify.audit(
            next(draft.glob("*.eprj3")),
            key,
            out / "draft-evidence" / key,
            cmd,
            layout=True,
        )
        print(key, layout["status"], layout["ratlines"], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--skill", type=Path, required=True, help="easyeda-eprj3-skill 2.2.13 根目录"
    )
    ap.add_argument("--eda")
    ap.add_argument("--out", type=Path, required=True, help="新目录，不能已存在")
    ap.add_argument("--only", choices=("GV", "VG"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    for variant in [args.only] if args.only else ["GV", "VG"]:
        build(
            variant,
            args.out.absolute(),
            args.skill.resolve(),
            verify.eda_command(args.eda),
        )
