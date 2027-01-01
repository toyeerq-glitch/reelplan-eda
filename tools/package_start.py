"""Build an offline teaching pack, or verify a published pack by its exact contents."""

import argparse
import hashlib
import json
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "docs/edgedesk"
VERSION = json.loads((ROOT / "extension/extension.json").read_text("utf8"))["version"]
ARCHIVE = ROOT / "docs/downloads" / f"EdgeDesk-Start-{VERSION}.zip"
PRE = f"EdgeDesk-{VERSION}/"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        for key, val in attrs:
            if key in {"href", "src"} and val:
                self.urls.append(val)


def contents():
    entry = ROOT / "start.html"
    data = {
        "先打开我.html": entry.read_text(encoding="utf-8").encode("utf-8"),
        "docs/media/edgedesk-harbor.jpg": (
            ROOT / "docs/media/edgedesk-harbor.jpg"
        ).read_bytes(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
    }

    def add(path):
        if not path.is_file() or not path.resolve().is_relative_to(ROOT):
            raise ValueError(path)
        data[path.relative_to(ROOT).as_posix()] = path.read_bytes()

    for layer in ("2", "4", "6"):
        folder = ROOT / "edge/acceptance/hands_on" / layer
        (lesson,) = folder.glob("*.epro2")
        add(lesson)
    add(ROOT / "edge/acceptance/hands_on/6/guide.png")
    add(DIST / "Readback.html")
    add(ROOT / "tools/launch_classroom.py")
    data["启动本机助教.cmd"] = (
        '@echo off\r\nsetlocal\r\npython -B -X utf8 "%~dp0tools\\launch_classroom.py"\r\nif errorlevel 1 pause\r\n'
    ).encode("ascii")
    add(DIST / "SHA256SUMS.txt")
    for line in (DIST / "SHA256SUMS.txt").read_text("utf8").splitlines():
        want, name = line.split("  ", 1)
        if (
            Path(name).name != name
            or hashlib.sha256((DIST / name).read_bytes()).hexdigest() != want
        ):
            raise ValueError(name)
        add(DIST / name)
    for case in ("first", "contrast", "second", "color", "layout", "four"):
        location = ROOT / "edge/acceptance/skill" / case
        for name in ("report.html", "result.json", "events.jsonl"):
            add(location / name)
        if case != "contrast":
            record = json.loads((location / "result.json").read_text("utf8"))
            add(location / record["lesson"]["filename"])
            add(location / "evidence/report.json")
    for rel in list(data):
        if not (
            rel.endswith("/report.html")
            or rel in {"先打开我.html", "docs/edgedesk/index.html"}
        ):
            continue
        reader = Links()
        reader.feed(data[rel].decode("utf8"))
        for link in reader.urls:
            u = urlparse(link)
            if u.scheme in ("https", "data") or not u.path:
                continue
            if (
                u.scheme
                or u.netloc
                or (Path(rel).parent / u.path).as_posix() not in data
            ):
                raise ValueError(f"{rel} 缺少相对链接文件 {link}")
    data["SHA256SUMS.txt"] = "".join(
        hashlib.sha256(payload).hexdigest() + "  " + key + "\n"
        for key, payload in sorted(data.items())
    ).encode()
    return data


def build(check=False):
    data = contents()
    if not check:
        ARCHIVE.parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(
            ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as out:
            for rel, value in sorted(data.items()):
                info = zipfile.ZipInfo(PRE + rel, (2026, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                out.writestr(
                    info, value, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9
                )
    with zipfile.ZipFile(ARCHIVE) as z:
        if z.testzip() is not None or sorted(z.namelist()) != sorted(
            PRE + rel for rel in data
        ):
            raise ValueError("分发清单不一致")
        for rel, source in data.items():
            if z.read(PRE + rel) != source:
                raise ValueError(f"{rel} 与源码或验收包内容不匹配")
    print(
        ARCHIVE.name,
        len(data),
        "项一致",
        hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    build(parser.parse_args().check)
