"""Local-only application and self-contained report exports. Python 3.10+."""

import base64
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..files import dump_json, parse_json
from .assistant import MODELS, payload, propose
from .review import handoff, review, EXAMPLES
from .snapshot import LIMIT
from . import localdraft
from . import picker

WEB = Path(__file__).resolve().parent / "web"
ASSETS = {"index.html", "desk.js", "desk.css", "pcb.png", "schematic.png", "logo.svg"}
MAX_POST = LIMIT * 3


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _load(name):
    return (WEB / name).read_text(encoding="utf-8")


def _inline_data(value):
    return (_json(value).replace("&", "\\u0026").replace("<", "\\u003c")
            .replace(">", "\\u003e").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def _document(view):
    # Keep the original representation. Browsers serialize 0.0 as 0, which
    # would otherwise invalidate the digest on a downloaded report.
    return {"json": dump_json(view), "handoff": handoff(view)}


def site(records):
    """Static review of a real run. Never suggests a live check or AI call happened."""
    page = _load("index.html")
    page = page.replace('<link rel="stylesheet" href="desk.css">', "<style>" + _load("desk.css") + "</style>")
    for image in ("pcb.png", "schematic.png", "logo.svg"):
        mime = "image/svg+xml" if image.endswith(".svg") else "image/png"
        uri = f"data:{mime};base64," + base64.b64encode((WEB / image).read_bytes()).decode("ascii")
        page = page.replace(f'"{image}"', f'"{uri}"')
    script = _load("desk.js")
    if "</script" in script.lower():
        raise ValueError("脚本不能安全嵌入")
    saved = {"records": [_document(v) for v in records],
             "geometry": parse_json(_load("airlight-map.json"))}
    page = page.replace('<script src="desk.js" defer></script>',
                        '<script type="application/json" id="saved">' + _inline_data(saved) +
                        "</script><script>" + script + "</script>")
    if 'id="saved"' not in page:
        raise ValueError("未找到报告插入位置")
    return page


def render_kit():
    return site([review({"sample": code}) for code in EXAMPLES])


def call(route, data, runtime=None):
    if not isinstance(data, dict):
        raise ValueError("请求格式不正确")
    if route == "/api/review":
        r = review(data)
        return _document(r)
    if route not in ("/api/model-preview", "/api/model", "/api/export"):
        raise ValueError("此路径不可用")
    r = review(data.get("request"))
    if data.get("review_id") != r["review_id"]:
        raise ValueError("输入已变化，请重新核对并确认预览")
    if route == "/api/export":
        return {"html": site([r])}
    model = data.get("model")
    if model == localdraft.LOCAL:
        if not runtime:
            raise ValueError("本机没有配置模型")
        if route == "/api/model-preview":
            return {"local": True, "name": runtime[1].name, "rows": localdraft.inputs(r)}
        if data.get("confirm") is not True or data.get("key"):
            raise ValueError("本地模型不接收密钥，请确认生成请求")
        return localdraft.run(r, runtime)
    if route == "/api/model-preview":
        return payload(r, model)
    if data.get("confirm") is not True:
        raise ValueError("尚未确认发送匿名问题")
    return propose(r, model, data.get("key"))


class _LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # A traceback could contain project inputs or a transport exception.
        pass


class _Handler(BaseHTTPRequestHandler):
    server_version = "ReelPlanDesk"
    sys_version = ""

    def log_message(self, format, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def _ok(self):
        authority = f"127.0.0.1:{self.server.server_port}"
        return (self.headers.get_all("Host") == [authority] and
                (self.command == "GET" or (self.headers.get_all("Origin") == ["http://" + authority] and
                              self.headers.get_all("X-ReelPlan-Desk") == ["1"] and
                              len(self.headers.get_all("Content-Type") or []) == 1 and
                              self.headers.get_content_type() == "application/json" and
                              self.headers.get("Transfer-Encoding") is None and
                              len(self.headers.get_all("Content-Length") or []) == 1)))

    def _send(self, status, body, mime="application/json; charset=utf-8"):
        raw = body if isinstance(body, bytes) else _json(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; "
                         "style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; "
                         "base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if not self._ok():
            return self._send(403, {"error": "只允许本机访问"})
        path = self.path.split("?", 1)[0]
        if path == "/api/index":
            rt = self.server.runtime
            return self._send(200, {"samples": {k: v[0] for k, v in EXAMPLES.items()},
                                    "models": MODELS, "local": rt[1].name if rt else None,
                                    "picker": self.server.picker,
                                    "geometry": parse_json(_load("airlight-map.json"))})
        filename = "index.html" if path == "/" else path[1:]
        if filename not in ASSETS:
            return self._send(404, {"error": "找不到页面"})
        mime = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}
        return self._send(200, (WEB / filename).read_bytes(), mime[Path(filename).suffix])

    def do_POST(self):
        if not self._ok():
            return self._send(403, {"error": "仅接受本机同源请求"})
        selecting = self.path == "/api/capture" and self.server.picker
        if not selecting and self.path not in ("/api/review", "/api/export", "/api/model", "/api/model-preview"):
            return self._send(404, {"error": "未提供此接口"})
        try:
            n = int(self.headers["Content-Length"])
            if not 0 < n <= MAX_POST:
                return self._send(413, {"error": "输入过大，请拆分工程"})
            raw = self.rfile.read(n)
            if len(raw) != n:
                raise ValueError("输入未传输完整")
            body = parse_json(raw)
            response = picker.pick(body) if selecting else call(self.path, body, self.server.runtime)
        except (TypeError, OverflowError, RecursionError, LookupError, AttributeError, UnicodeError):
            return self._send(400, {"error": "资料结构异常或编码无效，请检查文件"})
        except ValueError as exc:
            # Raw keys, client bodies, third-party responses and request details stay private.
            if self.path == "/api/model":
                return self._send(400, {"error": "模型请求失败或回复未通过校验。请检查密钥、模型与网络，原始追问已保留。"})
            return self._send(400, {"error": str(exc)[:260]})
        except Exception:
            return self._send(500, {"error": "本次操作未完成，原工程未被修改"})
        return self._send(200, response)


def make_server(port=0, runtime=None, enable_picker=False):
    server = _LocalServer(("127.0.0.1", port), _Handler)
    server.runtime = runtime
    server.picker = enable_picker
    return server


def serve(port=0, open_browser=True, runtime=None, enable_picker=False):
    with make_server(port, runtime, enable_picker) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"换线尺 · 工程核对台   {url}", flush=True)
        print("只在本机运行。按 Ctrl+C 或关闭这个窗口停止服务。", flush=True)
        if open_browser:
            threading.Timer(0.25, webbrowser.open, args=(url,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
