"""No operator note can supply a missing manufacturing document or an empty netlist."""
from copy import deepcopy
from itertools import product
import unittest

from reelplan.desk.review import examples_directory, review, handoff
from reelplan.files import fingerprint, load_json, sha


def example(code):
    return load_json(examples_directory() / (code + ".json"))


def options():
    return dict(need="R1=RP-R0603-1K", separate={"J1": "手工装配"})


def tables(doc):
    return {key: doc[key] for key in ("schema", "board", "revision", "bom", "pnp")}


class PartialEvidenceTest(unittest.TestCase):
    def test_two_tables_do_not_clear_a_real_header_missing_from_bom(self):
        doc = tables(example("airlight"))
        doc["bom"] = "\n".join(row for row in doc["bom"].splitlines() if "J1" not in row)
        for notes in ({}, {"J1": "手工"}):
            with self.subTest(notes=notes):
                report = review(dict(current=doc, options={"separate": notes}))
                findings = {v["key"]: v for v in report["items"]}
                self.assertEqual(report["rows"]["J1"]["disposition"], "review")
                self.assertEqual(findings["parts:J1"]["status"], "block")
                self.assertIn("BOM", findings["parts:J1"]["detail"])
                self.assertFalse(report["rows"]["J1"]["process_only"])
                if notes:
                    self.assertEqual(findings["separate:J1"]["status"], "block")

    def test_missing_bom_needs_both_nets_even_for_an_unlabelled_wire_pad(self):
        source = example("indicator")
        for retained in ([], ["schNet"], ["pcbNet"]):
            with self.subTest(retained=retained):
                partial = {**tables(source), **{k: source[k] for k in retained}}
                report = review(dict(current=partial, options=options()))
                self.assertEqual(report["status"], "block")
                self.assertEqual(report["rows"]["J1"]["disposition"], "review")
        self.assertEqual(review(dict(current=source, options=options()))["status"], "record")

    def test_indications_of_purchased_part_prevent_implicit_exclusion(self):
        for extra in ('"Vendor"\t""', '""\t"sheet.pdf"'):
            with self.subTest(extra=extra):
                d = example("indicator")
                lines = d["pnp"].splitlines(keepends=True)
                self.assertTrue(lines[1].startswith('"J1"'))
                lines[1] = lines[1].replace('\t""\t""\r\n', '\t' + extra + '\r\n')
                d["pnp"] = "".join(lines)
                d["source"]["pnp_sha256"] = sha(d["pnp"].encode())
                report = review(dict(current=d, options=options()))
                self.assertEqual(report["status"], "block")
                self.assertEqual(report["rows"]["J1"]["disposition"], "review")

    def test_empty_net_on_either_revision_is_a_block_even_with_consistent_digest(self):
        for where, key in product(("previous", "current"), ("schNet", "pcbNet")):
            with self.subTest(where=where, key=key):
                old = example("indicator")
                job = dict(previous=old, current=dict(deepcopy(old), revision="A2"), options=options())
                job[where][key] = []
                job[where]["source"][key + "_sha256"] = fingerprint([])
                result = review(job)
                self.assertEqual(result["delta"]["before"]["integrity"], "consistent")
                self.assertEqual(result["meta"]["integrity"], "consistent")
                self.assertEqual(result["trial"]["current"]["status"], "hold")
                self.assertEqual(result["status"], "block")
                prefix = ("revision:base:" if where == "previous" else "") + "nets:"
                self.assertTrue(any(i["key"].startswith(prefix) and i["status"] == "block"
                                    for i in result["items"]))
                if where == "previous":
                    self.assertIn("基准版 A1", handoff(result))

    def test_explicit_empty_list_is_invalid_even_without_the_other_list(self):
        # The airlight connector has a BOM row, so a missing row cannot mask the net finding.
        for key in ("schNet", "pcbNet"):
            with self.subTest(key=key):
                doc = {**tables(example("airlight")), key: []}
                r = review(dict(current=doc))
                self.assertEqual(r["status"], "block")
                self.assertTrue(any(i["key"].startswith("nets:invalid_" + key[:3]) and
                                    i["status"] == "block" for i in r["items"]))
                self.assertEqual(r["trial"]["current"]["status"], "hold")

    def test_distinguish_bad_evidence_from_an_absent_counterpart(self):
        for key, other in (("schNet", "pcbNet"), ("pcbNet", "schNet")):
            for pins in ({}, {"1": None}, {"1": " GND"}):
                with self.subTest(key=key, pins=pins):
                    doc = example("airlight")
                    doc[key][0]["pins"] = pins
                    r = review(dict(current={**tables(doc), key: doc[key]}))
                    levels = {i["key"].split(":")[1]: i["status"]
                              for i in r["items"] if i["key"].startswith("nets:")}
                    self.assertEqual(levels["invalid_" + key[:3]], "block")
                    self.assertEqual(levels["invalid_" + other[:3]], "ask")
                    self.assertEqual(r["trial"]["current"]["status"], "hold")
        doc = example("airlight")
        r = review(dict(current={**tables(doc), "pcbNet": doc["pcbNet"], "ipc": "bad"}))
        self.assertTrue(any(i["key"].startswith("nets:invalid_ipc:") and i["status"] == "block"
                            for i in r["items"]))

    def test_no_record_when_a_partial_baseline_holds_the_trial(self):
        for fields in product((0, 1, 2), repeat=2):
            with self.subTest(fields=fields):
                old = example("indicator")
                current = dict(deepcopy(old), revision="A2")
                for key, state in zip(("schNet", "pcbNet"), fields):
                    if state == 1:
                        old[key] = []
                        old["source"][key + "_sha256"] = fingerprint([])
                    elif state == 2:
                        del old[key]
                        old["source"].pop(key + "_sha256")
                result = review(dict(previous=old, current=current, options=options()))
                if fields == (0, 0):
                    self.assertEqual(result["status"], "record")
                else:
                    self.assertNotEqual(result["status"], "record")
                    self.assertEqual(result["trial"]["current"]["status"], "hold")


if __name__ == "__main__":
    unittest.main()
