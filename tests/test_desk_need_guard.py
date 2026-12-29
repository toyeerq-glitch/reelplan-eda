"""Regression cases for mixed customer instructions and delivery boundaries."""

import unittest

from reelplan.desk.requirements import requirements
from reelplan.desk.review import AIR, review


class TestNeedGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = review({"sample": "airlight"})["rows"]

    def facts(self, text, boundary="unspecified"):
        return {f["key"]: f for f in requirements(self.rows, text, boundary)}

    def test_split_scope_conflicts_are_blocking(self):
        for text, chosen in (
            ("Type-C 充电，必须板载", "external"),
            ("Type-C 充电，必须板载且防水", "external"),
            ("要求板载；Type-C 接口", "external"),
            ("充电\n务必采用外置模块", "onboard"),
            ("锂电池供电。只能外置", "onboard"),
            ("电源接口，必须板载", "external"),
            ("必须外置，必须板载，Type-C 充电", "unspecified"),
        ):
            with self.subTest(text=text):
                power = self.facts(text, chosen)["need:power"]
                self.assertEqual(power["status"], "block")
                self.assertIn("冲突", power["title"])

    def test_split_scope_without_form_selection(self):
        onboard = self.facts("Type-C 充电，必须板载")["need:power"]
        self.assertEqual(onboard["status"], "block")
        self.assertIn("缺少板载依据", onboard["title"])
        external = self.facts("充电，要求外置")["need:power"]
        self.assertEqual(external["status"], "ask")
        self.assertIn("外置模块", external["title"])

    def test_uncovered_terms_stay_visible_alongside_a_valid_lock(self):
        for phrase in ("需要电源接口", "需要电源", "需要供电", "需要接口",
                       "必须板载", "必须外置", "需要单节", "需要电路"):
            for sep in ("，", " "):
                with self.subTest(phrase=phrase, sep=sep):
                    text = "R1=RP-R0603-1K" + sep + phrase
                    result = review({"sample": "indicator", "options": {"need": text}})
                    self.assertEqual(result["status"], "ask")
                    facts = {f["key"]: f for f in result["items"]}
                    self.assertEqual(facts["need:lock:R1"]["status"], "seen")
                    self.assertIn(phrase, facts["need:rest"]["detail"])

    def test_do_not_attach_unrelated_scope_to_the_charger(self):
        for text in ("Type-C 充电，LED 必须板载", "Type-C 充电，天线，必须板载",
                     "Type-C 充电，必须板载风扇", "Type-C 充电，必须板载吗？",
                     "Type-C 充电，板载或外置", "Type-C 充电，无需板载",
                     "Type-C 充电，必须板载？"):
            with self.subTest(text=text):
                facts = self.facts(text, "external")
                self.assertEqual(facts["need:power"]["status"], "ask")
                self.assertEqual(facts["need:rest"]["status"], "ask")

    def test_negations_and_questions_are_not_positive_requirements(self):
        for text in ("无 555", "勿用 555", "555？", "R1=C25804?", "555 可以吗",
                     "是否采用 555", "no充电", "Type-C 充电不必板载", "Type-C 充电非必须板载"):
            with self.subTest(text=text):
                self.assertEqual(list(self.facts(text)), ["need:rest"])

    def test_retain_unknown_conditions_without_inflating_the_standard_example(self):
        self.assertEqual(list(self.facts(AIR)), ["need:power", "need:timer", "need:light"])
        facts = self.facts("555 需要电源接口，Type-C 充电必须板载且防水", "external")
        self.assertEqual(facts["need:power"]["status"], "block")
        self.assertIn("防水", facts["need:rest"]["detail"])
        self.assertIn("电源接口", facts["need:rest"]["detail"])


if __name__ == "__main__":
    unittest.main()
