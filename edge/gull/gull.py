"""EdgeDesk two-key companion firmware. Never stores a personal budget or clock."""

from device import Button
from packets import Receiver
from rhythm import elapsed


class Link:
    def __init__(self, channel, screen, ident):
        if len(ident) != 8 or any(c not in b"0123456789abcdef" for c in ident):
            raise ValueError("expected eight hexadecimal characters")
        self.channel = channel
        self.channel.timeout = 0
        self.channel.write_timeout = 0
        self.hello = b"GULL/1 " + ident + b"\n"
        self.screen = screen
        self.receiver = Receiver()
        self.a = Button()
        self.b = Button()
        self.down = [None, None]
        self.last = None
        self.ping = None

    def stop(self):
        self.receiver.reset()
        self.down = [None, None]
        self.last = self.ping = None
        self.screen.sleep()

    def keys(self, now, a, b):
        for i, (key, pressed) in enumerate(((self.a, a), (self.b, b))):
            event = key.event(now, pressed)
            if event == 1:
                self.down[i] = now
            if event == -1 and self.down[i] is not None:
                long = elapsed(now, self.down[i]) >= 1100
                self.down[i] = None
                if self.last is not None:
                    self.channel.write(
                        ((b"PAGE\n", b"ACK\n"), (b"MODEL\n", b"TOGGLE\n"))[i][long]
                    )

    def step(self, now, a, b):
        p = self.channel
        if not p.connected:
            if self.ping is not None:
                self.stop()
            return False
        if self.last is not None and elapsed(now, self.last) >= 30000:
            self.stop()
        try:
            if self.ping is None or elapsed(now, self.ping) >= 900:
                p.write(self.hello)
                self.ping = now
            self.keys(now, a, b)
            block = p.read(min(128, p.in_waiting)) if p.in_waiting else None
        except (OSError, RuntimeError):
            self.stop()
            return False
        packet = self.receiver.feed(now, block)
        if packet is not None:
            if packet is not False:
                self.screen.paint(packet)
                self.last = now
            try:
                p.write(b"ERR\n" if packet is False else b"OK\n")
            except (RuntimeError, OSError):
                self.stop()
                return False
        self.screen.service()
        return self.a.stable or self.b.stable
