"""External, preassembled four-wire 3.3 V SSD1309 128x64 I²C teaching target only.
An I²C ACK does NOT identify a driver. No reset wire, SPI mode or automatic detection.
"""

from oled import Screen


class LargeScreen(Screen):
    def __init__(self, bus):
        self.bus = bus
        self.cursor = 1024
        self.buffer = bytearray(1024)
        self.indicator = None
        self.awake = self.lit = False
        if not bus.try_lock():
            raise OSError("I2C busy")
        try:
            found = bus.scan()
            if len(found) != 1 or found[0] not in (0x3C, 0x3D):
                raise OSError("need one known 3.3V I2C screen at 3C or 3D")
            self.address = found[0]
            # FD/12 unlock, AE display off, 64 rows, horizontal address mode,
            # common segment and COM orientation. No SSD1306 charge pump command.
            self.cmd(
                0xFD,
                0x12,
                0xAE,
                0xA8,
                0x3F,
                0xD3,
                0x00,
                0x40,
                0x20,
                0x00,
                0xA1,
                0xC8,
                0xDA,
                0x12,
                0x81,
                0x55,
                0xA4,
                0xA6,
                0x2E,
            )
        except Exception:
            bus.unlock()
            raise
