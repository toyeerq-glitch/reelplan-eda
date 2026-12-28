"""从随附输入重新生成网页中的六份换线单，在临时目录逐字节核对。"""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def invoke(*args, expected=0):
    child = subprocess.run(
        [sys.executable, "-B", "-E", "-X", "utf8", *args], cwd=ROOT,
        stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=120,
    )
    if child.returncode != expected:
        raise ValueError(f"预期退出码 {expected}，实际 {child.returncode}\n"
                         f"{child.stdout}\n{child.stderr}")


def check(out):
    invoke("tools/walkthrough.py", "--out", out)
    invoke("-m", "reelplan", "run", "examples/boards/alt/batch.json",
           "--oracle", "--out", out / "changed", expected=3)
    for case in ("boards", "four", "gap", "middle", "edge", "changed"):
        public = DOCS / "demo" / (case + ".html")
        generated = out / case / "report.html"
        if public.read_bytes() != generated.read_bytes():
            raise ValueError(f"{case} 报告与复跑结果不符，检查版本、文件换行和案例来源")
        print(f"一致  {case}.html")
    plans = json.loads((out / "gap/comparison.json").read_text(encoding="utf-8"))["plans"]
    excerpt = {k: {"loads": plans[k]["totals"]["loads"], "steps": plans[k]["steps"][:2]}
               for k in ("multistart", "joint")}
    script = (DOCS / "show.js").read_text(encoding="utf-8")
    data = re.search(r"^const plans = (.+);$", script, flags=re.MULTILINE)
    if not data or json.loads(data.group(1)) != excerpt:
        raise ValueError("网页槽位对照与实际排程不一致")
    print("一致  同序对照的前两步和总装入数")


def main():
    try:
        with tempfile.TemporaryDirectory(prefix="reelplan-demo-") as tmp:
            check(Path(tmp) / "demo")
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
