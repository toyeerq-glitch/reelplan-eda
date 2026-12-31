"""Build in a new directory, fill with Pro, then reopen a second copy."""

import argparse
import subprocess
import tempfile
import shutil
from pathlib import Path
from ed02 import wired
import verify
from annotations import profile
from rebuild import local_checks
from docio import copy_ground_plane
from finish import enrich


def build(out, skill, cmd):
    out.mkdir(parents=True, exist_ok=False)
    routed = out / "ED-02"

    def node(key, *args):
        s = subprocess.run(
            ["node", skill / "scripts" / (key + ".js"), *map(str, args)],
            capture_output=True,
            timeout=180,
        )
        if s.returncode:
            raise RuntimeError((s.stdout + s.stderr).decode("utf8", "replace")[-1700:])
        return s.stdout.decode("utf-8-sig")

    with tempfile.TemporaryDirectory(prefix="gull-spi-") as temp:
        scratch = Path(temp).resolve()
        src = scratch / "design.json"
        d = wired()
        verify.save(src, d)
        args = ["--design", src, "--dir", routed]
        node("build", *args, "--plan")
        node("build", *args, "--report", scratch / "check.json")
        enrich(routed, "SPI", profile(d))
        tmp = scratch / "fill"
        shutil.copytree(routed, tmp)
        verify.session(tmp, cmd, "fill.js")
        copy_ground_plane(routed, tmp)
        checks = local_checks(node, routed, src, scratch)
        verify.save(out / "independent.json", checks)
        print(checks, flush=True)
        from verify_ed02 import audit

        print(audit(routed, out / "evidence", cmd)["status"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--eda")
    a = ap.parse_args()
    build(a.out.absolute(), a.skill.resolve(), verify.eda_command(a.eda))
