"""Offline safeguards for the separate studies and board illustrations."""

import shutil
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest import mock

EDGE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EDGE / "agent"), str(EDGE.parent / "tools")]
import build_readback as boards
import check_phrases as questions
import replay_tutor as rt
import same_question as fixed
import tutor


class SeparateStudies(unittest.TestCase):
    def test_failure_cannot_change_the_next_study(self):
        before = list(rt.cases())
        self.assertEqual(len(before), 20)
        with self.assertRaisesRegex(RuntimeError, "simulated"), fixed.single_question():
            cases = list(rt.cases())
            self.assertEqual(len(cases), 10)
            self.assertEqual({row[1] for row in cases}, {fixed.PROMPT})
            self.assertEqual({row[2] for row in cases}, {2, 4, 6})
            self.assertEqual(len({row[4] for row in cases}), 5)
            raise RuntimeError("simulated interruption")
        self.assertEqual(before, list(rt.cases()))

    def test_ten_readings_cannot_be_counted_as_the_complete_trial(self):
        actual = rt.read(fixed.FOLDER / "trial.json")["models"][0]
        with fixed.single_question():
            self.assertEqual(rt.grade(actual, size=10)["total"], 10)
            with self.assertRaises(ValueError):
                rt.grade(actual)
        with self.assertRaises(ValueError):
            rt.grade(actual, size=10)

    def test_report_phase_does_not_reuse_a_deleted_skill_folder(self):
        # The current process already imported a source copy of tutor. A correct
        # replay must use only the fresh extracted release, independent of us.
        with tempfile.TemporaryDirectory(prefix="ed-verify-") as tmp:
            sample = Path(tmp) / "trial"
            shutil.copytree(fixed.FOLDER, sample, ignore=shutil.ignore_patterns("*.md"))
            args = [
                "same_question.py",
                "--server",
                "dummy-server",
                "--model",
                "dummy-model",
                "--out",
                str(sample),
            ]
            with (
                mock.patch.object(sys, "argv", args),
                mock.patch.object(fixed.rt, "sha", return_value="stub"),
                mock.patch.object(fixed, "pinned", return_value=("stub", "stub")),
                mock.patch.object(fixed.lt, "run") as live,
            ):
                fixed.main()
                live.assert_called_once()
            self.assertEqual(
                (sample / "README.md").read_bytes(),
                (fixed.FOLDER / "README.md").read_bytes(),
            )

    def test_recommendation_replay_rejects_a_changed_grade_question_or_permission(self):
        record = rt.read(questions.REPORT)
        self.assertEqual(questions.replay(tutor, record), record)
        for key in ("liveEDA", "modelInvoked", "hardwareTested"):
            altered = deepcopy(record)
            altered[key] = not altered[key]
            with self.assertRaises(ValueError):
                questions.replay(tutor, altered)
        for key in ("correct", "expected", "question", "firstRoute", "elapsedMs"):
            altered = deepcopy(record)
            altered["rows"][0][key] = None
            with self.assertRaises(ValueError):
                questions.replay(tutor, altered)
        for key in ("designWritten", "liveCheck", "releaseAuthorized", "reviewed"):
            altered = deepcopy(record)
            altered["rows"][0]["turn"][key] = True
            with self.assertRaises(ValueError):
                questions.replay(tutor, altered)

    def test_the_viewer_rejects_a_substituted_drawing_or_mismatched_geometry(self):
        name = "narrow"
        expected = rt.read(rt.ACCEPT / "limits" / (name + ".json"))["observed"]
        wanted = boards.SECTIONS[name]
        self.assertIn("image", boards.section(name, expected, wanted))
        wrong = deepcopy(expected)
        wrong["stack"]["planeEvidence"][0]["copperHits"] += 1
        with self.assertRaises(ValueError):
            boards.section(name, wrong, wanted)
        real_sha = boards.sha

        def modified(file):
            return "0" * 64 if file.suffix == ".svg" else real_sha(file)

        with mock.patch.object(boards, "sha", modified), self.assertRaises(ValueError):
            boards.section(name, expected, wanted)


if __name__ == "__main__":
    unittest.main()
