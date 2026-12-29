import copy
import unittest
from pathlib import Path

from reelplan.desk.review import review, handoff
from reelplan.files import dump_json, load_json, fingerprint
from reelplan.workflow import calculate

EX = Path(__file__).resolve().parents[1] / "examples"


def inputs():
    def get(what):
        return load_json(EX / "desk" / (what + ".json"))
    return dict(current=get("indicator-a2"), previous=get("indicator"), order=get("order"),
                options=dict(need="R1=RP-R0603-1K", separate={"J1": "手工装配"}))


def bind_scans(order):
    order["scans"].update(problem_sha256=fingerprint(order["problem"]),
                          plan_sha256=fingerprint(order["plan"]))


class OrderTest(unittest.TestCase):
    def test_old_steps_and_scan_regeneration(self):
        old, status = calculate(EX / "boards/batch.json", scans=EX / "boards/scans.json")
        self.assertEqual(status, 0)
        order = inputs()["order"]
        self.assertEqual(order, {k: old[k] for k in ("problem", "plan", "scans")})
        r = review({"sample": "change"})
        trace = r["delta"]["order"]
        self.assertTrue(trace["replay"]["ok"])
        self.assertTrue(trace["demo"])
        self.assertEqual(trace["matched"], [dict(job="I", side="Top", step=2,
                                                 quantity=10, refs=["R1"], scans=["I-01", "I-02"])])
        self.assertEqual(trace["other_jobs"], ["S"])
        self.assertEqual(trace["missing_feeders"], ["RP-R0603-1K-ALT"])
        self.assertEqual(trace["binding"], "unbound")
        rows = trace["trace"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["slot"], 3)
        self.assertEqual(rows[0]["targets"], {"R1": "RP-R0603-1K-ALT"})
        self.assertEqual(rows[0]["peers"], ["R2"])
        self.assertEqual([h["overall"] for h in rows[0]["history"]], ["blocked", "passed"])
        self.assertEqual([h["observed"] for h in rows[0]["history"]], [["R-10K"], ["R-1K"]])
        self.assertIn("旧记录 I-01", handoff(r))
        self.assertIn("同槽未改位号 · R2", handoff(r))

    def test_two_machines_never_silently_mixed(self):
        out = review({"sample": "change", "options": {"slots": 7, "quantity": 30}})
        self.assertEqual(out["trial"]["current"]["status"], "optimal")
        self.assertEqual(out["trial"]["current"]["demand"]["RP-R0603-1K-ALT"], 30)
        self.assertEqual(out["delta"]["order"]["slots"], 4)
        self.assertEqual(out["delta"]["order"]["matched"][0]["quantity"], 10)
        out = review({"sample": "change", "options": {"separate": {}}})
        self.assertEqual(out["trial"]["current"]["status"], "hold")
        self.assertNotIn("order", out["delta"])
        self.assertIn("order_hold", out["delta"])

    def test_custom_order_and_binding(self):
        r = inputs()
        data = r["order"]
        checks = data["scans"]
        bind_scans(data)
        expected = review(r)
        self.assertEqual(expected["delta"]["order"]["binding"], "paired")
        self.assertFalse(expected["delta"]["order"]["demo"])
        self.assertEqual(expected, review({**r, "order": {k: dump_json(v) for k, v in data.items()}}))
        checks["plan_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "校验失败"):
            review(r)
        data.pop("scans")
        trace = review(r)["delta"]["order"]
        self.assertEqual(trace["binding"], "none")
        self.assertEqual(trace["trace"][0]["history"], [])

    def test_no_change(self):
        r = inputs()
        bind_scans(r["order"])
        r["current"] = copy.deepcopy(r["previous"])
        out = review(r)
        self.assertEqual(out["delta"]["order"]["trace"], [])
        self.assertNotIn("revision:orders", {x["key"] for x in out["items"]})

    def test_refuse_cross_batch_and_invalid_evidence(self):
        for edit in ("job", "quantity", "bom", "code", "coords", "action", "omit", "placements"):
            with self.subTest(edit=edit):
                data = inputs()
                target = data["order"]["problem"]["jobs"][0]
                if edit == "job":
                    target["revision"] = "B1"
                elif edit == "quantity":
                    target["quantity"] = 9
                elif edit == "bom":
                    target["sources"]["bom"]["sha256"] = "0" * 64
                elif edit == "code":
                    data["previous"]["source"]["bom_raw_sha256"] = "0" * 64
                elif edit == "coords":
                    target["placements"][0]["x_mm"] += 0.5
                elif edit == "action":
                    data["order"]["plan"]["steps"][0]["load"].clear()
                elif edit == "omit":
                    del data["previous"]
                elif edit == "placements":
                    del target["placements"]
                # Keep this check about the job and the source, not a missing scan digest.
                bind_scans(data["order"])
                with self.assertRaises(ValueError):
                    review(data)

    def test_absence_is_not_digest_consistency(self):
        for omit in ("ipc", "schNet", "ratlines"):
            d = inputs()
            bind_scans(d["order"])
            old = d["current"]
            old.pop(omit)
            old["source"].pop(omit + "_sha256", None)
            self.assertEqual(review({"current": old})["meta"]["integrity"], "mismatch")
            with self.assertRaises(ValueError):
                review(d)
        d = inputs()["current"]
        d["schNet"] = None
        with self.assertRaisesRegex(ValueError, "schNet"):
            review({"current": d})
