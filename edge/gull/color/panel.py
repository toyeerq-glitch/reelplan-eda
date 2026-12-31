"""SPI write-only bench target. Waveshare 2.8inch Capacitive Touch LCD, 13 pin harness.
No touch/SD device. Initial timing and colours still require a physical panel test.
"""

import time
import struct


class Panel:
    def __init__(self, bus, cs, dc, rst, backlight):
        self.bus = bus
        self.cs = cs
        self.dc = dc
        self.backlight = backlight
        self.dark()
        if not self.bus.try_lock():
            raise OSError("SPI busy")
        try:
            self.bus.configure(baudrate=8000000, polarity=0, phase=0)
            self.cs.value = True
            rst.value = False
            time.sleep(0.030)
            rst.value = True
            time.sleep(0.150)
            self.cmd(0x11)  # sleep out
            time.sleep(0.150)
            self.cmd(0x3A, b"\x55")  # 16 bit per pixel
            self.cmd(
                0x36, b"\x78"
            )  # landscape for this module, not a generic panel setting
            self.cmd(0x21)
            self.cmd(0x13)
            self.cmd(0x29)
            time.sleep(0.030)
        except Exception:
            self.bus.unlock()
            raise

    def cmd(self, opcode, data=None):
        self.cs.value = False
        try:
            self.dc.value = False
            self.bus.write(bytes([opcode]))
            if data is not None:
                self.dc.value = True
                self.bus.write(data)
        finally:
            self.cs.value = True

    def rows(self, y, data):
        if len(data) != 6400 or y % 10 or y < 0 or y > 230:
            raise ValueError("bad SPI window")
        self.cmd(0x2A, b"\x00\x00\x01\x3f")
        self.cmd(0x2B, struct.pack(">HH", y, y + 9))
        self.cmd(0x2C, data)

    def visible(self):
        self.backlight.value = True

    def dark(self):
        self.backlight.value = False
