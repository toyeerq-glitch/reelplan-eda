"""Two-class nearest-centroid classifier. No board imports, network or clock."""

SCALE = 1024
MIN_MS = 130
MAX_MS = 1650
MAX_DIST = 180 * 180
MIN_GAP = 22000
MIN_SEPARATION = 390 * 390
MAX_REPEAT = 220 * 220
DEFAULT = ((628, 198, 198), (198, 198, 628))
MASK = (1 << 29) - 1


def elapsed(now, before):
    return (now - before) & MASK


def feature(ms):
    if len(ms) != 3 or min(ms) < MIN_MS or max(ms) > MAX_MS:
        return None
    total = sum(ms)
    x, y = [(v * SCALE + total // 2) // total for v in ms[:2]]
    return (x, y, SCALE - x - y)


def distance(u, v):
    return sum((u[i] - v[i]) * (u[i] - v[i]) for i in range(3))


def classify(model, vector):
    if vector is None:
        return "miss"
    a = distance(model[0], vector)
    b = distance(model[1], vector)
    if min(a, b) > MAX_DIST or abs(a - b) < MIN_GAP:
        return "miss"
    return "a" if a < b else "b"


def center(u, v):
    x = (u[0] + v[0]) // 2
    y = (u[1] + v[1]) // 2
    return (x, y, SCALE - x - y)


def fit(samples):
    if len(samples) != 4 or None in samples:
        return None
    a, b, c, d = samples
    if max(distance(a, b), distance(c, d)) > MAX_REPEAT:
        return None
    model = (center(a, b), center(c, d))
    if distance(*model) < MIN_SEPARATION:
        return None
    if [classify(model, v) for v in samples] != ["a", "a", "b", "b"]:
        return None
    return model


class Game:
    """Hold MODE for training. Tap MODE to cancel or return to the name."""

    def __init__(self, model=DEFAULT):
        self.model = model
        self.home()

    def home(self):
        self.last = None
        self.intervals = []
        self.train = None
        self.prompt = "home"
        return self.prompt

    def learn(self):
        self.home()
        self.train = []
        self.prompt = "a1"
        return self.prompt

    def expire(self, now):
        if self.last is not None and elapsed(now, self.last) > MAX_MS:
            self.last = None
            self.intervals = []
            return "miss" if self.train is None else "retry"
        return None

    def tap(self, now):
        if self.last is None or elapsed(now, self.last) > MAX_MS:
            self.last = now
            self.intervals = []
            return "dot1"
        delta = elapsed(now, self.last)
        if delta < MIN_MS:
            self.last = None
            self.intervals = []
            return "retry" if self.train is not None else "miss"
        self.intervals.append(delta)
        self.last = now
        if len(self.intervals) < 3:
            return "dot" + str(len(self.intervals) + 1)
        self.last = None
        vector = feature(self.intervals)
        self.intervals = []
        if self.train is None:
            return classify(self.model, vector)
        if len(self.train) % 2 and distance(vector, self.train[-1]) > MAX_REPEAT:
            return "retry"
        samples = self.train + [vector]
        if len(samples) < 4:
            self.train = samples
            self.prompt = ("a1", "a2", "b1", "b2")[len(samples)]
            return self.prompt
        new = fit(samples)
        if new is None:
            self.train = self.train[:2]
            self.prompt = "b1"
            return "different"
        self.model = new
        self.home()
        return "save"
