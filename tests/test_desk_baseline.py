"""Revision holds, scope and provenance must survive a hand-off."""
from copy import deepcopy
import unittest

from reelplan.desk.review import examples_directory, handoff, review, verify_record
from reelplan.desk.snapshot import CHECK_KEYS
from reelplan.files import fingerprint, load_json, sha


def pair():
    old = load_json(examples_directory() / "indicator.json")
    now = deepcopy(old)
    now["revision"] = "A2"
    return dict(previous=old, current=now, options={
        "need": "R1=RP-R0603-1K", "separate": {"J1": "接线区另列手焊"}})


def reseal(d):
    # Model a fresh, internally consistent export, not a broken checksum.
    d["source"]["checks_sha256"] = fingerprint({k: d[k] for k in CHECK_KEYS})
    for key in ("pcbNet", "schNet"):
        d["source"][key + "_sha256"] = fingerprint(d[key])
    for key in ("pnp", "ipc"):
        d["source"][key + "_sha256"] = sha(d[key].encode())


def rename_connector(d):
    # Simulate a removed J1 and a new connector named J2.
    for key in ("pcbNet", "schNet"):
        next(x for x in d[key] if x["ref"] == "J1")["ref"] = "J2"
    for key in ("pnp", "ipc"):
        d[key] = d[key].replace("J1", "J2")
    reseal(d)


class BaselineTest(unittest.TestCase):
    def test_old_only_ratline_is_visible_even_after_the_fix(self):
        job = pair()
        job["previous"]["ratlines"] = 1
        reseal(job["previous"])
        out = review(job)
        self.assertEqual(out["delta"]["before"]["integrity"], "consistent")
        self.assertEqual(out["delta"]["changes"], [])
        self.assertEqual(out["trial"]["current"]["status"], "hold")
        self.assertEqual(out["status"], "block")
        self.assertIn("ratlines", out["delta"]["followup"]["no_longer_seen"])
        self.assertIn("基准版 A1", handoff(out))
        self.assertIn("1 条飞线", handoff(out))
        self.assertEqual(verify_record(job, out), out["review_id"])

    def test_net_block_only_on_old_schematic_is_not_just_a_note(self):
        job = pair()
        doc = job["previous"]
        next(v for v in doc["schNet"] if v["ref"] == "R1")["pins"]["1"] = "GND"
        reseal(doc)
        r = review(job)
        self.assertEqual(r["delta"]["net"]["status"], "match")
        self.assertEqual(r["nets"]["status"], "match")
        self.assertEqual(r["status"], "block")
        self.assertTrue(any(i["key"].startswith("revision:base:nets:") and
                            i["status"] == "block" for i in r["items"]))
        self.assertIn("基准版 A1", handoff(r))

    def test_new_and_removed_connectors_do_not_exclude_other_designators(self):
        job = pair()
        rename_connector(job["current"])
        job["options"]["separate"]["J2"] = "新版接线区单独装配"
        job["order"] = load_json(examples_directory() / "order.json")
        job["order"].pop("scans")
        out = review(job)
        self.assertEqual(out["trial"]["previous"]["separate"], ["J1"])
        self.assertEqual(out["trial"]["current"]["separate"], ["J2"])
        self.assertTrue(out["trial"]["previous_plan"]["ok"])
        self.assertEqual(out["delta"]["order"]["matched"][0]["job"], "I")
        self.assertFalse(any(i["key"].startswith("separate:") for i in out["items"]))
        self.assertEqual(out["delta"]["changes"][0]["kind"], "remove")

    def test_previous_unassigned_handwork_holds_trial(self):
        job = pair()
        rename_connector(job["current"])
        job["options"]["separate"] = {"J2": "新版手焊"}
        out = review(job)
        self.assertEqual(out["trial"]["current"]["status"], "hold")
        self.assertIn("revision:base:parts:J1", [x["key"] for x in out["items"]])
        self.assertIn("基准版 A1", handoff(out))

    def test_unrecognized_reference_still_blocks(self):
        job = pair()
        for ref in ("J3", "R1"):
            with self.subTest(ref=ref):
                job["options"]["separate"] = {"J1": "手工", ref: "不应静默跳过"}
                out = review(job)
                self.assertEqual(out["status"], "block")
                self.assertEqual(out["trial"]["current"]["status"], "hold")
                keys = [i["key"] for i in out["items"]]
                self.assertIn("separate:" + ref, keys)
                self.assertEqual(len(keys), len(set(keys)))

    def test_explicit_distinct_notes_apply_to_one_version_only(self):
        job = pair()
        rename_connector(job["current"])
        job["options"].update(separate={"J2": "新版接头手焊"}, previous_separate={"J1": "上版压接"})
        out = review(job)
        self.assertTrue(out["trial"]["previous_plan"]["ok"])
        self.assertIn("上版压接", handoff(out))
        job["options"]["previous_separate"]["J2"] = "上版并无这个位号"
        out = review(job)
        self.assertEqual(out["status"], "block")
        self.assertEqual(out["trial"]["previous"]["status"], "hold")
        with self.assertRaises(ValueError):
            review({"current": job["current"], "options": job["options"]})


if __name__ == "__main__":
    unittest.main()
