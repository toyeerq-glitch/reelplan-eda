"""Compare a GV board using a pre-installed extension, or replay the 1.4.0 bundle."""

import argparse
import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from live import ACTIVATE, READY, ROOT, eda_command, fingerprints, load, need


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path, help="Fresh six-layer GV Skill output")
    parser.add_argument(
        "--installed",
        action="store_true",
        help="Call registered APIs only, without injecting the bundle",
    )
    parser.add_argument(
        "--record", type=Path, help="Write a new public-safe JSON result"
    )
    args = parser.parse_args()
    dist = ROOT / "docs/edgedesk"
    version = (
        load(ROOT / "extension/extension.json")["version"]
        if args.installed
        else "1.4.0"
    )
    pkg = dist / f"EdgeDesk-{version}.eext"
    digest = hashlib.sha256(pkg.read_bytes()).hexdigest()
    if args.installed:
        sums = (dist / "SHA256SUMS.txt").read_text("utf8").splitlines()
        need(f"{digest}  {pkg.name}" in sums, "Unexpected distribution package")
    else:
        need(
            digest
            == "0fdfa59abb7eecae2a82c4708d042eac35319a97363f766e94deb3b9d54e53ea",
            "Unexpected package",
        )
    with zipfile.ZipFile(pkg) as z:
        manifest = json.loads(z.read("extension.json"))
        if not args.installed:
            entry = z.read("dist/index.js")
    need(manifest["uuid"] == "f810fbc2bb054467a6230e4c312d25a6", "Wrong UUID")
    need(manifest["version"] == version, "Wrong version")
    report_data = {
        "version": version,
        "packageSHA256": digest,
        "installedEntry": args.installed,
        "injectedEntry": not args.installed,
        "hardwareTested": False,
        "cases": [],
    }
    result = load(args.folder / "result.json")
    reference = load(ROOT / "edge/acceptance/skill/first/result.json")["lesson"]
    need(result["lesson"]["sources"] == reference["sources"], "Unexpected GV project")
    need(
        result["check"]["copperLayers"] == 6 and result["check"]["matched"] == 58,
        "Wrong board",
    )
    live = result["live"]
    report = args.folder / "evidence/report.json"
    need(
        hashlib.sha256(report.read_bytes()).hexdigest() == live["reportSHA256"],
        "Report mismatch",
    )
    need(load(report)["sourceSHA256"] == reference["sources"], "Report source mismatch")
    need(
        live["ok"]
        and live["status"] == "SIX_LAYER_LAB_CHECKED"
        and (live["pads"], live["ratlines"], live["pcbDrcGroups"], live["schDrc"])
        == (58, 0, 0, 0),
        "Skill verification failed",
    )
    print(digest, manifest["version"], live["version"])
    cmd = eda_command()
    with tempfile.TemporaryDirectory() as tmp:
        copy = shutil.copytree(args.folder / "EDA", Path(tmp) / "EDA")
        need(fingerprints(copy) == reference["sources"], "Copy mismatch")
        project = next(copy.glob("*.eprj3")).resolve()
        pcb = next(iter(load(project)["profile"]["pcbs"]))
        session = cmd("open", "--path", project, "--headless", "--mode", "offline")
        need(
            session["headless"] and Path(session["path"]).resolve() == project,
            "Session mismatch",
        )
        sid = session["sessionId"]

        def invoke(code, **params):
            return cmd(
                "invoke",
                "--session",
                sid,
                "--timeout",
                120000,
                "--args",
                json.dumps(params),
                "--code",
                code,
            )

        try:
            health = cmd("doctor")
            need(health["connected"] and health["versionMatch"], "CLI mismatch")
            need(
                any(invoke(READY, path=str(project)) for _ in range(10)),
                "Project not ready",
            )
            need(invoke(ACTIVATE, pcb=pcb), "Wrong PCB")
            report_data["editor"] = health["bridgeVersion"]
            if args.installed:
                matches = [
                    i
                    for i in cmd("functions", "--session", sid)
                    if i["uuid"] == manifest["uuid"]
                ]
                need(
                    len(matches) == 1,
                    "Install and enable the matching EdgeDesk package in offline Pro first",
                )
                ext = matches[0]
                need(
                    ext["isEnable"] and ext["fileSize"] == pkg.stat().st_size,
                    "Package disabled or size differs",
                )
                need(
                    all(
                        ext["config"][k] == manifest[k]
                        for k in ("uuid", "publisher", "version", "entry")
                    ),
                    "Wrong extension",
                )
                title = invoke(
                    "return (await eda.sys_Help.help('external','edgedesk','checkScreen'))?.title;"
                )
                need(
                    title and version in title, "Registered API missing or out of date"
                )
                report_data.update(
                    uuid=manifest["uuid"],
                    title=title,
                    topMenuEnabled=bool(ext.get("isShowAtHeaderMenu")),
                    fileSize=ext["fileSize"],
                )
                check = "return await external.edgedesk.checkScreen(__CLI__.args);"
                locate = "return await external.edgedesk.locate(__CLI__.args);"
            else:
                runner = Path(tmp) / "entry.js"
                runner.write_bytes(
                    entry + b"\nreturn await edaEsbuildExportName.activate();\n"
                )
                tools = cmd("invoke", "--session", sid, "--code-file", runner)
                need(
                    tools["version"] == manifest["version"]
                    and "checkScreen" in tools["tools"],
                    "Entry missing",
                )
                check = "return await eda.sys_MessageBus.rpcCall('edgedesk.screen.v1',__CLI__.args,90000);"
                locate = "return await eda.sys_MessageBus.rpcCall('edgedesk.pick.v1',__CLI__.args,90000);"
            for marks, count, reason, pins in [
                ("GND VCC SCL SDA", 58, "PCB_MATCH", []),
                ("VCC GND SCL SDA", 56, "POWER_HOLD", [1, 2]),
            ]:
                r = invoke(check, markings=marks)
                mismatches = [p["pin"] for p in r["j1Pads"] if not p["exact"]]
                print(
                    marks,
                    r["reason"],
                    r["padsMatched"],
                    r["expectedPads"],
                    mismatches,
                    r["ratlines"],
                    r["pcbDrcGroups"],
                )
                need(
                    r["liveCheck"]
                    and r["reason"] == reason
                    and (r["padsMatched"], r["expectedPads"]) == (count, 58)
                    and mismatches == pins
                    and r["ratlines"] == r["pcbDrcGroups"] == 0,
                    "Unexpected check",
                )
                case = {
                    k: r[k]
                    for k in (
                        "reason",
                        "outcome",
                        "liveCheck",
                        "padsMatched",
                        "expectedPads",
                        "ratlines",
                        "pcbDrcGroups",
                    )
                }
                case.update(markings=marks, mismatchedJ1=mismatches)
                report_data["cases"].append(case)
                if pins:
                    pick = invoke(
                        locate,
                        ref="J1",
                        order=r["order"],
                        snapshot=r["snapshot"],
                    )
                    need(
                        pick["selected"] and pick["ref"] == "J1", "J1 selection failed"
                    )
                    case["selected"] = pick["ref"]
                    print("J1 selected")
        finally:
            need(
                cmd("session", "close", "--session", sid, "--destroy")["status"]
                == "closed",
                "Close failed",
            )

    need(fingerprints(args.folder / "EDA") == reference["sources"], "Source changed")
    report_data["sourceUnchanged"] = True
    if args.record:
        with args.record.open("x", encoding="utf8", newline="\n") as dst:
            json.dump(report_data, dst, ensure_ascii=False, indent=2)
            dst.write("\n")


if __name__ == "__main__":
    main()
