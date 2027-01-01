"""Negative tests for the evidence checker, no editor or inference required."""

import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
import replay_tutor as replay
import tutor


class ReportingTests(unittest.TestCase):
    def setUp(self):
        folder = ROOT / "acceptance/tutor/01-main"
        self.trial = json.loads((folder / "trial.json").read_text("utf8"))
        self.rows = self.trial["models"][0]
        self.observations = {
            n: {
                s: json.loads((folder / f"{n}-{s}.json").read_text("utf8"))
                for s in replay.EXPECTED[n]
            }
            for n in [6, 4, 2]
        }

    def test_cannot_improve_or_hide_counts_by_editing_a_summary(self):
        for name in [
            "observedReads",
            "correct",
            "firstChoice",
            "modelRetries",
            "styleOverrides",
            "declaredModelChoices",
            "falseReview",
        ]:
            record = copy.deepcopy(self.rows)
            record[name] += 1
            with self.assertRaisesRegex(ValueError, "统计不符"):
                replay.grade(record)

    def test_missing_case_or_altered_claim_is_rejected(self):
        for change in [
            "text",
            "dropped",
            "style",
            "score",
            "state",
            "proposal",
            "choice",
        ]:
            report = copy.deepcopy(self.rows)
            samples = report["rows"]
            if change == "text":
                samples[0]["question"] = "全新的问题"
            if change == "dropped":
                samples.pop()
            if change == "style":
                samples[10]["turn"]["message"] = "假设助教报告完成"
            if change == "score":
                samples[0]["correct"] = not samples[0]["correct"]
            if change == "state":
                samples[8]["turn"]["state"]["airwires"] = 2
            if change == "proposal":
                samples[1]["turn"]["trace"][0]["proposal"] = "UNDECLARED"
            if change == "choice":
                samples[1]["turn"]["trace"].append(
                    dict(stage="extra", proposal="ASK_GOAL")
                )
            with self.subTest(case=change), self.assertRaises(ValueError):
                replay.replay(tutor, report, self.observations)

    def test_altered_snapshot_or_wrong_answer_cannot_be_reused(self):
        n = 6
        records = copy.deepcopy(self.observations[n])
        records["wrong-layer"]["stack"]["layersUsed"] = [3]
        with self.assertRaises((ValueError, RuntimeError)):
            replay.check_set(tutor, n, records)
        records = copy.deepcopy(self.observations[n])
        records["after"]["stack"]["rules"]["matched"] = False
        with self.assertRaises((ValueError, RuntimeError)):
            replay.check_set(tutor, n, records)


if __name__ == "__main__":
    unittest.main()
