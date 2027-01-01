"""Exercise the local companion without a real user's board, ports or model."""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
import classroom as ui

VERSION = json.loads((ROOT.parent / "extension/extension.json").read_text("utf8"))[
    "version"
]
WINDOW = {
    "sessionId": "sid_A",
    "title": "D:/example/EDU-06",
    "headless": False,
    "status": "alive",
}


def record(stage):
    return json.loads(
        (ROOT / "acceptance/hands_on/6" / (stage + ".json")).read_text("utf8")
    )


class ClassroomTests(unittest.TestCase):
    def app(self, *actions):
        it = iter(actions)
        return ui.Classroom(None, lambda q, c: next(it), VERSION, "test")

    def test_course_and_download(self):
        app = self.app("PLANE")
        with patch("classroom.available", side_effect=AssertionError("editor")):
            r = app.handle({"action": "recommend", "question": "想检查整片铜的作用"})
            self.assertEqual(r["suggestion"]["layers"], 4)
            self.assertFalse(r["liveCheck"])
            self.assertEqual(app.handle({"action": "about"})["version"], VERSION)
            for count in [False, True, 3, [], {}, None, "2"]:
                with self.assertRaises(ValueError):
                    app.handle({"action": "task", "layers": count})

    def test_reject_chosen_sid_and_expire_old_selection(self):
        app = self.app("READ_PCB")
        with patch("classroom.available", return_value=[WINDOW]):
            a = app.handle({"action": "sessions"})["sessions"][0]
            self.assertNotIn("D:/example", a["label"])
            app.handle({"action": "sessions"})
            for token in [a["key"], "sid_A", "--help", None]:
                with self.assertRaises(ValueError):
                    app.handle(
                        dict(
                            action="read",
                            selection=token,
                            layers=6,
                            question="读这道题",
                        )
                    )
        self.assertFalse(app.prior)

    def test_require_live_window_with_matching_title(self):
        app = self.app("READ_PCB")
        with patch(
            "classroom.available",
            side_effect=[[WINDOW], [dict(WINDOW, title="another")]],
        ):
            k = app.handle({"action": "sessions"})["sessions"][0]["key"]
            with self.assertRaisesRegex(ValueError, "会话已变更"):
                app.handle(
                    dict(action="read", selection=k, layers=6, question="看一下作业")
                )
        self.assertFalse(app.prior)

    def test_open_only_visible_sessions(self):
        with patch("classroom.subprocess.run") as run:
            result = run.return_value
            result.returncode = 0
            result.stdout = json.dumps(
                {
                    "ok": True,
                    "value": [
                        WINDOW,
                        dict(WINDOW, status="closed"),
                        dict(WINDOW, headless=True),
                    ],
                }
            ).encode()
            self.assertEqual(ui.available("cli"), [WINDOW])

    def test_real_records_used_only_as_explicit_fixtures(self):
        app = self.app(
            "READ_PCB",
            "MOVE_LAYER",
            "WHY",
            "READ_PCB",
            "COMPARE",
            "READ_PCB",
            "COMPARE",
        )
        with (
            patch("classroom.available", return_value=[WINDOW]) as listing,
            patch("classroom.tutor.reader") as reader,
        ):

            def read(question):
                k = app.handle({"action": "sessions"})["sessions"][0]["key"]
                return app.handle(
                    dict(action="read", selection=k, layers=6, question=question)
                )

            reader.return_value.side_effect = [
                record(stage)
                for stage in ["wrong-layer", "after", "after", "reopened", "reopened"]
            ]
            a = read("为什么这次错了？")
            self.assertEqual(a["decision"], "MOVE_LAYER")
            self.assertEqual(read("再检查一下")["decision"], "REOPEN")
            listing.return_value = [dict(WINDOW, sessionId="sid_B")]
            self.assertEqual(read("刚重新打开，帮我确认")["decision"], "REVIEW_OK")
            app.handle({"action": "restart", "layers": 6})
            self.assertFalse(app.prior)
            self.assertEqual(reader.return_value.call_count, 5)


if __name__ == "__main__":
    unittest.main()
