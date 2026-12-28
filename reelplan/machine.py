"""Validation for reelplan.problem.v1. Never infer part identity or alter input."""

from bisect import bisect_left
from unicodedata import category


def _name(value: object, field: str) -> str:
    if (not isinstance(value, str) or not value or value != value.strip()
            or any(category(c) == "Cc" for c in value)):
        raise ValueError(f"{field} 必须是非空字符串，不能有首尾空白或控制字符")
    return value


def _fields(record: dict, path: str, *allowed: str) -> None:
    # In particular, treating 'lock' like an omitted 'locked' would move a reel.
    for key in record:
        if key not in allowed:
            raise ValueError(f"{path} 含未识别字段 {key!r}，仅允许 {'、'.join(allowed)}")


def _positive(value: object, field: str) -> int:
    # In Python True == 1, but JSON booleans are never valid slot numbers.
    if type(value) is not int or value < 1:
        raise ValueError(f"{field} 必须是正整数")
    return value


def _slots(values: object, end: int, field: str) -> list[int]:
    if not isinstance(values, list):
        raise ValueError(f"{field} 必须是数组")
    seen = set()
    for i, value in enumerate(values):
        slot = _positive(value, f"{field}[{i}]")
        if slot > end:
            raise ValueError(f"{field}[{i}] 的槽号 {slot} 超出允许范围")
        if slot in seen:
            raise ValueError(f"{field} 中的槽号 {slot} 重复")
        seen.add(slot)
    return sorted(seen)


def _check_initial(machine: dict, breaks: list[int]) -> None:
    initial = machine.get("initial", [])
    if not isinstance(initial, list):
        raise ValueError("machine.initial 必须是数组")
    spans = []
    installed = set()
    for i, item in enumerate(initial):
        path = f"machine.initial[{i}]"
        if not isinstance(item, dict):
            raise ValueError(f"{path} 必须是对象")
        _fields(item, path, "slot", "part", "locked")
        part = _name(item.get("part"), f"{path}.part")
        if part not in machine["feeders"]:
            raise ValueError(f"{path}.part 的料号 {part!r} 没有供料器配置")
        if part in installed:
            raise ValueError(f"{path}.part 的料号 {part!r} 重复预装")
        installed.add(part)
        if type(item.get("locked", False)) is not bool:
            raise ValueError(f"{path}.locked 必须是布尔值")
        feeder = machine["feeders"][part]
        start = _positive(item.get("slot"), f"{path}.slot")
        end = start + feeder["width"] - 1
        if end > machine["slots"]:
            raise ValueError(f"{path} 的预装盘 {part!r} 占位超出机台")
        bank = bisect_left(breaks, start)
        if bank < len(breaks) and breaks[bank] < end:
            raise ValueError(f"{path} 的预装盘 {part!r} 跨越供料区边界 {breaks[bank]}")
        if "starts" in feeder and start not in feeder["starts"]:
            raise ValueError(f"{path}.slot 不在 {part!r} 允许的起点中")
        spans.append((start, end, part))

    spans.sort()
    for (_, last, previous), (start, _, part) in zip(spans, spans[1:]):
        if start <= last:
            raise ValueError(f"预装盘 {previous!r} 和 {part!r} 在槽 {start} 重叠")


def validate_problem(problem: dict) -> None:
    """Validate the scheduling contract, ignoring optional traceability metadata.

    A machine can be valid even when a requested part will not fit on it.
    This is a question of feasibility, except for a physically invalid initial
    state, which can never be the starting point for a plan.
    """
    if not isinstance(problem, dict) or problem.get("schema") != "reelplan.problem.v1":
        raise ValueError("需要 schema 为 reelplan.problem.v1 的对象")
    machine = problem.get("machine")
    if not isinstance(machine, dict):
        raise ValueError("machine 必须是对象")
    _fields(machine, "machine", "slots", "breaks", "feeders", "initial")
    size = _positive(machine.get("slots"), "machine.slots")
    breaks = _slots(machine.get("breaks", []), size - 1, "machine.breaks")
    feeders = machine.get("feeders")
    if not isinstance(feeders, dict) or not feeders:
        raise ValueError("machine.feeders 必须是非空对象")
    codes = set()
    for part, feeder in feeders.items():
        _name(part, "machine.feeders 的料号")
        path = f"machine.feeders[{part!r}]"
        if not isinstance(feeder, dict):
            raise ValueError(f"{path} 必须是对象")
        _fields(feeder, path, "width", "code", "starts")
        code = _name(feeder.get("code"), f"{path}.code")
        if code in codes:
            raise ValueError(f"{path}.code 的盘码 {code!r} 重复")
        codes.add(code)
        _positive(feeder.get("width"), f"{path}.width")
        if "starts" in feeder and not _slots(feeder["starts"], size, f"{path}.starts"):
            raise ValueError(f"{path}.starts 不能为空")
    _check_initial(machine, breaks)

    jobs = problem.get("jobs")
    if not isinstance(jobs, list) or not jobs:
        raise ValueError("jobs 必须是非空数组")
    identifiers = set()
    for i, job in enumerate(jobs):
        path = f"jobs[{i}]"
        if not isinstance(job, dict):
            raise ValueError(f"{path} 必须是对象")
        job_id = _name(job.get("id"), f"{path}.id")
        if job_id in identifiers:
            raise ValueError(f"{path}.id 的工单编号 {job_id!r} 重复")
        identifiers.add(job_id)
        needs = job.get("needs")
        if not isinstance(needs, dict) or not needs:
            raise ValueError(f"{path}.needs 必须是非空对象")
        for part, count in needs.items():
            _name(part, f"{path}.needs 的料号")
            if part not in feeders:
                raise ValueError(f"工单 {job_id!r} 的料号 {part!r} 没有供料器配置")
            _positive(count, f"{path}.needs[{part!r}]")
