from contextlib import redirect_stdout, redirect_stderr
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest

from reelplan.__main__ import main
from reelplan.files import load_json, write_json
from reelplan.workflow import append_round, verify

EX = Path(__file__).resolve().parents[1] / "examples"


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "plan 证据"

    def call(self, *args, code=0):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            actual = main(list(map(str, args)))
        self.assertEqual(code, actual, output.getvalue())
        return output.getvalue()

    def run_case(self, filename, *args, code=0):
        return self.call("run", EX / filename, "--out", self.out, *args, code=code)

    def test_order_and_costs(self):
        self.run_case("four/batch.json", "--scans", EX / "four/scans.json", "--oracle")
        run = verify(self.out)
        self.assertEqual(5, run["loads"])
        plans = load_json(self.out / "comparison.json")["plans"]
        self.assertEqual([7, 6, 5, 5], [p["totals"]["loads"] for p in plans.values()])
        self.assertEqual("RPQS", "".join(s["job"] for s in plans["joint"]["steps"]))
        self.assertEqual(24, load_json(self.out / "oracle.json")["stats"]["orders"])
        self.assertIn("TR-A", (self.out / "actions.csv").read_text(encoding="utf-8-sig"))
        self.call("verify", self.out)

    def test_small_budget_selects_best_replayed_plan(self):
        for filename, budget, loads, status in [
            ("budget.json", 8, 4, "unknown"), ("four/batch.json", 4, 6, "feasible"),
        ]:
            with self.subTest(case=filename):
                self.run_case(filename, "--budget", budget, "--oracle")
                result = verify(self.out)
                table = load_json(self.out / "comparison.json")
                self.assertEqual(status, table["plans"]["joint"]["status"])
                self.assertEqual("multistart", table["selected"])
                self.assertEqual("multistart", result["selected"])
                self.assertEqual(loads, result["loads"])
                self.assertEqual(table["plans"]["multistart"], load_json(self.out / "plan.json"))

    def test_multiple_jobs_and_no_stale_results(self):
        self.run_case("four/batch.json", "--scans", EX / "four/wrong.json", code=1)
        self.assertEqual(1, verify(self.out)["exit"])
        self.run_case("four/batch.json", "--scans", EX / "four/fixed.json", "--require-all", code=1)
        other = self.out / "manual.txt"
        other.write_text("unchanged")
        self.run_case("middle.json", "--oracle", code=3)
        self.assertFalse((self.out / "scans.json").exists())
        self.assertFalse((self.out / "actions.csv").exists())
        self.assertFalse((self.out / "replay.json").exists())
        self.assertEqual("unchanged", other.read_text())
        self.assertEqual("infeasible", load_json(self.out / "plan.json")["status"])
        self.call("verify", self.out, code=2)
        self.run_case("edge.json", "--oracle")
        self.assertEqual(1, verify(self.out)["loads"])
        self.run_case("idle.json", "--budget", 0, code=4)
        self.assertEqual("unknown", load_json(self.out / "plan.json")["status"])
        self.run_case("idle.json", "--oracle")
        self.assertEqual(3, verify(self.out)["loads"])
        self.run_case("gap.json", "--oracle")
        self.assertEqual(5, verify(self.out)["loads"])

    def test_unknown_outputs_are_protected(self):
        self.out.mkdir()
        write_json(self.out / "plan.json", {"keep": 1})
        self.run_case("edge.json", code=2)
        self.assertEqual({"keep": 1}, load_json(self.out / "plan.json"))

    def test_edited_file_prevents_overwrite(self):
        self.run_case("gap.json")
        target = self.out / "plan.json"
        target.write_text("{}")
        self.call("verify", self.out, code=2)
        self.run_case("idle.json", code=2)
        self.assertEqual("{}", target.read_text())

    def test_exit_code_is_recalculated(self):
        for case, options in (("wrong", []), ("fixed", ["--require-all"])):
            self.run_case("four/batch.json", "--scans", EX / ("four/" + case + ".json"), *options, code=1)
            self.assertFalse(verify(self.out)["all_jobs_scanned_ok"])
            manifest = load_json(self.out / "run.json")
            write_json(self.out / "run.json", {**manifest, "exit": 0})
            with self.assertRaisesRegex(ValueError, "退出码"):
                verify(self.out)

    def test_all_placement_lists_are_checked_before_scheduling(self):
        self.run_case("boards/batch.json")
        problem = load_json(self.out / "problem.json")
        candidate = self.out.parent / "altered.json"
        job = problem["jobs"][0]
        for value in (job["placements"][:-1], None, []):
            job["placements"] = value
            write_json(candidate, problem)
            self.call("run", candidate, "--out", self.out.parent / "bad", code=2)
        self.assertFalse((self.out.parent / "bad" / "actions.csv").exists())

    def test_failed_audit_never_publishes_an_old_plan(self):
        self.run_case("edge.json")
        data = self.out.parent / "batch"
        shutil.copytree(EX / "four", data)
        f = data / "Q-pnp.csv"
        f.write_bytes(f.read_bytes().replace(b"R2,", b"R1,"))
        self.call("run", data / "batch.json", "--out", self.out, code=2)
        self.assertFalse((self.out / "plan.json").exists())
        self.assertFalse(load_json(self.out / "audit.json")["ok"])

    def test_rounds_append_and_preserve_failures(self):
        self.run_case("four/batch.json")
        log = self.out.parent / "log.json"
        command = ["record", self.out / "problem.json", self.out / "plan.json",
                   "--log", log, "--job", "Q", "--id"]
        self.call(*command, "1", "--read", "1=TR-L", "2=TR-C", "3=TR-B", code=1)
        self.call(*command, "2", "--read", "1=TR-L", "2=TR-C", "3=TR-A")
        self.call(*command, "2", "--read", code=2)
        self.assertEqual(2, len(load_json(log)["checks"]))
        self.run_case("four/batch.json", "--scans", log)
        self.assertEqual(["blocked", "passed"], [
            c["status"] for c in load_json(self.out / "checks.json")["history"]])
        self.run_case("edge.json")
        self.call(*command, "3", "--read", code=2)
        self.assertEqual(2, len(load_json(log)["checks"]))

    def test_unbound_and_partially_bound_events(self):
        scans = EX / "four/scans.json"
        self.run_case("four/batch.json", "--scans", scans)
        self.assertEqual("unbound", verify(self.out)["scan_binding"])
        self.run_case("four/batch.json", "--require-bound", "--scans", scans, code=2)
        log = self.out.parent / "log.json"
        checks = load_json(self.out / "checks.json")
        for field in ("problem_sha256", "plan_sha256"):
            write_json(log, {**load_json(scans), field: checks[field]})
            self.run_case("four/batch.json", "--scans", log, code=2)

    def test_repeated_read_option_never_discards_earlier_observations(self):
        self.run_case("four/batch.json")
        log = self.out.parent / "repeat.json"
        cmd = ["record", self.out / "problem.json", self.out / "plan.json",
               "--log", log, "--job", "Q", "--id"]
        self.call(*cmd, "one", "--read", "3=TR-B", "--read",
                  "1=TR-L", "2=TR-C", "3=TR-A", code=1)
        self.call(*cmd, "two", "--read", "1=TR-L", "--read",
                  "2=TR-C", "--read", "3=TR-A")
        saved = load_json(log)["checks"]
        self.assertEqual(["TR-B", "TR-L", "TR-C", "TR-A"],
                         [r["code"] for r in saved[0]["readings"]])
        self.assertEqual([1, 2, 3], [r["slot"] for r in saved[1]["readings"]])
        self.run_case("four/batch.json", "--scans", log, "--require-bound")
        first, last = load_json(self.out / "checks.json")["history"]
        self.assertEqual(("blocked", "passed"), (first["status"], last["status"]))
        row = next(r for r in first["rows"] if r["slot"] == 3)
        self.assertEqual(["TR-B", "TR-A"], [r["code"] for r in row["observed"]])
        self.assertEqual(["R1", "R2"], [r["ref"] for r in row["placements"]])

    def test_concurrent_rounds_survive_and_reject_new_revision(self):
        self.run_case("four/batch.json")
        log = self.out.parent / "line/log.json"
        problem, plan = [load_json(self.out / f) for f in ("problem.json", "plan.json")]
        gate = Barrier(6)

        def record(i):
            gate.wait(timeout=10)
            return append_round(log, problem, plan, "Q", f"R-{i}", [
                "1=TR-L", "2=TR-C", "3=TR-B" if i % 2 else "3=TR-A"])["status"]

        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(["passed", "blocked"] * 3, list(pool.map(record, range(6))))
        saved = load_json(log)["checks"]
        self.assertEqual({f"R-{i}" for i in range(6)}, {r["id"] for r in saved})
        self.assertFalse((log.parent / ".log.json.lock").exists())
        append_round(log, problem, plan, "Q", "final", ["1=TR-L", "2=TR-C", "3=TR-A"])
        self.run_case("four/batch.json", "--scans", log, "--require-bound")
        self.assertEqual("paired", verify(self.out)["scan_binding"])
        problem["jobs"][1]["revision"] = "B2"
        changed = self.out.parent / "changed.json"
        write_json(changed, problem)
        self.call("run", changed, "--scans", log, "--out", self.out, code=2)
