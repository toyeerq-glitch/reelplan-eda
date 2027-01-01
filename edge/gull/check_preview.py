"""Optional browser-to-firmware loopback. No USB device, model, or EDA required.
After building the extension, install Pillow and Playwright. Example on Windows
    python -B edge/gull/check_preview.py --channel msedge --out frames
For the bundled browser run "python -m playwright install chromium" and omit --channel.
The exported PNG is compared to firmware-decoded data (24 color packets or 1 mono).
"""

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

repo = Path(__file__).resolve().parents[2]
ext = repo / "extension"
import struct
from io import BytesIO

from PIL import Image

sys.path[:0] = [str(repo / "edge/gull/color"), str(repo / "edge/firmware")]
import transport
from panel import Panel
from packets import Receiver


class Pin:
    value = False


class RecordingSPI:
    """Capture command/data pin state and the bytes sent while chip select is low."""

    def __init__(self):
        self.cs = Pin()
        self.dc = Pin()
        self.writes = []

    def try_lock(self):
        return True

    def unlock(self):
        pass

    def configure(self, **options):
        assert options == {"baudrate": 8000000, "polarity": 0, "phase": 0}

    def write(self, data):
        assert not self.cs.value
        self.writes.append((self.dc.value, bytes(data)))


class LCD:
    """Read the frame from the firmware's SPI writes, without simulating panel optics."""

    def __init__(self):
        self.spi = RecordingSPI()
        self.light = Pin()
        self.panel = Panel(self.spi, self.spi.cs, self.spi.dc, Pin(), self.light)
        writes = self.spi.writes
        assert (True, bytes([0x55])) == writes[writes.index((False, bytes([0x3A]))) + 1]
        is_data, madctl = writes[writes.index((False, bytes([0x36]))) + 1]
        assert is_data and len(madctl) == 1 and madctl[0] & 0x20  # Swap row and column.
        assert (False, bytes([0x29])) in writes and not self.light.value
        writes.clear()
        self.rowsNext = 0
        self.raw = bytearray()

    @property
    def on(self):
        return self.light.value

    def visible(self):
        assert self.rowsNext == 240
        self.panel.visible()

    def dark(self):
        self.panel.dark()

    def rows(self, n, raw):
        assert n == self.rowsNext and not self.on
        self.panel.rows(n, raw)
        writes = self.spi.writes
        expected = [
            (False, bytes([0x2A])), (True, struct.pack(">HH", 0, 319)),
            (False, bytes([0x2B])), (True, struct.pack(">HH", n, n + 9)),
            (False, bytes([0x2C])),
        ]
        assert len(writes) == 6 and writes[:5] == expected and self.spi.cs.value
        is_data, pixels = writes[-1]
        assert is_data and len(pixels) == 320 * 10 * 2
        self.raw.extend(pixels)
        self.rowsNext += 10
        writes.clear()


init = r"""
const frames=[];window.framesSent=frames;
const encoder=new TextEncoder();
Object.defineProperty(navigator,'serial',{value:{requestPort:async()=>{
 let send;
 return {
 open:async()=>{},setSignals:async()=>{},close:async()=>{},
 readable:new ReadableStream({start(c){window.pressBoard=send=v=>c.enqueue(encoder.encode(v+'\n')); send(window.panelKind===1?'GULL/1 ed010001':'GULL/2 ed020002')}}),
 writable:new WritableStream({write(data){
  frames.push(btoa(String.fromCharCode(...data)));send(window.panelKind===1?'OK':'PIX '+(data[4]+data[5]*256)+' '+data[6])
 }})
 };
}}});
"""


def check_session(browser, broken):
    """A closed and reopened panel must not require writable persistent storage."""
    p = browser.new_page(offline=True, viewport={"width": 1080, "height": 696})
    errors = []
    p.on("pageerror", lambda error: errors.append(str(error)))
    if broken == "blocked":
        p.add_init_script(
            "Object.defineProperty(window,'localStorage',{get(){throw new DOMException('blocked','SecurityError')}})"
        )
    else:
        p.add_init_script("localStorage.setItem('edgedesk.gull.v1','{invalid')")
    p.set_default_timeout(9000)
    p.goto((ext / "out/demo.html").as_uri())
    p.locator("#dashboard").click()
    p.locator("#desk-light").select_option("sunset")
    p.locator("#desk-set").click()
    p.locator("#budget-limit").fill("100")
    p.locator("#budget-used").fill("24")
    p.locator(".gull-form [type=submit]").click()
    p.locator("#dismiss").click()
    p.locator("#infoDesk .gull").wait_for(state="hidden")
    p.locator("#dashboard").click()
    assert p.locator("#desk-light").input_value() == "sunset"
    assert "76" in p.locator("#desk-budget").inner_text()
    assert not p.locator("#desk-store").is_checked()
    p.locator("#desk-timer").click()
    if broken == "invalid":
        assert p.evaluate("localStorage.getItem('edgedesk.gull.v1')") == "{invalid"
    assert not errors, errors
    p.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default=None)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    results = []
    with sync_playwright() as pw:
        # Fix the rasterizer for comparisons between separate renders. GPU gradient
        # rounding can flip an RGB565 bit even with identical paths. Every frame is
        # still compared byte-for-byte against the actual browser output at send time.
        browser = pw.chromium.launch(
            channel=args.channel,
            headless=True,
            args=["--disable-accelerated-2d-canvas"],
        )
        p = browser.new_page(
            offline=True,
            accept_downloads=True,
            timezone_id="Asia/Shanghai",
            locale="zh-CN",
            viewport={"width": 1260, "height": 790},
        )
        from datetime import datetime

        p.clock.install(time=datetime.fromisoformat("2027-01-01T09:59:00+08:00"))
        p.clock.pause_at(datetime.fromisoformat("2027-01-01T10:01:00+08:00"))
        p.add_init_script(init)
        errors = []
        p.on("pageerror", lambda exc: errors.append(str(exc)))
        p.goto((ext / "out/Gull.html").as_uri())
        p.wait_for_selector('[data-ready="true"]')
        p.set_default_timeout(10000)

        def click(key):
            p.locator("#desk-" + key).click()

        def submit():
            p.locator(".gull-form [type=submit]").click()

        def primary(n, spending):
            p.locator("[data-midx]").nth(n).click()
            click("manage")
            for field, amount in zip(("limit", "used"), spending):
                p.locator("#budget-" + field).fill(amount)
            submit()

        def capture(key, action, mono=False):
            p.evaluate("window.framesSent.length=0")
            action()
            count = 1 if mono else 24
            p.wait_for_function(f"window.framesSent.length>={count}", timeout=9000)
            data = p.evaluate("window.framesSent")
            assert len(data) == count, (key, len(data))
            if mono:
                packet = base64.b64decode(data[0])
                assert len(packet) == 1032 and packet[:4] == b"EDP1"
                receiver = Receiver()
                for offset in range(0, len(packet), 101):
                    raw = receiver.feed(offset // 101, packet[offset : offset + 101])
                assert len(raw) == 1024
                image = Image.new("RGB", (128, 64))
                image.putdata(
                    [
                        (161, 242, 255)
                        if raw[x + 128 * (y >> 3)] & (1 << (y % 8))
                        else (6, 20, 37)
                        for y in range(64)
                        for x in range(128)
                    ]
                )
                return compare(key, image, raw, 1, len(packet))
            lcd = LCD()
            stream = transport.Stream(lcd)
            for i, encoded in enumerate(data):
                record = base64.b64decode(encoded)
                assert len(record) == 6412 and record[:4] == b"EDC2"
                for offset in range(0, len(record), 193):
                    ack = stream.receive(
                        i * 100 + offset // 193, record[offset : offset + 193]
                    )
                frame_id = int.from_bytes(record[4:6], "little")
                assert ack == f"PIX {frame_id} {i}\n".encode()
            assert lcd.on and len(lcd.raw) == 320 * 240 * 2
            image = Image.new("RGB", (320, 240))
            image.putdata(
                [
                    (
                        (v >> 11 << 3) | (v >> 13),
                        ((v >> 5 & 63) << 2) | ((v >> 9) & 3),
                        ((v & 31) << 3) | ((v >> 2) & 7),
                    )
                    for (v,) in struct.iter_unpack(">H", lcd.raw)
                ]
            )
            compare(key, image, lcd.raw, 24, 24 * transport.SIZE)

        def compare(key, image, raw, count, wire):
            image.save(args.out / ("native-" + key + ".png"))
            p.locator("#desk-pixels").click()
            screen = Image.open(
                BytesIO(
                    base64.b64decode(
                        p.locator(".native-pixel img")
                        .get_attribute("src")
                        .split(",")[1]
                    )
                )
            ).convert("RGB")
            assert screen.size == image.size and screen.tobytes() == image.tobytes(), (
                key
            )
            p.locator("#close-desk-form").click()
            results.append(
                {
                    "page": key,
                    "packets": count,
                    "pixels": image.width * image.height,
                    "payloadBytes": len(raw),
                    "wireBytes": wire,
                    "differentPixels": 0,
                    "format": "RGB565" if count == 24 else "mono1",
                    "payloadSHA256": hashlib.sha256(raw).hexdigest(),
                }
            )
            print(
                key,
                count,
                "packets",
                len(raw),
                "bytes",
                results[-1]["payloadSHA256"][:12],
                flush=True,
            )

        click("timer")
        click("models")
        capture("unconfigured", lambda: click("connect"))
        click("connect")
        for i, values in [
            (2, ("250", "226")),
            (1, ("1000000", "331200")),
            (0, ("120", "36.5")),
        ]:
            primary(i, values)
        for k in range(7):
            p.clock.fast_forward(60000)
        click("clock")
        p.locator("#desk-light").select_option("day")
        capture("harbor-day", lambda: click("connect"))
        for key in ("dawn", "sunset", "dark"):
            capture(
                "harbor-" + key,
                lambda key=key: p.locator("#desk-light").select_option(key),
            )
        capture("harbor-auto", lambda: p.locator("#desk-light").select_option("auto"))
        assert results[-1]["payloadSHA256"] == results[-5]["payloadSHA256"]
        for key in ("harbor", "coast", "dawn", "porcelain", "night"):
            if key != "harbor":
                click("clock")
                capture(key + "-clock", lambda key=key: click(key))
            for option in ("models", "wellness"):
                capture(key + "-" + option, lambda option=option: click(option))
        click("harbor")
        click("clock")
        assert p.locator("[role=meter]").get_attribute("aria-valuenow") == "69"
        for delta, key, label in [
            ("83.49", "low", "<1%"),
            ("0.01", "empty", "用完"),
            ("1", "over", "超出"),
        ]:
            click("add-use")
            p.locator("#amount").fill(delta)
            capture("harbor-" + key, submit)
            assert label in p.locator("#desk-budget").inner_text()
            assert p.locator("[role=meter]").get_attribute("aria-valuenow") == "0"
            width = p.locator(".budget-bar span").bounding_box()["width"]
            assert width > 0 if key == "low" else width == 0
        click("periods")
        for i in range(3):
            p.locator(f"#period-{i}").fill("1")
        submit()
        capture("alarm-eye", lambda: p.clock.fast_forward(60000))
        # Switching models should not silently advance behind an unresponsive alert page.
        p.evaluate("window.pressBoard('MODEL')")
        p.wait_for_function(
            "document.querySelector('#desk-frame').alt.includes('模型预算')"
        )
        assert "Qwen" in p.locator("#desk-frame").get_attribute("alt")
        assert p.locator("#desk-alert").is_visible()
        p.wait_for_function("window.framesSent.length==48")
        capture("alarm-stand", lambda: click("later0"))
        capture("alarm-water", lambda: click("done1"))
        click("done2")
        assert p.locator("#desk-r0").inner_text().startswith("5 ")
        click("connect")
        p.evaluate("window.panelKind=1")
        click("mono")
        click("clock")
        capture("mono-clock", lambda: click("connect"), True)
        for key in ["models", "wellness"]:
            capture("mono-" + key, lambda key=key: click(key), True)
        capture("mono-alarm", lambda: p.clock.fast_forward(60000), True)
        click("connect")
        # Confirm the maximum-size import, including eight non-default names.
        body = {
            "schema": "edgedesk.budget/1",
            "models": [
                {"name": f"本地-{i}", "unit": "次", "limit": 100, "used": i}
                for i in range(8)
            ],
        }
        file = {
            "name": "budgets.json",
            "mimeType": "application/json",
            "buffer": json.dumps(body, ensure_ascii=False).encode(),
        }
        p.locator("#desk-file").set_input_files(file)
        p.wait_for_function(
            "document.querySelector('#desk-notice').textContent.includes('超过八个')"
        )
        assert p.locator("[data-midx]").count() == 3
        p.reload()
        p.wait_for_selector('[data-ready="true"]')
        p.locator("#desk-file").set_input_files(file)
        p.wait_for_selector(".gull-form[open]")
        assert p.locator("[data-midx]").count() == 3
        for item in body["models"]:
            assert item["name"] in p.locator(".gull-form").inner_text()
        submit()
        assert p.locator("[data-midx]").count() == 8
        assert "本地-7" in p.locator("#desk-frame").get_attribute("alt")
        assert not errors, errors
        assert len(results) == 30, len(results)
        print("Verified 26 simulated SPI frames, 624 address windows. No physical panel.")
        for condition in ("blocked", "invalid"):
            check_session(browser, condition)
        print(
            "8 budgets fit on first use. Full merge and storage failures retain entered values."
        )
        browser.close()
        (args.out / "results.json").write_text(
            json.dumps(
                {"transport": "simulated", "hardwareTested": False, "frames": results},
                indent=2,
            )
            + "\n",
            encoding="utf8",
            newline="\n",
        )
