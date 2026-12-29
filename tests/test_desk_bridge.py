"""Run the real production CLI, then consume its unsummarized files in the desk."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reelplan.__main__ import main as line
from reelplan.desk.__main__ import main as desk
from reelplan.files import load_json

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
I = EXAMPLES / "desk" / "indicator.json"


class BridgeTest(unittest.TestCase):
    def run_cli(self, func, expected, *argv):
        console = StringIO()
        with redirect_stdout(console), redirect_stderr(console):
            code = func(list(map(str, argv)))
        self.assertEqual(code, expected, console.getvalue())
        return console.getvalue()

    def test_fresh_record_workflow_and_immutable_earlier_report(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            run, log = root / "线体", root / "scan.json"
            self.run_cli(line, 0, "run", EXAMPLES / "boards" / "batch.json", "--out", run)
            base = ["--input", I, "--previous", I, "--order", run,
                    "--need", "R1=RP-R0603-1K", "--separate", "J1=手工"]
            self.run_cli(desk, 0, "check", *base, "--out", root / "no-scan")
            self.assertEqual(load_json(root / "no-scan/review.json")["status"], "ask")

            def scan(name, third, rc):
                self.run_cli(line, rc, "record", run / "problem.json", run / "plan.json",
                             "--log", log, "--job", "I", "--id", name, "--read",
                             "1=C-100N", "2=LED-AMB", "3=" + third, "4=LED-RED")

            base.extend(["--scans", log])
            scan("I-01", "R-10K", 1)
            self.run_cli(desk, 3, "check", *base, "--out", root / "bad")
            bad = root / "bad/review.json"
            self.run_cli(desk, 0, "verify", *base, "--report", bad)
            self.assertEqual(load_json(bad)["delta"]["order"]["binding"], "paired")
            scan("I-02", "R-1K", 0)
            self.run_cli(desk, 2, "verify", *base, "--report", bad)
            self.run_cli(desk, 0, "check", *base, "--out", root / "ok")
            clean = load_json(root / "ok/review.json")
            self.assertEqual(clean["status"], "record")
            self.assertNotEqual(load_json(bad)["review_id"], clean["review_id"])
            self.assertEqual(clean["delta"]["order"]["matched"][0]["scans"], ["I-01", "I-02"])
            new = EXAMPLES / "desk" / "indicator-a2.json"
            base[1] = new
            self.run_cli(desk, 3, "check", *base, "--out", root / "change")
            migrated = load_json(root / "change/review.json")
            self.assertEqual(migrated["trial"]["previous_plan"]["code"], "missing_part")
            self.assertEqual(migrated["delta"]["order"]["trace"][0]["slot"], 3)

    def test_do_not_overlay_or_ignore_external_scans(self):
        with TemporaryDirectory() as tmp:
            for args in ([], ["--order", I.parent / "order.json"]):
                self.assertIn("--scans", self.run_cli(
                    desk, 2, "check", "--input", I, *args, "--scans", I,
                    "--out", Path(tmp) / "should-not-exist"))

    def test_process_notes_can_be_versioned_explicitly(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            base = ["--previous", I, "--input", I, "--need", "R1=RP-R0603-1K", "--separate", "J1=手工"]
            self.run_cli(desk, 0, "check", *base, "--previous-separate", "J1=原版手焊",
                         "--out", folder / "v1")
            self.assertEqual(load_json(folder / "v1/review.json")["status"], "record")
            self.run_cli(desk, 0, "check", *base, "--previous-none", "--out", folder / "v2")
            held = load_json(folder / "v2/review.json")
            self.assertEqual(held["status"], "ask")
            self.assertEqual(held["trial"]["current"]["status"], "hold")


if __name__ == "__main__":
    unittest.main()
