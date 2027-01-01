"""EDC2 RGB565 transport for 320×240. Buffer = ten rows, never an entire RGB frame."""

from device import Button
from packets import checksum
from rhythm import elapsed
import struct

MAGIC = b"EDC2"
WIDTH = 320
HEIGHT = 240
ROWS = 10
COUNT = HEIGHT // ROWS
PAYLOAD = WIDTH * ROWS * 2
SIZE = PAYLOAD + 12


class Stream:
    def __init__(self, lcd):
        self.lcd = lcd
        self.record = bytearray(SIZE)
        self.view = memoryview(self.record)
        self.last = None
        self.sequence = None
        self.pos = 0
        self.next = 0
        self.ready = False

    def clear(self):
        self.lcd.dark()
        self.pos = self.next = 0
        self.ready = False
        self.sequence = self.last = None

    def receive(self, now, chunk):
        if (self.pos or self.sequence is not None) and elapsed(now, self.last) > 1800:
            self.clear()
        if not chunk:
            return None
        self.last = now
        n = len(chunk)
        if n > SIZE - self.pos:
            self.clear()
            return b"ERR\n"
        self.view[self.pos : self.pos + n] = chunk
        self.pos += n
        prefix = min(4, self.pos)
        if bytes(self.view[:prefix]) != MAGIC[:prefix]:
            self.clear()
            return b"ERR\n"
        if self.pos >= 8 and (self.record[6] >= COUNT or self.record[7] != 255 - self.record[6]):
            self.clear()
            return b"ERR\n"
        if self.pos < SIZE:
            return None
        self.pos = 0
        seq, band, other = struct.unpack_from("<HBB", self.record, 4)
        actual = checksum(self.view[4 : SIZE - 4])
        expected = struct.unpack_from("<I", self.record, SIZE - 4)[0]
        if band >= COUNT or other != 255 - band or expected != actual:
            self.clear()
            return b"ERR\n"
        if band == 0:
            self.sequence = seq
            self.next = 0
        if seq != self.sequence or band != self.next:
            self.clear()
            return b"ERR\n"
        self.lcd.rows(ROWS * band, self.view[8 : SIZE - 4])
        self.next += 1
        if self.next == COUNT:
            self.ready = True
            self.lcd.visible()
            self.sequence = None
        return ("PIX %d %d\n" % (seq, band)).encode()


class Controller:
    def __init__(self, channel, lcd):
        self.channel = channel
        channel.timeout = 0
        channel.write_timeout = 0.02
        self.stream = Stream(lcd)
        self.ping = None
        self.drain_at = None
        self.buttons = (Button(), Button())
        self.holds = [None, None]

    def clear(self):
        self.drain_at = None
        self.stream.clear()
        self.ping = None
        self.holds = [None, None]

    def update(self, now, down_a, down_b):
        p = self.channel
        if not p.connected:
            if self.ping is not None:
                self.clear()
                self.drain_at = now
            return False
        if self.stream.last is not None and elapsed(now, self.stream.last) >= 30000:
            self.clear()
        try:
            # A bad header can be rejected before the rest of a 6412-byte
            # packet has arrived. Drain its tail silently, including any magic
            # sequences inside pixel data. Resume only after an idle interval
            # and a new beacon. The host reconnects and waits for that beacon.
            if self.drain_at is not None:
                waiting = p.in_waiting
                if waiting:
                    p.read(min(waiting, 512))
                    self.drain_at = now
                    return False
                if elapsed(now, self.drain_at) < 180:
                    return False
                self.drain_at = self.ping = None
            if self.ping is None or elapsed(now, self.ping) >= 950:
                p.write(b"GULL/2 ed020002\n")
                self.ping = now
            for i, (key, down) in enumerate(zip(self.buttons, (down_a, down_b))):
                event = key.event(now, down)
                if event == 1:
                    self.holds[i] = now
                elif event == -1 and self.holds[i] is not None:
                    long = elapsed(now, self.holds[i]) >= 1100
                    self.holds[i] = None
                    if self.stream.ready:
                        p.write(
                            ((b"PAGE\n", b"ACK\n"), (b"MODEL\n", b"TOGGLE\n"))[i][long]
                        )
            waiting = p.in_waiting
            block = (
                p.read(min(waiting, 512, SIZE - self.stream.pos)) if waiting else None
            )
        except (RuntimeError, OSError):
            self.clear()
            self.drain_at = now
            return False
        response = self.stream.receive(now, block)
        if response is not None:
            if response == b"ERR\n":
                self.clear()
                self.drain_at = now
            try:
                p.write(response)
            except (RuntimeError, OSError):
                self.clear()
                self.drain_at = now
        return self.buttons[0].stable or self.buttons[1].stable
