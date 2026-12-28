"""Regression cases for the scheduler. The independent oracle lives separately."""

import unittest
from copy import deepcopy
from itertools import permutations
from random import Random

from reelplan.machine import validate_problem
from reelplan.solver import solve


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
        self.assertEqual(solve(case)["status"], "infeasible")

    def test_strategy_and_budget_are_strict(self):
        for value in (-1, 0.5, None, False):
            with self.subTest(budget=value), self.assertRaises(ValueError):
                solve(self.case, budget=value)
        for name in ("guess", "GREEDY", None, []):
            with self.subTest(strategy=name), self.assertRaises(ValueError):
                solve(self.case, name)


STRATEGIES = ("input", "greedy", "multistart", "joint")


def gap_case():
    return problem(3, list(zip("PQRS", ("BD", "AC", "CW", "DW"))), widths={"W": 2})


def benchmark_case(n, catalog, demand, wide):
    """Reproducible synthetic workload used in docs/solver.md."""
    rng = Random(230)
    parts = [f"P{i:03}" for i in range(catalog)]
    jobs = [(f"JOB{i + 1}", rng.sample(parts, demand)) for i in range(n)]
    widths = {part: 2 for part in parts[::5]} if wide else {}
    return problem(demand + demand // 2, jobs, widths=widths)


class Acceptance(unittest.TestCase):
    def test_four_jobs_and_locked_common_reel(self):
        case = problem(
            3, list(zip("PQRS", ("LAB", "LAC", "LBD", "LCE"))), initial=[(1, "L", True)],
        )
        case["jobs"][1]["needs"].update(L=10, A=20, C=10)
        before = deepcopy(case)
        expected = {
            "input": ("PQRS", ["LAB", "LAC", "LBD", "LCE"], 7),
            "greedy": ("PQSR", ["LAB", "LAC", "LEC", "LBD"], 6),
            "multistart": ("RPQS", ["LBD", "LBA", "LCA", "LCE"], 5),
            "joint": ("RPQS", ["LBD", "LBA", "LCA", "LCE"], 5),
        }
        for method, (order, layouts, loads) in expected.items():
            with self.subTest(method=method):
                plan = solve(case, method)
                self.assertEqual(plan["schema"], "reelplan.plan.v1")
                self.assertEqual(plan["strategy"], method)
                self.assertEqual(plan["lower_bound"], 5)
                self.assertEqual(plan["status"], "optimal" if loads == 5 else "feasible")
                self.assertEqual(plan["stats"]["gap"], loads - 5)
                steps = plan["steps"]
                self.assertEqual("".join(step["job"] for step in steps), order)
                self.assertEqual(
                    ["".join(r["part"] for r in s["after"]) for s in steps], layouts,
                )
                self.assertEqual(plan["totals"], {
                    "loads": loads, "unloads": loads - 2, "first_loads": 2,
                    "changeover_loads": loads - 2, "changeovers": 3,
                })
                self.assertEqual(plan, solve(case, method))
                self.assertEqual(case, before)

    def test_idle_reel_retained_over_an_intervening_job(self):
        case = problem(3, [("1", "AB"), ("2", "BC"), ("3", "AB")])
        for method in ("input", "joint"):
            plan = solve(case, method)
            self.assertEqual(plan["totals"], {
                "loads": 3, "unloads": 0, "first_loads": 2,
                "changeover_loads": 1, "changeovers": 1,
            })
            a, b, c = plan["steps"]
            self.assertEqual(a["after"], b["keep"])
            self.assertEqual(c["keep"], b["after"])
            self.assertEqual(c["load"], [])

    def test_middle_lock_vs_edge_lock(self):
        case = problem(3, [("wide", "XW")], initial=[(2, "X", True)], widths={"W": 2})
        for method in STRATEGIES:
            plan = solve(case, method)
            self.assertEqual(plan["status"], "infeasible")
            self.assertIn("槽2", plan["reason"])
            self.assertIn("W", plan["reason"])
            self.assertIsNone(plan["totals"])
            self.assertEqual(plan["steps"], [])
        case["machine"]["initial"][0]["slot"] = 1
        good = solve(case)
        self.assertEqual(good["status"], "optimal")
        self.assertEqual(good["steps"][0]["load"], [{"slot": 2, "part": "W"}])
        self.assertEqual(good["totals"]["loads"], 1)

    def test_planning_the_gap_changes_placement_even_for_the_same_order(self):
        case = gap_case()
        baseline = solve(case, "multistart")
        best = solve(case)
        self.assertEqual(baseline["totals"]["loads"], 6)
        self.assertEqual(best["totals"]["loads"], 5)
        self.assertEqual(best["stats"]["seed_loads"], 6)
        self.assertEqual(best["lower_bound"], 5)
        self.assertEqual(best["status"], "optimal")
        for result in (baseline, best):
            self.assertEqual([step["job"] for step in result["steps"]], list("PSRQ"))
        self.assertEqual(baseline["steps"][0]["after"][-1], {"slot": 2, "part": "D"})
        self.assertEqual(best["steps"][0]["after"][-1], {"slot": 3, "part": "D"})
        self.assertEqual(best["steps"][1]["load"], [{"slot": 1, "part": "W"}])
        # Reordering alone cannot fix this particular greedy allocator.
        for order in permutations(case["jobs"]):
            fixed = solve({**case, "jobs": list(order)}, "input")
            self.assertGreaterEqual(fixed["totals"]["loads"], 6)

    def test_search_certifies_a_strict_improvement_on_the_initial_bound(self):
        case = problem(
            3, [("P", "ABC"), ("Q", "CW"), ("R", "BW")],
            widths={"W": 2}, starts={"A": [3]},
        )
        plan = solve(case)
        # All jobs fill the machine. Whichever job is in the middle forces
        # an unload and reload of the common reel of the first and last jobs.
        self.assertEqual(plan["stats"]["distinct_bound"], 4)
        self.assertEqual(plan["stats"]["tree_bound"], 4)
        self.assertEqual(plan["stats"]["proof"], "search")
        self.assertEqual(plan["status"], "optimal")
        self.assertEqual(plan["lower_bound"], 5)
        self.assertEqual(plan["totals"]["loads"], 5)

    def test_order_search_beats_all_greedy_starts(self):
        demands = ("ACD", "ABC", "BCF", "ABD", "ACE")
        case = problem(3, list(zip("PQRST", demands)))
        plans = [solve(case, method) for method in STRATEGIES]
        self.assertEqual([p["totals"]["loads"] for p in plans], [9, 9, 8, 7])
        self.assertEqual(plans[-1]["status"], "optimal")
        # Three first loads + at least one at each of the four transitions.
        self.assertEqual(plans[-1]["stats"]["tree_bound"], 7)

    def test_nearest_future_use_can_improve_an_incumbent(self):
        case = problem(3, list(zip("PQRST", ("BDF", "CE", "DE", "BCE", "ACF"))))
        plan = solve(case)
        self.assertEqual(plan["stats"]["seed_loads"], 8)
        self.assertEqual(plan["stats"]["lookahead_loads"], 7)
        self.assertEqual(plan["totals"]["loads"], 7)
        self.assertEqual([s["job"] for s in plan["steps"]], list("PRQST"))
        # B and F are each needed one more time. Keep B, the one needed sooner.
        self.assertEqual(plan["steps"][1]["unload"], [{"slot": 3, "part": "F"}])

    def test_dictionary_and_slot_list_order_do_not_break_ties(self):
        case = gap_case()
        case["machine"]["feeders"]["W"]["starts"] = [1, 2, 3]
        other = deepcopy(case)
        machine = other["machine"]
        machine["feeders"] = dict(reversed(list(machine["feeders"].items())))
        machine["feeders"]["W"]["starts"].reverse()
        for job in other["jobs"]:
            job["needs"] = dict(reversed(list(job["needs"].items())))
        for method in STRATEGIES:
            self.assertEqual(solve(case, method), solve(other, method))


class PhysicalConstraints(unittest.TestCase):
    def test_breaks_and_explicit_starts_apply_together(self):
        case = problem(5, [("J", "W")], widths={"W": 2}, breaks=[2], starts={"W": [5, 2]})
        self.assertEqual(solve(case)["status"], "infeasible")
        case["machine"]["feeders"]["W"]["starts"].append(3)
        self.assertEqual(solve(case)["steps"][0]["load"], [{"slot": 3, "part": "W"}])

    def test_physical_search_distinguishes_conflict_from_budget_limit(self):
        case = problem(3, [("J", "AB")], starts={"A": [2], "B": [2]})
        self.assertEqual(solve(case, budget=0)["status"], "unknown")
        self.assertEqual(solve(case)["status"], "infeasible")

    def test_preloaded_reel_can_move_to_free_a_contiguous_span(self):
        case = problem(
            3, [("J", "AW")], initial=[(2, "A", False)], widths={"W": 2}, starts={"W": [1]},
        )
        plan = solve(case)
        self.assertEqual(plan["status"], "optimal")
        self.assertEqual(plan["steps"][0]["unload"], [{"slot": 2, "part": "A"}])
        self.assertEqual(plan["steps"][0]["load"], [
            {"slot": 1, "part": "W"}, {"slot": 3, "part": "A"},
        ])
        self.assertEqual(plan["totals"]["loads"], 2)
        self.assertEqual(plan["totals"]["unloads"], 1)
        self.assertEqual(plan["totals"]["changeovers"], 0)

    def test_no_substitution_and_wide_locks_apply_even_if_unrequested(self):
        case = problem(
            4, [("J", ["a"])], initial=[(1, "L", True), (3, "A", False)],
            widths={"L": 2}, starts={"a": [3]},
        )
        plan = solve(case)
        step = plan["steps"][0]
        self.assertEqual(step["keep"], [{"slot": 1, "part": "L"}])
        self.assertEqual(step["unload"], [{"slot": 3, "part": "A"}])
        self.assertEqual(step["load"], [{"slot": 3, "part": "a"}])
        case["machine"]["feeders"]["a"]["starts"] = [2]
        self.assertEqual(solve(case)["status"], "infeasible")

    def test_no_work_required_when_initial_covers_every_job(self):
        case = problem(
            4, [("P", "L"), ("Q", "A"), ("R", "LA")],
            initial=[(2, "A", False), (1, "L", True), (3, "W", False)], widths={"W": 2},
        )
        for method in STRATEGIES:
            plan = solve(case, method)
            self.assertEqual(plan["status"], "optimal")
            self.assertEqual(sum(plan["totals"].values()), 0)
            self.assertEqual(len(plan["steps"][-1]["after"]), 3)

    def test_repair_single_slot_matching_without_factorial_backtracking(self):
        parts = "ABCDEFGHIJKL"
        starts = {p: range(1, 12) for p in parts}
        case = problem(12, [("J", parts)], starts=starts)
        self.assertEqual(solve(case, budget=30)["status"], "unknown")
        self.assertEqual(solve(case, budget=200)["status"], "infeasible")
        # The first greedy choice takes slot 1. Only A can free it by moving to 12.
        case["machine"]["feeders"]["A"]["starts"][-1] = 12
        for method in STRATEGIES:
            plan = solve(case, method, budget=50)
            self.assertEqual(plan["status"], "optimal")
            self.assertEqual(plan["steps"][0]["load"][-1], {"slot": 12, "part": "A"})

    def test_mixed_layout_backtracks_when_first_wide_position_blocks_the_rest(self):
        case = problem(
            4, [("J", "WAB")], widths={"W": 2},
            starts={"W": [1, 3], "A": [1, 2], "B": [1, 2]},
        )
        for method in STRATEGIES:
            plan = solve(case, method)
            self.assertEqual(plan["status"], "optimal")
            self.assertEqual(plan["steps"][0]["load"], [
                {"slot": 1, "part": "A"}, {"slot": 2, "part": "B"}, {"slot": 3, "part": "W"},
            ])

    def test_large_slot_numbers_use_intervals(self):
        # No allocation proportional to a possibly mistyped machine size.
        n = 10**12
        case = problem(
            n, [("J", "XW")], initial=[(1, "L", True)], breaks=[n - 2],
            widths={"L": n - 3, "W": 2},
        )
        self.assertEqual(solve(case)["steps"][0]["load"], [
            {"slot": n - 2, "part": "X"}, {"slot": n - 1, "part": "W"},
        ])


class Budget(unittest.TestCase):
    def test_unknown_then_feasible_then_certified(self):
        case = gap_case()
        unknown = solve(case, budget=0)
        self.assertEqual(unknown["status"], "unknown")
        self.assertEqual(unknown["steps"], [])
        self.assertIsNone(unknown["totals"])
        self.assertTrue(unknown["stats"]["budget_exhausted"])
        self.assertIsNone(unknown["stats"]["gap"])
        enough_for_input = solve(case, "input")["stats"]["nodes"]
        partial = solve(case, budget=enough_for_input)
        self.assertEqual(partial["status"], "feasible")
        self.assertEqual(len(partial["steps"]), 4)
        self.assertEqual(partial["stats"]["gap"], 1)
        self.assertEqual(partial["stats"]["nodes"], enough_for_input)
        self.assertTrue(partial["stats"]["budget_exhausted"])
        complete = solve(case)
        self.assertEqual(complete["status"], "optimal")
        self.assertFalse(complete["stats"]["budget_exhausted"])
        self.assertEqual(complete["stats"]["gap"], 0)

    def test_increasing_the_budget_preserves_complete_incumbents(self):
        case = gap_case()
        full = solve(case)
        best = None
        for budget in range(full["stats"]["nodes"] + 1):
            plan = solve(case, budget=budget)
            self.assertLessEqual(plan["stats"]["nodes"], budget)
            if best is None and not plan["steps"]:
                self.assertEqual(plan["status"], "unknown")
                continue
            self.assertEqual(len(plan["steps"]), 4)
            cost = plan["totals"]["loads"]
            if best is not None:
                self.assertLessEqual(cost, best)
            best = cost
        self.assertEqual(best, 5)

    def test_larger_synthetic_cases_preserve_an_executable_fallback(self):
        for wide in (False, True):
            with self.subTest(wide=wide):
                case = benchmark_case(25, 50, 10, wide)
                plan = solve(case, budget=3000)
                self.assertIn(plan["status"], ("optimal", "feasible"))
                self.assertLessEqual(plan["stats"]["nodes"], 3000)
                self.assertCountEqual(
                    [step["job"] for step in plan["steps"]], [job["id"] for job in case["jobs"]],
                )
                self.assertLessEqual(plan["totals"]["loads"], solve(case, "input")["totals"]["loads"])
                self.assertLessEqual(plan["lower_bound"], plan["totals"]["loads"])
