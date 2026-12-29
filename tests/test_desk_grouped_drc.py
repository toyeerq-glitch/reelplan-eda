"""Desktop 4.1.140 can return grouped PCB checks, even when the grid group is hidden."""
from copy import deepcopy
import unittest

from reelplan.desk.review import review, handoff, examples_directory
from reelplan.desk.snapshot import CHECK_KEYS
from reelplan.files import fingerprint, load_json


def report(group, previous=False):
    board = load_json(examples_directory() / "indicator.json")
    current = deepcopy(board) if previous else board
    board["pcbDrc"] = [group]
    board["source"]["checks_sha256"] = fingerprint({k: board[k] for k in CHECK_KEYS})
    return review(dict(current=current, previous=board if previous else None,
                       options={"need": "R1=RP-R0603-1K", "separate": {"J1": "手装"}}))


def group():
    # Retain only classification fields from a real intermediate desktop report.
    leaf = dict(errorType="Netlist Error", errorObjType="Netlist Error",
                ruleName="Import Changes", ruleTypeName="Import Changes", visible=True)
    nested = dict(name="Netlist Error", count=1, visible=True, list=[leaf])
    return dict(name="Netlist Error", count=1, visible=True, list=[nested])


class DrcTest(unittest.TestCase):
    def test_real_nested_rule_title_and_severity(self):
        r = report(group())
        self.assertEqual(r["status"], "block")
        self.assertEqual(r["trial"]["current"]["status"], "hold")
        self.assertIn("Netlist Error", handoff(r))
        self.assertIn("Import Changes", handoff(r))

    def test_hidden_group_and_baseline_still_block(self):
        g = group()
        g["visible"] = False
        g["list"][0]["visible"] = False
        self.assertIn("基准版 A1", handoff(report(g, True)))
        self.assertEqual(report(g)["status"], "block")

    def test_warning_is_visible_and_mixed_children_cannot_cancel_an_error(self):
        warn = dict(type="warning", rule="Silk")
        g = dict(name="Warnings", list=[warn])
        self.assertEqual(report(g)["status"], "ask")
        self.assertIn("Silk", handoff(report(g)))
        g["list"].append(group())
        self.assertEqual(report(g)["status"], "block")

    def test_unrelated_names_are_not_severity_evidence(self):
        for name in ("InfoViaCollision", "预警提示记录", "Warnings for missing net"):
            with self.subTest(name=name):
                group_data = dict(name=name, errorType="Constraint failed")
                for previous in (False, True):
                    r = report(group_data, previous)
                    self.assertEqual(r["status"], "block")
                    self.assertEqual(r["trial"]["current"]["status"], "hold")

    def test_parent_severity_cannot_be_cancelled_by_a_mild_child(self):
        for field, value in (("severity", "critical"), ("level", "danger"),
                             ("type", "Critical"), ("severity", 0), ("errorType", "critical")):
            for previous in (False, True):
                with self.subTest(field=field, value=value, previous=previous):
                    data = {field: value, "list": [{"list": [{"type": "info"}]}]}
                    r = report(data, previous)
                    self.assertEqual(r["status"], "block")
                    self.assertEqual(r["trial"]["current"]["status"], "hold")
        self.assertEqual(report({"level": "warning", "list": [{"type": "info"}]})["status"], "ask")

    def test_warning_on_baseline_remains_visible_when_current_board_is_clean(self):
        group_data = dict(type="warn", rule="TraceWidth")
        r = report(group_data, True)
        self.assertEqual(r["status"], "ask")
        self.assertIn("revision:base:drc:pcbDrc:0", [i["key"] for i in r["items"]])
        self.assertIn("TraceWidth", handoff(r))
        self.assertIn("基准版 A1", handoff(r))
        self.assertIn("drc:pcbDrc:0", r["delta"]["followup"]["no_longer_seen"])

    def test_invalid_children_are_not_treated_as_clean_results(self):
        for entry in ({"list": "broken"}, {"list": [False]}, {"primitives": 5}):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                report(entry)


if __name__ == "__main__":
    unittest.main()
