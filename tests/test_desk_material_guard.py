"""Part identity is a board-wide constraint, including manually fitted items."""
import unittest
from pathlib import Path

from reelplan.desk.review import review
from reelplan.desk.snapshot import SCHEMA, inspect
from reelplan.files import fingerprint, load_json, sha


def sample(name):
    return load_json(Path(__file__).resolve().parents[1] / "examples" / "desk" / (name + ".json"))


def two_parts(*, fp="R0603", value="1k", model="R-1K", supplier="A", pins=2,
              smd="Yes", dnp="No"):
    # The second part is on the opposite face. Its identity still has to agree.
    return dict(schema=SCHEMA, board="test", revision="A1",
                bom="Quantity,Designator,Footprint,Supplier Part,Value,Manufacturer Part,Supplier,DNP\n"
                    "1,R1,R0603,RP-1,1k,R-1K,A,No\n"
                    f"1,R2,{fp},RP-1,{value},{model},{supplier},{dnp}\n",
                pnp="Designator,Footprint,Mid X,Mid Y,Layer,Rotation,SMD,Pins\n"
                    "R1,R0603,1,2,T,0,Yes,2\n"
                    f"R2,{fp},3,4,B,0,{smd},{pins}\n")


class TestMaterialGuard(unittest.TestCase):
    def test_same_part_different_values_even_with_consistent_digests(self):
        doc = sample("sensor")
        doc["bom"] = doc["bom"].replace("RP-R0603-10K", "RP-R0603-1K")
        doc["source"]["bom_sha256"] = sha(doc["bom"].encode())
        for key in ("schNet", "pcbNet"):
            next(row for row in doc[key] if row["ref"] == "R1")["part"] = "RP-R0603-1K"
            doc["source"][key + "_sha256"] = fingerprint(doc[key])
        opts = {"need": "C1=RP-C0603-100N", "separate": {"J1": "手焊", "J2": "手焊"}}
        result = review({"current": doc, "options": opts})
        self.assertEqual(result["meta"]["integrity"], "consistent")
        self.assertEqual(result["status"], "block")
        self.assertEqual(result["trial"]["current"]["status"], "hold")
        self.assertNotIn("RP-R0603-1K", result["trial"]["current"]["demand"])
        self.assertEqual(result["trial"]["current"]["pending"], ["R1", "R2"])

    def test_distinct_netlist_models_when_optional_bom_column_is_empty(self):
        doc = sample("indicator")
        for key in ("schNet", "pcbNet"):
            for component in doc[key]:
                if component["ref"] in ("R1", "R2"):
                    component["model"] = "MODEL-" + component["ref"]
            doc["source"][key + "_sha256"] = fingerprint(doc[key])
        result = inspect(doc, {"J1": "手焊"})
        self.assertEqual(result["meta"]["integrity"], "consistent")
        for ref in ("R1", "R2"):
            row = result["rows"][ref]
            self.assertEqual(row["disposition"], "review")
            self.assertEqual(row["mpn"], "")  # Source fields stay unchanged.
            for token in ("网表", "MODEL-R1", "MODEL-R2"):
                self.assertIn(token, row["reason"])

    def test_one_conflicting_attribute_blocks_both_faces_with_line_evidence(self):
        for key, value in (("fp", "R0805"), ("value", "10k"), ("model", "R-1K-B"),
                           ("supplier", "B"), ("pins", 3)):
            with self.subTest(key=key):
                result = inspect(two_parts(**{key: value}))
                details = {i["key"]: i for i in result["findings"]}
                for ref in ("R1", "R2"):
                    self.assertEqual(result["rows"][ref]["disposition"], "review")
                    issue = details["parts:" + ref]
                    self.assertEqual((issue["status"], issue["topic"]), ("block", "material"))
                    for token in ("RP-1", "R1", "R2", "BOM 第 2 行", "BOM 第 3 行"):
                        self.assertIn(token, issue["detail"])

    def test_manual_assembly_cannot_hide_a_shared_part_conflict(self):
        result = inspect(two_parts(smd="No", fp="R0805"), {"R2": "单独手装"})
        self.assertEqual([row["disposition"] for row in result["rows"].values()], ["review"] * 2)
        blocked = {i["key"] for i in result["findings"] if i["status"] == "block"}
        self.assertEqual(blocked, {"parts:R1", "parts:R2", "separate:R2"})

    def test_equal_unknown_and_explicitly_unfitted_are_not_conflicts(self):
        for data, expected in ((two_parts(), "include"), (two_parts(model=""), "include"),
                               (two_parts(dnp="Yes", fp="R0805"), "exclude")):
            result = inspect(data)
            self.assertEqual(result["rows"]["R1"]["disposition"], "include")
            self.assertEqual(result["rows"]["R2"]["disposition"], expected)
            self.assertFalse(any(i["status"] == "block" for i in result["findings"]))

    def test_missing_connector_bom_is_not_a_process_exception(self):
        doc = sample("airlight")
        doc["bom"] = "".join(s for s in doc["bom"].splitlines(True) if "\tJ1\t" not in s)
        doc["source"]["bom_sha256"] = sha(doc["bom"].encode())
        for separate in ({}, {"J1": "另列手工装配"}):
            with self.subTest(separate=separate):
                result = review({"current": doc, "options": {"separate": separate}})
                self.assertEqual(result["meta"]["integrity"], "consistent")
                self.assertEqual(result["status"], "block")
                self.assertEqual(result["trial"]["current"]["status"], "hold")
                self.assertEqual(result["rows"]["J1"]["disposition"], "review")
                items = {i["key"]: i for i in result["items"]}
                self.assertEqual(items["parts:J1"]["status"], "block")
                self.assertIn("C124375", items["parts:J1"]["detail"])
                if separate:
                    self.assertEqual(items["separate:J1"]["status"], "block")

    def test_present_connector_with_missing_part_field_still_blocks(self):
        for side in ("bom", "nets"):
            with self.subTest(side=side):
                doc = sample("airlight")
                doc.pop("source")
                if side == "bom":
                    doc["bom"] = doc["bom"].replace("C124375", "")
                else:
                    for key in ("schNet", "pcbNet"):
                        next(row for row in doc[key] if row["ref"] == "J1").pop("part")
                result = inspect(doc, {"J1": "手焊"})
                self.assertEqual(result["rows"]["J1"]["disposition"], "review")
                self.assertIn("C124375", result["rows"]["J1"]["reason"])
                self.assertTrue(any(i["key"] == "parts:J1" and i["status"] == "block"
                                    for i in result["findings"]))

    def test_model_without_part_number_also_requires_a_bom_row(self):
        doc = sample("indicator")
        for key in ("schNet", "pcbNet"):
            next(row for row in doc[key] if row["ref"] == "J1")["model"] = "HDR-4"
        doc.pop("source")
        result = inspect(doc, {"J1": "手焊"})
        self.assertIn("HDR-4", result["rows"]["J1"]["reason"])
        self.assertEqual(result["rows"]["J1"]["disposition"], "review")

    def test_placement_part_number_without_bom_cannot_be_silenced(self):
        doc = two_parts(smd="No")
        doc["bom"] = "\n".join(doc["bom"].splitlines()[:2])
        doc["pnp"] = "\n".join(r + "," + v for r, v in
                               zip(doc["pnp"].splitlines(), ("Supplier Part", "RP-1", "RP-2")))
        result = inspect(doc, {"R2": "另列手装"})
        self.assertEqual(result["rows"]["R2"]["disposition"], "review")
        self.assertIn("RP-2", result["rows"]["R2"]["reason"])

    def test_empty_wire_holes_with_process_evidence_remain_allowed(self):
        for name, refs in (("indicator", ("J1",)), ("sensor", ("J1", "J2"))):
            result = inspect(sample(name), {ref: "手焊接线区" for ref in refs})
            self.assertFalse(result["findings"])
            for ref in refs:
                self.assertEqual(result["rows"][ref]["disposition"], "exclude")


if __name__ == "__main__":
    unittest.main()
