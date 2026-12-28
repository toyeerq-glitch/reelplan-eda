"""Regression cases for the scheduler. The independent oracle lives separately."""

import unittest
from copy import deepcopy

from reelplan.machine import validate_problem


def problem(slots, demands, *, initial=(), breaks=(), widths=None, starts=None):
    """Build a test case. Each demand is (job id, iterable of exact part names)."""
    feeders = {}
    jobs = []
    for name, parts in demands:
        jobs.append({"id": name, "needs": dict.fromkeys(parts, 1)})
        feeders.update(dict.fromkeys(jobs[-1]["needs"]))
    installed = []
    for slot, part, locked in initial:
        installed.append({"slot": slot, "part": part, "locked": locked})
        feeders[part] = None
    for part in feeders:
        feeders[part] = {"code": f"TR-{part}", "width": (widths or {}).get(part, 1)}
    for part, values in (starts or {}).items():
        feeders[part]["starts"] = list(values)
    return {
        "schema": "reelplan.problem.v1",
        "machine": {
            "slots": slots, "breaks": list(breaks), "initial": installed,
            "feeders": feeders,
        },
        "jobs": jobs,
    }


class InputContract(unittest.TestCase):
    def setUp(self):
        self.case = problem(
            6, [("Q", ["L", "A"]), ("q", ["a", "B"])],
            initial=[(1, "L", True), (4, "B", False)], breaks=[3],
            widths={"L": 2, "B": 2}, starts={"B": [6, 4]},
        )

    def test_accept_metadata_and_optional_fields_without_mutation(self):
        self.case["jobs"][0]["placements"] = [{"ref": "R1"}]
        del self.case["machine"]["initial"][1]["locked"]
        before = deepcopy(self.case)
        self.assertIsNone(validate_problem(self.case))
        self.assertEqual(self.case, before)
        del self.case["machine"]["initial"]
        del self.case["machine"]["breaks"]
        self.assertIsNone(validate_problem(self.case))

    def test_invalid_fields_raise_value_error(self):
        changes = (
            ("schema", "reelplan.problem.v0"),
            ("machine", None), ("machine.slots", True), ("machine.slots", -1),
            ("machine.breaks", [2, 2]), ("machine.breaks", [6]),
            ("machine.breaks", [0]), ("machine.breaks", [True]),
            ("machine.breaks", [1]),  # locked L crosses a bank boundary
            ("machine.feeders", {}), ("machine.feeders.A", None),
            ("machine.feeders.A.code", " TR-A"), ("machine.feeders.A.code", "TR-a"),
            ("machine.feeders.A.width", False), ("machine.feeders.B.width", 4),
            ("machine.feeders.A.starts", []), ("machine.feeders.A.starts", [2, 2]),
            ("machine.feeders.A.starts", [7]), ("machine.feeders.A.starts", [1.0]),
            ("machine.feeders.B.starts", [5]),
            ("machine.initial", {}), ("machine.initial.0", None),
            ("machine.initial.0.locked", 1), ("machine.initial.0.slot", True),
            ("machine.initial.0.part", "B"), ("machine.initial.0.part", "missing"),
            ("machine.initial.0.slot", 5),  # overlaps B at slot 5
            ("jobs", []), ("jobs.0", None), ("jobs.0.id", "q"), ("jobs.0.id", ""),
            ("jobs.0.needs", {}), ("jobs.0.needs", {"Unknown": 1}),
            ("jobs.0.needs", {"": 1}), ("jobs.0.needs.A", 1.5),
            ("jobs.0.needs.A", 0), ("jobs.0.needs.A", True),
        )
        for path, value in changes:
            with self.subTest(field=path, value=value):
                case = deepcopy(self.case)
                obj = case
                *prefix, field = path.split(".")
                for name in prefix:
                    obj = obj[int(name) if isinstance(obj, list) else name]
                obj[int(field) if isinstance(obj, list) else field] = value
                with self.assertRaises(ValueError):
                    validate_problem(case)

    def test_undersized_machine_is_valid_input(self):
        case = problem(3, [("W", "W")], widths={"W": 4}, starts={"W": [3]})
        self.assertIsNone(validate_problem(case))
