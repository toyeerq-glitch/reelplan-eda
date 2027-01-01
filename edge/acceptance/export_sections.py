"""Export a manufacturing cross-check for selected teaching counterexamples.

Re-run the unaltered classroom test actor on a new scratch project, check
the comparison against the installed extension, and only then export Gerber
and drill files. No session from the user's project list is selected.
"""

import argparse
import base64
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import challenge as c
from workshop import v, HERE, EXT, OUT, RUN

MODES = ("narrow", "clean", "crop", "fold", "refresh6", "partial", "spur")

EXPORT = """
const student = await (async () => {
@@ACTOR@@
})();
if ((await eda.dmt_SelectControl.getCurrentDocumentInfo())?.uuid !== __CLI__.args.pcb)
  throw Error("The active document changed");
const file = await eda.pcb_ManufactureData.getGerberFile('EDU-Section', false, 'mm');
const artwork = await new Promise((resolve,reject) => {
  const reader = new FileReader();
  reader.onload = () => resolve(reader.result.split(',')[1]);
  reader.onerror = () => reject(Error("Gerber export failed"));
  reader.readAsDataURL(file);
});
const confirmed = await check({layers: String(count)});
if (student.result.snapshot !== confirmed.snapshot ||
    student.result.document !== confirmed.document)
  throw Error("Different snapshot after export");
return {after: confirmed, before: student.first, artwork};
"""


def collect(cmd, mode, dest):
    template = v.load(HERE / "limits" / (mode + ".json"))
    c.validate(template)
    n, _ = c.CASES[mode]
    m = v.load(EXT / "extension.json")
    package = OUT / f"{m['name']}-v{m['version']}.eext"
    script = HERE / "challenge.js"
    v.need(
        v.digest(package) == template["packageSHA256"]
        and v.digest(RUN) == template["runnerSHA256"]
        and v.digest(script) == template["scriptSHA256"],
        "Use the matching release and test actor",
    )
    with tempfile.TemporaryDirectory(prefix="ed-section-") as tmp:
        root = Path(tmp).resolve()
        src = root / "lesson"
        subprocess.run(
            ["node", RUN, "--task", str(n), "--out", src],
            capture_output=True,
            check=True,
            timeout=90,
        )
        original = src / "EDA"
        work = shutil.copytree(original, root / "copy")
        v.need(
            v.fingerprints(work) == template["sourceSHA256"]
            and v.load(src / "result.json")["status"] == "WORK_PENDING",
            "Unexpected starting exercise",
        )
        v.check_format(work, cmd)
        test = root / "section.js"
        test.write_text(
            f'const count={n},mode="{mode}",version="{m["version"]}";\n'
            + "const check=p=>external.edgedesk.exercise(p);\n"
            + EXPORT.replace("@@ACTOR@@", script.read_text("utf8")),
            "utf8",
            newline="\n",
        )
        answer = v.session(work, cmd, test)
        v.check_format(work, cmd)
        v.need(
            answer["mode"].lower() == "offline"
            and v.fingerprints(original) == template["sourceSHA256"],
            "Original changed",
        )
        v.need(answer["version"] == template["editor"], "Different editor")
        ref = template["observed"]
        now = answer["after"]

        # Internal object IDs and retrieval order can vary across independently
        # generated copies. Compare the full measurements, sorted by layer.
        def canonical(stack):
            data = dict(stack)
            # Includes primitive IDs assigned when the scratch copy is created.
            # Require the actual boundary/fill digest for each plane instead.
            data.pop("geometryDigest")
            v.need(
                all(e.get("geometryDigest") for e in data["planeEvidence"]),
                "Missing fill digest",
            )
            for key in ("planes", "planeEvidence"):
                data[key] = sorted(stack[key], key=lambda e: (e["layer"], e["net"]))
            return data

        lhs, rhs = canonical(now["stack"]), canonical(ref["stack"])
        if lhs != rhs:
            print(
                mode,
                "different:",
                [k for k in set(lhs) | set(rhs) if lhs.get(k) != rhs.get(k)],
                flush=True,
            )
            v.save(dest / (mode + "-diagnose.json"), now)
            raise ValueError("Board measurements disagree")
        for tag in (
            "version",
            "exercise",
            "reason",
            "target",
            "ratlines",
            "pcbDrcGroups",
            "padsMatched",
        ):
            v.need(now[tag] == ref[tag], f"{mode} disagrees on {tag}")
        v.need(
            answer["before"] != now["snapshot"]
            and now["liveCheck"]
            and not (
                now["releaseAuthorized"]
                or now["designWritten"]
                or now["hardwareTested"]
            ),
            "Unsafe result",
        )
        gerber = root / (mode + ".zip")
        gerber.write_bytes(base64.b64decode(answer["artwork"], validate=True))
        with zipfile.ZipFile(gerber) as archive:
            v.need(
                not archive.testzip()
                and len(set(archive.namelist())) == len(archive.namelist()),
                "Corrupted export",
            )
            for suffix in ("G1", "G2", "DRL"):
                entries = [
                    key for key in archive.namelist() if key.endswith("." + suffix)
                ]
                v.need(len(entries) == 1, "Missing or duplicated layer")
                blob = archive.read(entries[0])
                v.need(len(blob) > 100, "Empty layer")
                (dest / (mode + "." + suffix)).write_bytes(blob)
        meta = dict(
            case=mode,
            source="external.edgedesk.exercise",
            editor=answer["version"],
            installedEntry=True,
            injectedEntry=False,
            sourceUnchanged=True,
            liveCheck=True,
            hardwareTested=False,
            releaseAuthorized=False,
            packageSHA256=v.digest(package),
            exerciseSHA256=v.digest(HERE / "limits" / (mode + ".json")),
            exportScriptSHA256=v.digest(Path(__file__)),
            actorSHA256=v.digest(script),
            start=answer["before"],
            geometryDigest=now["stack"]["geometryDigest"],
            observed=now,
            confirmedSnapshot=now["snapshot"],
            outcome=now["reason"],
            layerSHA256={
                ext: v.digest(dest / (mode + "." + ext)) for ext in ["G1", "G2", "DRL"]
            },
        )
        v.save(dest / (mode + ".json"), meta)
        print(
            mode,
            meta["outcome"],
            now["snapshot"][:12],
            "verified and exported",
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--mode", choices=MODES, action="append")
    p.add_argument("--eda")
    opts = p.parse_args()
    opts.out.mkdir(exist_ok=False)
    cli = v.eda_command(opts.eda)
    for mode in opts.mode or MODES:
        collect(cli, mode, opts.out)
