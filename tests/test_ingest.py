import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from reelplan.ingest import audit_batch
from reelplan.files import load_json, write_json, sha

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class ReadBatch(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "含空格 工单"
        shutil.copytree(EXAMPLES / "four", self.root)
        self.manifest = self.root / "batch.json"
        self.data = load_json(self.manifest)
        self.spec = self.data["jobs"][1]

    def run_batch(self):
        write_json(self.manifest, self.data)
        return audit_batch(self.manifest)

    def change(self, suffix, old, new, job="Q"):
        f = self.root / (job + "-" + suffix + ".csv")
        data = f.read_text(encoding="utf-8")
        self.assertIn(old, data)
        f.write_bytes(data.replace(old, new, 1).encode("utf-8"))

    def blocked(self, contains):
        audit, problem = self.run_batch()
        self.assertIsNone(problem)
        self.assertFalse(audit["ok"])
        self.assertIn(contains, "\n".join(audit["errors"]))

    def test_per_board_outer_join(self):
        audit, problem = self.run_batch()
        self.assertTrue(audit["ok"])
        self.assertEqual({"include": 13, "exclude": 1, "review": 0}, audit["counts"])
        q = problem["jobs"][1]
        self.assertEqual({"A": 20, "L": 10, "C": 10}, q["needs"])
        r = [x for x in q["placements"] if x["part"] == "A"]
        self.assertEqual([("R1", 6, [3], [3]), ("R2", 12, [3], [4])],
                         [(x["ref"], x["y_mm"], x["bom_lines"], x["pnp_lines"]) for x in r])
        excluded = [x for x in audit["jobs"][1]["records"] if x["disposition"] == "exclude"]
        self.assertEqual(["R3"], [x["ref"] for x in excluded])
        self.assertEqual(10, problem["jobs"][0]["needs"]["A"])

    def test_same_package_is_not_identity(self):
        self.change("bom", "1k,A,No", "1k,,No")
        self.blocked("Supplier Part")

    def test_original_code_preserved(self):
        self.change("bom", "1k,A,No", "1k,001X,No")
        self.data["machine"]["feeders"]["001X"] = {"width": 1, "code": "T-01"}
        _, problem = self.run_batch()
        self.assertEqual(20, problem["jobs"][1]["needs"]["001X"])
        self.assertNotIn("A", problem["jobs"][1]["needs"])

    def test_negative_and_other_face(self):
        self.change("pnp", "5.5mm,6mm", "-1.5mm,6mm")
        self.change("pnp", "2,T,180,Yes", "2,B,180,Yes")
        audit, problem = self.run_batch()
        self.assertEqual(2, audit["counts"]["exclude"])
        q = problem["jobs"][1]
        self.assertEqual(10, q["needs"]["A"])
        self.assertEqual([-1.5], [p["x_mm"] for p in q["placements"] if p["ref"] == "R1"])

    def test_missing_is_not_dnp(self):
        self.change("pnp", "R2,R0603", "R9,R0603")
        self.blocked("坐标缺行")
        self.blocked("BOM 缺行")

    def test_explicit_exclusion_for_through_hole_land(self):
        f = self.root / "Q-pnp.csv"
        with f.open("a", encoding="utf-8") as stream:
            stream.write("J1,WIRE,1,2,2,T,0,No,Wire,LAB-Q,A1,STD\n")
        self.blocked("BOM 缺行")
        self.spec["exclude"] = {"J1": "外接焊盘，不由供料器上机"}
        self.assertTrue(self.run_batch()[0]["ok"])
        self.spec["exclude"]["J2"] = "未核对"
        self.blocked("两表均未出现")

    def test_explicit_dnp_conflict(self):
        self.spec["exclude"] = {"R2": "不加工"}
        self.blocked("排除清单冲突")

    def test_repeated_ref(self):
        self.change("bom", '"R1, R2"', '"R1, R1"')
        self.blocked("BOM 位号重复")
        self.change("pnp", "R2,R0603", "R1,R0603")
        self.blocked("坐标位号重复")

    def test_conflicting_part_across_jobs(self):
        self.change("bom", "1k,A,No", "1k,B,No")
        self.blocked("多种 value")

    def test_metadata_in_pnp_prevents_false_merge(self):
        self.change("bom", "1k,A,No", ",B,No")
        self.blocked("多种 value")
        record = next(r for r in self.run_batch()[0]["jobs"][1]["records"] if r["ref"] == "R1")
        self.assertEqual("1k", record["value"])
        self.assertEqual(["pnp"], record["metadata_source"]["value"])

    def test_lowercase_dnp_not_silently_ignored(self):
        self.change("bom", "DNP", "dnp")
        self.change("bom", "1k,A,No", "1k,A,Yes")
        audit, problem = self.run_batch()
        self.assertTrue(audit["ok"])
        self.assertNotIn("A", problem["jobs"][1]["needs"])
        self.assertEqual(3, audit["counts"]["exclude"])
        self.change("bom", "dnp", "dnp,DNF")
        self.blocked("别名冲突")

    def test_non_material_marker(self):
        self.change("pnp", "8,T,90", "0,T,90")
        self.blocked("引脚数为零")

    def test_quantity(self):
        self.change("bom", '2,"R1, R2"', '1,"R1, R2"')
        self.blocked("数量与位号个数不符")

    def test_crossed_sources_and_version(self):
        for field, val in [("board", "Other"), ("revision", "A2"), ("variant", "ALT")]:
            with self.subTest(field=field):
                old = self.spec[field]
                self.spec[field] = val
                self.blocked("与工单")
                self.spec[field] = old
        self.spec["pnp"] = "P-pnp.csv"
        self.blocked("Board")

    def test_component_metadata(self):
        self.change("pnp", "R1,R0603", "R1,R0402")
        self.blocked("Footprint 冲突")
        self.change("pnp", "2,T,0,Yes", "2,?,0,Yes")
        self.blocked("板面未知")
        self.change("pnp", "5.5mm", "2mil")
        self.blocked("Mid X")

    def test_invalid_configuration_no_plan(self):
        self.data["machine"]["feeders"].pop("A")
        self.blocked("没有供料器")
        self.spec["quantity"] = False
        self.blocked("正整数")

    def test_source_binds_both_files(self):
        self.spec["source"] = "source.json"
        origin = {k: self.spec[k] for k in ("board", "revision", "variant")}
        origin["schema"] = "reelplan.export.v1"
        origin.update({k + "_sha256": sha((self.root / self.spec[k]).read_bytes()) for k in ["bom", "pnp"]})
        write_json(self.root / "source.json", origin)
        self.assertTrue(self.run_batch()[0]["ok"])
        self.change("pnp", "5.5mm", "5.6mm")
        self.blocked("与导出记录不匹配")
        self.spec["revision"] = "B"
        self.blocked("与导出记录不一致")

    def test_reject_bad_table_without_silent_fallback(self):
        self.change("bom", "Supplier Part", "Model")
        self.blocked("缺少列")
        self.spec["bom"] = "../other.csv"
        self.blocked("相对路径")

    def test_unknown_board_fields_are_not_ignored(self):
        self.spec["exlcude"] = {"R2": "DNP"}
        self.blocked("未识别字段")
        with self.assertRaises(ValueError):
            self.manifest.write_text(json.dumps([self.data]), encoding="utf-8")
            audit_batch(self.manifest)
