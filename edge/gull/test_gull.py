"""Run without hardware, in CPython. Exercises the real firmware modules."""

import pathlib
import sys
import unittest
import struct

here = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "firmware")]
from gull import Link
from large import LargeScreen
from packets import checksum


class Bus:
    def __init__(self, addresses=None):
        self.addresses = [0x3C] if addresses is None else addresses
        self.messages = []
        self.lock = False

    def try_lock(self):
        self.lock = True
        return True

    def unlock(self):
        self.lock = False

    def scan(self):
        return self.addresses

    def writeto(self, address, data):
        if not self.lock or address != self.addresses[0]:
            raise OSError("no device")
        self.messages.append(data)


class Port:
    def __init__(self):
        self.connected = True
        self.data = b""
        self.sent = []

    @property
    def in_waiting(self):
        return len(self.data)

    def write(self, b):
        self.sent.append(b)

    def read(self, n):
        b, self.data = self.data[:n], self.data[n:]
        return b


def frame(raw):
    return b"EDP1" + raw + struct.pack("<I", checksum(raw))


class TestGull(unittest.TestCase):
    def setUp(self):
        self.bus = Bus()
        self.p = Port()
        self.screen = LargeScreen(self.bus)
        self.link = Link(self.p, self.screen, b"ed020001")
        self.image = bytes(range(256)) * 4

    def send(self, data, t=0):
        self.p.data = data
        for i in range(30):
            self.link.step(t + 5 * i, False, False)

    def test_real_pixel_order_and_no_charge_pump(self):
        self.send(frame(self.image))
        self.assertEqual(self.p.sent[:2], [b"GULL/1 ed020001\n", b"OK\n"])
        self.assertNotIn(b"\x8d\x14", self.bus.messages[0])
        self.assertTrue(self.screen.lit)
        pixels = b"".join(x[1:] for x in self.bus.messages if x[0] == 64)
        self.assertEqual(pixels, self.image)

    def test_partial_and_corrupt_frames_do_not_light(self):
        self.send(frame(self.image)[:401])
        self.send(frame(self.image)[:-4] + bytes(4), 2100)
        self.assertFalse(self.screen.lit)
        self.assertIn(b"ERR\n", self.p.sent)
        self.send(frame(self.image), 2600)
        self.assertTrue(self.screen.lit)

    def test_lease_disconnect_and_rollover(self):
        self.send(frame(self.image), (1 << 29) - 300)
        self.link.step(8000, False, False)
        self.assertTrue(self.screen.lit)
        self.link.step(31000, False, False)
        self.assertFalse(self.screen.lit)
        self.send(frame(self.image), 31500)
        self.p.connected = False
        self.link.step(31700, False, False)
        self.assertFalse(self.screen.lit)

    def test_buttons(self):
        self.send(frame(self.image))
        t = 260
        for a, b, hold in [
            (True, False, 95),
            (False, True, 100),
            (True, False, 1290),
            (False, True, 1300),
        ]:
            for offset in [0, 32]:
                self.link.step(t + offset, a, b)
            for offset in [0, 32]:
                self.link.step(t + hold + offset, False, False)
            t += hold + 95
        self.assertEqual(
            [msg for msg in self.p.sent if not msg.startswith(b"GULL/")][1:],
            [b"PAGE\n", b"MODEL\n", b"ACK\n", b"TOGGLE\n"],
        )

    def test_multiple_displays_and_unknown_address_stop(self):
        for addresses in ([], [0x42], [0x3C, 0x3D]):
            bus = Bus(addresses)
            with self.assertRaises(OSError):
                LargeScreen(bus)
            self.assertFalse(bus.lock)
            self.assertEqual(bus.messages, [])


if __name__ == "__main__":
    unittest.main()
