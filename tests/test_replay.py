"""手写动作单和反例。既不生成也不导入求解器。"""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from reelplan.replay import replay


def rows(*items):
    return [dict(slot=slot, part=part) for slot, part in items]


def example():
    # 预装的双槽 M 从 2 移至 5，第三单仅卸料，末单不动。闲料 I 先保留再卸下。
    problem = {
        "schema": "reelplan.problem.v1",
        "machine": {
            "slots": 6,
            "breaks": [4],
            "feeders": {
                "L": {"code": "盘-L", "width": 1},
                "M": {"code": "盘-M", "width": 2, "starts": [2, 3, 5]},
                "A": {"code": "盘-A", "width": 1},
                "B": {"code": "盘-B", "width": 1},
                "I": {"code": "盘-I", "width": 1},
                "W": {"code": "盘-W", "width": 2},
            },
            "initial": [dict(slot=1, part="L", locked=True), *rows((2, "M"), (5, "I"))],
        },
        "jobs": [
            {"id": "甲", "needs": {"L": 1, "M": 2, "A": 20}},
            {"id": "乙", "needs": {"B": 3, "M": 1}},
            {"id": "丙", "needs": {"M": 8}},
            {"id": "丁", "needs": {"L": 5, "M": 5}},
        ],
    }
    plan = {
        "schema": "reelplan.plan.v1",
        "strategy": "input",
        "status": "feasible",
        "lower_bound": 2,
        "steps": [
            dict(job="甲", keep=rows((1, "L"), (2, "M"), (5, "I")), unload=[],
                 load=rows((4, "A")), after=rows((1, "L"), (2, "M"), (4, "A"), (5, "I"))),
            dict(job="乙", keep=rows((1, "L")), unload=rows((2, "M"), (4, "A"), (5, "I")),
                 load=rows((2, "B"), (5, "M")), after=rows((1, "L"), (2, "B"), (5, "M"))),
            dict(job="丙", keep=rows((1, "L"), (5, "M")), unload=rows((2, "B")),
                 load=[], after=rows((1, "L"), (5, "M"))),
            dict(job="丁", keep=rows((1, "L"), (5, "M")), unload=[],
                 load=[], after=rows((1, "L"), (5, "M"))),
        ],
        "totals": dict(loads=3, unloads=4, first_loads=1, changeover_loads=2, changeovers=2),
    }
    return problem, plan


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.problem, self.plan = example()

    def rejected(self, code, step=None, job=None):
        result = replay(self.problem, self.plan)
        self.assertFalse(result["ok"], result)
        self.assertEqual((result["code"], result["step"], result["job"]), (code, step, job))
        self.assertTrue(result["message"])
        return result

    def test_physical_moves_and_totals(self):
        result = replay(self.problem, self.plan)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["totals"], self.plan["totals"])
        self.assertIsNot(result["totals"], self.plan["totals"])
        self.assertEqual((self.problem, self.plan), example())

    def test_no_moves_and_no_forced_clear(self):
        self.problem["jobs"] = self.problem["jobs"][:1]
        del self.problem["jobs"][0]["needs"]["A"]
        self.plan["steps"] = [dict(job="甲", keep=rows((1, "L"), (2, "M"), (5, "I")),
                                    unload=[], load=[], after=rows((1, "L"), (2, "M"), (5, "I")))]
        self.plan["lower_bound"] = 0
        self.plan["totals"] = dict.fromkeys(self.plan["totals"], 0)
        self.assertTrue(replay(self.problem, self.plan)["ok"])

    def test_first_failure_precedes_snapshot_and_later_errors(self):
        self.plan["steps"][1]["load"].pop()
        self.plan["steps"][2] = None
        self.plan["totals"]["loads"] = 99
        result = self.rejected("missing_part", 2, "乙")
        self.assertIn("M", result["message"])
        self.assertIsNone(result["totals"])

    def test_jobs_exactly_once(self):
        self.plan["steps"].pop()
        self.rejected("missing_job", 4, "丁")
        self.plan["steps"][2]["job"] = "甲"
        self.rejected("duplicate_job", 3, "甲")
        self.plan["steps"][2]["job"] = "X"
        self.rejected("unknown_job", 3, "X")

    def test_unloading(self):
        for slot, part, code in [(1, "L", "locked"), (3, "M", "wrong_unload"),
                                 (5, "A", "wrong_unload")]:
            self.plan["steps"][0]["unload"] = rows((slot, part))
            self.rejected(code, 1, "甲")
        self.plan["steps"][0]["unload"] = []
        self.plan["steps"][1]["load"] = rows((2, "M"))
        self.rejected("redundant_reload", 2, "乙")

    def test_load_constraints(self):
        for slot, part, code in [(6, "W", "out_of_range"), (4, "W", "cross_break"),
                                 (3, "A", "overlap"), (6, "I", "duplicate_part"),
                                 (1, "B", "overlap"), (5, "W", "overlap")]:
            with self.subTest(slot=slot, part=part):
                self.plan["steps"][0]["load"] = rows((slot, part))
                self.rejected(code, 1, "甲")
        self.plan["steps"][0]["load"] = rows((4, "A"))
        self.plan["steps"][1]["load"] = rows((1, "M"))
        self.rejected("start_forbidden", 2, "乙")
        self.plan["steps"][1]["load"] = rows((2, "W"), (3, "B"))
        self.rejected("overlap", 2, "乙")

    def test_snapshot_and_order(self):
        for index, key in [(0, "keep"), (1, "after")]:
            _, self.plan = example()
            self.plan["steps"][index][key].pop()
            self.rejected(key + "_mismatch", index + 1, "甲乙"[index])
        for index, key in [(0, "keep"), (0, "after"), (1, "load"), (1, "unload")]:
            _, self.plan = example()
            self.plan["steps"][index][key].reverse()
            self.rejected("slot_order", index + 1, "甲乙"[index])

    def test_every_total_is_recomputed(self):
        for key in self.plan["totals"]:
            for value in (None, True, float(self.plan["totals"][key]), -1, 99):
                _, self.plan = example()
                self.plan["totals"][key] = value
                actual = self.rejected("totals_mismatch")["totals"]
                self.assertEqual(actual, example()[1]["totals"])
        _, self.plan = example()
        del self.plan["totals"]["changeovers"]
        self.rejected("totals_mismatch")

    def test_bad_plan_header(self):
        for key, bad in [("schema", None), ("strategy", []), ("steps", {}),
                         ("lower_bound", True), ("lower_bound", 4)]:
            _, self.plan = example()
            self.plan[key] = bad
            self.rejected("invalid_bound" if key == "lower_bound" else "invalid_plan")
        for status in ("unknown", "infeasible", {}, None):
            _, self.plan = example()
            self.plan["status"] = status
            self.rejected("not_executable")

    def test_bad_problem(self):
        for field, bad in [
            ("breaks", [0]), ("breaks", [6]), ("breaks", [4, 4]), ("slots", True),
            ("initial", rows((1, "M"))), ("initial", rows((2, "M"), (3, "I"))),
            ("initial", rows((4, "W"))), ("initial", rows((1, "L"), (2, "L"))),
            ("initial", [dict(slot=2, part="M", locked=1)]),
        ]:
            self.problem, _ = example()
            self.problem["machine"][field] = bad
            self.rejected("invalid_problem")
        for field, bad in [("width", 1.0), ("code", "盘-L"), ("code", " A"),
                           ("starts", []), ("starts", [1, 1]), ("starts", [7])]:
            self.problem, _ = example()
            self.problem["machine"]["feeders"]["A"][field] = bad
            self.rejected("invalid_problem")
        for job in [dict(id="乙", needs={"A": 1}), dict(id="甲", needs={"a": 1}),
                    dict(id="甲", needs={"A": False}), dict(id="甲", needs={})]:
            self.problem, _ = example()
            self.problem["jobs"][0] = job
            self.rejected("invalid_problem")

    def test_wrong_json_types_do_not_raise(self):
        def paths(value, prefix=()):
            yield prefix
            if isinstance(value, (dict, list)):
                pairs = value.items() if isinstance(value, dict) else enumerate(value)
                for key, child in pairs:
                    yield from paths(child, prefix + (key,))

        # 包含根、对象、数组及每个叶子，防止 True == 1 或把数组直接当字典键等问题。
        for path in paths([self.problem, self.plan]):
            if not path:
                continue
            for bad in (None, True, 1.0, [], {}, ""):
                pair = deepcopy([self.problem, self.plan])
                parent = pair
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = bad
                result = replay(*pair)
                self.assertIs(type(result["ok"]), bool, (path, bad))
                if bad is None:
                    self.assertFalse(result["ok"], path)


class StandaloneTests(unittest.TestCase):
    def test_copy_script_and_run_without_package(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            source = Path(__file__).resolve().parents[1] / "reelplan" / "replay.py"
            script = shutil.copy(source, target)
            p, q = target / "problem.json", target / "plan.json"
            problem, plan = example()
            p.write_text(json.dumps(problem), encoding="utf-8-sig")

            def check(status, code):
                proc = subprocess.run([sys.executable, "-I", "-B", script, p, q], cwd=target,
                                      capture_output=True, encoding="utf-8", timeout=15)
                self.assertEqual(proc.returncode, status, proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["code"], code)

            q.write_text(json.dumps(plan), encoding="utf-8")
            check(0, "ok")
            plan["steps"][0]["load"].clear()
            q.write_text(json.dumps(plan), encoding="utf-8")
            check(1, "missing_part")
            for raw in [b'{"x":{"a":1,"a":2}}', b'{"x":NaN}', b'{"x":1e400}', b'\xff', b'{']:
                q.write_bytes(raw)
                check(2, "input_error")
            q.unlink()
            check(2, "input_error")


if __name__ == "__main__":
    unittest.main()
