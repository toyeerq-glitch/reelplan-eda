"""Run diagnostic edits in fresh EDU copies. Only the test actor writes to those copies."""

import argparse, base64, hashlib, json, shutil, subprocess, tempfile, zipfile
from pathlib import Path
from workshop import v, HERE, EXT, OUT, RUN, activation

CASES = {
    "spur": (6, "PATH_HOLD"),
    "narrow": (4, "POUR_HOLD"),
    "partial": (4, "POUR_HOLD"),
    "thin": (2, "WIDTH_HOLD"),
    "profile": (2, "PROFILE_HOLD"),
    "clean": (4, "TASK_CHECKED"),
}


def challenge(case, mode, cmd, installed):
    n, want = CASES[mode]
    manifest = v.load(EXT / "extension.json")
    version = manifest["version"]
    package = OUT / (manifest["name"] + "-v" + version + ".eext")
    with zipfile.ZipFile(package) as z:
        js = z.read("dist/index.js").decode("utf8")
    with tempfile.TemporaryDirectory(prefix="ed-limit-") as scratch:
        root = Path(scratch).resolve()
        initial = root / "fresh"
        subprocess.run(
            ["node", RUN, "--task", str(n), "--out", initial],
            capture_output=True,
            check=True,
            timeout=90,
        )
        source = v.load(initial / "result.json")
        hashes = source["lesson"]["sources"]
        work = shutil.copytree(initial / "EDA", root / "copy")
        v.need(
            source["status"] == "WORK_PENDING" and v.fingerprints(work) == hashes,
            "Incorrect exercise",
        )
        if mode == "profile":
            # Change only the disposable copy's track minimum. Never write editor settings.
            path = next((work / "pcb").glob("*.epcb2"))
            text = path.read_text("utf8")
            lines = text.splitlines(keepends=True)
            hits = [
                i
                for i, x in enumerate(lines)
                if x.startswith('{"type":"RULE"')
                and "TRACK" in x
                and "copperThickness1oz" in x
                and '"stroMin":5,' in x
            ]
            v.need(len(hits) == 1, "Cannot identify example rule")
            lines[hits[0]] = lines[hits[0]].replace('"stroMin":5,', '"stroMin":4,')
            path.write_text("".join(lines), "utf8", newline="\n")
        v.check_format(work, cmd)
        body = (
            f"const count={n},version={json.dumps(version)},mode={json.dumps(mode)};\n"
        )
        body += (
            "const check=p=>external.edgedesk.exercise(p);\n"
            if installed
            else activation(js)
            + "const check=p=>eda.sys_MessageBus.rpcCall('preview.edgedesk.exercise.v1',p,90000);\n"
        )
        script = root / "challenge.js"
        script.write_text(body + (HERE / "challenge.js").read_text("utf8"), "utf8")
        result = v.session(work, cmd, script)
        v.check_format(work, cmd)
        v.need(
            result["mode"].lower() == "offline"
            and v.fingerprints(initial / "EDA") == hashes,
            "Source changed",
        )
        r = result["result"]
        record = dict(
            case=mode,
            expected=want,
            exercise=n,
            editor=result["version"],
            version=version,
            installedEntry=installed,
            injectedEntry=not installed,
            hardwareTested=False,
            sourceUnchanged=True,
            student="isolated test script",
            scriptSHA256=v.digest(HERE / "challenge.js"),
            runnerSHA256=v.digest(RUN),
            packageSHA256=v.digest(package),
            sourceSHA256=hashes,
            updatedSHA256=v.fingerprints(work),
            first=result["first"],
            observed=r,
        )
        png = base64.b64decode(result["screenshot"], validate=True)
        v.need(png.startswith(b"\x89PNG\r\n"), "Not a PNG")
        record["imageSHA256"] = hashlib.sha256(png).hexdigest()
        (case / (mode + ".png")).write_bytes(png)
        v.save(case / (mode + ".json"), record)
        print(
            mode, r["reason"], r["ratlines"], r["pcbDrcGroups"], r["next"], flush=True
        )
        return record


def validate(record):
    mode = record["case"]
    n, want = CASES[mode]
    r = record["observed"]
    s = r["stack"]
    v.need(
        r["version"] == record["version"]
        and r["exercise"] == n
        and r["reason"] == want
        and record["expected"] == want,
        mode + " unexpected decision",
    )
    v.need(
        r["exercisePassed"] == (mode == "clean")
        and not any(
            r[k] for k in ("designWritten", "releaseAuthorized", "hardwareTested")
        ),
        mode + " unexpected permission",
    )
    v.need(
        r["liveCheck"]
        and r["trainingOnly"]
        and s["rightCopy"]
        and record["sourceUnchanged"]
        and r["padsMatched"] == 58
        and record["first"] != r["snapshot"],
        mode + " incomplete evidence",
    )
    if mode == "spur":
        v.need(
            s["route"] == "branch" and s["layersUsed"] == [3],
            "Did not isolate the branch",
        )
    if mode == "thin":
        v.need(s["widthMil"] == 8 and s["rules"]["matched"], "Width check")
    if mode == "profile":
        v.need(not s["rules"]["matched"] and s["widthMil"] == 14, "Rule drift check")
    if n == 4:
        p = next(e for e in s["planeEvidence"] if e["net"] == "3V3")
        if mode == "narrow":
            v.need(
                p["reason"] == "narrow" and len(p["contacts"]) == 5,
                "Narrow plane not isolated",
            )
        if mode == "partial":
            v.need(
                "R2.2" in p["missing"] and len(p["contacts"]) == 4, "Wrong missing pad"
            )
        if mode == "clean":
            v.need(
                p["ok"] and p["count"] == 5 and r["ratlines"] == r["pcbDrcGroups"] == 0,
                "Good plane rejected",
            )
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--case", choices=list(CASES))
    parser.add_argument("--installed", action="store_true")
    parser.add_argument("--eda")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    cmd = v.eda_command(args.eda)
    errors = []
    for tag in [args.case] if args.case else CASES:
        try:
            validate(challenge(args.out, tag, cmd, args.installed))
        except Exception as e:
            errors.append(tag)
            print(tag, type(e).__name__, str(e)[:400], flush=True)
    if errors:
        raise SystemExit("Review: " + ",".join(errors))
