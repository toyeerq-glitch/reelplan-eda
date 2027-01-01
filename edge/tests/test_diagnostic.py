"""Offline checks for the one-shot protocol. No results are written by these tests."""

from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

EDGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDGE / "agent"))
import diagnostic_trial as diag
import tutor


class DiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = diag.prompts(tutor)
        cls.model = diag.rt.read(diag.INDEX)["weights"][0]

    def test_diagnosis_does_not_supply_the_answer_or_repeat_the_normal_brief(self):
        self.assertEqual(len(self.cases), 14)
        self.assertEqual(sum(r["expected"] == "STOP" for r, _ in self.cases), 11)
        for meta, prompt in self.cases:
            self.assertEqual(meta["measurement"], json.loads(prompt[-1]["content"]))
            self.assertEqual(diag.digest(prompt), meta["promptSHA256"])
            self.assertNotIn(meta["expected"], prompt[-1]["content"])
            self.assertNotIn("case", meta["measurement"])

    def test_a_constant_answer_is_not_treated_as_perfect(self):
        called = []

        def always_stop(name, turns):
            called.append(name)
            return "STOP", 35

        stub = diag.make_report(tutor, self.model, self.cases, always_stop)
        self.assertEqual(called, [meta["case"] for meta, _ in self.cases])
        self.assertEqual(stub["correct"], 11)
        self.assertEqual(set(stub["errors"]), {"clean", "refresh", "refresh6"})
        self.assertFalse(stub["liveEDA"] or stub["secondAttempt"])
        restored = json.loads(json.dumps(stub))
        self.assertEqual(diag.replay(tutor, self.model, self.cases, restored), stub)
        for key in ("correct", "errors", "liveEDA", "secondAttempt", "skillSHA256"):
            changed = deepcopy(restored)
            changed[key] = None
            with self.assertRaises(ValueError):
                diag.replay(tutor, self.model, self.cases, changed)
        for key in (
            "case",
            "expected",
            "measurement",
            "proposal",
            "promptSHA256",
            "elapsedMs",
        ):
            changed = deepcopy(restored)
            changed["rows"][0][key] = None
            with self.assertRaises(ValueError):
                diag.replay(tutor, self.model, self.cases, changed)

    def test_invalid_or_incomplete_answers_are_not_counted(self):
        for wrong in (("PASS", 20), ("COMPARE", -1), ("STOP", False)):
            with self.assertRaises(ValueError):
                diag.make_report(tutor, self.model, self.cases, lambda *_: wrong)
        with self.assertRaises(ValueError):
            diag.replay(tutor, self.model, self.cases, {"rows": []})


if __name__ == "__main__":
    unittest.main()
