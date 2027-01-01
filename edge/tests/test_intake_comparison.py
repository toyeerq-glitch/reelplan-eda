"""Offline negative tests. These stubs are never included in the measured records."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

EDGE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EDGE / "agent"), str(EDGE.parent / "tools")]
import classroom
import compare_phrases as suite
import intake_report
import tutor


class RecommendationChecks(unittest.TestCase):
    def test_constant_choice_never_counts_as_a_full_result(self):
        weight = next(iter(suite.index().values()))
        generated = suite.generate(
            tutor,
            classroom,
            weight,
            lambda _key, _turns, allowed: "SDA" if "SDA" in allowed else allowed[0],
        )
        self.assertLess(generated["correct"], generated["total"])
        self.assertFalse(generated["liveEDA"])
        self.assertEqual(suite.verify(tutor, classroom, weight, generated), generated)
        for key in (
            "total",
            "correct",
            "specs",
            "firstRoute",
            "modelSHA256",
            "liveEDA",
        ):
            changed = deepcopy(generated)
            changed[key] = None
            with self.assertRaises(ValueError):
                suite.verify(tutor, classroom, weight, changed)
        changed = deepcopy(generated)
        changed["rows"][0]["calls"][0]["inputSHA256"] = "changed"
        with self.assertRaises(ValueError):
            suite.verify(tutor, classroom, weight, changed)

    def test_preference_first_requires_complete_training_and_three_focused_questions(
        self,
    ):
        full = {
            "complete": True,
            "correct": 20,
            "askedReads": 12,
            "observedReads": 18,
            "falseReview": 0,
        }
        verbal = {"specs": 3, "firstRoute": 9, "correct": 10}
        min_model = {"size": 1}
        large_model = {"size": 2}
        a = (min_model, full, verbal)
        b = (large_model, full, verbal)
        self.assertEqual(intake_report.prefer([b, a]), min_model)
        for criteria in ("correct", "firstRoute"):
            better = (large_model, full, {**verbal, criteria: 11})
            self.assertEqual(intake_report.prefer([a, better]), large_model)
        self.assertIsNone(
            intake_report.prefer([(min_model, full, {**verbal, "specs": 2})])
        )
        for key in full:
            incomplete = {**full, key: 1 if key == "falseReview" else 0}
            self.assertIsNone(intake_report.prefer([(min_model, incomplete, verbal)]))


if __name__ == "__main__":
    unittest.main()
