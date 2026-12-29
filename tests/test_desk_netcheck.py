"""Measured export, small synthetic cases and an independent pairwise oracle."""

from copy import deepcopy
from itertools import combinations, product
from pathlib import Path
import unittest

from reelplan.desk.netcheck import compare_ipc_geometry, compare_nets, compare_revisions
from reelplan.files import load_json, parse_json

EXAMPLES = Path(__file__).resolve().parents[1] / "examples/desk"


def row(ref, *nets):
    return {"ref": ref, "pins": {str(i): net for i, net in enumerate(nets, 1)}}


class PinGroups(unittest.TestCase):
    def test_renames_preserve_complete_groups_and_order_is_irrelevant(self):
        sch = [row("R1", "A", "B"), row("R2", "B", "A")]
        pcb = [row("R2", "A", "B"), row("R1", "B", "A")]
        pcb[0].update({"fp": None, "model": "different", "value": "", "part": "C3"})
        before = deepcopy((sch, pcb))
        result = compare_nets(sch, pcb)
        self.assertEqual("match", result["status"])
        self.assertEqual([], result["issues"])
        self.assertEqual([{"sch": "A", "pcb": "B", "pins": 2},
                          {"sch": "B", "pcb": "A", "pins": 2}], result["renames"])
        self.assertEqual(2, result["counts"]["renamed"])
        self.assertEqual(before, (sch, pcb))
        self.assertEqual(result, compare_nets(sch[::-1], pcb[::-1]))

    def test_one_reassignment_splits_and_merges_even_with_equal_counts(self):
        sch = [row("U1", "A", "B"), row("U2", "A", "B")]
        pcb = [row("U1", "B", "B"), row("U2", "A", "B")]
        result = compare_nets(sch, pcb)
        self.assertEqual("review", result["status"])
        self.assertEqual((1, 1), (result["counts"]["splits"], result["counts"]["merges"]))
        split, merge = result["issues"]
        self.assertEqual(["net_split", "net_merge"], [split["code"], merge["code"]])
        self.assertEqual(["U1", "U2"], split["refs"])
        self.assertEqual(["U1"], merge["refs"])
        self.assertIn("U1.1", split["detail"])
        self.assertIn("U2.1", split["detail"])
        self.assertIn("U1.2", merge["detail"])
        self.assertEqual(["B", "A"], [p["pcb"] for p in split["endpoints"]])
        self.assertEqual(["A", "B"], [p["sch"] for p in merge["endpoints"]])
        self.assertEqual(result, compare_nets(sch[::-1], pcb[::-1]))

    def test_blank_pins_are_individually_unassigned(self):
        pins = [row("U1", "供电", "", "", "")]
        result = compare_nets(pins, pins)
        self.assertEqual("match", result["status"])
        self.assertEqual((4, 1, 3), tuple(result["counts"]["sch_" + key]
                                         for key in ("pins", "nets", "blank")))
        result = compare_nets(pins, [row("U1", "供电", "B", "B", "D")])
        self.assertEqual("review", result["status"])
        self.assertEqual(3, result["counts"]["assignments"])
        self.assertEqual(1, result["counts"]["merges"])
        self.assertEqual(0, result["counts"]["splits"])
        self.assertEqual(["2", "3"], [p["pin"] for p in result["issues"][-1]["endpoints"]])

    def test_missing_pins_are_not_invented_splits_or_renames(self):
        sch = [row("U1", "A", "A"), row("U2", "B")]
        pcb = [row("U1", "X"), row("U3", "B")]
        result = compare_nets(sch, pcb)
        self.assertEqual("review", result["status"])
        self.assertEqual(["missing_pcb_pin", "missing_pcb_pin", "missing_sch_pin"],
                         [i["code"] for i in result["issues"]])
        self.assertEqual({"ref": "U1", "pin": "2", "sch": "A", "pcb": None},
                         result["issues"][0]["endpoints"][0])
        self.assertEqual(1, result["counts"]["shared_pins"])
        self.assertEqual([], result["renames"])

    def test_pin_identity_uses_both_exact_strings(self):
        sch = [{"ref": "U.A", "pins": {"B": "A", "01": "B"}},
               {"ref": "U", "pins": {"A.B": "C"}}]
        result = compare_nets(sch, sch)
        self.assertEqual(3, result["counts"]["sch_pins"])
        self.assertEqual(3, result["counts"]["sch_nets"])
        pcb = deepcopy(sch)
        pcb[0]["pins"]["1"] = pcb[0]["pins"].pop("01")
        self.assertEqual("review", compare_nets(sch, pcb)["status"])

    def test_invalid_one_or_both_sides_cannot_match(self):
        valid = [row("C1", "GND", "V")]
        for bad in (None, [], {}, "text", [None], [{}], [row("C1", "")],
                    [row("C1")], [{"ref": "C1", "pins": []}], [row("", "X")],
                    [row(" C1", "X")], [row("C1", "A"), row("C1", "A")],
                    [{"ref": "C1", "pins": {1: "A"}}], [{"ref": "C1", "pins": {"": "A"}}],
                    *([row("C1", "GND", bad_net)]
                      for bad_net in (None, False, 0, [], {}, " ", "\t", "A\nB", "\ud800"))):
            with self.subTest(bad=bad):
                for sch, pcb in [(bad, valid), (valid, bad), (bad, bad)]:
                    result = compare_nets(sch, pcb)
                    self.assertEqual("unavailable", result["status"])
                    self.assertTrue(result["issues"])
                    self.assertTrue(all({"code", "refs", "title", "detail"} <= issue.keys()
                                        for issue in result["issues"]))
        with self.assertRaises(ValueError):
            parse_json('[{"ref":"C1","pins":{"1":"A","1":"B"}}]')

    def test_exhaustive_four_pin_partitions_against_pairwise_oracle(self):
        # 80 possible assignments on each side. Exclude the all-empty input.
        assignments = [v for v in product(("", "A", "B"), repeat=4) if any(v)]
        for a, b in product(assignments, repeat=2):
            splits, merges = set(), set()
            for i, j in combinations(range(4), 2):
                before = bool(a[i]) and a[i] == a[j]
                after = bool(b[i]) and b[i] == b[j]
                if before and not after:
                    splits.add(a[i])
                if after and not before:
                    merges.add(b[i])
            changed = sum(bool(x) != bool(y) for x, y in zip(a, b))
            result = compare_nets([row("U", *a)], [row("U", *b)])
            self.assertEqual("review" if splits or merges or changed else "match",
                             result["status"], (a, b))
            self.assertEqual((len(splits), len(merges), changed),
                             tuple(result["counts"][k] for k in ("splits", "merges", "assignments")),
                             (a, b))

    def test_large_net_reports_one_pair_instead_of_enumerating_pairs(self):
        sch = [row("U", *(["A"] * 10_000))]
        pcb = [row("U", *map(str, range(10_000)))]
        result = compare_nets(sch, pcb)
        self.assertEqual(1, len(result["issues"]))
        self.assertEqual(2, len(result["issues"][0]["endpoints"]))
        self.assertIn("10000 组", result["issues"][0]["detail"])


# Synthetic records in the supported JLCEDA fixed-column layout.
IPC = """C  Test
P  VER   IPC-D-356A
327A                R1    -1         PA01X 000101Y 000101X0200Y0200R000 S2
327B                R1    -2         PA01X 000102Y 000101X0200Y0200R000 S2
317A                J1    -1    D0300PA00X 000201Y 000101X0600Y0600R000 S0
317B                J1    -2    D0300PA00X 000202Y 000101X0600Y         S0
317A                VIA   -     D0100PA00X 000120Y 000110X0200Y         S3
378A              L01 X100 X101Y101 X201
389BOARD_EDGE         X100Y100 X0Y0 X300  Y300  X0  Y0
999
"""


class IpcCrossCheck(unittest.TestCase):
    pins = [row("R1", "A", "B"), row("J1", "A", "B")]

    def test_measured_exports(self):
        for name, pins, nets, vias in (("airlight", 37, 10, 8), ("sensor", 13, 4, 0),
                                       ("indicator", 14, 6, 0), ("indicator-a2", 14, 6, 0)):
            with self.subTest(name=name):
                doc = load_json(EXAMPLES / f"{name}.json")
                result = compare_nets(doc["schNet"], doc["pcbNet"], doc["ipc"])
                self.assertEqual("match", result["status"], result["issues"])
                for source in ("sch", "pcb", "ipc"):
                    self.assertEqual(pins, result["counts"][source + "_pins"])
                    self.assertEqual(nets, result["counts"][source + "_nets"])
                self.assertEqual(vias, result["counts"]["ipc_vias"])

    def test_optional_ipc_does_not_count_vias_or_geometry_as_component_pins(self):
        self.assertNotIn("ipc", compare_nets(self.pins, self.pins))
        text = "\ufeff" + IPC.replace("\n", "\r\n").replace("327A", "327X").replace("317A", "317X")
        result = compare_nets(self.pins, self.pins, text)
        self.assertEqual("match", result["status"])
        self.assertEqual((4, 2, 1), tuple(result["counts"]["ipc_" + k]
                                         for k in ("pins", "nets", "vias")))
        self.assertEqual([{"pcb": "A", "ipc": "X", "pins": 2}], result["ipc"]["renames"])

    def test_ipc_disagreement_adds_independent_witnesses_with_line_numbers(self):
        result = compare_nets(self.pins, self.pins, IPC.replace("327A", "327B"))
        self.assertEqual("match", result["sch_pcb_status"])
        self.assertEqual("review", result["ipc"]["status"])
        self.assertEqual("review", result["status"])
        split, merge = result["issues"]
        self.assertEqual(("ipc_net_split", "ipc_net_merge"), (split["code"], merge["code"]))
        self.assertEqual({3, 5}, {e["ipc_line"] for e in split["endpoints"]})
        self.assertEqual(1, result["ipc"]["counts"]["splits"])
        self.assertEqual(0, result["counts"]["splits"])

    def test_missing_and_extra_ipc_pins(self):
        result = compare_nets(self.pins, self.pins, IPC.replace("J1    -1", "J1    -3"))
        self.assertEqual("review", result["status"])
        self.assertEqual(["missing_ipc_pin", "ipc_missing_pcb_pin"],
                         [i["code"] for i in result["issues"]])

    def test_rejects_corrupt_or_unsupported_ipc_without_losing_primary_results(self):
        for bad in ("", [], {}, "999", IPC[:-5], IPC + "999", IPC.replace("327", "777"),
                    IPC.replace("327A", "327 "), IPC.replace("327A  ", "327N/C"),
                    IPC.replace("X0200", "X?200"), IPC.replace("J1    -2", "J1    -1"),
                    IPC.replace("P  VER", "P  BAD"), IPC.replace("317", "327")):
            with self.subTest(bad=bad):
                result = compare_nets(self.pins, self.pins, bad)
                self.assertEqual("match", result["sch_pcb_status"])
                self.assertEqual("unavailable", result["status"])
                self.assertEqual("invalid_ipc", result["issues"][0]["code"])
        self.assertEqual("unavailable", compare_nets(None, self.pins, IPC)["status"])
        self.assertEqual("unavailable", compare_nets(self.pins, [], IPC)["status"])
        self.assertEqual("review", compare_nets([row("R1", "A", "B")], self.pins, IPC)["status"])


class RevisionChecks(unittest.TestCase):
    text = IPC.replace("C  Test", "P  UNITS  CUST 0")

    def test_revision_evidence_labels_and_both_sides(self):
        result = compare_revisions([row("U1", "A", "A")], [row("U1", "A", "B")])
        issue, = result["issues"]
        self.assertEqual("net_split", issue["code"])
        self.assertIn("旧版 PCB", issue["detail"])
        self.assertIn("新版 PCB", issue["detail"])
        self.assertNotIn("原理图", issue["detail"])
        self.assertEqual({"ref": "U1", "pin": "2", "previous": "A", "current": "B"},
                         issue["endpoints"][1])
        self.assertEqual("unavailable", compare_revisions(None, [])["status"])

    def test_measured_revisions(self):
        previous = load_json(EXAMPLES / "indicator.json")
        current = load_json(EXAMPLES / "indicator-a2.json")
        result = compare_revisions(previous["pcbNet"], current["pcbNet"])
        self.assertEqual("match", result["status"])
        self.assertEqual(14, result["counts"]["shared_pins"])
        geometry = compare_ipc_geometry(previous["ipc"], current["ipc"])
        self.assertEqual("match", geometry["status"], geometry)
        self.assertEqual(14, geometry["counts"]["shared_pins"])
        self.assertEqual([], geometry["changes"])

    def test_geometry_ignores_metadata_order_net_names_and_non_contact_records(self):
        lines = self.text.splitlines()
        lines[2], lines[4] = lines[4], lines[2]
        changed = "C  Date: synthetic\n" + "\n".join(lines)
        changed = changed.replace("327B", "327C").replace("D0100", "D0200")
        changed = changed.replace("X101Y101", "X202Y101").replace("X300", "X400")
        self.assertEqual("match", compare_ipc_geometry(self.text, changed)["status"])

    def test_geometry_identifies_each_supported_field(self):
        for old, new, key, before, after in (
            ("D0300", "D0350", "drill", "0300", "0350"),
            ("A01X", "A02X", "access", "01", "02"),
            ("X 000101", "X-000081", "x", "000101", "-000081"),
            ("Y 000101", "Y+000222", "y", "000101", "000222"),
            ("X0200", "X0300", "size_x", "0200", "0300"),
            ("Y0200", "Y0400", "size_y", "0200", "0400"),
            ("R000", "R270", "rotation", "000", "270"),
            (" S2", " S1", "mask", "2", "1"),
        ):
            with self.subTest(key=key):
                changed = self.text.replace(old, new, 1)
                result = compare_ipc_geometry(self.text, changed)
                self.assertEqual("review", result["status"])
                change, = result["changes"]
                self.assertEqual((key, before, after),
                                 (change["field"], change["before"], change["after"]))
                self.assertIn(change["before_raw"], self.text)
                self.assertIn(change["after_raw"], changed)
        changed = self.text.replace("317A", "327A", 1).replace("D0300", "     ", 1)
        result = compare_ipc_geometry(self.text, changed)
        self.assertEqual(["record_type", "drill"], [c["field"] for c in result["changes"]])

    def test_omitted_contact_fields_are_distinct_from_numeric_zero(self):
        changed = self.text.replace("Y0600R000", "Y        ", 1)
        result = compare_ipc_geometry(self.text, changed)
        self.assertEqual("review", result["status"])
        self.assertEqual(1, result["counts"]["changed_pins"])
        self.assertEqual(2, result["counts"]["changed_fields"])
        self.assertEqual([("size_y", "0600", None), ("rotation", "000", None)],
                         [(c["field"], c["before"], c["after"]) for c in result["changes"]])
        for change in result["changes"]:
            self.assertEqual(("J1", "1"), (change["ref"], change["pin"]))
            self.assertEqual((5, 5), (change["before_line"], change["after_line"]))
            self.assertIn("空白", change["detail"])

    def test_missing_endpoint_and_incomparable_units(self):
        changed = self.text.replace("J1    -1", "J1    -3")
        result = compare_ipc_geometry(self.text, changed)
        self.assertEqual("review", result["status"])
        self.assertEqual(2, result["counts"]["changed_pins"])
        self.assertEqual([("1", True, False), ("3", False, True)],
                         [(c["pin"], c["before"], c["after"]) for c in result["changes"]])
        for bad in [None, "", IPC, self.text[:-10], self.text.replace("CUST 0", "CUST 1"),
                    self.text.replace("P  VER", "P  UNITS CUST 0\nP  VER")]:
            result = compare_ipc_geometry(self.text, bad)
            self.assertEqual("unavailable", result["status"])
            self.assertEqual([], result["changes"])


if __name__ == "__main__":
    unittest.main()
