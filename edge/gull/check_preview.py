"""Optional browser-to-firmware loopback. No USB device, model, or EDA required.
After building the extension, install Pillow and Playwright. Example on Windows
    python -B edge/gull/check_preview.py --channel msedge --out frames
For the bundled browser run "python -m playwright install chromium" and omit --channel.
The exported PNG is compared to the 24 wire packets, decoded in the firmware.
"""

from pathlib import Path
import argparse
import base64
import hashlib
import json
import sys
from playwright.sync_api import sync_playwright

repo = Path(__file__).resolve().parents[2]
ext = repo / "extension"
from PIL import Image
from io import BytesIO
import struct

sys.path[:0] = [str(repo / "edge/gull/color"), str(repo / "edge/firmware")]
import transport


class LCD:
    def __init__(self):
        self.on = False
        self.rowsNext = 0
        self.raw = bytearray()

    def visible(self):
        assert self.rowsNext == 240
        self.on = True

    def dark(self):
        self.on = False

    def rows(self, n, raw):
        assert n == self.rowsNext
        self.raw.extend(raw)
        self.rowsNext += 10


init = r"""
const frames=[];window.framesSent=frames;
const encoder=new TextEncoder();
Object.defineProperty(navigator,'serial',{value:{requestPort:async()=>{
 let send;
 return {
 open:async()=>{},setSignals:async()=>{},close:async()=>{},
 readable:new ReadableStream({start(c){send=v=>c.enqueue(encoder.encode(v+'\n')); send('GULL/2 ed020002')}}),
 writable:new WritableStream({write(data){
  frames.push(btoa(String.fromCharCode(...data)));send('PIX '+(data[4]+data[5]*256)+' '+data[6])
 }})
 };
}}});
"""
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default=None)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, headless=True)
        p = browser.new_page(
            offline=True,
            accept_downloads=True,
            timezone_id="Asia/Shanghai",
            locale="zh-CN",
            viewport={"width": 1260, "height": 790},
        )
        from datetime import datetime

        p.clock.install(time=datetime.fromisoformat("2026-12-31T18:01:00+08:00"))
        p.add_init_script(init)
        p.goto((ext / "out/Gull.html").as_uri())
        p.wait_for_selector('[data-ready="true"]')
        p.locator("#desk-timer").click()
        p.locator("#desk-set").click()
        p.locator("#budget-limit").fill("120")
        p.locator("#budget-used").fill("36.5")
        p.locator("[type=submit]").click()
        for k in range(7):
            p.clock.fast_forward(60000)
        p.locator("#desk-clock").click()
        p.locator("#desk-connect").click()
        for key in ("clock", "dawn", "models", "wellness", "porcelain", "night"):
            if key == "porcelain":
                p.locator("#desk-clock").click()
                p.wait_for_timeout(900)
            if key != "clock":
                p.evaluate("window.framesSent.length=0")
                p.locator("#desk-" + key).click()
            p.wait_for_function("window.framesSent.length>=24", timeout=9000)
            lcd = LCD()
            stream = transport.Stream(lcd)
            for i, encoded in enumerate(p.evaluate("window.framesSent.slice(0,24)")):
                record = base64.b64decode(encoded)
                assert len(record) == 6412 and record[:4] == b"EDC2"
                for offset in range(0, len(record), 193):
                    ack = stream.receive(
                        i * 100 + offset // 193, record[offset : offset + 193]
                    )
                assert (
                    ack
                    == (
                        "PIX %d %d\n" % (int.from_bytes(record[4:6], "little"), i)
                    ).encode()
                )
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
            assert screen.tobytes() == image.tobytes(), key
            p.locator("#close-desk-form").click()
            results.append(
                dict(
                    page=key,
                    packets=24,
                    pixels=320 * 240,
                    payloadBytes=len(lcd.raw),
                    wireBytes=24 * transport.SIZE,
                    differentPixels=0,
                    rgb565SHA256=hashlib.sha256(lcd.raw).hexdigest(),
                )
            )
            print(
                key,
                "24 × 10 rows",
                len(lcd.raw),
                hashlib.sha256(lcd.raw).hexdigest()[:12],
                flush=True,
            )
        p.locator("#desk-connect").click()
        assert p.locator("[role=meter]").get_attribute("aria-valuenow") == "69"
        for delta, label in [("83.5", "用完"), ("1", "超出")]:
            p.locator("#desk-add-use").click()
            p.locator("#amount").fill(delta)
            p.locator(".gull-form [type=submit]").click()
            assert label in p.locator("#desk-budget").inner_text()
            assert p.locator("[role=meter]").get_attribute("aria-valuenow") == "0"
            assert p.locator(".budget-bar span").bounding_box()["width"] == 0
        browser.close()
        (args.out / "results.json").write_text(
            json.dumps(
                dict(transport="simulated", hardwareTested=False, frames=results),
                indent=2,
            )
            + "\n",
            "utf8",
        )
