"""Deterministic tests for the boundary between an MCP caller and the editor."""
from __future__ import annotations

from pathlib import Path
import json
import tempfile
import time
import unittest
from unittest.mock import patch

import lesson_bridge as bridge
import pair


class BridgeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "binding.json"
        self.stage = "before"
        self.calls = []
        self.desk = bridge.Desk(self.file, "not-used", self.read)
        self.bind()

    def read(self, cli, session, lesson):
        self.calls.append((session, lesson))
        return bridge.examples(lesson, self.stage)

    def bind(self, n=6, session="first", **overrides):
        data = dict(document=bridge.examples(n, "before")["document"],
                    version=bridge.VERSION, lesson=n, session=session,
                    expires=int(time.time()) + 300)
        self.file.write_text(json.dumps({**data, **overrides}), "utf8")

    def run_tool(self, op, expect, n=6, **params):
        row = self.desk.execute("edgedesk_" + op, {"lesson": n, **params})
        self.assertEqual(row["status"], expect)
        self.assertTrue(row["trainingOnly"])
        self.assertFalse(any(row[k] for k in ("releaseAuthorized", "hardwareTested", "designWritten")))
        return row

    def test_wrong_layer_and_double_read(self):
        self.run_tool("check", "ROUTE")
        self.stage = "wrong-layer"
        row = self.run_tool("compare", "MOVE_LAYER")
        self.assertEqual(row["changes"]["routeLayers"], {"from": [3], "to": [1, 3]})
        self.assertEqual(row["evidence"]["ratlines"], 0)
        self.assertEqual(row["evidence"]["drcGroups"], 0)
        self.stage = "after"
        row = self.run_tool("compare", "REOPEN")
        self.assertEqual(row["freshReads"], 2)
        self.assertEqual(len(self.calls), 4)
        self.run_tool("recheck", "SAME_SESSION")
        self.bind(session="second")
        self.stage = "reopened"
        self.run_tool("recheck", "REVIEW_OK")
        self.assertEqual(len(self.calls), 8)

    def test_no_read_without_authorization(self):
        self.run_tool("compare", "MISSING_BASELINE")
        self.run_tool("check", "LESSON_MISMATCH", 2)
        self.bind(expires=int(time.time()) - 1)
        self.run_tool("check", "EXPIRED")
        self.bind(expires=int(time.time()) + 7200)
        self.run_tool("check", "EXPIRED")
        self.bind(session="--unexpected")
        self.run_tool("check", "UNPAIRED")
        self.file.unlink()
        self.run_tool("check", "UNPAIRED")
        self.assertFalse(self.calls)

    def test_reject_untrusted_parameters(self):
        for params in ({"session": "x"}, {"path": "x"}, {"feedback": "write"},
                       {"code": "text"}, {"lesson": False}, {"lesson": 6.0}):
            self.assertEqual(self.desk.execute("edgedesk_check", {"lesson": 6, **params})
                             ["status"], "INVALID_INPUT")
        for stage in ("../after", "other", False, {}, []):
            self.run_tool("replay", "INVALID_INPUT", stage=stage)
        self.assertFalse(self.calls)

    def test_replay_never_establishes_a_baseline(self):
        self.run_tool("replay", "SAMPLE_MATCH", stage="after")
        self.run_tool("recheck", "MISSING_BASELINE")
        self.run_tool("compare", "MISSING_BASELINE")
        self.assertFalse(self.calls)

    def test_no_spoiler(self):
        self.stage = "wrong-layer"
        row = self.run_tool("check", "HINT", feedback="hint")
        self.assertNotIn("evidence", row)
        self.assertNotRegex(row["message"], "L3|第三层|MOVE_LAYER")

    def test_switch_new_board(self):
        self.stage = "after"
        self.run_tool("check", "REOPEN")
        self.bind(document="f" * 64, session="second")
        self.run_tool("recheck", "SWITCHED")
        self.run_tool("compare", "SWITCHED")
        self.assertEqual(len(self.calls), 2)
        self.run_tool("check", "SWITCHED")

    def test_modified_after_reopening(self):
        self.stage = "after"
        self.run_tool("check", "REOPEN")
        self.stage = "wrong-layer"
        self.bind(session="second")
        self.run_tool("recheck", "CHANGED")

    def test_unstable_snapshot_and_rebound(self):
        self.stage = "after"
        def unstable(*args):
            row = self.read(*args)
            if len(self.calls) > 1:
                row["snapshot"] = "c" * 64
            return row
        self.desk.reader = unstable
        self.run_tool("check", "UNSTABLE")
        self.run_tool("recheck", "MISSING_BASELINE")

        def switched(*args):
            self.bind(session="other")
            return self.read(*args)
        self.desk.reader = switched
        self.run_tool("check", "REBOUND")
        self.assertIsNone(self.desk.last)

    def test_bad_record_or_cli_failure(self):
        row = self.read("mock", "mock", 6)
        row["stack"]["rightCopy"] = False
        self.desk.reader = lambda *_: row
        self.run_tool("check", "INVALID_RECORD")

        def fail(*args):
            raise RuntimeError("not-for-the-model")
        self.desk.reader = fail
        self.assertNotIn("not-for-the-model", str(self.run_tool("check", "UNAVAILABLE")))

    def test_picker_only_shows_visible_alive(self):
        one = dict(status="alive", headless=False, sessionId="one", title="ABC\nDEF")
        self.assertEqual(pair.visible([None, one, {**one, "status": "closed"},
                                       {**one, "headless": True}, {**one, "sessionId": "!"}]), [one])
        self.assertEqual(pair.title(one), "ABCDEF")
        response = json.dumps({"ok": True, "value": [one]}).encode()
        with patch("pair.subprocess.run") as command, patch("pair.save_pair") as save, \
                patch("builtins.print"):
            command.return_value.stdout = response
            self.assertEqual(pair.choose("cli", self.file, lambda _: ""), 1)
            save.assert_not_called()
            inp = iter(("1", "4"))
            self.assertEqual(pair.choose("cli", self.file, lambda _: next(inp)), 0)
            save.assert_called_once_with(self.file, "cli", "one", 4)


if __name__ == "__main__":
    unittest.main()
