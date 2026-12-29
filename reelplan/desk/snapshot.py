"""Read a single board without treating the opposite face as an omission.

The material decision is delegated to the same row matcher used by G1.
A matching hash detects accidental mix-ups. It cannot certify provenance.
"""
from collections import defaultdict
import re

from ..files import fingerprint, name, sha
from ..ingest import _check_consistency, _index, _reference
from ..tabular import LAYERS, flag, read_table, refs_in

SCHEMA = "reelplan.desk.input.v1"
LIMIT = 12 * 1024 * 1024
MAX_REFS = 15000
NET_KEYS = ("schNet", "pcbNet")
CHECK_KEYS = ("schDrc", "pcbDrc", "ratlines")
ASSEMBLY_FLAG = "非贴片或 SMD 标志未知，需明确装配工序"


def finding(key, section, status, title, detail, refs=(), *, question="", owner="工程",
            source="", topic="evidence"):
    """Stable issue IDs attach questions to their evidence, not a list position."""
    return dict(key=key, section=section, status=status, title=title, detail=detail,
                refs=list(dict.fromkeys(refs)), question=question, owner=owner,
                source=source, topic=topic)


def brief(text, limit=220):
    return (text[:limit] + "…") if len(text) > limit else text


def _label(doc, key):
    value = name(doc.get(key), key)
    if len(value) > 96:
        raise ValueError(f"{key} 超过 96 字符")
    return value


def _check_rows(table, grouped):
    count = 0
    for row in table:
        ids = refs_in(row.get("Designator"), grouped)
        count += len(ids)
        if count > MAX_REFS:
            raise ValueError(f"单表展开后超过 {MAX_REFS} 个位号，请按板分开核对")
        if any(len(ref) > 80 for ref in ids):
            raise ValueError(f"第 {row.line} 行位号过长")
        for key, value in row.fields.items():
            if key != "Designator" and len(value) > 2048:
                raise ValueError(f"第 {row.line} 行 {key} 过长")
    if not count:
        raise ValueError("制造表没有可核对的位号")


def _tables(doc):
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise ValueError("请选择核对台工程快照，或成对导入 BOM 和坐标表")
    board, revision = _label(doc, "board"), _label(doc, "revision")
    spec = dict(board=board, revision=revision, variant=_label(doc, "variant")
                if "variant" in doc else "STD")
    tables, hashes = {}, {}
    for key in ("bom", "pnp"):
        if not isinstance(doc.get(key), str) or len(doc[key]) > LIMIT:
            raise ValueError(f"缺少 {key} 文本或文件过大")
        table, meta = read_table(doc[key].encode("utf-8"), key)
        _check_rows(table, key == "bom")
        tables[key] = table
        hashes[key] = meta["sha256"]
    return spec, tables, hashes


def _binding(doc, hashes):
    for key in NET_KEYS:
        if key in doc:
            hashes[key] = fingerprint(doc[key])
    if "ipc" in doc:
        if not isinstance(doc["ipc"], str):
            raise ValueError("IPC-D-356A 应为文本")
        hashes["ipc"] = sha(doc["ipc"].encode())
    if any(k in doc for k in CHECK_KEYS):
        hashes["checks"] = fingerprint({k: doc.get(k) for k in CHECK_KEYS})
    src = doc.get("source")
    if src is None:
        return "manual", [], {}
    if not isinstance(src, dict):
        raise ValueError("导出来源格式有误")
    invalid = []
    for k in sorted(set(hashes) | set(NET_KEYS) | {"checks", "ipc"}):
        declared = src.get(k + "_sha256")
        if k not in hashes or declared != hashes[k]:
            invalid.append(k)
    if not all(k in doc for k in CHECK_KEYS) and "checks" not in invalid:
        invalid.append("checks")
    if not re.fullmatch("[a-f0-9]{64}", str(src.get("project_sha256", ""))):
        invalid.append("project")
    for flag_name in ("original_unchanged", "session_closed"):
        if src.get(flag_name) is not True:
            invalid.append(flag_name)
    return ("mismatch" if invalid else "consistent"), invalid, src


def _net_index(doc, key):
    """Never silently pick one of two records with the same designator."""
    group = doc.get(key)
    if key not in doc:
        return {}
    if not isinstance(group, list) or len(group) > MAX_REFS:
        raise ValueError(f"{key} 数组格式或数量异常")
    result = {}
    for entry in group:
        if not isinstance(entry, dict):
            raise ValueError(f"{key} 器件格式有误")
        ref = name(entry.get("ref"), "网表位号")
        if len(ref) > 80:
            raise ValueError("网表位号过长")
        for attr in ("fp", "part", "value", "model"):
            if entry.get(attr) is not None and not isinstance(entry[attr], str):
                raise ValueError(f"{ref} 的 {attr} 应为文本")
            if len(entry.get(attr) or "") > 2048:
                raise ValueError(f"{ref} 的 {attr} 过长")
        pins = entry.get("pins")
        if not isinstance(pins, dict) or any(not isinstance(k, str)
                                             or (v is not None and not isinstance(v, str))
                                             for k, v in pins.items()):
            raise ValueError(f"{ref} 的 pin 结构有误")
        if ref in result:
            raise ValueError(f"{key} 中 {ref} 重复，请按唯一位号导出")
        result[ref] = entry
    return result


def _sources(row):
    def pos(key):
        return "、".join(str(v) for v in row[key][:6]) or "缺失"
    return f"BOM {pos('bom_lines')} 行 · 坐标 {pos('pnp_lines')} 行"


def _material(row, sch, pcb, has_sch, has_pcb, placement):
    """Cross-check both native lists; a marking may be PCB-only."""
    problems, absent = [], []
    fitted = row["disposition"] != "exclude"
    if fitted and not row["bom_lines"] and placement:
        identity = placement.get("Supplier Part") or placement.get("Manufacturer Part")
        if identity:
            problems.append(f"坐标含料号或型号 {identity}，BOM 缺行")
        elif any(placement.get(k).strip() for k in ("Supplier", "Manufacturer", "Datasheet", "DataSheet")):
            problems.append("坐标含供应商、制造商或资料表信息，BOM 缺行")
        if not sch or not pcb:
            problems.append("BOM 缺行，缺少两份网表中的对应位号，无法确认只是手焊接线区")
    for label, component, present in (("原理图", sch, has_sch), ("PCB", pcb, has_pcb)):
        if present and not component:
            absent.append(label)
        if not component:
            continue
        if fitted:
            part, model = component.get("part"), component.get("model")
            if not row["part"] and (part or model):
                missing = "缺少原始料号" if row["bom_lines"] else "缺行"
                problems.append(f"{label}含料号或型号 {part or model}，BOM {missing}")
            elif row["part"] and not part:
                problems.append(f"{label}缺少原始料号，BOM 为 {row['part']}")
        for key, field, title in (("part", "part", "料号"), ("fp", "footprint", "封装"),
                                  ("model", "mpn", "型号"), ("value", "value", "标称值")):
            v, expected = component.get(key), row[field]
            if v and expected and v != expected:
                problems.append(f"{label} {title} {v} 与制造表 {expected} 不同")
    if sch and pcb:
        for key, label in (("part", "料号"), ("model", "型号"), ("value", "标称值"), ("fp", "封装")):
            a, b = sch.get(key) or "", pcb.get(key) or ""
            if a != b:
                problems.append(f"原理图{label} {a or '空'}，PCB {b or '空'}")
    if pcb and row.get("pins_count") is not None and len(pcb["pins"]) != row["pins_count"]:
        problems.append(f"坐标标注 {row['pins_count']} 脚，PCB 网表有 {len(pcb['pins'])} 个脚号")
    return problems, absent


def _board_rows(spec, refs, bom, pnp, problems, sch, pcb):
    """Run G1's same-part check before any manual process can hide a conflict."""
    rows, records = {}, []
    for ref in sorted(refs):
        pos = pnp[ref]
        side = LAYERS.get(pos[0].get("Layer").strip().lower()) if pos else None
        if not pos and not bom[ref]:
            problems[ref].append("仅在网表中找到，制造表缺少该位号")
        row = _reference(ref, bom[ref], pos, {**spec, "side": side or "Top"}, problems[ref])
        row["smd"] = flag(pos[0].get("SMD")) if pos else None
        rows[ref] = row
        # Non-SMD parts also have to be procured. Compare a view sharing only
        # the issue list for output, preserving raw fields and process state.
        manual = row["smd"] is False and row["issues"] == [ASSEMBLY_FLAG]
        if row["disposition"] != "include" and not manual:
            continue
        net = pcb.get(ref) or sch.get(ref) or {}
        records.append(dict(row, disposition="include",
                            mpn=row["mpn"] or net.get("model"),
                            value=row["value"] or net.get("value"),
                            _pins=row["_pins"] or len(net.get("pins", {})) or None))
    source = spec["board"] + (" · 制造表及网表" if sch or pcb else " · 制造表")
    _check_consistency([{**spec, "id": source, "records": records}])
    return rows


def _check_group(check, refs):
    """Desktop PCB DRC uses nested groups. Visibility is not a severity flag."""
    stack, labels, affected = [check], [], []
    blocked = False
    while stack:
        node = stack.pop()
        if not isinstance(node, dict):
            raise ValueError("DRC 组内条目格式无效")
        children = node.get("list", [])
        primitives = node.get("primitives", [])
        if not isinstance(children, list) or not isinstance(primitives, list):
            raise ValueError("DRC 子组或图元必须是列表")
        stack.extend(reversed(children))
        for part in primitives:
            if isinstance(part, dict):
                ref = str(part.get("name", "")).split("(")[0]
                if ref in refs:
                    affected.append(ref)
        for field in ("name", "errorType", "rule", "ruleName"):
            label = brief(str(node.get(field) or "").strip(), 70)
            if label and label not in labels and len(labels) < 5:
                labels.append(label)
        levels = [str(node[k]).strip().casefold() for k in ("severity", "type", "level")
                  if node.get(k) is not None]
        labels_for_errors = [*levels, str(node.get("errorType") or "").casefold(),
                             str(node.get("name") or "").casefold()]
        if any(word in label for label in labels_for_errors
               for word in ("critical", "fatal", "error", "错误", "致命", "严重")):
            blocked = True
        # A neutral heading may omit severity. Never let mild children erase a
        # parent's explicit severity, even if we don't recognise the encoding.
        known = {"warn", "warning", "info", "information", "警告", "提示", "信息"}
        if (not children and not any(levels)) or any(v not in known for v in levels if v):
            blocked = True
    rule = " · ".join(labels) or brief(str(check.get("type") or "未分类"), 80)
    return rule, "block" if blocked else "ask", affected


def _check_attention(doc, refs, issues):
    for key, title in (("schDrc", "原理图"), ("pcbDrc", "PCB")):
        if key not in doc:
            continue
        checks = doc[key]
        if not isinstance(checks, list) or any(not isinstance(v, dict) for v in checks):
            raise ValueError(f"{key} 应为检查结果列表")
        for num, check in enumerate(checks):
            rule, severity, affected = _check_group(check, refs)
            issues.append(finding(f"drc:{key}:{num}", "engineering", severity,
                                  f"{title}提示 · {rule}",
                                  "保留客户端原始检查结果，请打开对应图页确认原因和处理方式。",
                                  affected, question=f"请工程师复核{title}中的 {rule}，是否需要修订或补齐资料？",
                                  source=f"{key} 第 {num+1} 项", topic="drc"))
    if "ratlines" in doc:
        rat = doc["ratlines"]
        if type(rat) is not int or rat < 0:
            raise ValueError("飞线数必须是非负整数")
        if rat:
            issues.append(finding("ratlines", "engineering", "block", f"PCB 有 {rat} 条飞线",
                                  "请回到客户端逐网复查。", question="请核实未连接项是否符合设计预期。", topic="drc"))


def invalid_separation(ref):
    return finding("separate:" + ref, "assembly", "block", f"不能将 {ref} 单列工序",
                   "只支持明确标为非贴片且无资料冲突的位号。请检查本次工序说明。",
                   [ref], question="请复核本版的非贴片清单。", topic="process")


def inspect(doc, separate=None, *, shared=False):
    from .netcheck import compare_nets
    spec, tables, hashes = _tables(doc)
    integrity, invalid, src = _binding(doc, hashes)
    issues = []
    if integrity == "mismatch":
        issues.append(finding("binding", "engineering", "block", "快照与导出记录不符",
                              "不一致或缺少的字段 " + "、".join(invalid),
                              question="请在同一工程版本下重新导出全套资料。", source="source", topic="source"))
    elif integrity == "manual":
        issues.append(finding("binding", "engineering", "ask", "缺少工程导出记录",
                              "可核对已提供的表，无法确认是否来自同一版工程。",
                              question="请提供同一版工程的完整 CLI 快照。", source="来源", topic="source"))
    sch, pcb = (_net_index(doc, k) for k in NET_KEYS)
    separate = separate or {}
    problems = defaultdict(list)
    bom = _index(tables["bom"], True, spec, problems)
    pnp = _index(tables["pnp"], False, spec, problems)
    refs = set(bom) | set(pnp) | set(sch) | set(pcb)
    if len(refs) > MAX_REFS:
        raise ValueError("合并后位号数量超出单板限制")
    rows = _board_rows(spec, refs, bom, pnp, problems, sch, pcb)
    for ref, row in rows.items():
        pos = pnp[ref]
        row["pins_count"] = row.pop("_pins")
        row.pop("_assembly")
        row.pop("metadata_source", None)
        row["pins"] = (pcb.get(ref) or {}).get("pins", {})
        row["sch_pins"] = (sch.get(ref) or {}).get("pins", {})
        row["origin"] = _sources(row)
        row["comment"] = bom[ref][0].get("Comment") if bom[ref] else ""
        row["device"] = pos[0].get("Device") if pos else ""
        row["in_sch"], row["in_pcb"] = ref in sch, ref in pcb
        different, absent = _material(row, sch.get(ref), pcb.get(ref), bool(sch), bool(pcb),
                                      pos[0] if pos else None)
        # Missing BOM is exceptional. Only a documented non-SMD point present in
        # both native nets without a procurement identity can be treated as a pad.
        allowed = {ASSEMBLY_FLAG}
        if ref in sch and ref in pcb and not different and not absent:
            allowed.add("坐标有位号，BOM 缺行")
        manual = (row["smd"] is False and ASSEMBLY_FLAG in row["issues"]
                  and set(row["issues"]) <= allowed)
        if manual and not different and not absent and ref in separate:
            # A separate operation resolves only the explicitly documented process.
            # It cannot silence conflicts between sources or any DRC or net issue.
            row.update(disposition="exclude", reason=separate[ref], process_only=True)
            row["issues"] = []
        if not pos and not bom[ref]:
            row["issues"] = ["仅在网表中找到，制造表缺少该位号"]
        if different or absent or row["issues"]:
            pieces = row["issues"] + different
            if absent:
                pieces.append("、".join(absent) + "未找到该位号")
            only_process = manual and not different and not absent
            row.update(disposition="review", reason=brief("。".join(pieces), 600))
            row["process_only"] = only_process
            title = f"{ref} 需确认装配工序" if only_process else f"{ref} 资料需核对"
            status = "ask" if only_process or (not different and not row["issues"]) else "block"
            question = (f"请确认 {ref} 采用哪道装配工序，是否单独备料？" if only_process else
                        f"请确认 {ref} 的原始料号、封装及装配要求，并提供同版工程资料。")
            issues.append(finding("parts:" + ref, "assembly", status, title, row["reason"], [ref],
                                  question=question, source=row["origin"], owner="工艺" if only_process else "工程",
                                  topic="process" if only_process else "material"))
        row.pop("issues", None)
    for ref in separate:
        if shared and ref not in rows:
            # The caller checks for unknown references against the union of both revisions.
            continue
        if ref not in rows or not rows[ref].get("process_only") or rows[ref]["disposition"] != "exclude":
            issues.append(invalid_separation(ref))
    net = compare_nets(doc.get("schNet"), doc.get("pcbNet"), doc.get("ipc"))
    # Only absent input can be a request for more evidence. A fault in a
    # supplied netlist or IPC record must stand on its own, even in a partial import.
    missing = {"invalid_" + k[:3] for k in NET_KEYS if k not in doc}
    if net["status"] != "match" and not net["issues"]:
        issues.append(finding("nets:missing", "engineering", "ask" if missing else "block", "未完成跨网表核对",
                              "当前缺少可比对的网表。", question="请补齐原理图和 PCB 网表。", topic="source"))
    for num, item in enumerate(net["issues"]):
        net_level = "ask" if item["code"] in missing else "block"
        issues.append(finding(f"nets:{item['code']}:{num}", "engineering",
                              net_level, item["title"], item["detail"],
                              item.get("refs") or [], question="请按列出的引脚回查工程连接和导出版本。",
                              source="网表与电测" if doc.get("ipc") else "原理图与 PCB", topic="net"))
    _check_attention(doc, refs, issues)
    if not all(k in doc for k in CHECK_KEYS):
        issues.append(finding("checks:missing", "engineering", "ask", "检查记录不完整",
                              "未提供完整的原理图、PCB DRC 与飞线记录。",
                              question="请补齐客户端检查记录。", topic="source"))
    meta = dict(**spec, integrity=integrity, client=str(src.get("client") or "手动导入"),
                project=src.get("project_sha256", ""), digest=fingerprint(doc),
                hashes=hashes, bom_rows=len(tables["bom"]), pnp_rows=len(tables["pnp"]),
                sch_drc=len(doc["schDrc"]) if "schDrc" in doc else None,
                pcb_drc=len(doc["pcbDrc"]) if "pcbDrc" in doc else None,
                ratlines=doc.get("ratlines"))
    return dict(meta=meta, rows=rows, findings=issues, nets=net)
