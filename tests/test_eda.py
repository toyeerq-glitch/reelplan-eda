import base64
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from reelplan import eda
from reelplan.files import load_json, write_json
from reelplan.ingest import audit_batch
from reelplan.workflow import calculate

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "examples/boards"
BOARD = ROOT / "hardware/indicator/Indicator.eprj3"


class RealBoardTables(unittest.TestCase):
    def test_change_only_r1_and_retain_original_coordinates(self):
        changed = SOURCES / "alt"
        expected = load_json(changed / "difference.json")
        before = audit_batch(SOURCES / "batch.json")[1]["jobs"][0]
        after = audit_batch(changed / "batch.json")[1]["jobs"][0]
        for run, field in ((before, "before"), (after, "after")):
            self.assertEqual(expected[field], {r["ref"]: r["part"] for r in run["placements"]})
            self.assertEqual(expected["demand_" + field], run["needs"])
        self.assertEqual(["R1"], [k for k, v in expected["before"].items() if v != expected["after"][k]])
        self.assertEqual((SOURCES / "indicator/PickAndPlace.tsv").read_bytes(),
                         (changed / "PickAndPlace.tsv").read_bytes())
        a, code = calculate(changed / "batch.json", oracle_budget=2_000_000)
        self.assertEqual(3, code)
        self.assertEqual("infeasible", a["oracle"]["status"])

    def test_all_nine_smt_and_three_hand_soldered(self):
        audit, problem = audit_batch(SOURCES / "batch.json")
        self.assertTrue(audit["ok"], audit["errors"])
        self.assertEqual({"include": 9, "review": 0, "exclude": 3}, audit["counts"])
        expected = load_json(SOURCES / "expected.json")
        for job, checked in zip(problem["jobs"], audit["jobs"]):
            expected_job = expected[job["id"]]
            self.assertEqual(expected_job["exclude"], [r["ref"] for r in checked["records"]
                                                         if r["disposition"] == "exclude"])
            self.assertEqual(expected_job["include"], {
                r["ref"]: [r["part"], r["x_mm"], r["y_mm"], r["rotation"]]
                for r in job["placements"]})
            for item in job["placements"]:
                self.assertEqual("Top", item["side"])
                self.assertTrue(item["bom_lines"] and item["pnp_lines"])

    def test_hash_links_project_and_exports(self):
        for folder, title in [("indicator", "Indicator"), ("sensor", "Sensor")]:
            sample = ROOT / "hardware" / folder / (title + ".eprj3")
            source = load_json(SOURCES / folder / "source.json")
            self.assertEqual(source["project_sha256"], eda.project_hash(sample))
            self.assertTrue(source["session_closed"] and source["original_unchanged"] and source["ready"])

    def test_real_boards_and_simulated_scanner(self):
        a, code = calculate(SOURCES / "batch.json", scans=SOURCES / "scans.json",
                            oracle_budget=2_000_000, require_all=True)
        self.assertEqual(0, code)
        self.assertEqual(4, a["comparison"]["plans"]["input"]["totals"]["loads"])
        self.assertEqual(3, a["plan"]["totals"]["loads"])
        self.assertEqual(3, a["oracle"]["loads"])
        self.assertEqual("SI", "".join(s["job"] for s in a["plan"]["steps"]))
        checks = a["checks"]
        self.assertTrue(checks["all_jobs_ok"])
        bad = checks["history"][1]
        self.assertEqual("blocked", bad["status"])
        self.assertEqual("I", bad["job"])
        self.assertEqual(["R1", "R2"], [p["ref"] for p in bad["rows"][2]["placements"]])


class ClientBoundary(unittest.TestCase):
    """Mock only the process boundary. Live captures are independently stored in examples/boards."""

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.calls = []
        self.output = self.home / "fresh"
        self.project = eda.working_copy(BOARD, self.home / "original")
        self.uid, _ = eda._profile(self.project, None)
        self.responses = {"pcb": self.uid, "ready": True}
        for key, path in [("bom", "BOM.csv"), ("pnp", "PickAndPlace.tsv")]:
            self.responses[key] = base64.b64encode((SOURCES / "indicator" / path).read_bytes()).decode()

    def client(self, exe, *args):
        self.calls.append(args)
        if args[0] == "open":
            p = Path(args[2])
            self.assertNotEqual(self.project.resolve(), p)
            self.assertEqual(eda.project_hash(self.project), eda.project_hash(p))
            self.assertFalse((p.parent / "private-note.txt").exists())
            return {"path": str(p), "sessionId": "mine", "headless": True, "mode": "HALF_OFFLINE"}
        if args[0] == "doctor":
            return {"connected": True, "versionMatch": True, "bridgeVersion": "test"}
        if args[0] == "session":
            self.assertEqual(("session", "close", "--session", "mine", "--destroy"), args)
            return {"status": "closed"}
        self.assertEqual(("invoke", "--session", "mine"), args[:3])
        if "--code" in args:
            return True
        return self.responses

    def run_export(self):
        with patch.object(eda, "_call", side_effect=self.client), patch.object(eda, "executable"):
            return eda.export(self.project, self.output, board="I", revision="A1", variant="STD")

    def test_one_owned_session_and_new_outputs_only(self):
        (self.project.parent / "private-note.txt").write_text("do not copy")
        info = self.run_export()
        self.assertEqual((4, 6), (info["bom_rows"], info["pnp_rows"]))
        self.assertEqual(["open", "doctor", "invoke", "invoke", "session"], [c[0] for c in self.calls])
        with self.assertRaisesRegex(ValueError, "新目录"):
            self.run_export()
        self.assertEqual(5, len(self.calls))

    def test_wrong_board_and_malformed_data_do_not_leak_session(self):
        self.responses["pcb"] = "other"
        with self.assertRaises(RuntimeError):
            self.run_export()
        self.assertEqual("session", self.calls[-1][0])
        self.responses.update(pcb=self.uid, pnp="bad base64")
        with self.assertRaises(ValueError):
            self.run_export()
        self.assertFalse(self.output.exists())
        self.assertEqual("session", self.calls[-1][0])

    def test_select_by_title_or_uuid_in_multiboard(self):
        profile = load_json(self.project)
        pcbs = profile["profile"]["pcbs"]
        pcbs["second"] = {"title": "Backplane"}
        write_json(self.project, profile)
        with self.assertRaisesRegex(ValueError, "唯一"):
            self.run_export()
        self.assertEqual(("second", "Backplane"), eda._profile(self.project, "Backplane"))
        self.assertEqual(("second", "Backplane"), eda._profile(self.project, "second"))
        self.assertFalse(self.calls)

    def test_original_tree_not_output_directory(self):
        self.output = self.project.parent / "out"
        with self.assertRaisesRegex(ValueError, "之外"):
            self.run_export()
        self.assertFalse(self.calls)
