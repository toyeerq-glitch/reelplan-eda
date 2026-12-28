"""独立回放 ReelPlan v1 动作单。仅用 Python 标准库，可单独复制运行。"""

import argparse
import json
import math
from pathlib import Path
import re
import sys


class _Failure(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _require(valid, message, code="invalid_problem"):
    if not valid:
        raise _Failure(code, message)


def _name(value):
    return (type(value) is str and bool(value) and value == value.strip()
            and not re.search(r"[\x00-\x1f\x7f-\x9f]", value))


def _configuration(record, field, allowed):
    """独立识别机台字段，拒绝可能被默认值掩盖的拼写错误。"""
    _require(type(record) is dict, f"{field} 必须是对象")
    unknown = record.keys() - allowed
    if unknown:
        keys = "、".join(sorted(map(repr, unknown)))
        raise _Failure("invalid_problem", f"{field} 包含未知字段 {keys}，应使用 {'、'.join(sorted(allowed))}")


def _positive(value):
    return type(value) is int and value > 0


def _positions(values, upper, field):
    _require(type(values) is list, f"{field} 必须是数组")
    seen = set()
    for value in values:
        _require(_positive(value) and value <= upper, f"{field} 中有非法槽号")
        _require(value not in seen, f"{field} 含重复槽号")
        seen.add(value)
    return seen


class _Machine:
    """用料号到起始槽的映射表示实际状态，按闭区间逐一检查占位。"""

    def __init__(self, config):
        _configuration(config, "machine", {"slots", "breaks", "feeders", "initial"})
        self.slots = config.get("slots")
        _require(_positive(self.slots), "slots 必须是正整数")
        self.breaks = _positions(config.get("breaks", []), self.slots - 1, "breaks")

        feeders = config.get("feeders")
        _require(type(feeders) is dict and feeders, "feeders 必须是非空对象")
        self.width = {}
        self.starts = {}
        codes = set()
        for part, spec in feeders.items():
            _require(_name(part), "供料器料号无效")
            _configuration(spec, f"供料器 {part}", {"width", "code", "starts"})
            _require(_positive(spec.get("width")), f"{part} 的 width 必须是正整数")
            self.width[part] = spec["width"]
            code = spec.get("code")
            _require(_name(code) and code not in codes, f"{part} 的盘码无效或重复")
            codes.add(code)
            if "starts" in spec:
                allowed = _positions(spec["starts"], self.slots, f"{part} 的 starts")
                _require(allowed, f"{part} 的 starts 不能为空")
                self.starts[part] = allowed

        self.on = {}
        self.locked = set()
        initial = config.get("initial", [])
        _require(type(initial) is list, "initial 必须是数组")
        for index, row in enumerate(initial, 1):
            _configuration(row, f"预装第 {index} 项", {"slot", "part", "locked"})
            part, slot = self._entry(row, f"预装第 {index} 项", "invalid_problem")
            locked = row.get("locked", False)
            _require(type(locked) is bool, f"预装料 {part} 的 locked 必须是布尔值")
            try:
                self._put(part, slot)
            except _Failure as error:
                raise _Failure("invalid_problem", f"预装第 {index} 项无效，{error}") from error
            if locked:
                self.locked.add(part)

    def _entry(self, row, field, code):
        _require(type(row) is dict, f"{field} 必须是对象", code)
        part, slot = row.get("part"), row.get("slot")
        _require(_name(part) and part in self.width, f"{field} 的料号缺失或未知", code)
        _require(_positive(slot) and slot <= self.slots, f"{field} 的起始槽无效", code)
        return part, slot

    def _put(self, part, slot):
        last = slot + self.width[part] - 1
        _require(part not in self.on, f"{part} 已在机台上，不能重复装入", "duplicate_part")
        _require(last <= self.slots, f"{part} 从槽 {slot} 装入将超出机台", "out_of_range")
        _require(part not in self.starts or slot in self.starts[part],
                 f"{part} 不允许从槽 {slot} 装入", "start_forbidden")
        for border in self.breaks:
            _require(not slot <= border < last,
                     f"{part} 跨越槽 {border} 后的分区边界", "cross_break")
        for other, start in self.on.items():
            end = start + self.width[other] - 1
            if start <= last and slot <= end:
                raise _Failure("overlap", f"{part} 与 {other} 在槽 {max(slot, start)} 重叠")
        self.on[part] = slot

    def _actions(self, change, key):
        rows = change.get(key)
        _require(type(rows) is list, f"{key} 必须是数组", "invalid_step")
        previous = 0
        for index, row in enumerate(rows, 1):
            field = f"{key} 第 {index} 项"
            part, slot = self._entry(row, field, "invalid_step")
            _require(slot > previous, f"{field} 起始槽重复或未按升序排列", "slot_order")
            previous = slot
            yield part, slot

    def _snapshot(self, change, key):
        remaining = self.on.copy()
        for part, slot in self._actions(change, key):
            _require(remaining.pop(part, None) == slot,
                     f"{key} 中槽 {slot} 的 {part} 与实际状态不符", f"{key}_mismatch")
        if remaining:
            part, slot = next(iter(remaining.items()))
            raise _Failure(f"{key}_mismatch", f"{key} 漏记槽 {slot} 的 {part}")

    def execute(self, change, needs):
        removed = {}
        for part, slot in self._actions(change, "unload"):
            _require(self.on.get(part) == slot, f"槽 {slot} 上没有可卸的 {part}", "wrong_unload")
            _require(part not in self.locked, f"槽 {slot} 的 {part} 已锁定，不得卸下", "locked")
            removed[part] = self.on.pop(part)
        self._snapshot(change, "keep")

        loads = 0
        for part, slot in self._actions(change, "load"):
            _require(removed.get(part) != slot,
                     f"槽 {slot} 的 {part} 应原位保留，不能卸下再原位装入", "redundant_reload")
            self._put(part, slot)
            loads += 1

        # 先查工单能否生产。即使 after 仍写着所需料盘，也不能替代真实的装入动作。
        for part in needs:
            _require(part in self.on, f"工单缺料，未装入 {part}", "missing_part")
        self._snapshot(change, "after")
        return loads, len(removed)


def _problem(problem):
    _require(type(problem) is dict and problem.get("schema") == "reelplan.problem.v1",
             "需要 reelplan.problem.v1 需求文件")
    machine = _Machine(problem.get("machine"))
    jobs = problem.get("jobs")
    _require(type(jobs) is list and jobs, "jobs 必须是非空数组")
    demands = {}
    for index, row in enumerate(jobs, 1):
        _require(type(row) is dict, f"工单第 {index} 项必须是对象")
        job, needs = row.get("id"), row.get("needs")
        _require(_name(job) and job not in demands, f"工单第 {index} 项 id 无效或重复")
        _require(type(needs) is dict and needs, f"工单 {job} 的 needs 必须是非空对象")
        for part, count in needs.items():
            _require(_name(part), f"工单 {job} 的需求料号无效")
            _require(part in machine.width, f"工单 {job} 包含未配置供料器的料号 {part}")
            _require(_positive(count), f"工单 {job} 的 {part} 需求量必须是正整数")
        demands[job] = needs
    return machine, demands


def _result(ok, code, message, step=None, job=None, totals=None):
    return dict(ok=ok, code=code, message=message, step=step, job=job, totals=totals)


def replay(problem: dict, plan: dict) -> dict:
    """按动作重建机台，返回首次失败或重算结果。不会修改输入，也不验证最优性。"""
    step = job = totals = None
    try:
        machine, demands = _problem(problem)
        _require(type(plan) is dict and plan.get("schema") == "reelplan.plan.v1",
                 "需要 reelplan.plan.v1 动作单", "invalid_plan")
        _require(plan.get("strategy") in ("input", "greedy", "multistart", "joint"),
                 "动作单策略无效", "invalid_plan")
        _require(plan.get("status") in ("feasible", "optimal"),
                 "仅可回放状态为 feasible 或 optimal 的动作单", "not_executable")
        steps = plan.get("steps")
        _require(type(steps) is list, "steps 必须是数组", "invalid_plan")

        done = set()
        loads = unloads = first = changes = 0
        for step, change in enumerate(steps, 1):
            job = None
            _require(type(change) is dict and _name(change.get("job")),
                     "步骤应为带有工单号 job 的对象", "invalid_step")
            job = change["job"]
            _require(job in demands, f"未知工单 {job}", "unknown_job")
            _require(job not in done, f"工单 {job} 重复执行", "duplicate_job")
            added, removed = machine.execute(change, demands[job])
            done.add(job)
            loads += added
            unloads += removed
            if step == 1:
                first = added
            elif added or removed:
                changes += 1

        if len(done) != len(demands):
            step = len(steps) + 1
            job = next(name for name in demands if name not in done)
            raise _Failure("missing_job", f"动作单已结束，工单 {job} 尚未执行")

        step = job = None
        totals = dict(loads=loads, unloads=unloads, first_loads=first,
                      changeover_loads=loads - first, changeovers=changes)
        declared = plan.get("totals")
        _require(type(declared) is dict, "缺少有效的 totals 汇总", "totals_mismatch")
        for key, actual in totals.items():
            value = declared.get(key)
            _require(type(value) is int and value == actual,
                     f"汇总 {key} 不符，重算为 {actual}", "totals_mismatch")
        if "lower_bound" in plan:
            bound = plan["lower_bound"]
            _require(type(bound) is int and 0 <= bound <= loads,
                     "lower_bound 必须是非负整数且不高于实际装入数", "invalid_bound")
    except _Failure as error:
        return _result(False, error.code, str(error), step, job, totals)

    return _result(True, "ok", "动作和计数核对通过，未验证最优性", totals=totals)


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"JSON 中存在重复键 {key!r}")
        obj[key] = value
    return obj


def _finite(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("JSON 中含非有限数")
    return value


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_object,
                          parse_float=_finite, parse_constant=_finite)
    except (OSError, ValueError, RecursionError) as error:
        raise _Failure("input_error", f"无法读取 {path}，{error}") from error


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problem", type=Path, help="需求 JSON 文件")
    parser.add_argument("plan", type=Path, help="动作单 JSON 文件")
    args = parser.parse_args(argv)
    try:
        result = replay(_read(args.problem), _read(args.plan))
        status = 0 if result["ok"] else 1
    except _Failure as error:
        result = _result(False, error.code, str(error))
        status = 2
    print(json.dumps(result, ensure_ascii=False))
    return status


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    raise SystemExit(main())
