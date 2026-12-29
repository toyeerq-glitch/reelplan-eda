"""A clean revision diff must never conceal missing or conflicting reel scans."""

import unittest
from pathlib import Path

from reelplan.desk.review import handoff, review, verify_record
from reelplan.files import fingerprint, load_json


def request(*, paired=True, changed=False):
    folder = Path(__file__).resolve().parents[1] / "examples" / "desk"
    order = load_json(folder / "order.json")
    if paired:
        order["scans"].update(problem_sha256=fingerprint(order["problem"]),
                              plan_sha256=fingerprint(order["plan"]))
    current = "indicator-a2.json" if changed else "indicator.json"
    return dict(current=load_json(folder / current), previous=load_json(folder / "indicator.json"),
                order=order, options=dict(need="R2=RP-R0603-1K", separate={"J1": "单列手焊"}))


def issues(result):
    return {x["key"]: x for x in result["items"] if x["key"].startswith("revision:scan:")}


class OrderGuardTest(unittest.TestCase):
    def test_unbound_rejected_even_if_same_data_as_built_in(self):
        for changed in (True, False):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "绑定"):
                review(request(paired=False, changed=changed))
        out = review({"sample": "change"})
        self.assertEqual(out["delta"]["order"]["binding"], "unbound")
        self.assertFalse(issues(out))

    def test_same_revision_wrong_reel_cannot_disappear(self):
        data = request()
        data["order"]["scans"]["checks"].pop()  # I-01 is still wrong, no I-02.
        out = review(data)
        self.assertEqual(out["delta"]["order"]["trace"], [])
        self.assertEqual(out["status"], "block")
        item = issues(out)["revision:scan:I"]
        self.assertEqual(item["status"], "block")
        self.assertEqual(item["refs"], ["R1", "R2"])
        self.assertIn("I-01", item["detail"])
        self.assertIn("第 3 槽", item["detail"])
        self.assertIn("料号不符", handoff(out))
        self.assertEqual(verify_record(data, out), out["review_id"])

    def test_missing_required_slot_does_not_inherit_earlier_scan(self):
        data = request()
        del data["order"]["scans"]["checks"][-1]["readings"][2]
        out = review(data)
        self.assertEqual(out["status"], "ask")
        item = issues(out)["revision:scan:I"]
        self.assertEqual(item["status"], "ask")
        self.assertEqual(item["refs"], ["R1", "R2"])
        self.assertIn("I-02", item["detail"])
        self.assertIn("漏扫", item["detail"])

    def test_unscanned_job_or_no_file_requires_confirmation(self):
        for omitted in (True, False):
            with self.subTest(omitted=omitted):
                data = request()
                if omitted:
                    data["order"].pop("scans")
                else:
                    data["order"]["scans"]["checks"] = data["order"]["scans"]["checks"][:1]
                out = review(data)
                self.assertEqual(out["status"], "ask")
                self.assertEqual(out["delta"]["order"]["binding"], "none" if omitted else "paired")
                self.assertEqual(list(issues(out)), ["revision:scan:I"])
                self.assertEqual(issues(out)["revision:scan:I"]["status"], "ask")

    def test_rescan_supersedes_an_error_and_other_jobs_are_outside_scope(self):
        data = request()
        rounds = data["order"]["scans"]["checks"]
        rounds[0]["readings"][0]["code"] = "bad"
        for _ in range(2):
            out = review(data)
            self.assertFalse(issues(out))
            self.assertEqual(out["status"], "record")
            self.assertEqual(out["delta"]["order"]["matched"][0]["scans"], ["I-01", "I-02"])
            rounds.pop(0)  # S first fails, then has no scan at all.

    def test_revision_and_unrelated_slot_error_are_reported_together(self):
        data = request(changed=True)
        data["order"]["scans"]["checks"][-1]["readings"][-1]["code"] = "bad"
        out = review(data)
        self.assertIn("revision:orders", {x["key"] for x in out["items"]})
        item = issues(out)["revision:scan:I"]
        self.assertEqual(item["status"], "block")
        self.assertEqual(item["refs"], ["D1"])
        self.assertIn("第 4 槽", item["detail"])
        self.assertEqual(out["delta"]["order"]["trace"][0]["targets"], {"R1": "RP-R0603-1K-ALT"})

    def test_user_provided_partial_binding_still_rejected(self):
        data = request()
        data["order"]["scans"].pop("problem_sha256")
        with self.assertRaisesRegex(ValueError, "同时绑定"):
            review(data)
