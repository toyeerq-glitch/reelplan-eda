"""Byte-level tests for the actual 320 x 240 CircuitPython companion code."""

import sys
import struct
import unittest
from pathlib import Path
import zlib
import subprocess

root = Path(__file__).resolve().parent
sys.path[:0] = [str(root / "color"), str(root.parent / "firmware")]
from transport import Stream, Controller
from panel import Panel


def packet(seq, n, payload):
    p = struct.pack("<HBB", seq, n, 255 - n) + payload
    return b"EDC2" + p + struct.pack("<I", zlib.adler32(p))


class Display:
    def __init__(self):
        self.buf = bytearray(153600)
        self.active = False

    def dark(self):
        self.active = False

    def visible(self):
        self.active = True

    def rows(self, y, d):
        self.buf[y * 640 : (y + 10) * 640] = d


class Pin:
    value = False


class SPI:
    def __init__(self):
        self.t = []

    def try_lock(self):
        return True

    def configure(self, **options):
        pass

    def write(self, data):
        self.t.append(bytes(data))


class ColorChecks(unittest.TestCase):
    def setUp(self):
        self.lcd = Display()
        self.stream = Stream(self.lcd)
        self.frame = bytes(range(256)) * 600

    def band(self, n, seq=23456):
        return packet(seq, n, self.frame[n * 6400 : (n + 1) * 6400])

    def test_split_frame_lights_only_after_last_band(self):
        ms = 0
        for n in range(24):
            self.assertFalse(self.lcd.active)
            data = self.band(n)
            for k in range(0, len(data), 117):
                ack = self.stream.receive(ms, data[k : k + 117])
                ms += 1
            self.assertEqual(ack, ("PIX 23456 %d\n" % n).encode())
        self.assertTrue(self.lcd.active)
        self.assertEqual(self.lcd.buf, self.frame)

    def test_corrupt_wrong_sequence_stale_or_out_of_order(self):
        for data in (
            self.band(2),
            self.band(1, 32),
            self.band(1)[:-4] + bytes(4),
            self.band(24),
        ):
            self.stream.receive(0, self.band(0))
            self.assertEqual(self.stream.receive(20, data), b"ERR\n")
            self.assertFalse(self.lcd.active)
        self.stream.receive(90, b"ED")
        self.assertEqual(self.stream.receive(2100, self.band(0)), b"PIX 23456 0\n")
        self.assertEqual(self.stream.receive(2200, b"EDP1"), b"ERR\n")

    def test_spi_window_and_backlight(self):
        spi = SPI()
        light = Pin()
        panel = Panel(spi, Pin(), Pin(), Pin(), light)
        self.assertFalse(light.value)
        panel.rows(230, self.frame[-6400:])
        self.assertEqual(
            spi.t[-6:],
            [
                b"\x2a",
                b"\0\0\x01\x3f",
                b"\x2b",
                b"\0\xe6\0\xef",
                b"\x2c",
                self.frame[-6400:],
            ],
        )
        with self.assertRaises(ValueError):
            panel.rows(240, self.frame[:6400])
        with self.assertRaises(ValueError):
            panel.rows(3, b"")
        panel.visible()
        self.assertTrue(light.value)

    def test_corrupt_header_nacks_once_then_reconnects_at_a_fresh_boundary(self):
        from test_gull import Port

        for reconnect in (True, False):
            with self.subTest(reconnect=reconnect):
                self.lcd.dark()
                port = Port()
                app = Controller(port, self.lcd)
                # One bad header followed by its remaining 6 kB, including a false magic.
                port.data = b"EDC!" + self.band(0)[4:512] + b"EDC2" + self.band(0)[516:]
                app.update(0, False, False)
                self.assertEqual(port.sent[-1], b"ERR\n")
                if reconnect:
                    port.connected = False
                    app.update(1, False, False)
                    port.connected = True
                for tick in range(2, 50):
                    app.update(tick, False, False)
                self.assertFalse(port.data)
                self.assertEqual(port.sent.count(b"ERR\n"), 1)
                self.assertEqual(port.sent.count(b"GULL/2 ed020002\n"), 1)
                self.assertFalse(self.lcd.active)
                app.update(300, False, False)
                self.assertEqual(port.sent[-1], b"GULL/2 ed020002\n")
                # Begin a clean handshaken transfer; no stale NACK should follow.
                port.data = b"".join(self.band(i, 34) for i in range(24))
                for tick in range(310, 710):
                    app.update(tick, False, False)
                self.assertEqual(port.sent.count(b"ERR\n"), 1)
                self.assertEqual(port.sent[-1], b"PIX 34 23\n")
                self.assertEqual(self.lcd.buf, self.frame)
                self.assertTrue(self.lcd.active)

    def test_watchdog(self):
        from test_gull import Port

        port = Port()
        app = Controller(port, self.lcd)
        port.data = b"".join(self.band(i) for i in range(24))
        i = 0
        while port.data:
            app.update(i, False, False)
            i += 1
            self.assertLess(i, 500)
        self.assertTrue(self.lcd.active)
        self.assertEqual(port.sent[0], b"GULL/2 ed020002\n")
        self.assertEqual(port.sent[-1], b"PIX 23456 23\n")
        app.update(i + 31000, False, False)
        self.assertFalse(self.lcd.active)

    def test_js_sender_is_byte_compatible_with_firmware(self):
        ext = root.parents[1] / "extension"
        if not (ext / "node_modules").exists():
            self.skipTest("Run npm ci in extension for cross-language test")
        src = "import {stripe} from './ui/desk-usb.js';const f=Uint8Array.from({length:153600},(_,i)=>i&255);for(let i=0;i<24;i++)process.stdout.write(stripe(f,23456,i))"
        data = subprocess.check_output(
            ["node", "--input-type=module", "-e", src], cwd=ext
        )
        self.assertEqual(len(data), 24 * 6412)
        for n in range(24):
            part = data[n * 6412 : (n + 1) * 6412]
            self.assertEqual(part, self.band(n))
            self.stream.receive(n, part)
        self.assertEqual(self.lcd.buf, self.frame)


if __name__ == "__main__":
    unittest.main()
