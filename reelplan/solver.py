"""Deterministic order and feeder placement search. See docs/solver.md for proofs."""

from bisect import bisect_left
from collections import Counter, defaultdict
from itertools import combinations, islice, pairwise

from .machine import validate_problem


# One physical reel per part. Keep locks outside the search, restore them on output.
State = dict[str, int]
Route = list[tuple[int, State]]


class _Limit(Exception):
    """The requested node budget would be exceeded."""


class _Impossible(Exception):
    """A single job provably cannot fit even with all movable reels removed."""


def _banks(machine: dict, locked: State, widths: dict) -> list[tuple[int, int]]:
    """Unlocked, half-open intervals split at every bank boundary."""
    blocked = [(s, s + widths[p]) for p, s in locked.items()]
    blocked.extend((s + 1, s + 1) for s in machine.get("breaks", []))
    end = machine["slots"] + 1
    blocked.append((end, end))
    banks = []
    first = 1
    for start, stop in sorted(blocked):
        if first < start:
            banks.append((first, start))
        first = stop
    return banks


def _domain(feeder: dict, banks: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Allowed start intervals. A large slot count need not allocate a large list."""
    width = feeder["width"]
    starts = sorted(feeder["starts"]) if "starts" in feeder else None
    result = []
    for left, right in banks:
        stop = right - width + 1
        if stop <= left:
            continue
        if starts is None:
            result.append((left, stop))
        else:
            for s in starts[bisect_left(starts, left):bisect_left(starts, stop)]:
                result.append((s, s + 1))
    return result


class _Case:
    def __init__(self, problem: dict):
        machine = problem["machine"]
        feeders = machine["feeders"]
        self.width = {p: f["width"] for p, f in feeders.items()}
        self.initial: State = {}
        self.locked: State = {}
        for item in machine.get("initial", []):
            target = self.locked if item.get("locked") else self.initial
            target[item["part"]] = item["slot"]
        self.ids = [job["id"] for job in problem["jobs"]]
        self.jobs = [frozenset(job["needs"]) - self.locked.keys() for job in problem["jobs"]]
        self.uses = Counter(p for required in self.jobs for p in required)
        self.banks = _banks(machine, self.locked, self.width)
        self.capacity = sum(stop - start for start, stop in self.banks)
        self.domain = {p: _domain(feeders[p], self.banks) for p in self.uses}
        self.options = {p: sum(b - a for a, b in spans) for p, spans in self.domain.items()}
        self.symmetric = all(
            self.width[p] == 1 and "starts" not in feeders[p]
            for p in self.uses.keys() | self.initial.keys()
        )
        locks = sorted(self.locked.items(), key=lambda item: item[1])
        self.lock_info = "，锁定 " + "、".join(f"{p}@槽{s}" for p, s in locks) if locks else ""

    def check_capacity(self) -> None:
        for index, required in enumerate(self.jobs):
            for p in sorted(required):
                if not self.options[p]:
                    raise _Impossible(
                        f"工单 {self.ids[index]} 的料盘 {p} 需连续 {self.width[p]} 槽，"
                        f"按允许起点和分区找不到合法位置{self.lock_info}。"
                    )
            demand = sum(self.width[p] for p in required)
            if demand > self.capacity:
                raise _Impossible(
                    f"工单 {self.ids[index]} 需要 {demand} 个可用槽，机台仅有 "
                    f"{self.capacity} 个{self.lock_info}。"
                )

    def advance(self, before: State, assigned: State) -> State:
        """Keep every old idle reel that does not collide with a required reel."""
        if self.symmetric:
            used = set(assigned.values())
            idle = {p: s for p, s in before.items() if s not in used}
        else:
            taken = sorted((s, s + self.width[p]) for p, s in assigned.items())
            idle = {}
            for p, s in before.items():
                # The last selected span starting below this end is the only
                # one we need to check, since selected spans never overlap.
                i = bisect_left(taken, (s + self.width[p],)) - 1
                if i < 0 or taken[i][1] <= s:
                    idle[p] = s
        return idle | assigned  # a moved reel exists only at its new start

    def unit_layouts(self, required: set, state: State, uses: Counter):
        """For interchangeable slots branch only on which live idle reels to evict."""
        held = {p: state[p] for p in required if p in state}
        missing = sorted(required - state.keys())
        used = set(state.values())
        vacant = (s for a, b in self.banks for s in range(a, b) if s not in used)
        free = list(islice(vacant, len(missing)))
        count = len(missing) - len(free)
        idle = sorted(state.keys() - required, key=lambda p: (uses[p], state[p]))
        dead = min(count, sum(not uses[p] for p in idle))
        free.extend(state[p] for p in idle[:dead])
        for evict in combinations(idle[dead:], count - dead):
            slots = sorted(free + [state[p] for p in evict])
            yield held | dict(zip(missing, slots))

    def positions(self, part: str, chosen: State, state: State, required: set, uses: Counter):
        """Rank legal starts by sweeping intervals, without enumerating every slot."""
        w = self.width[part]
        old = state.get(part)
        if old is not None and all(
            old + w <= s or s + self.width[p] <= old for p, s in chosen.items()
        ):
            yield old

        # A feeder starting at s with width v forbids [s-w+1, s+v).
        # Field 0 is 1 in the legal domain minus all hard conflicts.
        # The remaining fields rank displacement of unassigned residents.
        events = defaultdict(lambda: [0, 0, 0, 0])

        def mark(left, right, weights):
            for i, amount in enumerate(weights):
                events[left][i] += amount
                events[right][i] -= amount

        for a, b in self.domain[part]:
            mark(a, b, (1, 0, 0, 0))
        for p, s in chosen.items():
            mark(s - w + 1, s + self.width[p], (-1, 0, 0, 0))
        for p, s in state.items():
            if p != part and p not in chosen:
                mark(s - w + 1, s + self.width[p], (0, int(p in required), 1, uses[p]))
        available = needed = hits = weight = 0
        ranked = []
        for a, b in pairwise(sorted(events)):
            active, mandatory, occupied, frequency = events[a]
            available += active
            needed += mandatory
            hits += occupied
            weight += frequency
            if available == 1:
                ranked.append((needed, hits, weight, a, b))
        for _, _, _, a, b in sorted(ranked):
            for s in range(a, b):
                if s != old:
                    yield s


def _added(state: State, layout: State) -> int:
    return sum(state.get(p) != s for p, s in layout.items())


def _rows(state: State) -> list[dict]:
    return [{"slot": s, "part": p} for p, s in sorted(state.items(), key=lambda item: item[1])]


def _actions(case: _Case, route: Route) -> tuple[list[dict], dict]:
    state = case.initial
    steps = []
    loads = unloads = changes = 0
    for index, layout in route:
        after = case.advance(state, layout)
        keep = {p: s for p, s in state.items() if after.get(p) == s}
        unload = {p: s for p, s in state.items() if p not in keep}
        load = {p: s for p, s in after.items() if p not in keep}
        if steps and (unload or load):
            changes += 1
        loads += len(load)
        unloads += len(unload)
        steps.append({
            "job": case.ids[index], "keep": _rows(keep | case.locked),
            "unload": _rows(unload), "load": _rows(load), "after": _rows(after | case.locked),
        })
        state = after
    first = len(steps[0]["load"])
    return steps, {
        "loads": loads, "unloads": unloads, "first_loads": first,
        "changeover_loads": loads - first, "changeovers": changes,
    }


class _TreeBound:
    """Minimum spanning tree on pairwise, capacity-only transition lower bounds."""

    def __init__(self, case: _Case):
        n = len(case.jobs)
        self.cache = {}
        self.edges = [[0] * n for _ in range(n)] if n <= 32 else []
        if not self.edges:
            return
        for i, j in combinations(range(n), 2):
            widths = [case.width[p] for p in case.jobs[i] | case.jobs[j]]
            excess = sum(widths) - case.capacity
            if excess > 0:
                # Even removing the widest reels first must free this many slots.
                for k, width in enumerate(sorted(widths, reverse=True), 1):
                    excess -= width
                    if excess <= 0:
                        self.edges[i][j] = self.edges[j][i] = k
                        break

    def weight(self, pending: tuple[int, ...]) -> int:
        if not self.edges or len(pending) < 2:
            return 0
        if pending in self.cache:
            return self.cache[pending]
        # Prim's algorithm. Only the weight matters.
        frontier = {j: self.edges[pending[0]][j] for j in pending[1:]}
        weight = 0
        while frontier:
            closest = min(frontier, key=frontier.get)
            weight += frontier.pop(closest)
            for other in frontier:
                frontier[other] = min(frontier[other], self.edges[closest][other])
        if len(self.cache) < 8192:
            self.cache[pending] = weight
        return weight


class _Search:
    def __init__(self, case: _Case, strategy: str, budget: int):
        self.case = case
        self.strategy = strategy
        self.budget = budget
        self.nodes = 0
        self.greedy_starts = 0
        self.pruned = 0
        self.seen = {}
        self.route: Route = []
        self.cost = None
        self.seed_cost = None
        self.pending = tuple(range(len(case.jobs)))
        self.distinct = len(case.uses.keys() - case.initial.keys())
        self.tree = _TreeBound(case)
        first = min(len(required - case.initial.keys()) for required in case.jobs)
        self.tree_bound = first + self.tree.weight(self.pending)
        self.bound = max(self.distinct, self.tree_bound)

    def tick(self) -> None:
        if self.nodes >= self.budget:
            raise _Limit
        self.nodes += 1

    def layouts(self, index: int, state: State, uses: Counter):
        """Enumerate mandatory assignments. The first is the heuristic choice."""
        self.tick()
        required = self.case.jobs[index]
        if not required:
            yield {}
            return
        if self.case.symmetric:
            for i, layout in enumerate(self.case.unit_layouts(required, state, uses)):
                if i:
                    self.tick()
                yield layout
            return
        order = sorted(required, key=lambda p: (
            self.case.options[p], p not in state, -self.case.width[p], p,
        ))
        chosen = {}
        stack = [self.case.positions(order[0], chosen, state, required, uses)]
        while stack:
            depth = len(stack) - 1
            part = order[depth]
            chosen.pop(part, None)
            slot = next(stack[-1], None)
            if slot is None:
                stack.pop()
                continue
            self.tick()
            chosen[part] = slot
            if len(stack) == len(order):
                yield chosen.copy()
            else:
                stack.append(self.case.positions(order[depth + 1], chosen, state, required, uses))

    def save(self, route: Route, cost: int) -> None:
        if self.cost is None or cost < self.cost:
            self.route = route.copy()
            self.cost = cost

    def seed(self, start: int | None) -> None:
        """A complete fixed-order run (None) or greedy run from a specified job."""
        pending = dict.fromkeys(self.pending)
        uses = self.case.uses.copy()
        state = self.case.initial
        route = []
        cost = 0
        for pos in self.pending:
            if start is None:
                index = pos
            elif not pos:
                index = start
            else:
                index = min(pending, key=lambda i: len(self.case.jobs[i] - state.keys()))
            del pending[index]
            layout = next(self.layouts(index, state, uses), None)
            if layout is None:
                # A full layout search never fixes any movable prior reel in place.
                raise _Impossible(
                    f"工单 {self.case.ids[index]} 的所有合法起点组合均有占位冲突"
                    f"{self.case.lock_info}。"
                )
            route.append((index, layout))
            cost += _added(state, layout)
            state = self.case.advance(state, layout)
            uses.subtract(self.case.jobs[index])
        if start is not None:
            self.greedy_starts += 1
        self.save(route, cost)
        self.seed_cost = self.cost

    def expand(self, pending: tuple[int, ...], state: State, cost: int):
        """Generate children of one joint search state in deterministic order."""
        missing = {i: len(self.case.jobs[i] - state.keys()) for i in pending}
        for index in pending:
            if not missing[index]:
                # Execute a covered job now for free. No later job depends on it.
                self.tick()
                held = {p: state[p] for p in self.case.jobs[index]}
                yield index, held, tuple(i for i in pending if i != index), state, cost
                return
        uses = Counter(p for i in pending for p in self.case.jobs[i])
        residual = max(len(uses.keys() - state.keys()), min(missing.values()) + self.tree.weight(pending))
        if cost + residual >= self.cost:
            self.pruned += 1
            return
        live = state.keys() & uses.keys()
        key = (pending, frozenset(live) if self.case.symmetric else frozenset((p, state[p]) for p in live))
        if key in self.seen and self.seen[key] <= cost:
            self.pruned += 1
            return
        if len(self.seen) < 50000:
            self.seen[key] = cost
        for index in sorted(pending, key=missing.get):
            rest = tuple(i for i in pending if i != index)
            for layout in self.layouts(index, state, uses):
                total = cost + _added(state, layout)
                if total < self.cost:
                    yield index, layout, rest, self.case.advance(state, layout), total
                else:
                    self.pruned += 1

    def exact(self) -> None:
        """Depth-first branch and bound. The explicit stack avoids recursion limits."""
        route = []
        stack = [self.expand(self.pending, self.case.initial, 0)]
        while stack:
            child = next(stack[-1], None)
            if child is None:
                stack.pop()
                if route:
                    route.pop()
                continue
            index, layout, pending, state, cost = child
            route.append((index, layout))
            if pending:
                stack.append(self.expand(pending, state, cost))
            else:
                self.save(route, cost)
                route.pop()
                if self.cost == self.bound:
                    return

    def run(self) -> dict:
        exhausted = False
        proof = "none"
        try:
            self.case.check_capacity()
            if self.strategy in ("input", "joint"):
                self.seed(None)
            if self.strategy != "input":
                starts = (0,) if self.strategy == "greedy" else self.pending
                for start in starts:
                    if self.cost == self.bound:
                        break
                    self.seed(start)
            if self.strategy == "joint" and self.cost != self.bound:
                self.exact()
                if self.cost != self.bound:
                    proof = "search"
                    self.bound = self.cost
            if self.cost == self.bound:
                status = "optimal"
                if proof == "search":
                    reason = f"已穷尽可能改进的工单和槽位组合，最少装入 {self.cost} 次。"
                else:
                    proof = "bound"
                    reason = f"装入 {self.cost} 次，已达到全局下界。"
            else:
                status = "feasible"
                reason = f"已生成可行方案，装入次数与下界相差 {self.cost - self.bound} 次。"
        except _Limit:
            exhausted = True
            if self.cost is None:
                status = "unknown"
                reason = "搜索节点预算用尽，尚未找到完整方案，无法判定可行性。"
            else:
                status = "feasible"
                reason = "搜索节点预算用尽，已保留完整可行方案，尚未证明最优。"
        except _Impossible as exc:
            status = "infeasible"
            proof = "packing"
            reason = str(exc)
        steps, totals = _actions(self.case, self.route) if self.route else ([], None)
        return {
            "schema": "reelplan.plan.v1", "strategy": self.strategy, "status": status,
            "lower_bound": self.bound, "reason": reason, "steps": steps, "totals": totals,
            "stats": {
                "budget": self.budget, "nodes": self.nodes, "budget_exhausted": exhausted,
                "proof": proof, "gap": None if self.cost is None else self.cost - self.bound,
                "distinct_bound": self.distinct, "tree_bound": self.tree_bound,
                "greedy_starts": self.greedy_starts, "seed_loads": self.seed_cost,
                "states": len(self.seen), "pruned": self.pruned,
                "symmetric_slots": self.case.symmetric,
            },
        }


def solve(problem: dict, strategy: str = "joint", *, budget: int = 200000) -> dict:
    """Return a reelplan.plan.v1 dictionary or raise ValueError for invalid inputs."""
    validate_problem(problem)
    if strategy not in ("input", "greedy", "multistart", "joint"):
        raise ValueError("strategy 必须是 input、greedy、multistart 或 joint")
    if type(budget) is not int or budget < 0:
        raise ValueError("budget 必须是非负整数")
    return _Search(_Case(problem), strategy, budget).run()
