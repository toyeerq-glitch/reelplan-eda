"""Host integration exercises run the same Device, Screen and Receiver classes as the board."""

import io
import struct
import sys
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "firmware"))
import packets as p
import rhythm as r
from device import Device
from oled import Screen


def packet(payload):
    return payload + struct.pack("<I", zlib.adler32(payload))


def skin():
    return b"EDK1a1b2c3d4" + b"".join(
        packet(bytes([i]) * 1024) for i in range(len(p.FRAMES))
    )


class Bus:
    def __init__(self, found):
        self.found = found
        self.locked = False
        self.log = []

    def try_lock(self):
        if self.locked:
            return False
        self.locked = True
        return True

    def scan(self):
        return self.found

    def unlock(self):
        self.locked = False

    def writeto(self, addr, body):
        if not self.locked or addr not in self.found:
            raise OSError
        self.log.append((addr, bytes(body)))


class Port:
    def __init__(self):
        self.connected = True
        self.writes = []
        self.q = b""

    def write(self, b):
        self.writes.append(bytes(b))

    def read(self, n):
        data, self.q = self.q[:n], self.q[n:]
        return data

    @property
    def in_waiting(self):
        return len(self.q)


class Firmware(unittest.TestCase):
    def setUp(self):
        self.bus = Bus([60])
        self.port = Port()
        self.nvm = bytearray(64)
        self.skin = p.Skin(io.BytesIO(skin()))
        self.time = 0
        self.screen = Screen(self.bus)
        self.device = Device(self.screen, self.skin, self.nvm, self.port, self.time)

    def page(self):
        return p.FRAMES[self.screen.buffer[0]]

    def at(self, t, a=False, b=False):
        self.time = t
        self.device.update(t & r.MASK, a, b)

    def press(self, t, mode=False, ms=40):
        self.at(t, not mode, mode)
        self.at(t + 28, not mode, mode)
        self.at(t + ms, not mode, mode)
        self.at(t + ms + 5)
        self.at(t + ms + 40)

    def four(self, intervals):
        t = self.time + 200
        self.press(t)
        for gap in intervals:
            t += gap
            self.press(t)
        return self.page()

    def serial(self, blob):
        self.port.q = blob
        while self.port.q:
            self.at(self.time + 3)

    def test_screen_and_led_timing(self):
        self.assertEqual(self.page(), "home")
        self.assertEqual(self.four((800, 250, 240)), "a")
        self.assertEqual(self.four((160, 162, 510)), "b")
        self.assertEqual(self.four((570, 520, 540)), "miss")
        self.at(self.time + 2300)
        self.assertEqual(self.page(), "home")
        self.assertEqual(sum(len(command) == 41 for _, command in self.bus.log), 9)
        self.at(self.time + 63000)
        self.assertFalse(self.screen.awake)
        self.press(self.time + 100)
        self.assertTrue(self.screen.awake)
        self.assertIsNone(self.device.game.last)

    def test_invalid_design_rejected_without_writes(self):
        ident = b"g1b2c3d4"
        bad = packet(b"EDR2" + ident + struct.pack("<6H", *(r.DEFAULT[0] + r.DEFAULT[1])))
        self.assertIsNone(p.restore(bad))
        self.assertIsNone(p.restore(bad, ident))
        with self.assertRaises(ValueError):
            p.preset(bad, ident)
        before = bytes(self.nvm)
        self.assertFalse(p.remember(self.nvm, r.DEFAULT, ident))
        self.assertEqual(before, bytes(self.nvm))

    def test_relearn_and_restore(self):
        self.press(3, True, 1600)
        self.assertEqual(self.page(), "a1")
        self.assertEqual(self.four([230, 800, 240]), "a2")
        self.assertEqual(self.four([260, 770, 225]), "b1")
        self.assertEqual(self.four([815, 230, 240]), "b2")
        self.assertEqual(self.four([790, 256, 205]), "saved")
        self.assertEqual(self.four([210, 750, 220]), "a")
        self.assertEqual(self.four([780, 210, 230]), "b")
        self.assertEqual(self.four([245, 250, 790]), "miss")
        self.assertEqual(p.restore(self.nvm), self.device.game.model)
        self.assertNotEqual(p.restore(self.nvm), r.DEFAULT)
        self.nvm[8] ^= 1
        self.assertEqual(p.load_model(self.nvm, self.skin.ident), r.DEFAULT)

    def test_unknown_nv_storage_is_not_overwritten(self):
        self.nvm[33] = 0x5A
        before = bytes(self.nvm)
        self.assertFalse(p.remember(self.nvm, r.DEFAULT, self.skin.ident))
        self.assertFalse(p.remember(None, r.DEFAULT, self.skin.ident))
        self.assertFalse(p.remember(bytearray(8), r.DEFAULT, self.skin.ident))
        self.assertEqual(before, bytes(self.nvm))

    def test_preset_is_bound_to_the_current_design(self):
        alt = (r.DEFAULT[1], r.DEFAULT[0])
        ident = self.skin.ident
        other = b"feed1234"
        raw = packet(b"EDR2" + ident + struct.pack("<6H", *(alt[0] + alt[1])))
        self.assertEqual(p.preset(raw, ident), alt)
        self.assertEqual(p.load_model(self.nvm, ident, alt), alt)
        self.assertTrue(p.remember(self.nvm, r.DEFAULT, ident))
        self.assertEqual(p.load_model(self.nvm, ident, alt), r.DEFAULT)
        self.assertEqual(p.load_model(self.nvm, other, alt), alt)
        before = bytes(self.nvm)
        self.assertFalse(p.remember(self.nvm, alt, other))
        self.assertEqual(before, bytes(self.nvm))
        for wrong in [
            raw[:-1],
            raw + b"0",
            raw[1:],
            packet(b"EDR2" + other + raw[12:24]),
            packet(b"EDR2" + ident + bytes(12)),
        ]:
            with self.assertRaises(ValueError):
                p.preset(wrong, ident)

    def test_ambiguous_training_rejected(self):
        self.press(1, True, 1600)
        for _ in range(4):
            self.four((180, 670, 220))
        self.assertEqual(self.page(), "different")
        self.assertEqual(self.device.game.model, r.DEFAULT)
        self.assertFalse(any(self.nvm))
        self.at(self.time + 2500)
        self.assertEqual(self.page(), "b1")
        self.press(self.time + 50, True)
        self.assertIsNone(self.device.game.train)

    def test_bad_repeat_can_retry(self):
        self.press(1, True, 1600)
        self.four([900, 330, 280])
        self.assertEqual(self.four([200, 300, 910]), "retry")
        self.at(self.time + 3000)
        self.assertEqual(self.page(), "a2")
        self.assertEqual(self.four([900, 330, 280]), "b1")

    def test_retry_does_not_consume_the_next_tap(self):
        self.press(1, True, 1600)
        self.four([900, 330, 280])
        self.assertEqual(self.four([200, 300, 910]), "retry")
        self.assertEqual(self.four([900, 330, 280]), "b1")
        self.four([900, 330, 280])
        self.assertEqual(self.four([900, 330, 280]), "different")
        self.assertEqual(self.four([210, 300, 910]), "b2")

    def test_bounded_transfers_and_priority_overlay(self):
        data = bytes((i // 64) for i in range(1024))
        self.screen.paint(data)
        start = len(self.bus.log)
        for _ in range(16):
            self.screen.service()
        self.assertTrue(self.screen.lit)
        log = [body for _, body in self.bus.log[start:]]
        self.assertLessEqual(max(map(len, log)), 65)
        frames = [v[1:] for v in log if v[0] == 64]
        self.assertEqual(b"".join(frames), data)
        for i in range(16):
            x = 64 * (i % 2)
            self.assertEqual(log[2 * i], bytes([0, 33, x, x + 63, 34, i // 2, i // 2]))
        self.screen.paint(data)
        self.screen.dots(2)
        self.screen.service()
        self.assertEqual(self.screen.cursor, 0)
        line = self.bus.log[-1][1][1:]
        for _ in range(16):
            self.screen.service()
        self.assertEqual(self.screen.buffer[940:980], line)
        self.assertEqual(self.bus.log[-3][1][45:] + self.bus.log[-1][1][1:21], line)

    def test_rollover_and_bounce(self):
        self.at(0, True)
        self.at(9)
        self.at(12, True)
        self.at(19)
        self.assertIsNone(self.device.game.last)
        self.time = r.MASK - 600
        self.device.show("home", self.time)
        self.assertEqual(self.four([920, 300, 290]), "a")
        self.press(self.time + 100)
        self.at(self.time + 1670)
        self.assertEqual(self.page(), "miss")
        self.assertIsNone(r.feature([100, 190, 220]))
        self.assertIsNone(r.feature([1700, 200, 210]))

    def test_i2c_address_and_failure(self):
        other = Bus([61])
        screen = Screen(other)
        screen.paint(bytes(1024))
        screen.service()
        self.assertTrue(all(addr == 61 for addr, _ in other.log))
        for wrong in ([], [0x20], [60, 61], [0x32, 60]):
            bus = Bus(wrong)
            with self.assertRaises(OSError):
                Screen(bus)
            self.assertFalse(bus.locked)
            self.assertFalse(bus.log)

    def test_no_command_over_serial(self):
        self.serial(b"print(12)\n" + bytes(20))
        self.assertEqual(self.port.writes, [b"EDGEDESK/1 a1b2c3d4\n"])
        self.serial(b"EDP1" + packet(bytes([1]) * 1024))
        self.assertEqual(self.page(), "a")
        self.assertEqual(self.port.writes[-1], b"OK\n")
        self.serial(b"EDP1" + bytes(1028))
        self.assertEqual(self.port.writes[-1], b"ERR\n")
        self.assertEqual(self.page(), "a")
        self.press(300, True, 1700)
        self.serial(b"EDP1" + packet(bytes([4]) * 1024))
        self.assertEqual(self.port.writes[-1], b"BUSY\n")
        self.assertEqual(self.page(), "a1")

    def test_corrupt_skin(self):
        data = skin()
        for bad in (
            data[:-1],
            b"WRNG" + data[4:],
            data + b"\x01",
            data[:223] + b"\x01" + data[224:],
        ):
            with self.assertRaises(ValueError):
                p.Skin(io.BytesIO(bad))

    def test_stale_frame(self):
        rx = p.Receiver()
        rx.feed(0, b"EDP1" + bytes(8))
        rx.feed(1600, b"garbage")
        self.assertFalse(rx.data)
        for i in range(20):
            rx.feed(1601 + i, b"EDP1" * 200)
        self.assertLess(len(rx.data), 1032)
