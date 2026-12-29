import copy
import json
import unittest
from pathlib import Path

from reelplan.desk.requirements import requirements
from reelplan.desk.review import AIR, handoff, review, verify_record
from reelplan.desk.snapshot import inspect
from reelplan.files import fingerprint, load_json

SAMPLES = Path(__file__).resolve().parents[1] / "examples" / "desk"


def snapshot(name="airlight"):
    return load_json(SAMPLES / (name + ".json"))


def item(r, key):
    return next(i for i in r["items"] if i["key"] == key)


class TestReview(unittest.TestCase):
    def test_negated_clause_cannot_leak_into_positive_checks(self):
        rows = review({"sample": "airlight"})["rows"]
        examples = ["R1=C25804 或 R1=C22809", "禁用 555", "不采用 555", "LED 取消"]
        for need in examples:
            got = requirements(rows, need)
            self.assertEqual([f["key"] for f in got], ["need:rest"])
        self.assertNotIn("need:timer", {i["key"] for i in requirements(rows, "型号 C555")})
        got = requirements(rows, "无需充电，锂电池供电，禁止呼吸效果，LED 指示灯")
        self.assertIn("电池供电", got[0]["title"])
        self.assertNotIn("充电芯片", got[0]["detail"])
        self.assertIn("灯光效果待实测", [g["title"] for g in got])
        self.assertIn("need:rest", [g["key"] for g in got])

    def test_hard_scope_and_conflicting_form(self):
        rows = review({"sample": "airlight"})["rows"]
        self.assertEqual(requirements(rows, "Type-C 充电必须板载")[0]["status"], "block")
        got = requirements(rows, "Type-C 接口必须板载", "external")
        self.assertEqual(got[0]["status"], "block")
        self.assertIn("冲突", got[0]["title"])
        got = requirements(rows, "禁止板载充电，必须外置充电", "external")
        self.assertEqual(got[0]["status"], "ask")
        self.assertIn("need:rest", [g["key"] for g in got])

    def test_real_555_is_not_an_approval(self):
        s = review({"sample": "airlight"})
        self.assertEqual(s["meta"]["integrity"], "consistent")
        self.assertEqual((len(s["rows"]), s["nets"]["counts"]["sch_pins"]), (15, 37))
        self.assertEqual(s["nets"]["counts"]["ipc_vias"], 8)
        self.assertEqual(s["nets"]["status"], "match")
        self.assertEqual((s["meta"]["pcb_drc"], s["meta"]["ratlines"]), (0, 0))
        self.assertEqual(s["totals"], dict(include=14, review=1, exclude=0, ask=4, seen=1, block=0))
        self.assertEqual(item(s, "need:power")["refs"], ["J1"])
        self.assertEqual(item(s, "need:timer")["refs"], ["U1"])
        self.assertIn("VLOAD", item(s, "need:power")["detail"])
        self.assertIn("D1", item(s, "need:light")["refs"])
        self.assertIn("ATTRMATCHCODE", handoff(s))
        self.assertIn("单独备料", handoff(s))
        self.assertEqual(s["trial"]["current"]["status"], "hold")

    def test_explicit_scope_and_separate_process(self):
        opt = {"boundary": "onboard", "separate": {"J1": "另列手工装配"}}
        view = review({"sample": "airlight", "options": opt})
        self.assertEqual(item(view, "need:power")["status"], "block")
        self.assertEqual(view["rows"]["J1"]["disposition"], "exclude")
        self.assertEqual(item(view, "drc:schDrc:0")["status"], "ask")
        opt.update(boundary="external", evidence="外置清单 A")
        other = review({"sample": "airlight", "options": opt})
        self.assertEqual(item(other, "need:power")["status"], "ask")
        self.assertIn("未验证", item(other, "need:power")["detail"])
        self.assertNotEqual(view["review_id"], other["review_id"])
        self.assertEqual(other["trial"]["current"]["replay"]["ok"], True)

    def test_cannot_hide_a_part_or_a_conflict(self):
        s = review({"sample": "airlight", "options": {"separate": {"U1": "错误排除"}}})
        self.assertEqual(item(s, "separate:U1")["status"], "block")
        self.assertEqual(s["rows"]["U1"]["disposition"], "include")
        d = snapshot()
        d["bom"] = d["bom"].replace("C124375", "BAD")
        s = review({"current": d, "options": {"separate": {"J1": "手焊"}}})
        self.assertEqual(item(s, "parts:J1")["status"], "block")
        self.assertEqual(s["meta"]["integrity"], "mismatch")
        self.assertEqual(s["trial"]["current"]["status"], "hold")

    def test_three_export_disagreement_survives_rehash(self):
        d = snapshot()
        next(r for r in d["pcbNet"] if r["ref"] == "C1")["pins"]["1"] = "GND"
        d["source"]["pcbNet_sha256"] = fingerprint(d["pcbNet"])
        r = review({"current": d})
        self.assertEqual(r["meta"]["integrity"], "consistent")
        self.assertEqual(r["nets"]["status"], "review")
        self.assertTrue(any("C1" in x["refs"] for x in r["nets"]["issues"]))
        self.assertEqual(r["status"], "block")

    def test_omitted_check_and_edited_tables(self):
        d = snapshot()
        d.pop("ipc")
        d.pop("ratlines")
        r = review({"current": d})
        self.assertIn("ipc", item(r, "binding")["detail"])
        self.assertIn("checks", item(r, "binding")["detail"])
        self.assertEqual(r["status"], "block")
        d = snapshot()
        d["bom"] = d["bom"].replace("C25804", "C00001")
        r = review({"current": d})
        self.assertIn("C25804", item(r, "parts:R1")["detail"])
        self.assertEqual(r["rows"]["R1"]["part"], "C00001")

    def test_table_only_never_looks_complete(self):
        d = snapshot()
        doc = {k: d[k] for k in ("schema", "board", "revision", "bom", "pnp")}
        r = review({"current": doc, "options": {"need": AIR}})
        self.assertEqual(r["nets"]["status"], "unavailable")
        self.assertEqual(item(r, "need:timer")["status"], "ask")
        self.assertEqual(r["trial"]["current"]["status"], "hold")
        self.assertEqual(r["meta"]["integrity"], "manual")
        doc["pnp"] = "\n".join(t for t in doc["pnp"].splitlines() if '"D1"' not in t)
        missing = review({"current": doc})
        self.assertEqual(item(missing, "parts:D1")["status"], "block")

    def test_ambiguous_words_are_not_inverted(self):
        rows = inspect(snapshot())["rows"]
        for phrase in ("不需要 Type-C", "不要 555", "电池容量至少 2000mAh", "湿度 85%", "外壳必须防水"):
            with self.subTest(phrase=phrase):
                issues = requirements(rows, phrase)
                self.assertTrue(any(v["key"] == "need:rest" for v in issues))
                self.assertFalse(any(v["status"] == "seen" for v in issues))
        self.assertEqual(requirements(rows, "R1=C25804, R1=C22809")[0]["status"], "block")
        self.assertEqual(requirements(rows, "R1=C25804")[0]["status"], "seen")
        self.assertEqual(requirements(rows, "R1=c25804")[0]["status"], "block")
        self.assertEqual(requirements(rows, "R100=C25804")[0]["status"], "block")

    def test_strict_shape_and_same_product(self):
        for invalid in [{"sample": "n/a"}, {"sample": "sensor", "previous": {}},
                        {"current": "{"+'"board":"x","board":"y"}'},
                        {"current": snapshot(), "previous": snapshot("sensor")},
                        {"current": []}, {"sample": "sensor", "options": {"slots": True}},
                        {"sample": "sensor", "options": {"quantity": 0}},
                        {"sample": "airlight", "options": {"separate": {"J1": " "}}}]:
            with self.assertRaises(ValueError):
                review(invalid)

    def test_record_fixed_input_and_recompute(self):
        inp = {"sample": "sensor"}
        result = review(inp)
        self.assertEqual(result["totals"]["include"], 4)
        self.assertEqual(result["trial"]["current"]["demand"]["RP-C0603-100N"], 20)
        self.assertEqual(verify_record(inp, result), result["review_id"])
        wrong = copy.deepcopy(result)
        wrong["rows"]["R1"]["part"] = "CHANGED"
        with self.assertRaises(ValueError):
            verify_record(inp, wrong)
        with self.assertRaises(ValueError):
            verify_record({**inp, "options": {"quantity": 8}}, result)

    def test_simulation_is_reproducible_and_does_not_modify_sample(self):
        before = snapshot()
        r = review({"sample": "mismatch"})
        self.assertIn("模拟故障", handoff(r))
        self.assertEqual(r["meta"]["integrity"], "mismatch")
        self.assertEqual(r["nets"]["counts"]["splits"], 1)
        self.assertEqual(r["nets"]["counts"]["merges"], 1)
        self.assertEqual(r["totals"]["seen"], 0)
        self.assertEqual(fingerprint(before), fingerprint(snapshot()))

    def test_same_label_changed_content(self):
        s = snapshot("indicator")
        patched = json.loads(json.dumps(s))
        patched["pnp"] = s["pnp"].replace("2.286mm", "2.287mm")
        r = review({"current": patched, "previous": s})
        self.assertEqual(item(r, "revision:label")["status"], "block")
        self.assertFalse(r["delta"]["same_coordinates"])
        self.assertTrue(r["delta"]["changes"])

    def test_real_same_coordinates_new_part_rejects_previous_loadout(self):
        r = review({"sample": "change"})
        self.assertEqual([c["ref"] for c in r["delta"]["changes"]], ["R1"])
        self.assertTrue(r["delta"]["same_coordinates"])
        self.assertFalse(r["delta"]["same_bom"])
        self.assertEqual(r["delta"]["net"]["status"], "match")
        self.assertEqual(r["delta"]["geometry"]["status"], "match")
        self.assertEqual(r["trial"]["diff"], [
            {"part":"RP-R0603-1K", "before":20, "after":10},
            {"part":"RP-R0603-1K-ALT", "before":0, "after":10}])
        self.assertEqual(item(r, "need:lock:R1")["status"], "block")
        self.assertEqual(item(r, "need:lock:R2")["status"], "seen")
        self.assertEqual(r["trial"]["previous_plan"]["code"], "missing_part")
        self.assertEqual(r["trial"]["current"]["status"], "infeasible")
        again = review({"sample":"change", "options":{"slots":5, "quantity":3}})
        self.assertTrue(again["trial"]["current"]["replay"]["ok"])
        self.assertFalse(again["trial"]["previous_plan"]["ok"])
        self.assertEqual(again["trial"]["diff"][0]["before"], 6)
        self.assertNotIn("capacity:slots", [x["key"] for x in again["items"]])

    def test_real_identity_can_be_recomputed(self):
        r = review({"current": snapshot("indicator"), "previous":snapshot("indicator"),
                    "options":{"separate":{"J1":"端子单列"},"slots":4,"need":"R1=RP-R0603-1K"}})
        self.assertEqual(r["delta"]["changes"], [])
        self.assertTrue(r["trial"]["previous_plan"]["ok"])
        self.assertEqual(r["status"], "record")


if __name__ == "__main__":
    unittest.main()
