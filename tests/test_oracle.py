"""穷举器的外部真值来自可手算的小实例。"""

from copy import deepcopy
from itertools import product
import unittest

from reelplan.oracle import oracle


def problem(slots, parts, jobs, *, fixed=()):
    return {
        "schema": "reelplan.problem.v1",
        "machine": {
            "slots": slots,
            "feeders": {p: dict(width=1, code="TR-" + p) for p in parts},
            "initial": [dict(slot=s, part=p, locked=True) for s, p in fixed],
        },
        "jobs": [dict(id=job, needs=dict.fromkeys(needs, 1)) for job, needs in jobs.items()],
    }


def hand_case():
    return problem(3, "LABCDE", dict(P="LAB", Q="LAC", R="LBD", S="LCE"), fixed=[(1, "L")])


def two_slot_reference():
    """手列两个槽的全部物理状态，直接遍历两工单的完整路径。"""
    states = ("..", "A.", ".A", "B.", ".B", "AB", "BA", "WW")
    demands = ("A", "B", "W", "AB", "AW", "BW", "ABW")

    def loads(old, new):
        # 双槽 W 的右半边不另计装入。
        left = new[0] != "." and new[0] != old[0]
        right = new[1] not in ".W" and new[1] != old[1]
        return int(left) + int(right)

    for seam, a, b in product((False, True), (0, 1, 2), (0, 1, 2)):
        starts = {p: s for p, s in [("A", a), ("B", b)] if s}
        legal = [q for q in states if not (seam and q == "WW")
                 and all(p not in q or q[s - 1] == p for p, s in starts.items())]
        for initial in legal:
            parts = [p for p in "ABW" if p in initial]
            for flags in product((False, True), repeat=len(parts)):
                fixed = [p for p, lock in zip(parts, flags) if lock]
                active = [q for q in legal if all(q[initial.index(p)] == p for p in fixed)]
                options = {d: [q for q in active if all(p in q for p in d)] for d in demands}
                base = problem(2, "ABW", {})
                machine = base["machine"]
                machine["initial"] = [dict(part=p, slot=initial.index(p) + 1, locked=p in fixed)
                                      for p in parts]
                machine["breaks"] = [1] if seam else []
                machine["feeders"]["W"]["width"] = 2
                for p, slot in starts.items():
                    machine["feeders"][p]["starts"] = [slot]
                for x, y in product(demands, repeat=2):
                    costs = (loads(initial, u) + loads(u, v)
                             for j, k in ((x, y), (y, x)) for u in options[j] for v in options[k])
                    jobs = [dict(id="x", needs=dict.fromkeys(x, 1)),
                            dict(id="y", needs=dict.fromkeys(y, 1))]
                    yield dict(base, jobs=jobs), min(costs, default=None)


class OracleTests(unittest.TestCase):
    def test_against_all_two_slot_paths(self):
        counts = {"optimal": 0, "infeasible": 0}
        for p, cost in two_slot_reference():
            result = oracle(p)
            expected = "infeasible" if cost is None else "optimal"
            self.assertEqual((result["status"], result["loads"]), (expected, cost), p)
            counts[expected] += 1
        self.assertEqual(counts, {"optimal": 1828, "infeasible": 7776})

    def test_a_four_job_hand_case(self):
        p = hand_case()
        result = oracle(p)
        self.assertEqual(result["status"], "optimal")
        self.assertEqual(result["loads"], 5)
        self.assertIn(result["order"], [list("RPQS"), list("SQPR")])
        self.assertEqual(p, hand_case())
        # L 固定。五种料各有 0/1/2/3 四个位置选择，31 个布局无重叠。
        # 四单各有两种布局，每个排列考察 2 + 3 * 4 次转移。
        self.assertEqual(result["stats"], dict(budget=2_000_000, assignments=4**5,
                                              layouts=1 + 2*5 + 5*4,
                                              transitions=24 * (2 + 3*4), orders=24))

    def test_b_can_retain_idle_parts(self):
        p = problem(3, "ABC", dict(J1="AB", J2="BC", J3="AB"))
        result = oracle(p)
        self.assertEqual(result["loads"], 3)
        self.assertEqual(result["order"], ["J1", "J2", "J3"])
        self.assertEqual(result["stats"]["layouts"], 1 + 9 + 18 + 6)
        self.assertEqual(result["stats"]["orders"], 6)

    def test_c_contiguous_slots(self):
        p = problem(3, "XW", dict(J="XW"), fixed=[(2, "X")])
        p["machine"]["feeders"]["W"]["width"] = 2
        result = oracle(p)
        self.assertEqual(result["status"], "infeasible")
        self.assertEqual(result["stats"]["layouts"], 1)
        self.assertIsNone(result["loads"])
        self.assertEqual(result["order"], [])
        p["machine"]["initial"][0]["slot"] = 1
        self.assertEqual(oracle(p)["loads"], 1)

    def test_relocation_counts_once_even_for_double_width(self):
        p = problem(4, "AB", dict(J="AB"))
        p["machine"]["initial"] = [dict(slot=2, part="A")]
        for f in p["machine"]["feeders"].values():
            f["width"] = 2
        self.assertEqual(oracle(p)["loads"], 2)
        p["machine"]["initial"][0]["slot"] = 1
        self.assertEqual(oracle(p)["loads"], 1)
        p["machine"]["initial"].append(dict(slot=3, part="B"))
        self.assertEqual(oracle(p)["loads"], 0)

    def test_width_breaks_and_allowed_starts(self):
        p = problem(4, "W", dict(J="W"))
        p["machine"]["breaks"] = [2]
        spec = p["machine"]["feeders"]["W"]
        spec.update(width=2, starts=[2, 4])
        self.assertEqual(oracle(p)["status"], "infeasible")
        spec["starts"].append(3)
        self.assertEqual(oracle(p)["loads"], 1)
        spec["width"] = 10**12
        self.assertEqual(oracle(p)["status"], "infeasible")

    def test_exact_budget_boundary_and_no_partial_claim(self):
        for budget in (0, 1023, 1024, 1359):
            result = oracle(hand_case(), budget=budget)
            self.assertEqual(result["status"], "unknown")
            self.assertIsNone(result["loads"])
            self.assertEqual(result["order"], [])
            stats = result["stats"]
            self.assertEqual(stats["assignments"] + stats["transitions"], budget)
        self.assertEqual(oracle(hand_case(), budget=1360)["loads"], 5)

    def test_scale_and_storage_guards(self):
        for p in [problem(10**12, "A", dict(J="A")),
                  problem(2, "ABCDEFGHIJKLM", dict(J="A")),
                  problem(1, "A", {str(i): "A" for i in range(8)}),
                  problem(12, "ABCDE", dict(J="A"))]:
            result = oracle(p)
            self.assertEqual(result["status"], "unknown")
            self.assertLessEqual(result["stats"]["layouts"], 20_000)
            self.assertIsNone(result["loads"])

    def test_input_errors_are_not_infeasibility(self):
        p = hand_case()
        for bad in [None, False, [], {}, {"schema": 3}]:
            with self.assertRaises(ValueError):
                oracle(bad)
        for bad in [False, -1, 1.5]:
            with self.assertRaises(ValueError):
                oracle(p, budget=bad)
        for key, bad in [("slots", True), ("breaks", [3]), ("breaks", [1, 1]),
                         ("initial", [dict(part="A", slot=1, locked=1)]),
                         ("initial", [dict(part="A", slot=4)]),
                         ("initial", [dict(part="A", slot=2), dict(part="B", slot=2)]),
                         ("initial", [dict(part="A", slot=1), dict(part="A", slot=2)])]:
            q = deepcopy(p)
            q["machine"][key] = bad
            with self.assertRaises(ValueError):
                oracle(q)
        for key, bad in [("code", "TR-L"), ("width", False), ("starts", []),
                         ("starts", [3, 3]), ("starts", [False])]:
            q = deepcopy(p)
            q["machine"]["feeders"]["A"][key] = bad
            with self.assertRaises(ValueError):
                oracle(q)
        for bad in [dict(id="P", needs={"A": 1}), dict(id="T", needs={"a": 1}),
                    dict(id="T", needs={"A": 1.0}), dict(id="T", needs={})]:
            q = deepcopy(p)
            q["jobs"].append(bad)
            with self.assertRaises(ValueError):
                oracle(q)


if __name__ == "__main__":
    unittest.main()
