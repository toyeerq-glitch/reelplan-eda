"""Self-contained reporting, untrusted labels and integrity of human-facing results."""
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from reelplan.files import load_json, sha, write_json
from reelplan.report import render
from reelplan.sheet import _safe, action_csv
from reelplan.workflow import calculate, publish, verify

EX = Path(__file__).resolve().parents[1] / "examples"


class LocalReport(unittest.TestCase):
    def payload(self, html):
        m = re.search(r'<script id="payload" type="application/json">(.*?)</script>', html, re.S)
        return json.loads(m[1])

    def test_text_cannot_end_a_script_or_issue_a_request(self):
        items, code = calculate(EX / "four/batch.json", scans=EX / "four/scans.json")
        attack = '</script><iframe src="https://invalid.example">&\u2028{{SCRIPT}}'
        items["audit"]["jobs"][0]["records"][0]["ref"] = attack
        html = render(items, code)
        self.assertNotIn(attack, html)
        self.assertEqual(2, html.count("</script>"))
        self.assertEqual(attack, self.payload(html)["audit"]["jobs"][0]["records"][0]["ref"])
        self.assertIn("connect-src 'none'", html)
        script = re.search(r"<script>(.*?)</script>", html, re.S)[1]
        self.assertNotIn("innerHTML", script)
        self.assertNotIn("eval(", script)
        digest = b64encode(sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", html)
        self.assertEqual(html, render(items, code))

    def test_empty_or_uncertain_plans_never_have_replay(self):
        for path, budget, expected in [("middle.json", 2000, 3), ("edge.json", 0, 4)]:
            a, code = calculate(EX / path, budget=budget)
            data = self.payload(render(a, code))
            self.assertEqual(expected, data["exit"])
            self.assertNotIn("replay", data)
        a = {"audit": {"ok": False, "jobs": [], "errors": ["输入不完整"]}}
        data = self.payload(render(a, 2))
        self.assertNotIn("problem", data)
        self.assertEqual(["输入不完整"], data["audit"]["errors"])

    def test_rebuilds_actions_and_report_even_if_file_digest_was_updated(self):
        a, code = calculate(EX / "boards/batch.json", scans=EX / "boards/scans.json",
                            require_all=True, oracle_budget=2_000_000)
        for filename in ("report.html", "actions.csv", "comparison.json"):
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                meta = publish(root, a, code, require_all=True, html=render(a, code, require_all=True),
                               csv=action_csv(a["problem"], a["plan"]))
                self.assertTrue(verify(root)["ok"])
                dest = root / filename
                if filename == "comparison.json":
                    write_json(dest, {"schema": load_json(dest)["schema"]})
                else:
                    dest.write_bytes(dest.read_bytes() + b"changed")
                meta["files"][filename] = sha(dest.read_bytes())
                write_json(root / "run.json", meta)
                with self.assertRaises(ValueError):
                    verify(root)

    def test_csv_distinguishes_a_literal_quotation_mark(self):
        codes = ["+00123", "'+00123", "''+00123", "=F1", "'=F1", "00123", "  @x"]
        self.assertEqual(len(codes), len({_safe(s) for s in codes}))
        self.assertEqual("'+00123", _safe("+00123"))
        self.assertEqual("''+00123", _safe("'+00123"))
