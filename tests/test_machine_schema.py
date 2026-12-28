"""The three independent readers must fail closed on unsafe machine settings."""

from copy import deepcopy
import unittest

from reelplan.machine import validate_problem
from reelplan.oracle import oracle
from reelplan.replay import replay
from reelplan.solver import solve


class MachineSchema(unittest.TestCase):
    def setUp(self):
        self.case = {
            "schema": "reelplan.problem.v1",
            "machine": {
                "slots": 3,
                "breaks": [1],
                "feeders": {
                    "L": {"width": 1, "code": "盘 01"},
                    "W": {"width": 2, "code": "盘 02", "starts": [2]},
                },
                "initial": [{"slot": 1, "part": "L", "locked": True}],
            },
            "jobs": [{"id": "试产 A", "needs": {"L": 1, "W": 1}}],
        }
        self.plan = solve(self.case)

    def rejected(self, case, *tokens):
        before = deepcopy(case)
        # Corrupt input never becomes a budget or physical feasibility result.
        for reader in (validate_problem, solve, oracle):
            with self.subTest(reader=reader.__name__):
                with self.assertRaises(ValueError) as error:
                    reader(case)
                for token in tokens:
                    self.assertIn(token, str(error.exception))
        result = replay(case, self.plan)
        self.assertFalse(result["ok"])
        self.assertEqual(result["code"], "invalid_problem")
        self.assertIsNone(result["step"])
        for token in tokens:
            self.assertIn(token, result["message"])
        self.assertEqual(case, before)

    def test_misspelled_constraints_cannot_be_silently_dropped(self):
        for group, field, typo in (
            ("machine", "slots", "slot"),
            ("machine", "breaks", "break"),
            ("machine", "initial", "init"),
            ("machine", "feeders", "feeder"),
            ("feeder", "starts", "start"),
            ("feeder", "starts", "allowed_starts"),
            ("feeder", "width", "widht"),
            ("feeder", "code", "Code"),
            ("initial", "locked", "lock"),
            ("initial", "locked", "Locked"),
            ("initial", "locked", "locked "),
            ("initial", "part", "part_id"),
            ("initial", "slot", "slots"),
        ):
            with self.subTest(group=group, typo=typo):
                case = deepcopy(self.case)
                machine = case["machine"]
                target = {
                    "machine": machine, "feeder": machine["feeders"]["W"],
                    "initial": machine["initial"][0],
                }[group]
                target[typo] = target.pop(field)
                self.rejected(case, typo, field)

    def test_extra_fields_rejected_even_alongside_valid_fields(self):
        for group in ("machine", "feeder", "initial"):
            with self.subTest(group=group):
                case = deepcopy(self.case)
                machine = case["machine"]
                target = {
                    "machine": machine, "feeder": machine["feeders"]["L"],
                    "initial": machine["initial"][0],
                }[group]
                target["reserved"] = False
                self.rejected(case, "reserved")

    def test_mistyped_middle_lock_is_an_input_error_even_at_zero_budget(self):
        machine = self.case["machine"]
        machine["initial"] = [{"slot": 2, "part": "L", "lock": True}]
        del machine["breaks"]
        del machine["feeders"]["W"]["starts"]
        self.rejected(self.case, "lock", "locked")
        for reader in (solve, oracle):
            with self.assertRaises(ValueError):
                reader(self.case, budget=0)
        machine["initial"][0] = {"slot": 2, "part": "L", "locked": True}
        self.assertEqual(solve(self.case)["status"], "infeasible")
        self.assertEqual(oracle(self.case)["status"], "infeasible")

    def test_control_characters_in_names_cannot_reach_scanning(self):
        for char in ("\x00", "\t", "\n", "\r", "\x1f", "\x7f", "\x85", "\x9f"):
            for field in ("code", "id", "part"):
                with self.subTest(char=repr(char), field=field):
                    case = deepcopy(self.case)
                    machine = case["machine"]
                    job = case["jobs"][0]
                    invalid = "A" + char + "B"
                    if field == "code":
                        machine["feeders"]["W"]["code"] = invalid
                    elif field == "id":
                        job["id"] = invalid
                    else:
                        machine["feeders"][invalid] = machine["feeders"].pop("L")
                        machine["initial"][0]["part"] = invalid
                        job["needs"][invalid] = job["needs"].pop("L")
                    self.rejected(case)

    def test_legitimate_extensions_and_internal_spaces_still_work(self):
        self.case["jobs"][0].update(
            board="B", revision="01", variant="STD", side="Top", quantity=1,
            sources={"bom": {"rows": 2}}, notes={"starts": "trace data"},
        )
        self.assertIsNone(validate_problem(self.case))
        self.assertEqual(solve(self.case), self.plan)
        self.assertEqual(oracle(self.case)["loads"], 1)
        self.plan["stats"]["extra"] = {"diagnostics": True}
        self.assertTrue(replay(self.case, self.plan)["ok"])
