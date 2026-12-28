"""在仓库外调用演示脚本，真实运行 CLI、verify 和独立回放。"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/walkthrough.py"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class WalkthroughTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.out = self.base / "演示 存档"

    def launch(self, script=SCRIPT):
        return subprocess.run([sys.executable, "-B", "-I", script, "--out", self.out.name],
                              cwd=self.base, capture_output=True, encoding="utf-8", timeout=90)

    def test_end_to_end_and_portable_results(self):
        proc = self.launch()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        index = read(self.out / "walkthrough.json")
        cases = index["cases"]
        self.assertEqual(cases["boards"]["counts"], dict(include=9, exclude=3, review=0))
        self.assertTrue(cases["boards"]["verify"]["all_jobs_scanned_ok"])
        self.assertEqual(cases["four"]["loads"], dict(input=7, greedy=6, multistart=5, joint=5))
        self.assertEqual(cases["four"]["checks"]["refs"], ["R1", "R2"])
        self.assertFalse(cases["four"]["verify"]["all_jobs_scanned_ok"])
        self.assertEqual(cases["gap"]["oracle_loads"], 5)
        self.assertEqual(cases["middle"]["exit"], 3)
        self.assertEqual(cases["edge"]["oracle_loads"], 1)
        for case in cases.values():
            self.assertTrue((self.out / case["run"]).is_file())
            if "report" in case:
                self.assertTrue((self.out / case["report"]).is_file())

        original = read(self.out / "four/plan.json")
        self.assertEqual(original["steps"][2]["load"].pop(), index["tampered"]["removed"])
        self.assertEqual(original, read(self.out / "tampered/plan.json"))
        bad = read(self.out / "tampered/replay.json")
        self.assertEqual((bad["ok"], bad["code"], bad["step"], bad["job"]),
                         (False, "missing_part", 3, "Q"))
        for word in ("指示灯", "传感器", "TR-A", "TR-B", "R1、R2", "第 3 步"):
            self.assertIn(word, proc.stdout)
        for path in self.out.rglob("*.json"):
            self.assertNotIn(self.out.name, str(read(path)), path.name)

    def test_refuses_existing_directory_or_file(self):
        self.out.mkdir()
        self.assertEqual(self.launch().returncode, 2)
        self.assertEqual(list(self.out.iterdir()), [])
        self.out.rmdir()
        self.out.write_text("keep", encoding="ascii")
        self.assertEqual(self.launch().returncode, 2)
        self.assertEqual(self.out.read_text(encoding="ascii"), "keep")

    def test_changed_history_does_not_print_success(self):
        # 末轮仍是正确盘码，run 和 verify 都能成功，演示还应发现首轮错料样本消失。
        for folder in ("reelplan", "examples"):
            shutil.copytree(ROOT / folder, self.base / folder, ignore=shutil.ignore_patterns("__pycache__"))
        script = self.base / "tools/walkthrough.py"
        script.parent.mkdir()
        shutil.copyfile(SCRIPT, script)
        src = self.base / "examples/four/scans.json"
        scans = read(src)
        scans["checks"][0]["readings"] = scans["checks"][-1]["readings"]
        src.write_text(json.dumps(scans), encoding="utf-8")
        proc = self.launch(script)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn("复查历史", proc.stderr)
        self.assertNotIn("仅 Q 通过", proc.stdout)
        self.assertFalse((self.out / "walkthrough.json").exists())


if __name__ == "__main__":
    unittest.main()
