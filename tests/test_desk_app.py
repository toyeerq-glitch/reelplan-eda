"""Local transport, report fidelity, and privacy tests. No vendor account is needed."""

import http.client
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from reelplan.desk import app, assistant, localdraft, picker
from reelplan.desk.__main__ import main
from reelplan.desk.review import handoff, review, verify_record
from reelplan.files import dump_json, load_json, parse_json

DATA = Path(__file__).resolve().parents[1] / "examples" / "desk"


def pack(report, **kwargs):
    return dict(request={"sample": report["sample"], "options": report["options"]},
                review_id=report["review_id"], model="deepseek-flash", **kwargs)


def questions():
    return [{"id": f"Q{i}", "ask": question} for i, question in enumerate((
        "请问充电部分需要集成在本板吗？", "灯光的验收标准和实测结果能提供吗？",
        "能否提供装配工序及对应的清单？", "能否提供图纸提示的复核意见？"), 1)]


class DeskAppTest(unittest.TestCase):
    def setUp(self):
        self.view = review({"sample": "airlight"})

    def test_anonymize_before_preview_or_call(self):
        posted = review({"sample": "airlight", "options": {
            "need": "客户甲定制的扩展板，含 Type-C 和充电接口，R1=PRIVATE-ITEM",
            "boundary": "external", "evidence": "内部采购单号VERY-PRIVATE"}})
        data = pack(posted)
        body = app.call("/api/model-preview", data)
        payload = dump_json(body)
        incoming = json.loads(body["messages"][1]["content"])
        self.assertTrue(incoming)
        self.assertEqual(incoming, assistant.request_rows(posted)[0])
        for row in incoming:
            self.assertEqual(set(row), {"id", "role", "priority", "topic", "terms"})
            self.assertIn(row["role"], assistant.ROLES)
            self.assertIn(row["topic"], [v[0] for v in assistant.TOPICS.values()])
        for word in ("客户甲", "扩展板", "VERY-PRIVATE", "PRIVATE-ITEM", "U1", "C124375",
                     "VLOAD", "ATTRMATCHCODE", posted["review_id"], posted["meta"]["project"]):
            self.assertNotIn(word, payload)

    def test_confirm_and_id_required(self):
        args = pack(self.view)
        with patch.object(assistant, "_post") as http:
            app.call("/api/model-preview", args)
            with self.assertRaises(ValueError):
                app.call("/api/model", args)
            with self.assertRaises(ValueError):
                app.call("/api/model", {**args, "confirm": 1})
            with self.assertRaises(ValueError):
                app.call("/api/model", {**args, "confirm": True, "review_id": "old"})
            with self.assertRaises(ValueError):
                app.call("/api/model-preview", {**args, "model": "custom-server"})
            http.assert_not_called()
            http.return_value = dump_json({"questions": questions()})
            answer = app.call("/api/model", {**args, "confirm": True, "key": "fake-test-key"})
            http.assert_called_once()
            self.assertEqual(http.call_args.args[0], app.call("/api/model-preview", args))
            self.assertNotIn("fake-test-key", dump_json(answer))
            self.assertEqual(len(answer["draft"]), 4)
            self.assertEqual(answer["draft"][0]["keys"], ["need:power"])
            self.assertEqual(review(args["request"]), self.view)

    def test_reject_incomplete_irrelevant_and_unsafe_drafts(self):
        for value in ("请确认具体需要哪些资料？", "充电模块可以直接上电了吗？", "充电已经验证可以放行吗？",
                      "是否用指定充电控制器X1？", "请确认充电需求", "充电？", "<script>问句</script>"):
            q = questions()
            q[0]["ask"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                assistant.validate_draft(self.view, dump_json({"questions": q}))
        q = questions()
        for group in (q[1:], q + [q[0]], [], q + [dict(id="Q99", ask="多出条目")],
                      [dict(q[0], guess=12)] + q[1:]):
            with self.assertRaises(ValueError):
                assistant.validate_draft(self.view, dump_json({"questions": group}))
        with self.assertRaises(ValueError):
            assistant.validate_draft(self.view, '{"questions":[],"questions":[]}')

    def test_one_row_many_edges(self):
        v = review({"sample": "mismatch"})
        rows, lookup = assistant.request_rows(v)
        ids = [i for i in lookup.values() if i["kind"] == "net"]
        self.assertEqual(len(ids), 1)
        self.assertEqual(len(ids[0]["keys"]), 5)
        self.assertEqual(sorted(k for q in lookup.values() for k in q["keys"]),
                         sorted(i["key"] for i in v["items"] if i["status"] != "seen"))
        self.assertEqual(len(rows), 7)
        self.assertEqual(next(x for x in rows if x["id"] == ids[0]["id"])["priority"], "优先处理")
        with self.assertRaises(ValueError):
            assistant.payload(review({"sample": "sensor"}), "deepseek-flash")

    def test_fixed_tls_host_no_http_redirect(self):
        key = "synthetic-value-only"
        with patch("http.client.HTTPSConnection") as https:
            conn = https.return_value
            resp = conn.getresponse.return_value
            for status in (302, 401, 402, 429, 503):
                resp.status = status
                with self.assertRaises(ValueError) as raised:
                    assistant._post({}, key)
                self.assertNotIn(key, str(raised.exception))
            self.assertEqual(conn.request.call_count, 5)
            self.assertEqual(conn.close.call_count, 5)
            self.assertEqual(https.call_args.args[0], "api.deepseek.com")
            self.assertEqual(conn.request.call_args.args[:2], ("POST", "/chat/completions"))
            resp.status = 200
            resp.read.return_value = b'{"choices":[{"finish_reason":"length"}]}'
            with self.assertRaises(ValueError):
                assistant._post({}, key)

    def test_local_requires_explicit_runtime_and_human_confirmation(self):
        args = {**pack(self.view), "model": "local-gguf"}
        runtime = (Path("llama-completion"), Path("test.gguf"))
        v = app.call("/api/model-preview", args, runtime)
        self.assertEqual(v["name"], "test.gguf")
        self.assertEqual(len(v["rows"]), 4)
        with patch.object(localdraft, "run") as run:
            for req, rt in [(args, runtime), (dict(args, confirm=True, key="absent"), runtime),
                            (dict(args, confirm=True), None)]:
                with self.assertRaises(ValueError):
                    app.call("/api/model", req, rt)
            run.assert_not_called()

    def test_serialization_and_static_page(self):
        request = {"sample": "airlight", "options": {"need": "</script><script>alert(72)</script>\u2028\n"}}
        view = review(request)
        result = app.call("/api/review", request)
        self.assertEqual(verify_record(request, parse_json(result["json"])), view["review_id"])
        html = app.call("/api/export", dict(request=request, review_id=view["review_id"]))["html"]
        self.assertNotIn("<script>alert(72)", html)
        self.assertNotIn('<script src=', html)
        parsed = parse_json(re.search(r'id="saved">([^<]+)</script>', html).group(1))
        self.assertEqual(parsed["records"][0], result)
        self.assertEqual(result["handoff"], handoff(view))
        self.assertEqual(len(parsed["records"]), 1)

    def test_cli_does_not_overwrite_and_rechecks(self):
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            out = Path(tmp) / "输出"
            args = ["check", "--sample", "change", "--out", str(out)]
            self.assertEqual(main(args), 3)
            check = ["verify", "--sample", "change", "--report", str(out / "review.json")]
            self.assertEqual(main(check), 0)
            self.assertEqual(main(check + ["--slots", "6"]), 2)
            self.assertEqual(main(args), 2)
            self.assertEqual(main(["showcase", "--out", str(out / "index.html")]), 2)


class LocalTransportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.make_server()
        cls.worker = Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join(3)

    def request(self, path, body=None, **headers):
        host, port = self.server.server_address
        self.assertEqual(host, "127.0.0.1")
        client = http.client.HTTPConnection(host, port, timeout=4)
        origin = f"http://{host}:{port}"
        expected = {"Content-Type": "application/json", "X-ReelPlan-Desk": "1", "Origin": origin}
        try:
            raw = None if body is None else dump_json(body).encode()
            client.request("GET" if raw is None else "POST", path, raw, {**expected, **headers})
            reply = client.getresponse()
            self.assertEqual(reply.getheader("Cache-Control"), "no-store")
            self.assertEqual(reply.getheader("X-Frame-Options"), "DENY")
            self.assertIsNone(reply.getheader("Access-Control-Allow-Origin"))
            return reply.status, reply.read()
        finally:
            client.close()

    def test_http_guards(self):
        for name in ("/", "/desk.js", "/desk.css", "/api/index", "/pcb.png", "/schematic.png"):
            self.assertEqual(self.request(name)[0], 200)
        for name in ("/../setup.py", "/capture.js", "/api/index/anything"):
            self.assertEqual(self.request(name)[0], 404)
        for headers in ({"Origin": "https://example.org"}, {"Host": "example.org"},
                        {"Content-Type": "text/plain"}, {"X-ReelPlan-Desk": ""}):
            self.assertEqual(self.request("/api/review", {"sample": "change"}, **headers)[0], 403)
        status, data = self.request("/api/review", {"sample": "airlight"})
        self.assertEqual(status, 200)
        self.assertEqual(parse_json(parse_json(data)["json"])["meta"]["board"], "Airlight555")

    def test_credential_not_reflected(self):
        token = "test-value-never-reflect"
        q = pack(review({"sample": "airlight"}), confirm=True, key=token)
        with patch.object(assistant, "_post", side_effect=ValueError(token)):
            status, body = self.request("/api/model", q)
        self.assertEqual(status, 400)
        self.assertNotIn(token, body.decode("utf8"))
        self.assertIn("原始追问已保留", body.decode("utf8"))

    def test_client_never_selects_local_paths(self):
        fields = {"board": "I", "revision": "A1"}
        with patch.object(picker, "_choose") as choose:
            self.assertEqual(self.request("/api/capture", fields)[0], 404)
            with self.assertRaises(ValueError):
                picker.pick({**fields, "file": "Indicator.eprj3"})
            choose.assert_not_called()
            choose.return_value = Path("digitally-selected.eprj3")

            def choose_copy(project, output, *, board, revision):
                self.assertEqual(board, "I")
                self.assertEqual(revision, "A1")
                output.write_bytes((DATA / "indicator.json").read_bytes())

            with patch.object(picker, "capture", side_effect=choose_copy):
                selected = picker.pick(fields)
            self.assertEqual(parse_json(selected["snapshot"]), load_json(DATA / "indicator.json"))
