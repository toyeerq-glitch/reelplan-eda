"""A temporary loopback classroom for the packaged EdgeDesk tutor.

Only explicit selection can trigger a live read. The web app cannot supply
commands, paths or arbitrary sessions. The browser keeps no persistent history.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import tutor

HERE = Path(__file__).resolve().parent
LOCAL = "127.0.0.1"
SID = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}\Z")
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def available(cli):
    if not cli:
        raise ValueError("找不到 lceda-pro。请先打开专业版并检查官方 CLI。")
    r = subprocess.run(
        [cli, "session", "list"], timeout=20, capture_output=True, creationflags=FLAGS
    )
    data = json.loads(r.stdout.decode("utf-8-sig"))
    if (
        r.returncode
        or data.get("ok") is not True
        or type(data.get("value")) is not list
    ):
        raise ValueError("读不到会话列表，请确认嘉立创 EDA 专业版已打开。")
    return [
        s
        for s in data["value"]
        if s.get("status") == "alive" and s.get("headless") is False
    ]


def prepare_task(n, version):
    """Return an untouched assignment as a download. No calls to the editor."""
    if type(n) is not int or n not in tutor.LESSON:
        raise ValueError("请先选练习。")
    node = shutil.which("node")
    if not node:
        raise ValueError("请安装 Node.js 20.17+，或从插件的 PCB 实训页面领题。")
    with tempfile.TemporaryDirectory(prefix="edgedesk-edu-") as tmp:
        out = Path(tmp) / "task"
        subprocess.run(
            [node, tutor.BIN / "agent.cjs", "--task", str(n), "--out", out],
            capture_output=True,
            timeout=60,
            creationflags=FLAGS,
            check=True,
        )
        log = tutor.load(out / "result.json", 1_000_000)
        lesson = log["lesson"]
        p = out / lesson["filename"]
        if not (
            p.resolve().parent == out.resolve()
            and p.suffix == ".epro2"
            and f"EDU-0{n}" in p.name
            and log["status"] == "WORK_PENDING"
            and log["version"] == version
            and tutor.file_sha(p) == lesson["archive"]
        ):
            raise ValueError("练习包未通过校验，请使用原始 Skill。")
        return p.read_bytes()


def describe(s):
    sid = str(s.get("sessionId", ""))
    if not SID.fullmatch(sid):
        raise ValueError("无效的会话编号。")
    # A short title is displayed on this computer only. No title reaches the model.
    label = str(s.get("title") or s.get("path") or "专业版窗口")
    leaf = re.split(r"[\\/]", label.strip())[-1][:70] or "专业版窗口"
    return sid, leaf + " · " + sid[-6:]


class Classroom:
    def __init__(self, cli, ask, version, model):
        self.cli = cli
        self.ask = ask
        self.version = version
        self.model = model
        self.prior = {}
        self.choices = {}
        self.last = time.monotonic()
        self.closing = False
        self.lock = threading.Lock()

    def handle(self, body):
        if type(body) is not dict or type(body.get("action")) is not str:
            raise ValueError("请求无效。")
        self.last = time.monotonic()
        action = body["action"]
        n = body.get("layers")
        if action == "about":
            return {"version": self.version, "model": self.model}
        if action == "finish":
            self.closing = True
            return {"stopped": True}
        if action == "sessions":
            self.choices.clear()
            sessions = []
            for s in available(self.cli):
                sid, label = describe(s)
                key = secrets.token_urlsafe(12)
                self.choices[key] = (sid, label)
                sessions.append(dict(key=key, label=label))
            return {"sessions": sessions}
        q = body.get("question")
        if action == "recommend":
            return tutor.teach(self.ask, q, version=self.version, recommend=True)
        if type(n) is not int or n not in tutor.LESSON:
            raise ValueError("请选择二、四或六层练习。")
        if action == "task":
            return prepare_task(n, self.version)
        if action == "restart":
            self.prior.pop(n, None)
            return {"reset": n}
        if (
            action != "read"
            or type(body.get("selection")) is not str
            or body["selection"] not in self.choices
        ):
            raise ValueError("请刷新并亲自选中当前练习的窗口。")
        prior = self.prior.get(n)
        sid, label = self.choices[body["selection"]]
        read = tutor.reader(self.cli, sid, self.version)

        def checked_read(count):
            if (sid, label) not in [describe(s) for s in available(self.cli)]:
                self.choices.clear()
                raise ValueError("选中的会话已变更，请刷新窗口列表，重新选择。")
            return read(count)

        result = tutor.teach(
            self.ask, q, n, sid, checked_read, prior, version=self.version
        )
        if result.get("decision") == "CHANGED":
            self.prior.pop(n, None)
        elif "state" in result:
            self.prior[n] = result["state"]
        return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, data, mime="application/json; charset=utf-8"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def own_host(self):
        return (
            self.headers.get("Host") == self.server.host
            and self.client_address[0] == LOCAL
        )

    def do_GET(self):
        if not self.own_host() or self.path != "/":
            return self.reply(404, {})
        self.reply(
            200, (HERE / "classroom.html").read_bytes(), "text/html; charset=utf-8"
        )

    def do_POST(self):
        if (
            not self.own_host()
            or self.path != "/classroom"
            or self.headers.get("Origin") != "http://" + self.server.host
            or self.headers.get_content_type() != "application/json"
            or not secrets.compare_digest(
                self.headers.get("X-EdgeDesk", "").encode(), self.server.key.encode()
            )
        ):
            return self.reply(
                403,
                {"error": "本次课堂已经关闭，或页面与服务不匹配。请从启动器重新打开。"},
            )
        app = self.server.app
        if self.headers.get("X-EdgeDesk-Closing") == "yes":
            app.closing = True
            return self.reply(200, {"stopped": True})
        if not app.lock.acquire(False):
            return self.reply(409, {"error": "上一轮还在处理，请稍候。"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                return self.reply(413, {"error": "请缩短问题。"})
            result = app.handle(json.loads(self.rfile.read(length)))
            if isinstance(result, bytes):
                return self.reply(200, result, "application/octet-stream")
            self.reply(200, result)
        except (
            ValueError,
            TypeError,
            KeyError,
            RuntimeError,
            OSError,
            AttributeError,
            subprocess.SubprocessError,
        ) as e:
            text = str(e)
            friendly = (
                text
                if type(e) is ValueError
                and not re.search(r"[\\/:{}]", text)
                and len(text) <= 118
                else "本轮未完成。请核对模型、专业版会话、插件版本和当前 PCB 标签后重试。"
            )
            self.reply(400, {"error": friendly})
        finally:
            app.last = time.monotonic()
            app.lock.release()


def local_server(app):
    server = ThreadingHTTPServer((LOCAL, 0), Handler)
    server.app = app
    server.host = f"{LOCAL}:{server.server_port}"
    server.key = secrets.token_urlsafe(32)
    server.timeout = 0.5
    return server


def choose(server, model):
    if server and model:
        return server, model
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            if not server:
                server = filedialog.askopenfilename(
                    parent=root,
                    title="选本机 llama-server 程序",
                    filetypes=[("llama.cpp", "llama-server*")],
                )
            if server and not model:
                model = filedialog.askopenfilename(
                    parent=root,
                    title="选择本机 GGUF 模型",
                    filetypes=[("GGUF", "*.gguf")],
                )
        finally:
            root.destroy()
    except (ImportError, RuntimeError) as e:
        raise ValueError(
            "请使用 --server 和 --model 指定已有的本机程序和模型文件。"
        ) from e
    if not server or not model:
        raise ValueError("已取消，没有打开工程。")
    return Path(server), Path(model)


def main():
    p = argparse.ArgumentParser(
        description="打开本机 EdgeDesk 助教。只在选中窗口并按下读板后读取作业。"
    )
    p.add_argument("--server", type=Path)
    p.add_argument("--model", type=Path)
    p.add_argument("--eda")
    a = p.parse_args()
    exe, model = choose(a.server, a.model)
    cli = a.eda or os.environ.get("LCEDA_PRO_CLI") or shutil.which("lceda-pro")
    print("正在加载本机模型。请保留这个窗口。", flush=True)
    with tutor.engine(exe, model, "edgedesk", "0") as port:
        app = Classroom(
            cli, lambda t, c: tutor.infer(port, t, c), tutor.release(), model.name
        )
        with local_server(app) as server:
            if not webbrowser.open("http://" + server.host + "/#" + server.key, new=2):
                raise ValueError("无法打开本机浏览器，请确认已设置默认浏览器。")
            print(
                "请在浏览器里选择练习。结束时点「结束本次练习」或在这里按 Ctrl+C。",
                flush=True,
            )
            while not app.closing and (
                app.lock.locked() or time.monotonic() - app.last < 1800
            ):
                server.handle_request()
            with app.lock:
                pass
    print("本机助教和模型已退出。")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
        sys.exit("启动未完成。" + str(e)[:180])
