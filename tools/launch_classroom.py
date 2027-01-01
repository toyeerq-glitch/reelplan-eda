"""Start the checked Skill from this extracted offline bundle. No installs."""

import argparse
import hashlib
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "docs/edgedesk"


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    p.add_argument("--server", type=Path)
    p.add_argument("--model", type=Path)
    a = p.parse_args()
    if sys.version_info < (3, 11):
        raise RuntimeError("请使用 Python 3.11 及以上版本。")
    pairs = [
        line.split("  ", 1)
        for line in (DIST / "SHA256SUMS.txt").read_text("utf8").splitlines()
    ]
    ((digest, name),) = [
        (s, k)
        for s, k in pairs
        if k.startswith("edgedesk-skill-") and k.endswith(".zip")
    ]
    source = DIST / name
    if (
        Path(name).name != name
        or hashlib.sha256(source.read_bytes()).hexdigest() != digest
    ):
        raise ValueError("Skill 文件校验失败，请从完整的新手包解压。")
    with tempfile.TemporaryDirectory(prefix="edgedesk-class-") as tmp:
        root = Path(tmp).resolve()
        code = root / "edgedesk"
        with zipfile.ZipFile(source) as z:
            if z.testzip() or any(
                not (root / k).resolve().is_relative_to(code) for k in z.namelist()
            ):
                raise ValueError("Skill 目录损坏。")
            z.extractall(root)
        for line in (code / "SHA256SUMS.txt").read_text("utf8").splitlines():
            value, file = line.split("  ", 1)
            f = code / file
            if (
                not f.resolve().is_relative_to(code)
                or hashlib.sha256(f.read_bytes()).hexdigest() != value
            ):
                raise ValueError("本机课堂与 Skill 清单不符。")
        args = [sys.executable, "-B", "-X", "utf8", str(code / "scripts/classroom.py")]
        if a.check:
            args.append("--help")
        else:
            for key, file in [("--server", a.server), ("--model", a.model)]:
                if file:
                    args.extend([key, str(file.resolve(strict=True))])
        return subprocess.run(args, cwd=code, check=False).returncode


if __name__ == "__main__":
    try:
        sys.exit(run())
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as error:
        sys.exit("启动中止。" + str(error))
