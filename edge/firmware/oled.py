"""Small SSD1306 transport for a single 128 x 64 I2C panel with a charge pump."""


class Screen:
    def __init__(self, i2c):
        self.bus = i2c
        self.buffer = bytearray(1024)
        self.cursor = 1024
        self.indicator = None
        self.lit = False
        self.awake = False
        self.address = None
        if not self.bus.try_lock():
            raise OSError("I2C busy")
        try:
            found = self.bus.scan()
            if len(found) != 1 or found[0] not in (0x3C, 0x3D):
                raise OSError("expected a single 0x3C or 0x3D display")
            self.address = found[0]
            self.cmd(
                0xAE,
                0xD5,
                0x80,
                0xA8,
                0x3F,
                0xD3,
                0x00,
                0x40,
                0x8D,
                0x14,
                0x20,
                0x00,
                0xA1,
                0xC8,
                0xDA,
                0x12,
                0x81,
                0x5F,
                0xD9,
                0xF1,
                0xDB,
                0x40,
                0xA4,
                0xA6,
                0x2E,
            )
        except Exception:
            self.bus.unlock()
            raise

    def cmd(self, *payload):
        self.bus.writeto(self.address, b"\x00" + bytes(payload))

    def paint(self, page):
        if len(page) != 1024:
            raise ValueError("bad image")
        # Queue a frame. A synchronous full update takes over 92 ms at 100 kHz.
        self.buffer[:] = page
        self.cursor = 0
        self.indicator = None
        self.awake = True

    def dots(self, count):
        if not self.awake:
            return
        line = b"".join(
            b"\0\0\x3c\x3c\x3c\x3c\x3c\x3c\0\0"
            if i < count
            else b"\0\0\x3c\x24\x24\x24\x24\x3c\0\0"
            for i in range(4)
        )
        self.buffer[940:980] = line
        self.indicator = line

    def service(self):
        """One I2C data write per poll (<=64 payload bytes); button feedback first."""
        if not self.awake:
            return
        if self.indicator is not None:
            self.cmd(0x21, 44, 83, 0x22, 7, 7)
            self.bus.writeto(self.address, b"\x40" + self.indicator)
            self.indicator = None
        elif self.cursor < 1024:
            off = self.cursor
            page, col = divmod(off, 128)
            self.cmd(0x21, col, col + 63, 0x22, page, page)
            self.bus.writeto(self.address, b"\x40" + bytes(self.buffer[off : off + 64]))
            self.cursor += 64
            if self.cursor == 1024 and not self.lit:
                self.cmd(0xAF)
                self.lit = True

    def sleep(self):
        if self.awake:
            self.cmd(0xAE)
            self.awake = False
            self.lit = False
            self.indicator = None
            self.cursor = 1024
