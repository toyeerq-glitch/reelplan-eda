"""Hardware-independent state machine. Called with active-high pressed flags."""

from packets import Receiver, load_model, remember
from rhythm import DEFAULT, Game, elapsed


class Button:
    def __init__(self):
        self.raw = False
        self.stable = False
        self.since = 0

    def event(self, now, down):
        if self.raw != down:
            self.raw = down
            self.since = now
        if self.stable != self.raw and elapsed(now, self.since) >= 24:
            self.stable = self.raw
            return 1 if down else -1
        return 0


class Device:
    def __init__(self, screen, skin, nvm, port, now, initial=DEFAULT):
        self.screen = screen
        self.skin = skin
        self.nvm = nvm
        self.port = port
        self.game = Game(load_model(nvm, skin.ident, initial))
        self.rx = Receiver()
        self.a = Button()
        self.b = Button()
        self.press = None
        self.return_delay = None
        self.beacon = None
        self.last = now
        if self.port is not None:
            self.port.timeout = 0
            self.port.write_timeout = 0
        self.show("home", now)

    def show(self, key, now):
        self.last = now
        self.return_delay = None
        if key == "save":
            key = (
                "saved"
                if remember(self.nvm, self.game.model, self.skin.ident)
                else "ram"
            )
        if key.startswith("dot"):
            self.screen.dots(int(key[-1]))
        else:
            self.screen.paint(self.skin.page(key))
        if key in ("retry", "different", "saved", "ram", "miss"):
            self.return_delay = 2100 if key != "ram" else 3500

    def update(self, now, a_down, b_down):
        a = self.a.event(now, a_down)
        b = self.b.event(now, b_down)
        if b == 1:
            self.press = now
        if self.press is not None:
            if elapsed(now, self.press) >= 1450:
                self.press = None
                self.show(self.game.learn(), now)
            elif b == -1:
                self.press = None
                self.show(self.game.home(), now)
        if a == 1 and not self.b.stable and self.press is None:
            if not self.screen.awake:
                self.show(self.game.home(), now)
            else:
                if self.return_delay is not None:
                    self.show(self.game.prompt, now)
                self.show(self.game.tap(now), now)
        result = self.game.expire(now)
        if result:
            self.show(result, now)
        if self.return_delay and elapsed(now, self.last) >= self.return_delay:
            self.show(self.game.prompt, now)
        if self.screen.awake and elapsed(now, self.last) >= 60000:
            self.game.home()
            self.screen.sleep()
        self.serial(now)
        self.screen.service()
        return self.a.stable or self.b.stable

    def serial(self, now):
        p = self.port
        if p is None:
            return
        if not p.connected:
            if self.beacon is not None:
                self.rx.reset()
                self.beacon = None
            return
        try:
            if self.beacon is None or elapsed(now, self.beacon) >= 900:
                p.write(b"EDGEDESK/1 " + self.skin.ident + b"\n")
                self.beacon = now
            if not p.in_waiting:
                return
            frame = self.rx.feed(now, p.read(min(128, p.in_waiting)))
        except (OSError, RuntimeError):
            self.rx.reset()
            return
        if frame is None:
            return
        if frame is False:
            ack = b"ERR\n"
        elif (
            self.game.train is not None
            or self.game.last is not None
            or self.press is not None
        ):
            ack = b"BUSY\n"
        else:
            self.screen.paint(frame)
            self.last = now
            self.return_delay = None
            ack = b"OK\n"
        try:
            p.write(ack)
        except (OSError, RuntimeError):
            pass
