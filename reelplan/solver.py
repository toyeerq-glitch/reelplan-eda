"""Deterministic order and feeder placement search. See docs/solver.md for proofs."""

from bisect import bisect_left
from collections import Counter, defaultdict, deque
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
                if result and result[-1][1] == s:
                    result[-1] = (result[-1][0], s + 1)
                else:
                    result.append((s, s + 1))
    return result


def _overflow(widths: list[int], capacity: int) -> int:
    """Keep the narrowest reels first to bound how many must be absent."""
    if sum(widths) <= capacity:
        return 0
    for kept, width in enumerate(sorted(widths)):
        if width > capacity:
            return len(widths) - kept
        capacity -= width
    return 0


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
        self.jobs = [job["needs"].keys() - self.locked.keys() for job in problem["jobs"]]
        self.uses = Counter(p for required in self.jobs for p in required)
        # Enable dense bit counts only for modest catalogs. Sparse part IDs and
        # a huge number of slots must never become indices in a machine bitset.
        self.bits = {}
        if len(self.jobs) >= 16 and len(self.uses) <= 2048:
            self.bits = {p: 1 << i for i, p in enumerate(sorted(self.uses))}
            self.masks = [sum(self.bits[p] for p in required) for required in self.jobs]
        self.banks = _banks(machine, self.locked, self.width)
        self.capacity = sum(stop - start for start, stop in self.banks)
        self.demand = [sum(self.width[p] for p in required) for required in self.jobs]
        self.domain = {p: _domain(feeders[p], self.banks) for p in self.uses}
        self.options = {p: sum(b - a for a, b in spans) for p, spans in self.domain.items()}
        self.flexible = {
            p for p in self.uses if self.width[p] == 1 and self.options[p] == self.capacity
        }
        self.domain_key = {p: (self.width[p], tuple(self.domain[p])) for p in self.uses}
        self.symmetric = self.uses.keys() <= self.flexible and all(
            self.width[p] == 1 for p in self.initial
        )
        locks = sorted(self.locked.items(), key=lambda item: item[1])
        self.lock_info = "，锁定 " + "、".join(f"{p}@槽{s}" for p, s in locks) if locks else ""

    def missing(self, pending, state: State) -> dict[int, int]:
        if self.bits:
            absent = ~sum(self.bits.get(p, 0) for p in state)
            return {i: (absent & self.masks[i]).bit_count() for i in pending}
        return {i: len(self.jobs[i] - state.keys()) for i in pending}

    def check_capacity(self) -> None:
        for index, required in enumerate(self.jobs):
            for p in sorted(required):
                if not self.options[p]:
                    raise _Impossible(
                        f"工单 {self.ids[index]} 的料盘 {p} 需连续 {self.width[p]} 槽，"
                        f"按允许起点和分区找不到合法位置{self.lock_info}。"
                    )
            demand = self.demand[index]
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

    def predecessors(self, order: list[str], state: State, uses: Counter) -> dict[str, str]:
        """Order equivalent starts only for missing reels used for the final time."""
        tail = {}
        previous = {}
        for p in order:
            if p not in state and uses[p] == 1:
                key = self.domain_key[p]
                if key in tail:
                    previous[p] = tail[key]
                tail[key] = p
        return previous

    def displaced(self, part: str, slot: int, state: State, uses: Counter) -> set[str]:
        """Live reels forced off their current starts by this placement."""
        end = slot + self.width[part]
        return {
            p for p, s in state.items() if p in uses and (
                (p == part and slot != s)
                or (p != part and slot < s + self.width[p] and s < end)
            )
        }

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
        self.edges = [[0] * n for _ in range(n)] if n <= 128 else []
        if not self.edges:
            return
        for i, j in combinations(range(n), 2):
            widths = [case.width[p] for p in case.jobs[i] | case.jobs[j]]
            self.edges[i][j] = self.edges[j][i] = _overflow(widths, case.capacity)

    def weight(self, pending: tuple[int, ...]) -> int:
        if not self.edges or len(pending) < 2 or 32 < len(pending) < len(self.edges):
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
        self.lookahead_cost = None
        self.pending = tuple(range(len(case.jobs)))
        self.distinct = len(case.uses.keys() - case.initial.keys())
        self.tree = _TreeBound(case)
        self.first = min(len(required - case.initial.keys()) for required in case.jobs)
        self.tree_bound = self.first + self.tree.weight(self.pending)
        self.bound = max(self.distinct, self.tree_bound)

    def tick(self) -> None:
        if self.nodes >= self.budget:
            raise _Limit
        self.nodes += 1

    def augment(self, start: str, chosen: State, state: State, required: set, uses: Counter) -> bool:
        """Find an alternating path from an unmatched single-slot part to a free slot."""
        owner = {s: p for p, s in chosen.items()}
        parent = {start: None}
        frontier = deque([start])
        while frontier:
            p = frontier.popleft()
            for slot in self.case.positions(p, {}, state, required, uses):
                self.tick()
                other = owner.get(slot)
                if other is None:
                    while p is not None:
                        chosen[p], slot = slot, chosen.get(p)
                        p = parent[p]
                    return True
                if other not in parent:
                    parent[other] = p
                    frontier.append(other)
        return False

    def layouts(self, index: int, state: State, uses: Counter, *, margin: int | None = None):
        """Enumerate mandatory assignments. The first is the heuristic choice."""
        self.tick()
        required = self.case.jobs[index]
        if not required:
            yield {}
            return
        if self.case.symmetric or (margin is not None and uses.keys() <= self.case.flexible):
            # Remaining jobs can treat slots as interchangeable after an earlier
            # constrained or wide idle reel loses its final use.
            active = state if self.case.symmetric else {p: state[p] for p in state if p in uses}
            for i, layout in enumerate(self.case.unit_layouts(required, active, uses)):
                if i:
                    self.tick()
                yield layout
            return
        # When matching the distinct-parts bound is the only improvement,
        # displacing *any* live resident would force one excess future load.
        chosen = {p: s for p, s in state.items() if p in uses} if margin == 0 else {}
        order = sorted(required - chosen.keys(), key=lambda p: (
            self.case.options[p], p not in state, -self.case.width[p], p,
        ))
        if not order:
            yield {p: chosen[p] for p in required}
            return
        if margin is None and all(self.case.width[p] == 1 for p in order):
            # For a heuristic we need just one layout. Use alternating paths
            # to repair a greedy dead end without trying every permutation.
            for p in order:
                slot = next(self.case.positions(p, chosen, state, required, uses), None)
                if slot is not None:
                    self.tick()
                    chosen[p] = slot
                elif not self.augment(p, chosen, state, required, uses):
                    return
            yield chosen
            return

        predecessor = self.case.predecessors(order, state, uses) if margin is not None else {}
        track = margin is not None and 0 < margin < len(state)
        lost = [set() for _ in range(len(order) + 1)] if track else []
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
            if part in predecessor and slot < chosen[predecessor[part]]:
                self.pruned += 1
                continue
            if track:
                lost[depth + 1] = lost[depth] | self.case.displaced(part, slot, state, uses)
                if len(lost[depth + 1]) > margin:
                    self.pruned += 1
                    continue
            chosen[part] = slot
            if len(stack) == len(order):
                yield {p: chosen[p] for p in required}
            else:
                stack.append(self.case.positions(order[depth + 1], chosen, state, required, uses))

    def save(self, route: Route, cost: int) -> None:
        if self.cost is None or cost < self.cost:
            self.route = route.copy()
            self.cost = cost

    def build(self, start: int | None, refit: list[int] | None = None) -> tuple[Route, int]:
        """Run in input order, from a greedy start, or refit a specific order."""
        pending = dict.fromkeys(self.pending)
        order = self.pending if refit is None else refit
        if refit is not None:
            later = defaultdict(deque)
            for pos, index in enumerate(order):
                for part in self.case.jobs[index]:
                    later[part].append(pos)
            uses = Counter({p: len(order) - times[0] for p, times in later.items()})
        else:
            uses = self.case.uses.copy()
        state = self.case.initial
        route = []
        cost = 0
        for turn, candidate in enumerate(order):
            if start is None:
                index = candidate
            elif turn == 0:
                index = start
            else:
                missing = self.case.missing(pending, state)
                index = min(pending, key=missing.get)
            del pending[index]
            layout = next(self.layouts(index, state, uses), None)
            if layout is None:
                # A full layout search never fixes any movable prior reel in place.
                raise _Impossible(
                    f"工单 {self.case.ids[index]} 的料盘 {'、'.join(sorted(self.case.jobs[index]))}"
                    f" 在允许起点和分区内无法同时放置{self.case.lock_info}。"
                )
            route.append((index, layout))
            cost += _added(state, layout)
            state = self.case.advance(state, layout)
            if refit is not None:
                for part in self.case.jobs[index]:
                    times = later[part]
                    times.popleft()
                    uses[part] = len(order) - times[0] if times else 0
            else:
                uses.subtract(self.case.jobs[index])
        return route, cost

    def seed(self, start: int | None) -> None:
        route, cost = self.build(start)
        if start is not None:
            self.greedy_starts += 1
        if self.seed_cost is not None and self.seed_cost <= cost:
            return
        self.seed_cost = cost
        self.save(route, cost)
        if (self.strategy == "joint" and self.cost != self.bound
                and min(self.case.demand) < self.case.capacity):
            # Refit every improving baseline. Evict reels needed farthest in
            # the future before nearer ones, with the order now known.
            route, cost = self.build(None, [i for i, _ in route])
            if self.lookahead_cost is None or self.lookahead_cost > cost:
                self.lookahead_cost = cost
            self.save(route, cost)

    def expand(self, pending: tuple[int, ...], state: State, cost: int, uses: Counter):
        """Generate children of one joint search state in deterministic order."""
        missing = self.case.missing(pending, state)
        absent = len(uses.keys() - state.keys())
        tree = self.tree.weight(pending)
        if cost + max(absent, min(missing.values()) + tree) >= self.cost:
            self.pruned += 1
            return
        live = state.keys() & uses.keys()
        flexible = uses.keys() <= self.case.flexible
        signature = frozenset(live) if flexible else frozenset((p, state[p]) for p in live)
        key = (pending, signature)
        if key in self.seen and self.seen[key] <= cost:
            self.pruned += 1
            return
        if len(self.seen) < 50000:
            self.seen[key] = cost
        for index in sorted(pending, key=missing.get):
            # Making room for this job can force live reels off the machine.
            # For unit slots the number of compulsory later reloads is exact.
            margin = self.cost - cost - absent - 1
            if margin < 0:
                return
            required = self.case.jobs[index]
            if flexible:
                losses = max(0, len(live) + missing[index] - self.case.capacity)
            else:
                idle_widths = [self.case.width[p] for p in live - required]
                losses = _overflow(idle_widths, self.case.capacity - self.case.demand[index])
            if cost + missing[index] + tree >= self.cost or losses > margin:
                self.tick()
                self.pruned += 1
                continue
            rest = tuple(i for i in pending if i != index)
            future = uses.copy()
            for part in required:
                future[part] -= 1
                if not future[part]:
                    del future[part]
            if not missing[index]:
                # A covered job can run now for free. No later job depends on it.
                self.tick()
                held = {p: state[p] for p in required}
                yield index, held, rest, state, cost, future
                return
            for layout in self.layouts(index, state, uses, margin=margin):
                total = cost + (missing[index] if flexible else _added(state, layout))
                if total < self.cost:
                    yield index, layout, rest, self.case.advance(state, layout), total, future
                else:
                    self.pruned += 1

    def exact(self) -> None:
        """Depth-first branch and bound. The explicit stack avoids recursion limits."""
        route = []
        stack = [self.expand(self.pending, self.case.initial, 0, self.case.uses)]
        while stack:
            child = next(stack[-1], None)
            if child is None:
                stack.pop()
                if route:
                    route.pop()
                continue
            index, layout, pending, state, cost, uses = child
            route.append((index, layout))
            if pending:
                stack.append(self.expand(pending, state, cost, uses))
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
                    if self.distinct == self.bound:
                        reason = f"初态缺少 {self.distinct} 种必需料盘，装入 {self.cost} 次达到下界。"
                    else:
                        transitions = self.tree_bound - self.first
                        reason = (
                            f"首单至少装入 {self.first} 次，后续按容量至少装入 {transitions} 次，"
                            f"方案达到 {self.cost} 次下界。"
                        )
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
                reason = (
                    f"搜索节点预算用尽，保留装入 {self.cost} 次的完整方案，"
                    f"已知下界为 {self.bound} 次，尚未证明最优。"
                )
        except _Impossible as exc:
            status = "infeasible"
            proof = "packing"
            reason = str(exc)
        steps, totals = _actions(self.case, self.route) if self.route else ([], None)
        if totals is not None and totals["loads"] != self.cost:
            raise RuntimeError("排程搜索与动作单的装入计数不一致")
        return {
            "schema": "reelplan.plan.v1", "strategy": self.strategy, "status": status,
            "lower_bound": self.bound, "reason": reason, "steps": steps, "totals": totals,
            "stats": {
                "budget": self.budget, "nodes": self.nodes, "budget_exhausted": exhausted,
                "proof": proof, "gap": None if self.cost is None else self.cost - self.bound,
                "distinct_bound": self.distinct, "first_bound": self.first,
                "tree_bound": self.tree_bound,
                "greedy_starts": self.greedy_starts, "seed_loads": self.seed_cost,
                "lookahead_loads": self.lookahead_cost,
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
