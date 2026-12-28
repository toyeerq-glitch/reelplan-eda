import contextlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from reelplan.explain import LIBRARY, assess, extract, local_query, main, rank, request_body
from reelplan.files import fingerprint
from reelplan.workflow import calculate

EX = Path(__file__).resolve().parents[1] / "examples"


class OperatorGuide(unittest.TestCase):
    def setUp(self):
        self.case, _ = calculate(EX / "four/batch.json", scans=EX / "four/scans.json")

    def evidence(self, i):
        c = self.case
        return extract(c["problem"], c["plan"], c["scans"], "Q-0" + str(i))

    def test_evidence_never_changes_or_supplies_the_model_answer(self):
        original = fingerprint(self.case)
        e = self.evidence(1)
        self.assertEqual("material", e["category"])
        self.assertIn("R2 (5.5, 12) mm", e["context"])
        request = request_body(["第 3 槽和 1 号槽的飞达，0603 能否用？"], "local")
        self.assertNotIn("LAB-Q", json.dumps(request))
        self.assertNotIn("TR-A", json.dumps(request))
        self.assertEqual("两个槽位的供料器，0603 能否用？", request["input"][-1])
        for i, key in enumerate(("material", "position", "missing", "match"), 1):
            e = self.evidence(i)
            for candidate in ["match", "material", "position", "missing", "layout"]:
                for confidence in [True, False]:
                    answer = assess(e, dict(choice=candidate, confident=confidence))
                    self.assertEqual(confidence and candidate == key, answer["accepted"])
                    self.assertEqual(answer["accepted"], bool(answer["note"]))
        self.assertEqual(original, fingerprint(self.case))

    def test_inconsistent_or_unknown_evidence_does_not_call_model(self):
        self.case["scans"]["checks"][0]["readings"][-1]["code"] = "UNKNOWN"
        with self.assertRaises(ValueError):
            self.evidence(1)
        self.case["plan"]["steps"][0]["load"].clear()
        with self.assertRaises(ValueError):
            self.evidence(2)
        layout, _ = calculate(EX / "middle.json")
        self.assertEqual("layout", extract(layout["problem"], layout["plan"])["category"])
        with self.assertRaises(ValueError):
            extract(self.case["problem"], layout["plan"])

    def test_invalid_vectors_cannot_turn_into_lexical_fallback(self):
        questions = ["盘码全部一致，实物呢？"]
        for bad in ([], [[0, 0]], [[0, 0]] * (len(LIBRARY) + 1),
                    [[False, 1]] * (len(LIBRARY) + 1), [[float("nan"), 1]] * (len(LIBRARY) + 1)):
            with self.assertRaises(ValueError):
                rank(questions, bad)
        with self.assertRaises(ValueError):
            request_body([""], "local")
        with self.assertRaises(ValueError):
            local_query(0, {})

    def test_local_endpoint_and_incomplete_output(self):
        with patch("reelplan.explain.http.client.HTTPConnection") as conn:
            reply = conn.return_value.getresponse.return_value
            reply.status = 200
            for model, indices in [("other", [0, 1]), ("test", [0]), ("test", [1, 1]), ("test", [False, 1])]:
                reply.read.return_value = json.dumps({"model": model, "data": [
                    {"index": i, "embedding": [2, 3]} for i in indices]})
                with self.assertRaises(ValueError):
                    local_query(8219, {"model": "test", "input": ["a", "b"]})
                conn.assert_called_with("127.0.0.1", 8219, timeout=90)

    def test_model_signal_can_change_ranking_and_batch_order_does_not(self):
        categories = list(dict.fromkeys(k for k, _ in LIBRARY))
        matrix = [[int(key == k) for k in categories] for key, _ in LIBRARY]
        qs = ["如何处理？", "如何处理？"]
        a, b = rank(qs, matrix + [matrix[0], matrix[-1]])
        self.assertNotEqual(a["choice"], b["choice"])
        self.assertEqual([b], rank(qs[:1], matrix + [matrix[-1]]))

    def test_no_service_is_required_for_core(self):
        with contextlib.redirect_stderr(io.StringIO()), patch("reelplan.explain.local_query") as q:
            code = main([str(EX / "missing"), "--round", "X", "--question", "什么情况", "--model", "abc"])
            self.assertEqual(2, code)
            q.assert_not_called()
