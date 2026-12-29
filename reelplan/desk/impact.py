"""Re-evaluate a revision against a deliberately small, disclosed machine model."""

from collections import Counter
from ..solver import solve
from ..replay import replay
from .snapshot import finding
from .netcheck import compare_revisions as compare_board_nets, compare_ipc_geometry

FIELDS = {
    "part": "原始料号", "mpn": "制造商型号", "value": "标称值", "footprint": "封装",
    "side": "板面", "x_mm": "X (mm)", "y_mm": "Y (mm)", "rotation": "角度",
    "smd": "SMD", "pins_count": "引脚数", "disposition": "工序判断",
    "supplier": "供应商", "device": "坐标器件",
}


def compare_revisions(old, new, prev_doc, doc):
    """Never match unrelated boards by position. Report additions and deletions."""
    before, after = old["meta"], new["meta"]
    if before["board"] != after["board"] or before["variant"] != after["variant"]:
        raise ValueError("两份快照的板号或配置不同，请提交同一板号与配置的前后版")
    changes, notices = [], []
    for ref in sorted(old["rows"].keys() | new["rows"].keys()):
        x, y = old["rows"].get(ref), new["rows"].get(ref)
        if x is None or y is None:
            diffs = [{"field": "ref", "label": "位号", "before": x and x["part"],
                      "after": y and y["part"]}]
            kind = "add" if x is None else "remove"
        else:
            kind, diffs = "change", []
            for field, label in FIELDS.items():
                a, b = x[field], y[field]
                if a == b:
                    continue
                if field == "rotation" and None not in (a, b) and (a - b) % 360 == 0:
                    continue
                diffs.append(dict(field=field, label=label, before=a, after=b))
        if diffs:
            changes.append(dict(ref=ref, kind=kind, diffs=diffs,
                                origin_before=x and x["origin"], origin_after=y and y["origin"]))
    if old["meta"]["integrity"] != "consistent":
        notices.append(finding("revision:origin", "revision", "block", "基准版来源未核实",
                               "可以查看字段变化，不能据此沿用旧工单。",
                               question="请重新提供可复算的基准版导出。", topic="source"))
    # A repair on the new board does not make a blocked baseline fit for replay.
    # Do not link its evidence to today's (possibly reassigned) designators.
    current_issues = {f["key"]: f for f in new["findings"]}
    for issue in old["findings"]:
        if issue["key"] == "binding":
            continue  # revision:origin already covers a missing or mismatched source
        if issue["status"] != "block":
            holds_trial = issue["section"] == "assembly" or issue["key"].startswith("nets:")
            if not holds_trial or issue == current_issues.get(issue["key"]):
                continue
        prefix = f"基准版 {before['revision']}"
        old_refs = "、".join(issue["refs"])
        detail = (("上版位号 " + old_refs + "。") if old_refs else "") + issue["detail"]
        notices.append(finding(
            "revision:base:" + issue["key"], "revision", issue["status"],
            prefix + " · " + issue["title"], detail,
            question="请先复查基准版。" + issue["question"], source=prefix + " " + issue["source"],
            owner=issue["owner"], topic=issue["topic"]))
    if changes:
        changed = [v["ref"] for v in changes]
        labels = sorted({d["label"] for v in changes for d in v["diffs"]})
        notices.append(finding("revision:delta", "revision", "ask", f"{len(changes)} 个位号发生变化",
                               "变更字段包括" + "、".join(labels) + "。请对照工程变更单核实授权。",
                               changed, question="这些位号变更是否已经批准，并同步到了生产资料和备料单？",
                               source="两版制造表", topic="revision"))
    net = compare_board_nets(prev_doc.get("pcbNet"), doc.get("pcbNet"))
    geometry = compare_ipc_geometry(prev_doc.get("ipc"), doc.get("ipc"))
    if geometry["status"] == "review":
        notices.append(finding("revision:geometry", "revision", "ask", "电测文件的引脚字段发生变化",
                               geometry["detail"], [x["ref"] for x in geometry["changes"]],
                               question="请核实变更字段、导出格式和焊盘定义是否符合本次改版。",
                               source="两版 IPC-D-356A", topic="geometry"))
    elif geometry["status"] == "unavailable":
        notices.append(finding("revision:no-geometry", "revision", "ask", "未核实两版电测引脚字段",
                               geometry["detail"], question="请补充可比对的电测导出记录。", topic="source"))
    if net["status"] == "review":
        refs = [r for i in net["issues"] for r in i.get("refs", [])]
        notices.append(finding("revision:pins", "revision", "ask", "两版 PCB 连接关系发生变化",
                               "旧版和新版直接比较。此处只描述改动，请核实它是否符合变更意图。",
                               refs, question="请确认 PCB 连接变化与改版要求一致，并复核相关端点。",
                               source="前后版 PCB 网表", topic="net"))
    if net["status"] == "unavailable":
        notices.append(finding("revision:no-pins", "revision", "ask", "缺少可比对的 PCB 网表",
                               "无法排除仅修改连接但制造表不变的情况。",
                               question="请补充两版可核对的 PCB 网表。", topic="source"))
    # Operator notes can change the process status even with byte-identical exports.
    field_change = any(diff["field"] != "disposition" for c in changes for diff in c["diffs"])
    if before["revision"] == after["revision"] and (
            field_change or net["status"] == "review" or geometry["status"] == "review" or
            any(before["hashes"].get(k) != after["hashes"].get(k)
                for k in ("bom", "pnp", "pcbNet", "schNet"))):
        notices.append(finding("revision:label", "revision", "block", "同版号出现不同记录",
                               "先确认权威版本，避免重复使用旧单。", question="请区分修订号并确认投产资料。",
                               topic="revision"))
    return dict(before=before, changes=changes, findings=notices, net=net, geometry=geometry,
                same_coordinates=before["hashes"]["pnp"] == after["hashes"]["pnp"],
                same_bom=before["hashes"]["bom"] == after["hashes"]["bom"])


def _demand(result, face, quantity):
    per_board = Counter(row["part"] for row in result["rows"].values()
                        if row["disposition"] == "include" and row["side"] == face)
    return {part: per_board[part] * quantity for part in sorted(per_board)}


def _summary(view, side, qty):
    return dict(demand=_demand(view, side, qty),
                pending=[r["ref"] for r in view["rows"].values() if r["disposition"] == "review"],
                separate=[r["ref"] for r in view["rows"].values() if r["disposition"] == "exclude"])


def _run(info, problem):
    if not info["demand"]:
        info["status"] = "empty"
        return
    # A one-boarding, single-slot proof does not require a factorial search.
    if len(info["demand"]) > problem["machine"]["slots"]:
        info["status"] = "infeasible"
        info["proof"] = "不同原始料号数超过槽数"
        return
    plan = solve(problem, strategy="input", budget=4000)
    info["status"] = plan["status"]
    if plan["status"] not in ("optimal", "feasible"):
        return
    info["plan"] = plan
    info["replay"] = replay(problem, plan)
    if not info["replay"]["ok"]:
        raise ValueError("单面容量示例的独立回放没有通过")


def capacity(new, old, quantity, slots, face):
    """A reproducible lower bound. No feed or approval decisions."""
    now = _summary(new, face, quantity)
    was = _summary(old, face, quantity) if old else None
    all_parts = sorted(set(now["demand"]) | (set(was["demand"]) if was else set()))
    desc = "每种料一只单槽供料器，槽位全空、无限位、料量充足。仅试算当前板面，不含待核位号。"
    response = dict(current=now, previous=was, quantity=quantity, slots=slots, side=face,
                    assumed=desc, previous_plan=None, findings=[])
    response["diff"] = [{"part": p, "before": was["demand"].get(p, 0), "after": now["demand"].get(p, 0)}
                        for p in all_parts if was and was["demand"].get(p) != now["demand"].get(p)]
    if now["pending"] or (was and was["pending"]):
        response["reason"] = "存在未判定的装配位号，仅列已识别物料。"
    elif any(v["meta"]["integrity"] != "consistent" or v["nets"]["status"] != "match" or
             any(f["status"] == "block" for f in v["findings"])
             for v in (new, old) if v):
        response["reason"] = "来源、连接或工程检查尚未核清，暂停排程试算。"
    if "reason" in response:
        now["status"] = "hold"
        if was:
            was["status"] = "hold"
        return response
    machine = {"initial": [], "slots": slots,
               "feeders": {p: {"code": p, "width": 1} for p in all_parts}}
    def job(info):
        return {"schema": "reelplan.problem.v1", "machine": machine,
                "jobs": [{"id": "desk-compare", "needs": info["demand"]}]}
    _run(now, job(now))
    if was:
        _run(was, job(was))
        if "plan" in was and now["demand"]:
            compatibility = replay(job(now), was["plan"])
            response["previous_plan"] = compatibility
            if not compatibility["ok"]:
                response["findings"].append(finding(
                    "revision:replay", "revision", "block", "旧上料动作不再覆盖本版",
                    compatibility["message"] + "。请重新排槽并扫码核实。", source="G4 引擎 · 旧动作按新需求回放",
                    owner="生产", question="请按新料号重新编制上料单，旧版物料如何隔离？", topic="capacity"))
    if now["status"] == "infeasible":
        response["findings"].append(finding(
            "capacity:slots", "revision", "block", "所选机台的槽位不足",
            f"本面需 {len(now['demand'])} 种料，当前 {slots} 槽。即使每种只占一槽，也无法同时上料。",
            source="机台槽数与本面已确认料种", owner="生产",
            question="请确认能否更换机台或调整工序，并重新核对上料方案。", topic="capacity"))
    return response
