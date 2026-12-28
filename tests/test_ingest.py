import csv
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

    def split_q(self):
        other = {**self.spec, "id": "Q2", "quantity": 3}
        for key in ("bom", "pnp"):
            other[key] = f"Q2-{key}.csv"
            shutil.copyfile(self.root / self.spec[key], self.root / other[key])
        self.data["jobs"] = [self.spec, other]
        return other

    def change_q2_part(self):
        self.change("bom", "1k,A,No", "10k,B,No", "Q2")
        for angle in (0, 180):
            self.change("pnp", f"T,{angle},Yes,1k", f"T,{angle},Yes,10k", "Q2")

    def q_bom_column(self, values):
        path = self.root / self.spec["bom"]
        lines = (EXAMPLES / "four" / "Q-bom.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), len(values))
        path.write_text("\n".join(f"{line},{v}" for line, v in zip(lines, values)), encoding="utf-8")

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

    def test_split_lots_keep_quantities_and_ignore_unfitted_part(self):
        self.split_q()
        self.change("bom", "R3,R0603,10k,B,Yes", "R3,R0603,1k,A,Yes", "Q2")
        audit, problem = self.run_batch()
        self.assertTrue(audit["ok"])
        self.assertEqual([20, 6], [job["needs"]["A"] for job in problem["jobs"]])
        for job in audit["jobs"] + problem["jobs"]:
            for item in job.get("records", job.get("placements")):
                self.assertEqual({"value", "mpn", "supplier"}, set(item["metadata_source"]))
                self.assertFalse(any(key.startswith("_") for key in item))

    def test_split_lots_must_agree_on_fitted_part(self):
        self.split_q()
        self.change_q2_part()
        audit, problem = self.run_batch()
        self.assertIsNone(problem)
        for job in audit["jobs"]:
            rows = [row for row in job["records"] if row["disposition"] == "review"]
            self.assertEqual(["R1", "R2"], [row["ref"] for row in rows])
            for row, line in zip(rows, [3, 4]):
                for detail in ("实装料号冲突", "LAB-Q", "A1", "STD", "'A'", "'B'",
                               "Q / " + row["ref"], "Q2 / " + row["ref"],
                               "BOM 第 3 行", f"坐标第 {line} 行"):
                    self.assertIn(detail, row["reason"])

    def test_split_lots_must_agree_on_assembly_and_physical_face(self):
        self.split_q()
        self.change("bom", "1k,A,No", "1k,A,Yes", "Q2")
        self.blocked("装配状态冲突")
        self.change("bom", "1k,A,Yes", "1k,A,No", "Q2")
        self.change("pnp", "2,T,180,Yes", "2,B,180,Yes", "Q2")
        self.blocked("板面冲突")

    def test_job_face_filter_is_not_a_population_change(self):
        self.change("pnp", "2,T,180,Yes", "2,B,180,Yes")
        other = self.split_q()
        other["side"] = "Bottom"
        audit, problem = self.run_batch()
        self.assertTrue(audit["ok"])
        self.assertEqual([["C1", "R1", "U1"], ["R2"]],
                         [[r["ref"] for r in job["placements"]] for job in problem["jobs"]])

    def test_split_lots_surface_conflicting_coordinates_and_rotation(self):
        self.split_q()
        self.change("pnp", "5.5mm,6mm,2,T,0", "15.5mm,-6mm,2,T,90", "Q2")
        audit, problem = self.run_batch()
        self.assertIsNone(problem)
        self.assertEqual(2, audit["counts"]["review"])
        for job in audit["jobs"]:
            item = next(r for r in job["records"] if r["ref"] == "R1")
            for fragment in ("X 坐标冲突", "Y 坐标冲突", "旋转角冲突",
                             "Q / R1", "Q2 / R1", "坐标第 3 行", "15.5", "90.0"):
                self.assertIn(fragment, item["reason"])

    def test_split_lots_compare_equivalent_units_and_rotations(self):
        self.split_q()
        self.change("pnp", "5.5mm,6mm,2,T,0", "5.500,6.0,2,T,-360", "Q2")
        self.change("pnp", "T,180,Yes", "T,540,Yes", "Q2")
        self.change("pnp", "T,270,Yes", "T,-90,Yes", "Q2")
        audit, problem = self.run_batch()
        self.assertTrue(audit["ok"])
        r1 = next(item for item in problem["jobs"][1]["placements"] if item["ref"] == "R1")
        self.assertEqual(-360, r1["rotation"])

    def test_design_scope_distinguishes_board_revision_and_variant(self):
        for key in ("board", "revision", "variant"):
            with self.subTest(key=key):
                other = self.split_q()
                self.change_q2_part()
                old = other[key]
                other[key] = "OTHER"
                for name in ("bom", "pnp"):
                    path = self.root / other[name]
                    path.write_text(path.read_text(encoding="utf-8").replace(old, other[key]), encoding="utf-8")
                self.assertTrue(self.run_batch()[0]["ok"])

    def test_inconsistent_pins_with_unknown_witness(self):
        self.change("pnp", "2,T,0,Yes", ",T,0,Yes", "P")
        self.change("pnp", "2,T,180,Yes", "8,T,180,Yes")
        audit, problem = self.run_batch()
        self.assertIsNone(problem)
        rows = [(job["id"], row) for job in audit["jobs"]
                for row in job["records"] if row["disposition"] == "review"]
        self.assertEqual([("Q", "R1"), ("Q", "R2")], [(job, row["ref"]) for job, row in rows])
        for _, row in rows:
            for detail in ("Pins", "Q / R1", "Q / R2", "坐标第 3 行", "坐标第 4 行", "为 2", "为 8"):
                self.assertIn(detail, row["reason"])

    def test_pins_across_different_boards_use_material_identity(self):
        self.change("pnp", "2,T,0,Yes", "8,T,0,Yes", "P")
        audit, problem = self.run_batch()
        self.assertIsNone(problem)
        self.assertEqual(3, audit["counts"]["review"])
        self.assertIn("同料号 'A'", audit["errors"][0])
        self.assertIn("P / R1", audit["errors"][0])
        self.assertIn("Q / R1", audit["errors"][0])

    def test_pins_optional_and_positive_when_present(self):
        old = "2"
        for new in ("-2", "2.0", "?", "0"):
            self.change("pnp", f"{old},T,180,Yes", f"{new},T,180,Yes")
            self.blocked("Pins")
            old = new
        self.change("pnp", "0,T,180,Yes", "02,T,180,Yes")
        self.assertTrue(self.run_batch()[0]["ok"])
        self.change("pnp", "02,T,180,Yes", ",T,180,Yes")
        self.assertTrue(self.run_batch()[0]["ok"])
        path = self.root / self.spec["pnp"]
        with path.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))
        col = rows[0].index("Pins")
        with path.open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerows(row[:col] + row[col + 1:] for row in rows)
        self.assertTrue(self.run_batch()[0]["ok"])

    def test_optional_bom_pins_check_both_sources(self):
        for count, expected in (("8", "Pins 引脚数冲突"), ("-2", "BOM 第 3 行 Pins"), ("2", None)):
            with self.subTest(count=count):
                self.q_bom_column(["pins", "", count, "", ""])
                if expected:
                    self.blocked(expected)
                else:
                    self.assertTrue(self.run_batch()[0]["ok"])

    def test_optional_bom_layer_checked_before_job_face_filter(self):
        self.q_bom_column(["layer", " Top ", "t", "", "T"])
        self.assertTrue(self.run_batch()[0]["ok"])
        self.change("pnp", "2,T,180,Yes", "2,B,180,Yes")
        audit, problem = self.run_batch()
        self.assertIsNone(problem)
        self.assertEqual(1, audit["counts"]["review"])
        for detail in ("Q / R2", "Layer 板面冲突", "BOM 第 3 行标注 Top", "坐标第 4 行标注 Bottom"):
            self.assertIn(detail, audit["errors"][0])
        self.q_bom_column(["Layer", "T", "", "T", ""])
        self.assertTrue(self.run_batch()[0]["ok"])
        self.q_bom_column(["Layer", "T", "?", "T", ""])
        self.blocked("BOM 第 3 行 Layer 板面未知")

    def test_bom_layer_cannot_mask_missing_pnp_face(self):
        self.q_bom_column(["Layer", "T", "Top", "Bottom", ""])
        self.change("pnp", "2,T,270,Yes", "2,B,270,Yes")
        self.assertTrue(self.run_batch()[0]["ok"])
        self.change("pnp", "2,B,270,Yes", "2,,270,Yes")
        self.blocked("板面未知")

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
