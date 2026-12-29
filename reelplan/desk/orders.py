"""Trace a board revision back into an archived ReelPlan action sheet.

One old scan can cover multiple designators. Split those references at the
revision boundary without turning a matching historical scan into a new one.
No host path embedded in a job or a source manifest is ever opened.
"""

from collections import defaultdict
import math

from ..files import fingerprint, parse_json, sha
from ..machine import validate_problem
from ..replay import replay
from ..scan import inspect_scans, trace_by_part
from .snapshot import LIMIT, finding


def _load(value):
    if isinstance(value, str):
        if len(value.encode("utf8")) > LIMIT:
            raise ValueError("每份工单记录最多 12 MiB")
        value = parse_json(value.lstrip("\ufeff"))
    if not isinstance(value, dict):
        raise ValueError("工单资料需要 JSON 对象")
    return value


def _join(job, old, source):
    """Match export bytes and the full material/position table, not just board labels."""
    for field in ("bom", "pnp"):
        text = source[field]
        allowed = {sha(text.encode("utf8")), sha(text.encode("utf-8-sig")),
                   sha(b"\xff\xfe" + text.encode("utf-16le")),
                   sha(b"\xfe\xff" + text.encode("utf-16be"))}
        origin = job.get("sources")
        meta = origin.get(field) if isinstance(origin, dict) else None
        raw = source["source"].get(field + "_raw_sha256")
        if not isinstance(meta, dict) or raw not in allowed or meta.get("sha256") != raw:
            raise ValueError(f"工单 {job['id']} 的 {field} 来源与旧工程不一致")
    want = {k: v for k, v in old["rows"].items()
            if v["side"] == job["side"] and v["disposition"] == "include"}
    pts = {p["ref"]: p for p in job["placements"]}
    if set(pts) != set(want):
        raise ValueError("旧动作单装配范围与旧快照不一致，请核对工序和版本")
    for ref, p in pts.items():
        for key in ("rotation", "x_mm", "y_mm"):
            if type(p.get(key)) not in (int, float) or not math.isfinite(p[key]):
                raise ValueError(f"旧工单 {ref} 的位置字段无效")
        if any(p.get(key) != want[ref][key] for key in
               ("part", "footprint", "x_mm", "y_mm", "rotation", "mpn", "supplier", "value")):
            raise ValueError(f"旧工单 {ref} 的料号、属性或位置与基准版不一致")
    return want


def _check_size(problem, plan, events):
    jobs, steps = problem["jobs"], plan.get("steps")
    if not isinstance(steps, list) or len(steps) != len(jobs) or len(jobs) > 100:
        raise ValueError("需要步骤完整且不超过 100 张工单的排程")
    if problem["machine"]["slots"] > 256:
        raise ValueError("归档复核最多支持 256 槽")
    count = 0
    for job in jobs:
        if not isinstance(job.get("placements"), list) or not job["placements"]:
            raise ValueError("请提供完整的逐位号工单，不接收仅含料号汇总的动作单")
        count += len(job["placements"])
    if count > 30000:
        raise ValueError("归档工单装配点过多，请拆分批次")
    if events is not None:
        checks = events.get("checks")
        if not isinstance(checks, list) or len(checks) > 250:
            raise ValueError("请提供不超过 250 轮的扫描记录")
    for job in jobs:
        trace_by_part(job)


def trace_order(bundle, prior, old, new, delta, *, demo=False):
    if not old or not delta:
        raise ValueError("追溯旧工单需要前后两版工程快照")
    if any(v["meta"]["integrity"] != "consistent" or v["nets"]["status"] != "match"
           or any(r["disposition"] == "review" for r in v["rows"].values())
           or any(x["status"] == "block" for x in v["findings"]) for v in (old, new)):
        raise ValueError("旧单追溯要求两版来源与网络一致且工序已核清，请先单独核对工程")
    bundle = _load(bundle)
    if not {"problem", "plan"} <= set(bundle) <= {"problem", "plan", "scans"}:
        raise ValueError("请同时提供旧 problem.json 和 plan.json，扫码记录可选")
    problem, plan = _load(bundle["problem"]), _load(bundle["plan"])
    events = _load(bundle["scans"]) if "scans" in bundle else None
    validate_problem(problem)
    _check_size(problem, plan, events)
    replayed = replay(problem, plan)
    if not replayed["ok"]:
        raise ValueError("旧动作单不能在原工单上复验，请先检查旧单")
    checks = inspect_scans(problem, plan, events) if events is not None else None
    if not demo and checks is not None and checks["binding"] != "paired":
        raise ValueError("导入的扫码记录必须同时绑定原需求与动作单摘要，未绑定记录仅供内置演示")
    jobs = {j["id"]: j for j in problem["jobs"]}
    changed = {c["ref"] for c in delta["changes"]}
    matched, others, history, trace = [], [], defaultdict(list), []
    if checks:
        for x in checks["history"]:
            history[x["job"]].append(x)
    for number, step in enumerate(plan["steps"], 1):
        job = jobs[step["job"]]
        if any(job[k] != old["meta"][k] for k in ("board", "revision", "variant")):
            others.append(job["id"])
            continue
        before = _join(job, old, prior)
        side, job_id = job["side"], job["id"]
        after = {k: v for k, v in new["rows"].items()
                 if v["side"] == side and v["disposition"] == "include"}
        impacted = sorted(changed & (set(before) | set(after)))
        slots = {p["part"]: p["slot"] for p in step["after"]}
        index = defaultdict(list)
        for k, v in before.items():
            index[v["part"]].append(k)
        observations = defaultdict(list)
        for check in history[job_id]:
            for row in check["rows"]:
                observations[row["slot"]].append(dict(
                    id=check["id"], overall=check["status"], slot_result=row["message"],
                    observed=[x["code"] for x in row["observed"]]))
        entry = dict(job=job_id, step=number, side=side, quantity=job["quantity"],
                     refs=impacted, scans=[c["id"] for c in history[job_id]])
        # The last round covers all loaded slots, including unchanged parts.
        # Never carry over a reading from an earlier round to fill a gap.
        latest = history[job_id][-1] if history[job_id] else None
        if latest is None:
            entry["scan_issue"] = dict(status="unscanned", id=None, slots=[])
        elif latest["status"] != "passed":
            slots_at_issue = [
                dict(slot=row["slot"], reason=row["message"],
                     refs=sorted(p["ref"] for p in row["placements"]))
                for row in latest["rows"] if row["issues"]
            ]
            entry["scan_issue"] = dict(status=latest["status"], id=latest["id"], slots=slots_at_issue)
        matched.append(entry)
        grouped = defaultdict(list)
        for ref in impacted:
            grouped[before.get(ref, {}).get("part")].append(ref)
        for part, refs in grouped.items():
            slot = slots[part] if part else None
            related = index[part]
            targets = {k: after.get(k, {}).get("part") for k in refs}
            trace.append(dict(job=job_id, slot=slot, old_part=part, targets=targets,
                              peers=[k for k in related if k not in changed],
                              history=observations.get(slot, [])))
    if not matched:
        raise ValueError("未找到板号、基准版次和配置均相同的旧工单")
    missing = sorted({v for x in trace for v in x["targets"].values()
                      if v and v not in problem["machine"]["feeders"]})
    return dict(demo=demo, jobs=len(jobs), slots=problem["machine"]["slots"], matched=matched,
                other_jobs=others, trace=trace, missing_feeders=missing,
                binding=checks["binding"] if checks else "none", replay=replayed,
                digests={"problem": fingerprint(problem), "plan": fingerprint(plan),
                         "scans": fingerprint(events) if events else None})


def _scan_finding(job):
    issue = job["scan_issue"]
    blocked = issue["status"] == "blocked"
    if issue["status"] == "unscanned":
        detail = "未提供该工单的扫码记录，无法核对原批次上料。"
    else:
        reasons = "、".join(f"第 {s['slot']} 槽 {s['reason']}" for s in issue["slots"])
        detail = f"该工单最后一轮扫码 {issue['id']}，{reasons}。"
    refs = sorted({r for s in issue["slots"] for r in s["refs"]})
    return finding("revision:scan:" + job["job"], "revision", "block" if blocked else "ask",
                   "旧工单 " + job["job"] + (" 扫码异常" if blocked else " 扫码记录不完整"),
                   detail, refs, source="旧动作单与扫码记录", topic="scan", owner="生产",
                   question="请复查旧批次上料，能否提供与该工单和动作单对应的完整复扫记录？")


def order_finding(order):
    alerts = [_scan_finding(j) for j in order["matched"] if "scan_issue" in j]
    ids = [j["job"] for j in order["matched"] if j["refs"]]
    if not ids:
        return alerts
    refs = sorted({r for j in order["matched"] for r in j["refs"]})
    detail = "涉及旧工单 " + "、".join(ids) + "。旧动作和扫码只能说明旧版，不能转作新版的核验记录。"
    if order["missing_feeders"]:
        detail += "旧机台未登记新料 " + "、".join(order["missing_feeders"]) + "。"
    alerts.append(finding("revision:orders", "revision", "ask", "旧工单需要按改版范围复查",
                          detail, refs, source="原工单、动作单与两版位号", topic="archive", owner="生产",
                          question="请核对受影响的工单，哪些旧槽位和备料需重新扫码确认？"))
    return alerts
