"""Check per-job slot/reel observations against a replayed action sheet."""

from collections import Counter, defaultdict
import math

from .files import fingerprint, name
from .replay import replay

LABELS = {
    "missing": "漏扫，待核",
    "duplicate_slot": "同一槽位重复扫码",
    "duplicate_code": "同一盘码重复出现",
    "unknown_code": "盘码未登记",
    "wrong_part": "料号不符",
    "wrong_slot": "料盘在其他槽位",
    "continuation": "扫到宽盘的非起始槽",
    "unexpected": "计划空槽出现盘码",
}


def trace_by_part(job):
    """Do not display a partial set of affected references as a complete one."""
    traces = defaultdict(list)
    if "placements" not in job:
        return traces
    for key in ("board", "revision", "variant"):
        name(job.get(key), key)
    quantity = job.get("quantity")
    if type(quantity) is not int or quantity < 1 or not isinstance(job["placements"], list):
        raise ValueError("位号追溯需有效的批量和装配点数组")
    seen = set()
    for p in job["placements"]:
        if not isinstance(p, dict):
            raise ValueError("装配点需要对象")
        ref = name(p.get("ref"), "位号")
        part = name(p.get("part"), "料号")
        if ref in seen or p.get("side") != job.get("side") or p.get("side") not in ("Top", "Bottom"):
            raise ValueError(f"{ref} 的位号重复或板面错误")
        seen.add(ref)
        for field in ("x_mm", "y_mm"):
            v = p.get(field)
            if type(v) not in (float, int) or not math.isfinite(v):
                raise ValueError(f"{ref} 需要有效坐标")
        traces[part].append(p)
    if {k: len(v) * quantity for k, v in traces.items()} != job["needs"]:
        raise ValueError(f"工单 {job['id']} 的位号、板数与需求不一致")
    return traces


def _readings(items, slots):
    if not isinstance(items, list):
        raise ValueError("readings 应为数组，漏扫请留空")
    by_slot = defaultdict(list)
    codes = Counter()
    for row in items:
        if not isinstance(row, dict) or set(row) != {"slot", "code"}:
            raise ValueError("每条扫码需提供且仅提供 slot 与 code")
        slot = row["slot"]
        if type(slot) is not int or not 1 <= slot <= slots:
            raise ValueError(f"扫码槽位 {slot!r} 不在 1–{slots} 之内")
        code = name(row["code"], "扫描盘码")
        by_slot[slot].append(code)
        codes[code] += 1
    return by_slot, codes


def _check(machine, job, step, number, check, previous):
    feeders = machine["feeders"]
    by_code = {f["code"]: part for part, f in feeders.items()}
    by_slot, codes = _readings(check.get("readings"), machine["slots"])
    expected = {e["slot"]: e["part"] for e in step["after"]}
    at = {part: slot for slot, part in expected.items()}
    trace = trace_by_part(job)
    rows, failures = [], []
    for slot in sorted(set(expected) | set(by_slot)):
        target = expected.get(slot)
        actual = by_slot[slot]
        flags = []
        if not actual:
            flags.append("missing")
        if len(actual) > 1:
            flags.append("duplicate_slot")
        if target is None:
            occupied = any(start < slot < start + feeders[p]["width"] for p, start in at.items())
            flags.append("continuation" if occupied else "unexpected")
        observed = []
        for code in actual:
            part = by_code.get(code)
            observed.append({"code": code, "part": part, "planned_slot": at.get(part)})
            if codes[code] > 1:
                flags.append("duplicate_code")
            if part is None:
                flags.append("unknown_code")
            elif part != target:
                flags.append("wrong_slot" if part in at else "wrong_part")
        flags = list(dict.fromkeys(flags))
        failures.extend(flags)
        rows.append({
            "slot": slot, "part": target,
            "expected_code": feeders[target]["code"] if target else None,
            "observed": observed, "issues": flags,
            "message": "、".join(LABELS[k] for k in flags) or "标识一致",
            "required": target in job["needs"],
            "placements": trace.get(target, []),
        })
    status = "blocked" if set(failures) - {"missing"} else ("pending" if failures else "passed")
    context = {k: job.get(k) for k in ("board", "revision", "variant", "side", "quantity")}
    return {"id": check["id"], "job": job["id"], "step": number, "previous": previous,
            "status": status, "rows": rows, "trace_available": "placements" in job, **context}


def inspect_scans(problem, plan, events):
    """Scan all installed start slots anew for each round. Never patch prior observations."""
    verified = replay(problem, plan)
    if not verified["ok"]:
        raise ValueError(f"动作单未通过独立回放，{verified['message']}")
    if not isinstance(events, dict) or events.get("schema") != "reelplan.scans.v1":
        raise ValueError("扫码记录需要 schema 为 reelplan.scans.v1")
    if set(events) - {"schema", "checks", "problem_sha256", "plan_sha256"}:
        raise ValueError("扫码记录含未识别字段")
    bound = {"problem_sha256": fingerprint(problem), "plan_sha256": fingerprint(plan)}
    provided = set(events).intersection(bound)
    if provided and provided != set(bound):
        raise ValueError("需同时绑定需求与动作单摘要，未绑定的演示输入应省略两项")
    for key, digest in bound.items():
        if key in events and events[key] != digest:
            raise ValueError(f"扫码记录与本次输入不同，{key} 校验失败")
    checks = events.get("checks")
    if not isinstance(checks, list) or not checks:
        raise ValueError("请提供至少一轮扫码记录")
    jobs = {j["id"]: j for j in problem["jobs"]}
    for job in jobs.values():
        trace_by_part(job)
    steps = {s["job"]: (s, i) for i, s in enumerate(plan["steps"], 1)}
    history, latest, seen = [], {}, set()
    for check in checks:
        if not isinstance(check, dict) or set(check) != {"id", "job", "readings"}:
            raise ValueError("每轮需提供且仅提供 id、job、readings")
        key = name(check["id"], "复查编号")
        ident = name(check["job"], "扫码工单")
        if key in seen or ident not in steps:
            raise ValueError(f"复查编号 {key} 重复或工单 {ident} 不存在")
        seen.add(key)
        result = _check(problem["machine"], jobs[ident], *steps[ident], check,
                        latest.get(ident, {}).get("id"))
        history.append(result)
        latest[ident] = result
    unscanned = [key for key in steps if key not in latest]
    current_ok = all(check["status"] == "passed" for check in latest.values())
    return {"schema": "reelplan.checks.v1", **bound, "binding": "paired" if provided else "unbound",
            "history": history,
            "latest": {k: {"id": v["id"], "status": v["status"]} for k, v in latest.items()},
            "unscanned": unscanned, "checked_jobs_ok": current_ok,
            "all_jobs_ok": current_ok and not unscanned}
