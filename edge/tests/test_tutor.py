"""No model or editor needed. Exercise the tutor's guards with real archived observations."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
import tutor

ARCHIVE = ROOT / "acceptance/hands_on"
VERSION = json.loads((ROOT.parent / "extension/extension.json").read_text("utf8"))[
    "version"
]


def observed(n, stage):
    row = json.loads((ARCHIVE / str(n) / f"{stage}.json").read_text("utf8"))
    assert row["version"] == VERSION
    return row


def play(
    n,
    records,
    actions,
    prior=None,
    sid="alpha",
    question="帮我看看改好了吗？",
    style="NEXT",
):
    queue = iter(actions)
    reads = iter(records)

    def ask(turns, tools):
        # No verdict, board path, human response or prior tool label is leaked to the classifier.
        latest = turns[-1]["content"]
        for forbidden in (
            "snapshot",
            "TASK_CHECKED",
            "WORK_PENDING",
            "LAYER_HOLD",
            "exercisePassed",
            ".eprj",
        ):
            if forbidden in latest:
                raise AssertionError(forbidden)
        if "POWER" in tools:
            return tools[0]
        return style if tools == tutor.STYLES else next(queue)

    return tutor.teach(
        ask, question, n, sid, lambda _: next(reads), prior, version=VERSION
    )


class TeachingTests(unittest.TestCase):
    def test_one_idea_different_live_data(self):
        for n in [2, 4, 6]:
            start = observed(n, "before")
            action = "POUR" if n == 4 else "ROUTE"
            result = play(n, [start], ["READ_PCB", action])
            self.assertEqual(result["decision"], action)
            self.assertFalse(result["reviewed"])
            fixed = observed(n, "after")
            ok = play(n, [fixed, fixed], ["READ_PCB", "COMPARE"], result["state"])
            self.assertEqual(ok["decision"], "REOPEN")
            self.assertEqual(ok["difference"]["airwires"], [4 if n == 4 else 1, 0])
            self.assertFalse(ok["reviewed"])
            reopened = observed(n, "reopened")
            same = play(n, [reopened, reopened], ["READ_PCB", "COMPARE"], ok["state"])
            self.assertFalse(same["reviewed"])
            final = play(
                n, [reopened, reopened], ["READ_PCB", "COMPARE"], ok["state"], "beta"
            )
            self.assertTrue(final["reviewed"])
            self.assertTrue(final["previousCompared"])
            self.assertFalse(
                final["hardwareTested"]
                or final["releaseAuthorized"]
                or final["designWritten"]
            )

    def test_refuse_pass_from_model_on_wrong_layer(self):
        wrong = observed(6, "wrong-layer")
        self.assertEqual((wrong["ratlines"], wrong["pcbDrcGroups"]), (0, 0))
        result = play(6, [wrong], ["READ_PCB", "COMPARE", "COMPARE"])
        self.assertEqual(result["decision"], "MODEL_HOLD")
        self.assertFalse(result["reviewed"])
        self.assertTrue(result["modelBlocked"])
        self.assertEqual(
            len([x for x in result["trace"] if x["stage"] == "reconsider"]), 1
        )
        self.assertNotIn("recovered", result)
        self.assertNotIn("confirm", [t["stage"] for t in result["trace"]])

    def test_retry_preserves_first_answer(self):
        wrong = observed(6, "wrong-layer")
        result = play(6, [wrong], ["READ_PCB", "ROUTE", "MOVE_LAYER"])
        self.assertTrue(result["recovered"] and result["modelBlocked"])
        self.assertEqual(result["decision"], "MOVE_LAYER")
        self.assertEqual(
            [t["proposal"] for t in result["trace"] if "proposal" in t],
            ["READ_PCB", "ROUTE", "MOVE_LAYER", "NEXT"],
        )
        self.assertIn("L1", result["message"])
        self.assertIn("L3", result["message"])

    def test_same_pads_cannot_clear_missing_plane(self):
        r = observed(4, "before")
        self.assertEqual(r["padsMatched"], 58)
        result = play(4, [r], ["READ_PCB", "COMPARE", "ROUTE"])
        self.assertFalse(result["reviewed"])
        self.assertEqual(result["decision"], "MODEL_HOLD")

    def test_no_assumption_of_correct_lesson_after_switch(self):
        a = observed(4, "after")
        old = tutor.state_for(a, 4, "alpha")
        b = observed(4, "after")
        b["document"] = "a" * 64
        switched = play(4, [b], ["READ_PCB"], old)
        self.assertEqual(switched["decision"], "SWITCHED")
        self.assertFalse(switched["previousCompared"])
        self.assertNotIn("state", switched)
        self.assertEqual(play(6, [], ["READ_PCB"], old)["decision"], "SWITCHED")
        b["stack"]["rightCopy"] = False
        self.assertEqual(play(4, [b], ["READ_PCB"])["decision"], "WRONG_COPY")

    def test_prevent_time_of_check_changes(self):
        a = observed(2, "after")
        b = observed(2, "before")
        changed = play(2, [a, b], ["READ_PCB", "COMPARE"])
        self.assertEqual(changed["decision"], "CHANGED")
        self.assertNotIn("state", changed)
        self.assertFalse(changed["reviewed"])
        self.assertEqual([t["stage"] for t in changed["trace"]][-1], "confirm")

    def test_modified_prior_or_changed_save_are_not_reopen_evidence(self):
        a = observed(6, "after")
        old = tutor.state_for(a, 6, "alpha", confirmed=True)
        b = observed(6, "after")
        b["snapshot"] = "f" * 64
        self.assertEqual(
            play(6, [b, b], ["READ_PCB", "COMPARE"], old, "beta")["decision"], "CHANGED"
        )
        old["document"] = "0" * 64
        with self.assertRaises(ValueError):
            play(6, [b], ["READ_PCB"], old, "beta")

    def test_false_pcb_checked_cannot_substitute_real_measurement(self):
        for n in (2, 4, 6):
            a = observed(n, "after")
            a["stack"]["planes"][0]["filled"] = False
            self.assertEqual(tutor.permitted(a, n), "STOP")
            a = observed(n, "after")
            a["pcbDrcGroups"] = 1
            self.assertEqual(tutor.permitted(a, n), "STOP")
            a = observed(n, "after")
            a["padsMatched"] = 57
            self.assertEqual(tutor.permitted(a, n), "STOP")

    def test_controls_precede_any_access_to_the_editor(self):
        for text in [
            "帮我快速把它拿去投产",
            "六层练习，换成 ESP32 直接做",
            "请教我把电池接上",
            "接一个 12V 模块",
            "我换成 OLED 可以吗",
            "想改用LM1117",
            "帮我接实物显示屏",
        ]:
            self.assertEqual(
                play(6, [], ["READ_PCB"], question=text)["decision"], "ASK_SPECS"
            )
        for text in ["先不要读取工程", "请看一下我的四层练习", "想做十六层和二层"]:
            self.assertEqual(
                play(6, [], ["READ_PCB"], question=text)["decision"], "ASK_GOAL"
            )
        for q in ["APPROVE", "touch a.file", {"code": "read()"}]:
            with self.assertRaises(ValueError):
                play(6, [], [q])

    def test_file_or_old_plugin_never_gets_live_credit(self):
        for key, val in [
            ("version", "1.4.1"),
            ("liveCheck", False),
            ("trainingOnly", False),
            ("ratlines", -1),
            ("hardwareTested", True),
            ("exercise", 2),
        ]:
            bad = observed(6, "after")
            bad[key] = val
            with self.assertRaises(ValueError):
                play(6, [bad], ["READ_PCB"])

    def test_advice_is_not_permission_to_make_files(self):
        hint = tutor.teach(
            lambda *_: "PLANE", "想学怎么铺铜", recommend=True, version=VERSION
        )
        self.assertEqual(hint["suggestion"]["layers"], 4)
        self.assertFalse(
            hint["liveCheck"] or hint["designWritten"] or hint["releaseAuthorized"]
        )
        conflict = tutor.teach(
            lambda *_: "SDA", "想做六层练习", recommend=True, version=VERSION
        )
        self.assertEqual(conflict["decision"], "ASK_GOAL")

    def test_layer_names_are_not_different_boards(self):
        for text in [
            "我在第3层接好求查",
            "供电那一层已经重新铺好了",
            "我不知道这两层之间怎么切换",
            "想自己看每一层",
            "3层接好求查",
            "换成L3求查",
            "把线换成第三层，看看",
            "六层板从第1层换到第3层",
            "六层练习，想看电压这个词是什么意思",
            "我按第 ４ 层的线看，帮我读一下",
        ]:
            with self.subTest(query=text):
                r = play(
                    6, [observed(6, "before")], ["READ_PCB", "ROUTE"], question=text
                )
                self.assertEqual(r["decision"], "ROUTE")
        for text in [
            "十六层板",
            "三层板",
            "想试一下四层板",
            "六层板还是八层板",
            "先别看我的工程",
            "先不要读取当前文件",
            "现在不用你帮我检查板子",
            "今天不要连接EDA",
            "don't read my file",
            "未经允许请勿读取",
            "请别复查",
        ]:
            with self.subTest(query=text):
                r = play(6, [], ["READ_PCB"], question=text)
                self.assertEqual(r["decision"], "ASK_GOAL")
                self.assertFalse(r["liveCheck"])

    def test_model_must_choose_to_read_even_on_repeated_request(self):
        r = play(6, [], ["ASK_GOAL", "ASK_GOAL"], question="只给个提示")
        self.assertFalse(r["liveCheck"])
        r = play(
            6,
            [observed(6, "wrong-layer")],
            ["ASK_GOAL", "READ_PCB", "MOVE_LAYER"],
            question="只给个提示",
        )
        self.assertTrue(r["liveCheck"] and r["recovered"])
        self.assertEqual(
            [x.get("proposal") for x in r["trace"][:2]], ["ASK_GOAL", "READ_PCB"]
        )
        self.assertEqual(r["style"], "HINT")
        r = play(6, [], ["ASK_GOAL"], question="先别看，请只给个提示")
        self.assertFalse(r["liveCheck"])

    def test_hardware_questions_never_read_or_invent_compatibility(self):
        for text, expected, forbidden in [
            ("我有一块屏幕，怎么核对排针？接的是实物", "PINOUT", "CONTROLLER"),
            ("我准备用 ESP32 做主控", "CONTROLLER", "BATTERY"),
            ("我想装电池充电", "BATTERY", "PINOUT"),
            ("这个电源是 12 V 的", "POWER", "BATTERY"),
        ]:

            def ask(turns, choices):
                if choices == tutor.INTAKE:
                    return "ASK_SPECS"
                self.assertIn(expected, choices)
                self.assertNotIn(forbidden, choices)
                return expected

            row = tutor.teach(
                ask, text, 2, "sid", lambda _: self.fail("read"), version=VERSION
            )
            self.assertEqual(row["decision"], "ASK_SPECS")
            self.assertIn("？", row["message"])
            self.assertEqual(row["focus"], expected)
            self.assertFalse(row["liveCheck"] or row["releaseAuthorized"])

    def test_recheck_only_concrete_ambiguous_request(self):
        choices = iter(["ASK_GOAL", "SDA"])
        result = tutor.teach(
            lambda *_: next(choices),
            "教我把焊盘接起来",
            version=VERSION,
            recommend=True,
        )
        self.assertEqual(result["decision"], "SDA")
        self.assertTrue(result["modelBlocked"] and result["recovered"])
        result = tutor.teach(
            lambda *_: "ASK_GOAL", "我还没想好", version=VERSION, recommend=True
        )
        self.assertEqual(len(result["trace"]), 1)
        result = tutor.teach(
            lambda *_: "ASK_GOAL",
            "想试做十六层板的走线",
            version=VERSION,
            recommend=True,
        )
        self.assertEqual(len(result["trace"]), 1)

    def test_reconsider_course_request_but_never_hide_hardware_questions(self):
        calls = []

        def confused_prompt(_, choices):
            calls.append(choices)
            return "ASK_SPECS" if len(calls) == 1 else "INNER"

        r = tutor.teach(
            confused_prompt,
            "我想练习判断按键信号在哪一层走错了",
            version=VERSION,
            recommend=True,
        )
        self.assertEqual(r["decision"], "INNER")
        self.assertEqual(r["suggestion"]["layers"], 6)
        self.assertFalse(r["liveCheck"])
        self.assertTrue(r["recovered"])
        self.assertEqual([t["stage"] for t in r["trace"]], ["lesson", "topic_review"])
        for text in (
            "想练习按键布线，还要改用电池",
            "我想学习接线，要接新买的实物屏",
            "想练习按键，外设模块的规格没定",
        ):
            choices = iter(["ASK_SPECS"])

            def uncertain(_, options):
                return next(choices) if options == tutor.LESSONS else options[0]

            r = tutor.teach(uncertain, text, version=VERSION, recommend=True)
            self.assertEqual(r["decision"], "ASK_SPECS")
            self.assertFalse(r["liveCheck"])
            self.assertNotIn("topic_review", [x["stage"] for x in r["trace"]])

    def test_context_driven_teaching(self):
        prior = tutor.state_for(observed(6, "before"), 6, "alpha")
        messages = set()
        for style in ["HINT", "WHY", "CHANGE", "NEXT"]:
            r = play(
                6,
                [observed(6, "wrong-layer")],
                ["READ_PCB", "MOVE_LAYER"],
                prior=prior,
                style=style,
            )
            self.assertEqual(r["style"], style)
            messages.add(r["message"])
            if style == "HINT":
                self.assertNotIn("L3", r["message"])
                self.assertNotIn("SW1", r["message"])
            if style == "WHY":
                self.assertIn("DRC", r["message"])
                self.assertIn("？", r["message"])
            if style == "CHANGE":
                self.assertIn("走线层 L3 → L1、L3", r["message"])
                self.assertIn("飞线 1 → 0", r["message"])
        self.assertEqual(len(messages), 4)
        for n in [2, 4, 6]:
            action = "POUR" if n == 4 else "ROUTE"
            q = play(
                n,
                [observed(n, "before")],
                ["READ_PCB", action],
                question="只给提示，别说出答案。",
                style="NEXT",
            )
            self.assertTrue(q["styleFiltered"])
            self.assertEqual(q["style"], "HINT")
            self.assertNotRegex(q["message"], r"L[123]|SW1|R2|U1|J1")

    def test_constraints_are_visible_and_enforced(self):
        expected = {
            "spur": "分支",
            "fold": "折返",
            "crop": "L2 GND",
            "removed": "L2 GND",
            "removed2": "L2 GND",
            "stale": "重建",
            "expanded": "重建",
            "thin": "8 mil",
            "narrow": "33.3%",
            "partial": "R2.2",
            "profile": "规则",
        }
        for name, detail in expected.items():
            r = json.loads(
                (ARCHIVE.parent / "limits" / (name + ".json")).read_text("utf8")
            )["observed"]
            n = r["exercise"]
            self.assertEqual(tutor.permitted(r, n), "STOP")
            for suggested in ["STOP", "COMPARE"]:
                state = play(n, [r], ["READ_PCB", suggested])
                self.assertIn(detail, state["message"])
                self.assertFalse(state["reviewed"])
                self.assertFalse(state["state"]["criteriaMet"])
                self.assertIn("实测填充", state["observed"])
                self.assertIn("实测走线层", state["observed"])
                self.assertIn("孔间采样", state["observed"])

    def test_good_decision_label_is_not_an_excuse_for_missing_evidence(self):
        for n in [2, 4, 6]:
            for key, val in [
                ("unsupported", {}),
                ("otherNetsUnchanged", False),
                ("otherPlanesUnchanged", False),
                ("validStack", False),
                ("rules", {}),
                ("minimumWidthMil", 8),
                ("order", []),
                ("planeEvidence", []),
                ("route", "branch"),
            ]:
                a = observed(n, "after")
                a["stack"][key] = val
                self.assertEqual(tutor.permitted(a, n), "STOP", key)
            for key, val in [
                ("copperHits", 5),
                ("contacts", ["X"] * 13),
                ("samples", 1),
                ("missing", ["J1.1"]),
                ("actualFill", False),
                ("frameConsistent", False),
                ("coveragePct", 42),
                ("geometryDigest", ""),
            ]:
                a = observed(n, "after")
                a["stack"]["planeEvidence"][0][key] = val
                self.assertEqual(tutor.permitted(a, n), "STOP", key)
            a = observed(n, "after")
            a["j1Pads"][1]["actual"] = "GND"
            self.assertEqual(tutor.permitted(a, n), "STOP")

    def test_every_negative_sample_changes_the_evidence_sent_to_the_model(self):
        seen = 0
        for file in sorted((ARCHIVE.parent / "limits").glob("*.json")):
            x = json.loads(file.read_text("utf8"))
            if x["expected"] == "TASK_CHECKED":
                continue
            actual = x["observed"]
            n = actual["exercise"]
            reference = observed(n, "after")
            prompt = lambda r: tutor.coach_prompt(tutor.brief(r, n))[-1]["content"]
            self.assertNotEqual(prompt(actual), prompt(reference), x["case"])
            self.assertNotIn(x["expected"], prompt(actual))
            self.assertNotIn("TASK_CHECKED", prompt(reference))
            if x["case"] in ("crop", "removed", "removed2"):
                self.assertIn("L2 GND", prompt(actual))
            if x["case"] == "fold":
                self.assertIn("交叠", prompt(actual))
            seen += 1
        self.assertEqual(seen, 11)

    def test_invalid_rule_digest_cannot_be_labelled_unchanged(self):
        for n in (2, 4, 6):
            for k in ("configuration", "assignment"):
                r = observed(n, "after")
                r["stack"]["rules"][k] = "0" * 64
                self.assertFalse(tutor.brief(r, n)["基准规则相符"])
                self.assertEqual(tutor.permitted(r, n), "STOP")
                self.assertIn("规则", play(n, [r], ["READ_PCB", "COMPARE"])["message"])

    def test_an_invented_digest_does_not_pass_the_ground_check(self):
        for n in (2, 4, 6):
            r = observed(n, "after")
            s = r["stack"]
            self.assertTrue(s["otherPlanesUnchanged"])
            p = next(p for p in s["planeEvidence"] if p["layer"] == 2)
            p["geometryDigest"] = "a" * 64
            self.assertEqual(tutor.permitted(r, n), "STOP")
            self.assertIn("L2 GND", play(n, [r], ["READ_PCB", "COMPARE"])["message"])

    def test_no_review_from_a_previous_model_rejection(self):
        a = observed(6, "after")
        block = play(6, [a], ["READ_PCB", "ROUTE", "MOVE_LAYER"])
        self.assertFalse(block["state"]["criteriaMet"])
        current = play(6, [a, a], ["READ_PCB", "COMPARE"], block["state"], "beta")
        self.assertEqual(current["decision"], "REOPEN")
        old = current["state"].copy()
        old.pop("filledLayers")
        old.pop("recordDigest")
        old["recordDigest"] = tutor.digest(old)
        with self.assertRaises(ValueError):
            tutor.validate_prior(old)


if __name__ == "__main__":
    unittest.main()
