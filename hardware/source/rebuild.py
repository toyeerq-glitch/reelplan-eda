"""Build and verify the two ReelPlan examples in a NEW directory.

Uses Python 3.10+, Node.js and a local EasyEDA Pro CLI. No cloud library lookups.
"""

import argparse
import base64
import csv
import hashlib
import io
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from project import copy_ground_plane, enrich, parse

from boards import design

HERE = Path(__file__).resolve().parent
SOURCES = {".eprj3", ".epcb2", ".esch2", ".ecfg", ".evar"}
IMAGES = {"schPrint": "schematic.png", "pcbImage": "pcb.png", "preview": "preview.png"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def execute(*args):
    proc = subprocess.run(args, capture_output=True, timeout=210)
    if proc.returncode:
        raise RuntimeError((proc.stderr + proc.stdout).decode("utf-8", errors="replace")[-1300:])
    return proc.stdout.decode("utf-8-sig")


def cli(*args):
    response = json.loads(execute(options.eda, *args))
    if not response.get("ok"):
        raise RuntimeError(response.get("error"))
    return response["value"]


def node(name, *args):
    return execute("node", options.skill / "scripts" / f"{name}.js", *args)


def validate(root):
    """Check doc streams independently and resolve their project-level links."""
    index = read(next(root.glob("*.eprj3")))
    profile = index["profile"]
    result = {}
    for suffix in (".esch2", ".epcb2", ".ecfg"):
        path = next(root.rglob("*" + suffix))
        report = cli("format", "validate", "--file", path.as_posix())
        require(report["ok"] and report["summary"]["warning"] == 0, report["problems"][:3])
        result[suffix] = report["summary"]
        docs = parse(path)
        for h, body in docs[-1]:
            if h["type"] == "META":
                if suffix == ".esch2":
                    require(body["schematic"] in profile["schematics"], "Unknown schematic")
                else:
                    require(body["board"] in profile["boards"], "Unknown board")
        for doc in docs:
            require(not doc[0][1].get("user"), "Unexpected user data")
            for h, body in doc:
                if body:
                    require(
                        h["type"] not in {"OBJ", "IMAGE", "FONT", "BLOB", "MODEL3D"},
                        "Unexpected embedded data",
                    )
    return result


def session(copy, script):
    project = next(copy.glob("*.eprj3"))
    profile = read(project)["profile"]
    ids = {
        name: next(iter(profile[field]))
        for name, field in [("sch", "schematics"), ("page", "sheets"), ("pcb", "pcbs")]
    }
    opened = cli("open", "--path", project.as_posix(), "--headless")
    sid = str(opened["sessionId"])
    try:
        require(opened["headless"] and Path(opened["path"]).resolve() == project, "Unexpected project")
        bridge = cli("doctor")
        require(bridge["connected"] and bridge["versionMatch"], "CLI and desktop version mismatch")
        state = cli("mode", "query", "--session", sid)
        # The app may initially report a ready blank tab. Wait for both document IDs.
        deadline = time.monotonic() + 75
        while True:
            ready = cli(
                "invoke",
                "--session",
                sid,
                "--args",
                json.dumps(ids),
                "--code",
                """
                const project = await eda.dmt_Project.getCurrentProjectInfo();
                if (!project?.uuid || !await eda.dmt_Project.waitForReady(project.uuid,12000)) return false;
                if (await eda.dmt_Project.getReadyState(project.uuid)!=="ready") return false;
                const [s] = await eda.dmt_Schematic.getAllSchematicsInfo();
                const [p] = await eda.dmt_Pcb.getAllPcbsInfo();
                const a = __CLI__.args;
                return s?.uuid===a.sch && s.page?.[0]?.uuid===a.page && p?.uuid===a.pcb;
                """,
                "--timeout",
                "25000",
            )
            if ready:
                break
            require(time.monotonic() < deadline, "Project not ready")
            time.sleep(0.5)
        result = cli(
            "invoke",
            "--session",
            sid,
            "--args",
            json.dumps(ids),
            "--code-file",
            (HERE / script).as_posix(),
            "--timeout",
            "160000",
        )
        result.update(version=bridge["bridgeVersion"], mode=state["mode"])
        return result
    finally:
        closed = cli("session", "close", "--session", sid, "--destroy")
        require(closed["status"] == "closed", "Could not close the session created for this copy")


def local_checks(root, source, tmp):
    def run(tool, *extras):
        return json.loads(node(tool, "--dir", root, "--json", *extras))

    audit = tmp / "audit.json"
    node("netlist", "--dir", root, "--design", source, "--audit", audit)
    require(read(audit)["mechanical"]["ok"], "Netlist differs from design")
    netcheck = run("netcheck", "--design", source)
    require(netcheck["match"] and not netcheck["summary"]["unconnected"], "Netlist mismatch")
    checks = {
        "validate": run("validate"),
        "erc": run("erc", "--design", source, "--strict"),
        "lint": run("lint-layout", "--strict"),
        "pads": run("padcheck", "--strict"),
        "drc": run("drc", "--routed", "--strict", "--design", source),
    }
    for tool, report in checks.items():
        require(not report["errors"] and not report["warnings"], f"{tool} failed")
    drc = checks["drc"]
    require(drc["mode"] == "routed" and not drc["skipped"], "Routing checks incomplete")
    return {"netcheck": netcheck["summary"], "counts": drc["counts"], "passed": list(checks)}


def check_output(root, spec, data):
    require(data["schDrc"] == data["pcbDrc"] == [], "DRC findings")
    require(data["rat"] == {"items": [], "hasMore": False, "total": 0}, "Unexpected ratlines")
    require(
        len(data["copper"]) == 1 and data["pours"] == [[data["copper"][0], "GND", 2]],
        "Missing or unlinked ground fill",
    )
    require(data["schNet"] == data["pcbNet"], "Client netlists differ")
    parts = {p["id"]: p for p in spec["parts"]}
    require(set(parts) == set(data["pcbNet"]), "Unexpected designators")
    expected = {}
    for ref, part in parts.items():
        observed = data["pcbNet"][ref]
        require(
            observed["pins"] == part["pins"] and observed["footprint"] == part["footprint"]["name"],
            f"Pin or footprint mismatch for {ref}",
        )
        if not ref.startswith("J"):
            require(observed["intoBom"] == "yes" and observed["sku"] == part["name"], f"Wrong SKU on {ref}")
            expected[ref] = part["name"]
        else:
            require(observed["intoBom"] == "no", "Wire lands must be excluded from BOM")

    def rows(name):
        raw = base64.b64decode(data[name], validate=True)
        return list(csv.DictReader(io.StringIO(raw.decode("utf-16")), delimiter="\t"))

    actual = {}
    for row in rows("bom"):
        refs = row["Designator"].split(",")
        require(len(refs) == int(row["Quantity"]), "Wrong BOM quantity")
        for ref in refs:
            require(ref not in actual, "Duplicate BOM entry")
            actual[ref] = row["Supplier Part"]
    require(expected == actual, "Wrong BOM contents")
    placements = rows("pnp")
    require(sorted(row["Designator"] for row in placements) == sorted(parts), "Unexpected placements")
    for row in placements:
        ref = row["Designator"]
        x, y, angle = spec["pcb"]["place"][ref]
        require(
            row["SMD"] == ("Yes" if ref in expected else "No") and row["Layer"] == "T",
            f"Unexpected assembly type for {ref}",
        )
        for field, mil in (("Mid X", x), ("Mid Y", y)):
            mm = float(row[field].removesuffix("mm"))
            require(abs(mm - mil * 0.0254) < 0.00051, f"Position mismatch for {ref}")
        require(float(row["Rotation"]) == angle, f"Rotation mismatch for {ref}")

    for field, name in IMAGES.items():
        image = base64.b64decode(data[field], validate=True)
        require(image.startswith(b"\x89PNG\r\n\x1a\n") and len(image) > 10000, "Unexpected image output")
        (root / name).write_bytes(image)
    return {
        "version": data["version"],
        "mode": data["mode"],
        "schematicDRC": data["schDrc"],
        "pcbDRC": data["pcbDrc"],
        "ratlines": data["rat"]["total"],
        "bottomGndFills": len(data["copper"]),
        "pins": sum(len(p["pins"]) for p in parts.values()),
        "skuByRef": actual,
        "wireLands": sorted(set(parts) - set(expected)),
        "coordinatesChecked": len(placements),
    }


def build(key):
    root = options.out / key
    spec = design(key)
    with tempfile.TemporaryDirectory(dir=options.out) as temp:
        tmp = Path(temp)
        source = tmp / "design.json"
        write(source, spec)
        args = ("--design", source, "--dir", root)
        node("build", *args, "--geometry")
        node("build", *args, "--plan")
        node("build", *args, "--report", tmp / "build.json")
        enrich(root, key)
        validate(root)
        # Save on a disposable copy, recovering only the two copper records.
        scratch = shutil.copytree(root, tmp / "pour")
        session(scratch, "fill.js")
        copy_ground_plane(root, scratch)
        formats = validate(root)
        local = local_checks(root, source, tmp)
        # Test a fresh open of the exact distributable document streams without sync or save.
        review = session(shutil.copytree(root, tmp / "review"), "review.js")
        desktop = check_output(root, spec, review)
        hashes = {
            p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*"))
            if p.suffix in SOURCES
        }
        return {"format": formats, "local": local, "desktop": desktop, "sourceSha256": hashes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", type=Path, required=True, help="easyeda-eprj3-skill root")
    parser.add_argument("--eda", required=True, help="lceda-pro executable")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    options = parser.parse_args()
    options.out = options.out.resolve()
    options.skill = options.skill.resolve()
    require(read(options.skill / "package.json")["name"] == "easyeda-eprj3-skill", "Unexpected skill")
    execute(options.eda, "--help")
    cli("doctor")
    cli("mode", "query")
    options.out.mkdir(parents=True, exist_ok=False)
    results = {}
    for board in ("indicator", "sensor"):
        print(f"Building and reopening {board} ...", flush=True)
        results[board] = build(board)
    write(options.out / "checks.json", results)
    print("Verified both projects in", options.out)
