"""Fixed-length display data, never executable code. Simple error detection only."""

import struct

from rhythm import DEFAULT, MIN_SEPARATION, SCALE, distance, elapsed

FRAMES = (
    "home",
    "a",
    "b",
    "miss",
    "a1",
    "a2",
    "b1",
    "b2",
    "retry",
    "different",
    "saved",
    "ram",
)
SLOT = 28
SIZE = 1024
PREFIX = b"EDP1"


def checksum(blob):
    a = 1
    b = 0
    for x in blob:
        a = (a + x) % 65521
        b = (b + a) % 65521
    return (b << 16) | a


def checked(raw):
    if len(raw) < 5 or checksum(raw[:-4]) != struct.unpack("<I", raw[-4:])[0]:
        raise ValueError("checksum")
    return raw[:-4]


def valid_id(ident):
    return (
        isinstance(ident, (bytes, bytearray))
        and len(ident) == 8
        and all(x in b"0123456789abcdef" for x in ident)
    )


def restore(nvm, ident=None):
    if nvm is None or len(nvm) < SLOT:
        return None
    try:
        blob = checked(bytes(nvm[:SLOT]))
    except (ValueError, OSError):
        return None
    if (
        blob[:4] != b"EDR2"
        or not valid_id(blob[4:12])
        or (ident is not None and blob[4:12] != ident)
    ):
        return None
    values = struct.unpack("<6H", blob[12:])
    model = (values[:3], values[3:])
    if (
        min(values) < 1
        or any(sum(v) != SCALE for v in model)
        or distance(*model) < MIN_SEPARATION
    ):
        return None
    return model


def preset(raw, ident):
    result = restore(raw, ident)
    if len(raw) != SLOT or result is None:
        raise ValueError("wrong rhythm data or design ID")
    return result


def remember(nvm, model, ident):
    """Never overwrite a different application's data. One write per changed model."""
    try:
        if nvm is None or len(nvm) < SLOT:
            return False
        if not valid_id(ident):
            return False
        current = restore(nvm, ident)
        if current == model:
            return True
        # Only take an otherwise empty region on a clean module.
        if current is None and not (
            all(x == 0 for x in nvm) or all(x == 255 for x in nvm)
        ):
            return False
        payload = b"EDR2" + ident + struct.pack("<6H", *(model[0] + model[1]))
        nvm[:SLOT] = payload + struct.pack("<I", checksum(payload))
        return model == restore(nvm, ident)
    except (ValueError, RuntimeError, OSError, TypeError):
        return False


def load_model(nvm, ident, initial=DEFAULT):
    return restore(nvm, ident) or initial


class Skin:
    """EDK1, 8 ASCII board ID bytes, then twelve pages of 1024 pixels bytes + checksum."""

    def __init__(self, file):
        header = file.read(12)
        if (
            len(header) != 12
            or header[:4] != b"EDK1"
            or not valid_id(header[4:])
        ):
            raise ValueError("skin id")
        self.ident = header[4:]
        # Cache the twelve checked screens at boot (12 KiB of pixel data).
        # File reads and per-byte Python checksums stay out of the timing loop.
        self.pages = {}
        for key in FRAMES:
            raw = checked(file.read(SIZE + 4))
            if len(raw) != SIZE:
                raise ValueError("skin size")
            self.pages[key] = raw
        if file.read(1):
            raise ValueError("skin length")

    def page(self, key):
        return self.pages[key]


class Receiver:
    """Small bounded decoder. Discard stale fragments and resynchronize on the next frame."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.data = bytearray()
        self.last = None

    def feed(self, now, block):
        if self.last is not None and elapsed(now, self.last) > 1500:
            self.reset()
        if not block:
            return None
        self.last = now
        self.data.extend(block[:128])
        while self.data and self.data[:4] != PREFIX[: min(4, len(self.data))]:
            del self.data[0]
        if len(self.data) < SIZE + 8:
            return None
        frame = self.data[4 : SIZE + 8]
        self.reset()
        try:
            return checked(frame)
        except ValueError:
            return False
