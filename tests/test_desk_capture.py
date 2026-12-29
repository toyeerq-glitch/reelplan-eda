"""Offline tests of the CLI boundary and shipped, independently readable evidence."""

import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from reelplan import eda
from reelplan.desk import capture
from reelplan.files import dump_json, fingerprint, load_json, sha, write_json


ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "hardware/indicator/Indicator.eprj3"
TABLES = ROOT / "examples/boards"
SAMPLES = ROOT / "examples/desk"


def encoded(raw):
    return base64.b64encode(raw).decode("ascii")


class CaptureBoundary(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.original = eda.working_copy(BOARD, self.home / "测试 目录")
        (self.original.parent / "private.txt").write_text("do not copy")
        self.out = self.home / "snapshots/test.json"
        self.calls = []
        self.origin = "cli"
        self.closed = False
        self.ready = True
        self.change = False
        self.confirm_close = True
        raw_net = {"components": {"local-id": {"props": {"Designator": "R1", "Value": "1kΩ"},
                                              "pinInfoMap": {"1": {"net": "GND"}, "2": {"net": ""}}}}}
        net = encoded(dump_json(raw_net).encode())
        self.bom = (TABLES / "indicator/BOM.csv").read_bytes().decode("utf-16").replace("\n", "\r\r\n")
        self.pnp = (TABLES / "indicator/PickAndPlace.tsv").read_bytes()
        self.data = {**capture._targets(self.original), "runtime": "4.1.140", "ready": True,
                     "schNet": net, "pcbNet": net, "bom": encoded(self.bom.encode("utf-16")),
                     "pnp": encoded(self.pnp), "ipc": encoded(b"P  VER   IPC-D-356A\n999\n"),
                     "schDrc": [{"type": "warn", "rule": "RULE", "primitives": [
                         {"sheet": "page-id", "primitiveId": "local-id", "name": "R1"}]}],
                     "pcbDrc": [], "ratlines": 2}
        for fake in (patch.object(eda, "_call", side_effect=self.client),
                     patch.object(eda, "executable", return_value="local-eda")):
            fake.start()
            self.addCleanup(fake.stop)

    def client(self, cli, *args):
        self.calls.append(args)
        if args[0] == "open":
            self.assertEqual(("--headless", "--mode", "offline"), args[3:])
            self.copy = Path(args[2])
            self.assertNotEqual(self.copy, self.original)
            self.assertEqual(eda.project_hash(self.original), eda.project_hash(self.copy))
            self.assertFalse((self.copy.parent / "private.txt").exists())
            self.record = dict(sessionId="mine", headless=True, path=str(self.copy), mode="OFFLINE")
            return self.record
        if args[:2] == ("session", "list"):
            status = "closed" if self.closed and self.confirm_close else "alive"
            return [dict(sessionId="other", origin="user", path=str(self.original)),
                    dict(**self.record, origin=self.origin, status=status)]
        if args[:2] == ("session", "close"):
            self.assertEqual(("session", "close", "--session", "mine", "--destroy"), args)
            self.closed = True
            return {"status": "closed"}
        if args[0] == "doctor":
            return {"connected": True, "versionMatch": True, "bridgeVersion": "4.1.140.test"}
        self.assertEqual(("invoke", "--session", "mine"), args[:3])
        params = json.loads(args[args.index("--args") + 1])
        self.assertEqual(self.copy, Path(params.pop("projectPath")))
        self.assertEqual(capture._targets(self.copy), params)
        if "--code" in args:
            return self.ready
        self.assertEqual(capture.SCRIPT, Path(args[args.index("--code-file") + 1]))
        if self.change:
            self.original.write_bytes(self.original.read_bytes() + b"\n")
        return self.data

    def take(self):
        return capture.capture(self.original, self.out, board="RP-I", revision="A1")

    def test_private_copy_original_eols_and_hashes(self):
        doc = self.take()
        self.assertEqual(doc, load_json(self.out))
        self.assertTrue(self.closed)
        self.assertFalse(self.copy.exists())
        self.assertEqual(self.bom, doc["bom"])
        self.assertEqual(self.pnp.decode("utf-16"), doc["pnp"])
        self.assertEqual(sha(self.pnp), doc["source"]["pnp_raw_sha256"])
        self.assertEqual(sha(self.bom.encode()), doc["source"]["bom_sha256"])
        self.assertEqual(eda.project_hash(self.original), doc["source"]["project_sha256"])
        self.assertEqual({"1": "GND", "2": ""}, doc["pcbNet"][0]["pins"])
        self.assertEqual(2, doc["ratlines"])
        self.assertEqual([{"name": "R1"}], doc["schDrc"][0]["primitives"])
        self.assertNotIn("local-id", dump_json(doc))
        self.assertNotIn("测试 目录", dump_json(doc))
        with self.assertRaisesRegex(ValueError, "已存在"):
            self.take()
        self.assertEqual(1, sum(args[0] == "open" for args in self.calls))

    def test_ambiguity_and_inconsistent_board_are_rejected_before_open(self):
        manifest = load_json(self.original)
        for key in ("boards", "pcbs", "schematics"):
            with self.subTest(key=key):
                invalid = load_json(BOARD)
                invalid["profile"][key]["more"] = {"uuid": "more"}
                write_json(self.original, invalid)
                with self.assertRaisesRegex(ValueError, "唯一"):
                    self.take()
        next(iter(manifest["profile"]["schematics"].values()))["board"] = "other"
        write_json(self.original, manifest)
        with self.assertRaisesRegex(ValueError, "同一块板"):
            self.take()
        self.assertFalse(self.calls)

    def test_no_output_in_project(self):
        self.out = self.original.parent / "data.json"
        with self.assertRaisesRegex(ValueError, "目录之外"):
            self.take()
        self.assertFalse(self.calls)

    def test_orphan_sheet_and_incomplete_local_files(self):
        document = load_json(self.original)
        pages = document["profile"]["sheets"]
        pages["extra"] = {"uuid": "extra", "schematic_uuid": "other"}
        write_json(self.original, document)
        with self.assertRaisesRegex(ValueError, "图页归属"):
            self.take()
        pages["extra"]["schematic_uuid"] = next(iter(document["profile"]["schematics"]))
        write_json(self.original, document)
        with self.assertRaisesRegex(ValueError, "文件数量"):
            self.take()
        self.assertFalse(self.calls)

    def test_unowned_session_never_invoked_or_closed(self):
        self.origin = "user"
        with self.assertRaisesRegex(RuntimeError, "不属于"):
            self.take()
        self.assertFalse(self.closed)
        self.assertFalse(any(args[0] == "invoke" for args in self.calls))

    def test_readiness_timeout_still_closes_owned_session(self):
        self.ready = False
        with self.assertRaisesRegex(RuntimeError, "未就绪"):
            self.take()
        self.assertTrue(self.closed)
        self.assertFalse(self.out.exists())

    def test_wrong_target_closes_before_rejecting(self):
        self.data["schematic"] = "other"
        with self.assertRaisesRegex(RuntimeError, "不匹配"):
            self.take()
        self.assertTrue(self.closed)
        self.assertFalse(self.out.exists())

    def test_close_must_be_confirmed(self):
        self.confirm_close = False
        with self.assertRaisesRegex(RuntimeError, "会话状态"):
            self.take()
        self.assertTrue(self.closed)
        self.assertFalse(self.out.exists())

    def test_original_changed_during_export(self):
        self.change = True
        with self.assertRaisesRegex(RuntimeError, "原工程发生变化"):
            self.take()
        self.assertTrue(self.closed)
        self.assertFalse(self.out.exists())

    def test_invalid_client_payload_does_not_become_clean_evidence(self):
        for field, value in (("schDrc", False), ("pcbDrc", None), ("ratlines", True),
                             ("ratlines", -1), ("bom", "not base64"), ("ipc", encoded(b"truncated")),
                             ("ipc", encoded(b"P  VER   IPC-D-356A\n319123999")),
                             ("pcbNet", encoded(b'{"components":{}}'))):
            with self.subTest(field=field, value=value), patch.dict(self.data, {field: value}):
                with self.assertRaises(ValueError):
                    capture._snapshot(self.data, "test", "0" * 64, "I", "1")
        with self.assertRaisesRegex(ValueError, "键重复"):
            capture._netlist(b'{"components":{"a":{"pinInfoMap":{"1":{},"1":{}}}}}')


class RealCaptures(unittest.TestCase):
    def test_indicator_replay_changes_one_supplier_part(self):
        first = load_json(SAMPLES / "indicator.json")
        changed = load_json(SAMPLES / "indicator-a2.json")
        self.assertEqual(("RP-I", "A1", "RP-I", "A2"),
                         (first["board"], first["revision"], changed["board"], changed["revision"]))
        self.assertEqual(first["pnp"], changed["pnp"])
        self.assertEqual(first["source"]["pnp_raw_sha256"], changed["source"]["pnp_raw_sha256"])
        for key in ("schNet", "pcbNet"):
            expected = {row["ref"]: row for row in first[key]}
            self.assertEqual("RP-R0603-1K", expected["R1"]["part"])
            expected["R1"] = dict(expected["R1"], part="RP-R0603-1K-ALT")
            self.assertEqual(expected, {row["ref"]: row for row in changed[key]})

        def without_time(doc):
            return [line for line in doc["ipc"].splitlines()
                    if not line.startswith(("C  Date:", "C  Time:"))]

        self.assertEqual(without_time(first), without_time(changed))

    def test_readings_and_digests(self):
        for sample, pins, nets in (("airlight", 37, 10), ("indicator", 14, 6),
                                   ("sensor", 13, 4), ("indicator-a2", 14, 6)):
            with self.subTest(sample=sample):
                doc = load_json(SAMPLES / (sample + ".json"))
                src = doc["source"]
                self.assertEqual(capture.SCHEMA, doc["schema"])
                self.assertIs(src["original_unchanged"], True)
                self.assertIs(src["session_closed"], True)
                self.assertEqual("OFFLINE", src["mode"])
                self.assertEqual(0, doc["ratlines"])
                self.assertEqual([], doc["pcbDrc"])
                self.assertEqual(doc["schNet"], doc["pcbNet"])
                values = [v for row in doc["schNet"] for v in row["pins"].values()]
                self.assertEqual((pins, nets), (len(values), len(set(values))))
                for key in ("bom", "pnp", "ipc"):
                    self.assertEqual(sha(doc[key].encode()), src[key + "_sha256"])
                for key in ("schNet", "pcbNet"):
                    self.assertEqual(fingerprint(doc[key]), src[key + "_sha256"])
                checks = {key: doc[key] for key in ("schDrc", "pcbDrc", "ratlines")}
                self.assertEqual(fingerprint(checks), src["checks_sha256"])
                if sample in ("indicator", "sensor"):
                    original = ROOT / "hardware" / sample / (sample.title() + ".eprj3")
                    self.assertEqual(eda.project_hash(original), src["project_sha256"])
                if sample != "airlight":
                    folder = TABLES / ("alt" if sample == "indicator-a2" else sample)
                    for key, filename in (("bom", "BOM.csv"), ("pnp", "PickAndPlace.tsv")):
                        expected = (folder / filename).read_bytes()
                        self.assertEqual(sha(expected), src[key + "_raw_sha256"])
                        self.assertEqual(expected.decode("utf-16"), doc[key])
