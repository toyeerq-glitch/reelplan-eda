from copy import deepcopy
from pathlib import Path
import unittest

from reelplan.files import load_json
from reelplan.ingest import audit_batch
from reelplan.scan import inspect_scans
from reelplan.solver import solve

EX = Path(__file__).resolve().parents[1] / "examples"


def events(*rows, job="Q"):
    return {"schema": "reelplan.scans.v1", "checks": [
        {"id": "take-01", "job": job, "readings": [{"slot": s, "code": c} for s, c in rows]}]}


class CheckReels(unittest.TestCase):
    def setUp(self):
        _, self.problem = audit_batch(EX / "four/batch.json")
        self.plan = solve(self.problem)

    def inspect(self, logs):
        return inspect_scans(self.problem, self.plan, logs)

    def test_history_keeps_failures_and_scope(self):
        logs = load_json(EX / "four/scans.json")
        snapshot = deepcopy(logs)
        report = self.inspect(logs)
        self.assertEqual(logs, snapshot)
        self.assertTrue(report["checked_jobs_ok"])
        self.assertFalse(report["all_jobs_ok"])
        self.assertEqual(["R", "P", "S"], report["unscanned"])
        first, swap, pending, corrected = report["history"]
        self.assertEqual(["blocked", "blocked", "pending", "passed"],
                         [s["status"] for s in report["history"]])
        self.assertEqual(("Q", "LAB-Q", "A1", "STD", "Top", 3),
                         tuple(first[k] for k in ("job", "board", "revision", "variant", "side", "step")))
        slot = first["rows"][2]
        self.assertEqual(["wrong_part"], slot["issues"])
        self.assertEqual("A", slot["part"])
        self.assertEqual("B", slot["observed"][0]["part"])
        self.assertEqual([("R1", 5.5, 6), ("R2", 5.5, 12)],
                         [(p["ref"], p["x_mm"], p["y_mm"]) for p in slot["placements"]])
        self.assertEqual([[], ["wrong_slot"], ["wrong_slot"]], [r["issues"] for r in swap["rows"]])
        self.assertEqual(["missing"], pending["rows"][1]["issues"])
        self.assertEqual("Q-03", corrected["previous"])

    def test_duplicate_does_not_fill_a_gap(self):
        result = self.inspect(events((1, "TR-L"), (3, "TR-A"), (3, "TR-A")))
        slots = result["history"][0]["rows"]
        self.assertEqual("blocked", result["latest"]["Q"]["status"])
        self.assertEqual(["missing"], slots[1]["issues"])
        self.assertEqual({"duplicate_slot", "duplicate_code"}, set(slots[2]["issues"]))
        self.assertFalse(result["checked_jobs_ok"])

    def test_letter_o_is_never_the_digit_zero(self):
        self.problem["machine"]["feeders"]["A"]["code"] = "1003"
        self.problem["machine"]["feeders"]["B"]["code"] = "10O3"
        self.plan = solve(self.problem)
        for code, flags in (("10O3", ["wrong_part"]), ("1OO3", ["unknown_code"]), ("1003", [])):
            with self.subTest(code=code):
                check = self.inspect(events((1, "TR-L"), (2, "TR-C"), (3, code)))["history"][0]
                self.assertEqual(flags, check["rows"][2]["issues"])
                self.assertEqual("blocked" if flags else "passed", check["status"])

    def test_same_footprint_cannot_authorize_a_substitute(self):
        parts = {p["part"]: p for p in self.problem["jobs"][0]["placements"]}
        self.assertEqual("R0603", parts["A"]["footprint"])
        self.assertEqual("R0603", parts["B"]["footprint"])
        self.assertNotEqual(parts["A"]["value"], parts["B"]["value"])
        check = self.inspect(events((1, "TR-L"), (2, "TR-C"), (3, "TR-B")))["history"][0]
        self.assertEqual(["wrong_part"], check["rows"][2]["issues"])
        self.assertEqual("blocked", check["status"])

    def test_r1_scope_is_this_board_only(self):
        # Distinct coordinates make a cross-board overwrite observable.
        for job in self.problem["jobs"]:
            if job["id"] == "P":
                next(p for p in job["placements"] if p["ref"] == "R1")["x_mm"] = 32.25
        self.plan = solve(self.problem)
        for job, expected in (("P", [("R1", 32.25)]), ("Q", [("R1", 5.5), ("R2", 5.5)])):
            step = next(s for s in self.plan["steps"] if s["job"] == job)
            readings = [(s["slot"], "TR-E" if s["part"] == "A" else "TR-" + s["part"])
                        for s in step["after"]]
            check = self.inspect(events(*readings, job=job))["history"][0]
            self.assertEqual("LAB-" + job, check["board"])
            bad = [r for r in check["rows"] if r["issues"]]
            self.assertEqual(1, len(bad))
            self.assertEqual(expected, [(p["ref"], p["x_mm"]) for p in bad[0]["placements"]])

    def test_every_job_scanned(self):
        logs = events()
        logs["checks"].clear()
        for step in self.plan["steps"]:
            logs["checks"].append({"id": "verify-" + step["job"], "job": step["job"],
                                   "readings": [{"slot": s["slot"], "code": "TR-" + s["part"]}
                                                for s in step["after"]]})
        self.assertTrue(self.inspect(logs)["all_jobs_ok"])
        logs["checks"][1]["readings"][1]["code"] = "tr-b"
        result = self.inspect(logs)
        self.assertEqual(["unknown_code"], result["history"][1]["rows"][1]["issues"])
        self.assertFalse(result["all_jobs_ok"])

    def test_empty_scan_pending(self):
        self.assertEqual("pending", self.inspect(events())["latest"]["Q"]["status"])

    def test_bad_plan_prevents_checks(self):
        self.plan["steps"][0]["load"].pop()
        with self.assertRaisesRegex(ValueError, "未通过"):
            self.inspect(events())

    def test_incomplete_trace_is_not_accepted(self):
        self.problem["jobs"][1]["placements"].pop()
        with self.assertRaisesRegex(ValueError, "不一致"):
            self.inspect(events())
        self.problem["jobs"][1]["placements"][0]["side"] = "Bottom"
        with self.assertRaisesRegex(ValueError, "板面"):
            self.inspect(events())

    def test_bindings_and_invalid_fields(self):
        bad = events()
        bad["checks"] *= 2
        for invalid in [bad, events((1, " A ")), events((True, "TR-A")), events((4, "TR-A")),
                        {}, events(job="J"), dict(events(), plan_sha256="bad")]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.inspect(invalid)

    def test_wide_reel_and_empty_slot(self):
        problem = load_json(EX / "edge.json")
        result = inspect_scans(problem, solve(problem), events((1, "TR-X"), (3, "TR-W"), job="Z"))
        self.assertIn("continuation", result["history"][0]["rows"][2]["issues"])
        self.assertEqual("blocked", result["latest"]["Z"]["status"])
        ok = inspect_scans(problem, solve(problem), events((1, "TR-X"), (2, "TR-W"), job="Z"))
        self.assertTrue(ok["all_jobs_ok"])
        self.assertFalse(ok["history"][0]["trace_available"])
        problem = load_json(EX / "idle.json")
        bad = inspect_scans(problem, solve(problem, "input"), events((3, "TR-A"), job="P"))
        self.assertIn("unexpected", bad["history"][0]["rows"][2]["issues"])
