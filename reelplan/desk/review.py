"""One entry point shared by the CLI, live desk, and exported records."""

from collections import Counter
from copy import deepcopy
from pathlib import Path

from ..files import name, fingerprint, load_json, parse_json
from .snapshot import inspect, invalid_separation, LIMIT
from .impact import compare_revisions, capacity
from .orders import trace_order, order_finding
from .requirements import requirements, BOUNDARY

AIR = "做一块锂电池供电的 555 呼吸灯板，要能 Type-C 充电。"
EXAMPLES = {
    "airlight": ("555 呼吸灯", "airlight", None,
                 {"need": AIR, "slots": 16, "quantity": 1}),
    "indicator": ("指示灯板 · 改料前", "indicator", None,
                  {"need": "R1=RP-R0603-1K，R2=RP-R0603-1K", "slots": 4, "quantity": 10,
                   "separate": {"J1": "原工单的四孔手焊接线区，单独装配"}}),
    "change": ("指示灯板 · 改料后", "indicator-a2", "indicator",
               {"need": "R1=RP-R0603-1K，R2=RP-R0603-1K", "slots": 4, "quantity": 10,
                "separate": {"J1": "原工单的四孔手焊接线区，单独装配"}}),
    "sensor": ("传感器转接板", "sensor", None,
               {"need": "C1=RP-C0603-100N，C2=RP-C0603-100N", "slots": 4, "quantity": 10,
                "separate": {"J1": "主机手焊接线区", "J2": "探头手焊接线区"}}),
    "mismatch": ("555 · 模拟换网", "airlight", "airlight", {"need": AIR, "slots": 16}),
}
DEFAULTS = dict(need="", boundary="unspecified", evidence="", side="Top", slots=16,
                quantity=1, separate={})
BOUNDARY_TEXT = "只核对提供的工程记录。不能替代实物试验、制板验证、IQC 或生产授权。"


def examples_directory():
    installed = Path(__file__).resolve().parent / "cases"
    return installed if installed.is_dir() else Path(__file__).resolve().parents[2] / "examples/desk"


def _example(code):
    if not isinstance(code, str) or code not in EXAMPLES:
        raise ValueError("未知工程案例")
    title, current, previous, preset = EXAMPLES[code]
    folder = examples_directory()
    doc = load_json(folder / (current + ".json"))
    old = load_json(folder / (previous + ".json")) if previous else None
    note = ""
    if code == "mismatch":
        # An intentionally inconsistent copy, never written into the raw fixture.
        c1 = next(x for x in doc["pcbNet"] if x["ref"] == "C1")
        if c1["pins"].get("1") != "VLOAD":
            raise ValueError("故障注入前提已改变")
        c1["pins"]["1"] = "GND"
        doc["revision"] = "A1-SIM"
        note = "模拟故障。只在内存中把 PCB 网表 C1.1 从 VLOAD 改到 GND，保留原始摘要和电测文件。"
    return title, doc, old, dict(preset), note


def _snapshot(value):
    if isinstance(value, str):
        if len(value.encode("utf-8")) > LIMIT:
            raise ValueError("单份工程快照不能超过 12 MiB")
        value = parse_json(value.lstrip("\ufeff"))
    if not isinstance(value, dict):
        raise ValueError("请导入工程快照 JSON")
    return value


def normalize(options):
    if not isinstance(options, dict) or set(options) - set(DEFAULTS) - {"previous_separate"}:
        raise ValueError("核对选项中有未知字段")
    opts = {**deepcopy(DEFAULTS), **options}
    if opts["side"] not in ("Top", "Bottom"):
        raise ValueError("请选择顶面或底面")
    for key, low, high in (("slots", 1, 96), ("quantity", 1, 1000000)):
        if type(opts[key]) is not int or not low <= opts[key] <= high:
            raise ValueError(f"{key} 应为 {low} 到 {high} 之间的整数")
    if opts.get("previous_separate") is None:
        opts.pop("previous_separate", None)
    for field in ("separate", "previous_separate"):
        separate = opts.get(field, {})
        if not isinstance(separate, dict) or len(separate) > 500:
            raise ValueError("另列工序必须是位号到原因的对象，最多 500 项")
        for ref, reason in separate.items():
            if len(name(ref, "位号")) > 80 or len(name(reason, "工序依据")) > 250:
                raise ValueError("工序说明超长")
    if opts["boundary"] != "external":
        opts["evidence"] = ""
    return opts


def review(request):
    if not isinstance(request, dict) or set(request) - {"current", "previous", "sample", "options", "order"}:
        raise ValueError("核对请求字段无效")
    sample, options = request.get("sample"), request.get("options", {})
    if not isinstance(options, dict):
        raise ValueError("选项必须是对象")
    if sample is not None:
        if "current" in request or "previous" in request or "order" in request:
            raise ValueError("自选资料和样例不能混用")
        title, current, previous, preset, note = _example(sample)
        opts = normalize({**preset, **options})
    else:
        current, previous = _snapshot(request.get("current")), request.get("previous")
        if previous is not None:
            previous = _snapshot(previous)
        title, note = str(current.get("board") or "导入工程")[:90], ""
        opts = normalize(options)
    if previous is None and "previous_separate" in opts:
        raise ValueError("单独指定基准版工序需要上一版快照")
    shared = previous is not None and "previous_separate" not in opts
    view = inspect(current, opts["separate"], shared=shared)
    old = None
    if previous is not None:
        old = inspect(previous, opts.get("previous_separate", opts["separate"]), shared=shared)
        if shared:
            for ref in sorted(opts["separate"].keys() - view["rows"].keys() - old["rows"].keys()):
                view["findings"].append(invalid_separation(ref))
    delta = compare_revisions(old, view, previous, current) if old else None
    if sample == "change" or "order" in request:
        demo = sample == "change"
        bundle = load_json(examples_directory() / "order.json") if demo else request["order"]
        try:
            trace = trace_order(bundle, previous, old, view, delta, demo=demo)
        except ValueError as exc:
            # The operator can revoke the hand-solder assignment in the example.
            if not demo or (opts["separate"] == preset["separate"] and "previous_separate" not in opts):
                raise
            delta["order_hold"] = str(exc)
        else:
            delta["order"] = trace
            delta["findings"] += order_finding(trace)
    trial = capacity(view, old, opts["quantity"], opts["slots"], opts["side"])
    facts = requirements(view["rows"], opts["need"], opts["boundary"], opts["evidence"])
    if view["meta"]["integrity"] == "mismatch":
        for item in facts:
            if item["status"] == "seen":
                item.update(status="ask", question="请先提供来源一致的记录，再复核本项。",
                            detail="快照摘要不一致，暂不采信。 " + item["detail"])
    issues = facts + view.pop("findings") + (delta.pop("findings") if delta else []) + trial.pop("findings")
    if old:
        def pending(data):
            return {x["key"] for x in data if x["status"] in ("ask", "block")}
        # Only common scopes may be compared. A disappearing warning is not a sign-off.
        old_facts = requirements(old["rows"], opts["need"], opts["boundary"], opts["evidence"])
        old_issues = old_facts + old["findings"]
        old_keys, new_keys = pending(old_issues), pending(x for x in issues if x["section"] != "revision")
        delta["followup"] = dict(appeared=sorted(new_keys-old_keys), persistent=sorted(old_keys & new_keys),
                                 no_longer_seen=sorted(old_keys-new_keys))
        delta["old_labels"] = {i["key"]: i["title"] for i in old_issues}
    # A trial remains a calculation even if the sample has no blocking records.
    counts = Counter(x["status"] for x in issues)
    decisions = Counter(r["disposition"] for r in view["rows"].values())
    totals = {**{k: counts[k] for k in ("ask", "block", "seen")},
              **{k: decisions[k] for k in ("include", "exclude", "review")}}
    status = "block" if totals["block"] else "ask" if totals["ask"] else "record"
    output = {"schema": "reelplan.desk.review.v1", "title": title, "sample": sample,
              "note": note, "limits": BOUNDARY_TEXT, "options": opts, "status": status,
              "totals": totals, **view, "items": issues, "delta": delta, "trial": trial}
    output["review_id"] = fingerprint(output)
    return output


def verify_record(request, record):
    """Recompute facts. An edited report or a different input cannot pass."""
    fresh = review(request)
    if fingerprint(fresh) != fingerprint(record):
        raise ValueError("核对报告与重算结果不一致，请检查工程版本、输入选项及文件完整性")
    return fresh["review_id"]


def handoff(view):
    """Plain text, deliberately not executable HTML or spreadsheet formulas."""
    meta, opts, sections = view["meta"], view["options"], []
    sections += ["换线尺 · 工程核对交接单", f"{meta['board']} / {meta['revision']} · {view['title']}",
                 "核对编号 " + view["review_id"], view["limits"]]
    if view["note"]:
        sections += [view["note"]]
    sections += ["", "需求原文", opts["need"] or "（未提供）", "供电范围 · " + BOUNDARY[opts["boundary"]]]
    if opts["evidence"]:
        sections.append("人工提供的外置说明 · " + opts["evidence"])
    sections.append("")
    for status, label in (("block", "需先处理"), ("ask", "待确认"), ("seen", "已有局部依据")):
        items = [x for x in view["items"] if x["status"] == status]
        if items:
            sections += [f"{label}（{len(items)}）"]
        for item in items:
            refs = "、".join(item["refs"]) or "整板"
            sections += [f"  [{item['key']}] {item['title']} · {item['owner']} · {refs}",
                         "  " + item["detail"]]
            if item["question"]:
                sections.append("  " + item["question"])
            for ref in item["refs"][:8]:
                if item["key"].startswith("revision:scan:"):
                    continue  # the scan belongs to the old part, not the current row
                row = view["rows"].get(ref)
                if row:
                    sections.append(f"  {ref} · {row['part'] or '未列料号'} · {row['origin']}")
            sections.append("")
    if opts["separate"]:
        sections += ["本版另列工序申请" if "previous_separate" in opts else "另列工序申请（以各位号核验为准）"]
        sections += [f"  {ref} · {cause}" for ref, cause in opts["separate"].items()]
    if "previous_separate" in opts:
        sections.append("基准版独立工序申请" if opts["previous_separate"] else "基准版未申请另列工序")
        sections += [f"  {ref} · {cause}" for ref, cause in opts["previous_separate"].items()]
    if view["delta"]:
        change_set = view["delta"]
        sections += ["", f"改版差异 · {change_set['before']['revision']} → {meta['revision']}"]
        for change in change_set["changes"]:
            for d in change["diffs"]:
                sections.append(f"  {change['ref']} · {d['label']} · {d['before']} → {d['after']}")
        for diff in view["trial"]["diff"]:
            sections.append(f"  {diff['part']} · 用量 {diff['before']} → {diff['after']}")
        sections += [change_set["geometry"]["detail"]]
        if "order_hold" in change_set:
            sections.append("旧批次暂停复查 · " + change_set["order_hold"])
        if "order" in change_set:
            order = change_set["order"]
            sections += ["", "旧批次追溯 · 仅限旧版" + ("（模拟工单与扫码）" if order["demo"] else ""),
                         "扫码绑定 · " + {"none": "未提供", "paired": "摘要已匹配",
                                         "unbound": "未绑定，仅供演示"}[order["binding"]]]
            for row in order["trace"]:
                sections.append(f"  工单 {row['job']} · 旧槽 {row['slot'] or '—'} · {row['old_part'] or '新增'}")
                for ref, target in row["targets"].items():
                    sections.append(f"  {ref} → {target or '不在本面贴装'}")
                if row["peers"]:
                    sections.append("  同槽未改位号 · " + "、".join(row["peers"]))
                for event in row["history"]:
                    sections.append(f"  旧记录 {event['id']} · {event['slot_result']} · "
                                    + ("、".join(event["observed"]) or "未扫"))
            sections.append("旧版扫码不能用于新版放行。")
    trial = view["trial"]
    sections += ["", "容量预估", trial["assumed"],
                 f"{opts['quantity']} 板 · {opts['slots']} 槽 · " +
                 ("顶面" if opts["side"] == "Top" else "底面") + f" · 已识别 {len(trial['current']['demand'])} 种料",
                 trial.get("reason", ""), "本版快照 " + meta["digest"]]
    if trial["previous_plan"]:
        old = trial["previous_plan"]
        sections.append("旧动作按新需求回放 · " + str(old["code"]) + " · " + str(old["message"]))
    if view["delta"]:
        sections.append("上版快照 " + view["delta"]["before"]["digest"])
    return "\n".join(sections) + "\n"
