"""微型真值穷举。只依赖标准库，不取用排程器或回放器的状态和规则实现。"""

from itertools import permutations, product


_MAX_SLOTS = 12
_MAX_FEEDERS = 12
_MAX_JOBS = 7
_MAX_LAYOUTS = 20_000


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _id(value):
    return (type(value) is str and value != "" and value.strip() == value
            and all(32 <= ord(c) < 127 or ord(c) >= 160 for c in value))


def _record(obj, label, keys):
    _check(type(obj) is dict, f"{label} 应为对象")
    unexpected = [repr(key) for key in obj if key not in keys]
    if unexpected:
        raise ValueError(f"{label} 有额外字段 {'、'.join(unexpected)}，支持 {'、'.join(keys)}")


def _integer(value):
    return type(value) is int and value >= 1


def _indices(array, limit):
    _check(type(array) is list and all(_integer(x) and x <= limit for x in array),
           "槽号数组包含非法值")
    _check(len(set(array)) == len(array), "槽号不能重复")
    return set(array)


class _Instance:
    def __init__(self, problem):
        _check(type(problem) is dict and problem.get("schema") == "reelplan.problem.v1",
               "需要 reelplan.problem.v1 需求文件")
        config = problem.get("machine")
        _record(config, "机台", ("slots", "feeders", "initial", "breaks"))
        _check(_integer(config.get("slots")), "机台槽数无效")
        self.slots = config["slots"]
        self.borders = _indices(config.get("breaks", []), self.slots - 1)
        specs = config.get("feeders")
        _check(type(specs) is dict and specs, "供料器表不能为空")
        self.widths = {}
        self.allowed = {}
        codes = set()
        for part, spec in specs.items():
            _check(_id(part), "料号无效")
            _record(spec, f"供料器 {part}", ("code", "width", "starts"))
            _check(_integer(spec.get("width")), "供料器宽度无效")
            code = spec.get("code")
            _check(_id(code) and code not in codes, "盘码无效或重复")
            codes.add(code)
            self.widths[part] = spec["width"]
            if "starts" in spec:
                self.allowed[part] = _indices(spec["starts"], self.slots)
                _check(self.allowed[part], "允许的起点不能为空")

        self.initial = {}
        self.fixed = {}
        initial = config.get("initial", [])
        _check(type(initial) is list, "预装清单必须是数组")
        for i, item in enumerate(initial, 1):
            _record(item, f"预装项 {i}", ("part", "slot", "locked"))
            part, slot, lock = item.get("part"), item.get("slot"), item.get("locked", False)
            _check(_id(part) and part in self.widths and part not in self.initial,
                   "预装料号无效或重复")
            _check(type(lock) is bool and _integer(slot) and self.permits(part, slot),
                   "预装位置或锁定标记无效")
            self.initial[part] = slot
            if lock:
                self.fixed[part] = slot
        end = 0
        for slot, part in sorted((s, p) for p, s in self.initial.items()):
            _check(slot > end, "预装盘占位重叠")
            end = slot + self.widths[part] - 1

        self.needs = {}
        jobs = problem.get("jobs")
        _check(type(jobs) is list and jobs, "工单清单不能为空")
        for job in jobs:
            _check(type(job) is dict, "工单必须是对象")
            key, counts = job.get("id"), job.get("needs")
            _check(_id(key) and key not in self.needs, "工单号无效或重复")
            _check(type(counts) is dict and counts, "单个工单的需求不能为空")
            _check(all(_id(p) and p in self.widths and _integer(n) for p, n in counts.items()),
                   "需求料号未配置或用量无效")
            self.needs[key] = set(counts)

    def permits(self, part, slot):
        end = slot + self.widths[part] - 1
        return (end <= self.slots
                and (part not in self.allowed or slot in self.allowed[part])
                and not any(slot <= k < end for k in self.borders))

    def choices(self, part):
        """用 0 表示不在机。锁定盘只能留在原位，未锁定盘即使暂时闲置也枚举。"""
        if part in self.fixed:
            return [self.fixed[part]]
        return [0] + [s for s in range(1, self.slots + 1) if self.permits(part, s)]

    def layout(self, positions):
        """每种料选择一个位置。若有占位冲突，返回 None。"""
        occupied = set()
        mounted = {}
        for part, slot in zip(self.widths, positions):
            if slot == 0:
                continue
            cells = range(slot, slot + self.widths[part])
            if not occupied.isdisjoint(cells):
                return None
            occupied.update(cells)
            mounted[part] = slot
        return mounted


def oracle(problem: dict, *, budget: int = 2_000_000) -> dict:
    """穷查所有工单排列、物理布局和相邻布局对。非法输入抛 ValueError。"""
    _check(type(budget) is int and budget >= 0, "穷举预算应为非负整数")
    data = _Instance(problem)
    stats = dict(budget=budget, assignments=0, layouts=0, transitions=0, orders=0)

    def result(status, reason, loads=None, order=()):
        return dict(status=status, reason=reason, loads=loads, order=list(order), stats=stats)

    if (data.slots > _MAX_SLOTS or len(data.widths) > _MAX_FEEDERS
            or len(data.needs) > _MAX_JOBS):
        return result("unknown", "超出微型穷举规模上限")

    compatible = {job: [] for job in data.needs}
    choices = [data.choices(p) for p in data.widths]
    for positions in product(*choices):
        if stats["assignments"] >= budget:
            return result("unknown", "物理布局枚举预算耗尽")
        stats["assignments"] += 1
        mounted = data.layout(positions)
        if mounted is None:
            continue
        if stats["layouts"] >= _MAX_LAYOUTS:
            return result("unknown", "达到微型穷举布局存储上限")
        stats["layouts"] += 1
        state = frozenset(mounted.items())
        for job, need in data.needs.items():
            if need.issubset(mounted):
                compatible[job].append(state)

    for job, layouts in compatible.items():
        if not layouts:
            return result("infeasible", f"已穷举全部位置组合，工单 {job} 没有可用布局")

    initial = frozenset(data.initial.items())
    best_cost, best_order = None, ()
    for order in permutations(data.needs):
        # 同一顺序、同一步的同一物理布局有相同后继。逐层考察所有前后布局对，
        # 只需保存抵达各布局的最小累计装入数，不枚举等价前缀的重复后缀。
        previous = [(initial, 0)]
        for job in order:
            current = []
            for after in compatible[job]:
                minimum = None
                for before, cost in previous:
                    if stats["assignments"] + stats["transitions"] >= budget:
                        return result("unknown", "相邻布局穷举预算耗尽")
                    stats["transitions"] += 1
                    candidate = cost + len(after - before)
                    if minimum is None or candidate < minimum:
                        minimum = candidate
                current.append((after, minimum))
            previous = current
        cost = min(value for _, value in previous)
        stats["orders"] += 1
        if best_cost is None or cost < best_cost:
            best_cost, best_order = cost, order
    return result("optimal", "已穷举全部工单排列、物理布局及相邻布局对", best_cost, best_order)
