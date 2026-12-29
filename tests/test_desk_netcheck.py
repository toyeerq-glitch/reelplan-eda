"""Measured export, small synthetic cases and an independent pairwise oracle."""

from copy import deepcopy
from itertools import combinations, product
from pathlib import Path
import unittest

from reelplan.desk.netcheck import compare_nets
from reelplan.files import load_json, parse_json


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

    def test_airlight_export(self):
        doc = load_json(Path(__file__).resolve().parents[1] / "examples/desk/airlight.json")
        result = compare_nets(doc["schNet"], doc["pcbNet"], doc["ipc"])
        self.assertEqual("match", result["status"], result["issues"])
        for source in ("sch", "pcb", "ipc"):
            self.assertEqual(37, result["counts"][source + "_pins"])
            self.assertEqual(10, result["counts"][source + "_nets"])
        self.assertEqual(8, result["counts"]["ipc_vias"])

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


if __name__ == "__main__":
    unittest.main()
