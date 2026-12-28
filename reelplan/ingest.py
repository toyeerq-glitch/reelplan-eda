"""Full outer join of BOM and pick-and-place, scoped to one board revision/variant."""

from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from .files import load_json, local_file, name
from .machine import validate_problem
from .tabular import LAYERS, flag, number, population, positive, read_table, refs_in

IDENTITY = ("id", "board", "revision", "variant", "side", "quantity")
LABELS = ("board", "revision", "variant")
COLUMN_LABELS = {"Board": "board", "Revision": "revision", "Variant": "variant"}
MANIFEST_FIELDS = set(IDENTITY) | {"bom", "pnp", "exclude", "source"}


def _metadata(spec):
    if not isinstance(spec, dict):
        raise ValueError("每个工单应为对象")
    if set(spec) - MANIFEST_FIELDS:
        raise ValueError(f"工单有未识别字段 {sorted(set(spec) - MANIFEST_FIELDS)}")
    for key in IDENTITY[:-1]:
        name(spec.get(key), key)
    if spec["side"] not in ("Top", "Bottom"):
        raise ValueError("工单 side 只接受 Top 或 Bottom")
    if type(spec.get("quantity")) is not int or spec["quantity"] < 1:
        raise ValueError("每批板数 quantity 应为正整数")
    exclude = spec.get("exclude", {})
    if not isinstance(exclude, dict):
        raise ValueError("exclude 必须是位号到排除依据的对象")
    for ref, reason in exclude.items():
        name(ref, "排除位号")
        name(reason, f"{ref} 的排除依据")
    return {k: spec[k] for k in IDENTITY}


def _sources(spec, root):
    tables, evidence = {}, {}
    for key in ("bom", "pnp"):
        data = local_file(root, spec.get(key)).read_bytes()
        tables[key], meta = read_table(data, key)
        evidence[key] = {"file": spec[key], **meta}
    if "source" in spec:
        origin = load_json(local_file(root, spec["source"]))
        if not isinstance(origin, dict) or origin.get("schema") != "reelplan.export.v1":
            raise ValueError("source 必须是 ReelPlan 专业版导出记录")
        for key in LABELS:
            if origin.get(key) != spec[key]:
                raise ValueError(f"工单 {key} 与导出记录不一致")
        for key in ("bom", "pnp"):
            if origin.get(key + "_sha256") != evidence[key]["sha256"]:
                raise ValueError(f"{key} 文件与导出记录不匹配，请核对工程版本或重新导出")
        evidence["source"] = spec["source"]
    return tables, evidence


def _index(table, grouped, spec, issues):
    by_ref = defaultdict(list)
    for row in table:
        try:
            refs = refs_in(row.get("Designator"), grouped)
        except ValueError as exc:
            raise ValueError(f"{'BOM' if grouped else '坐标'} 第 {row.line} 行，{exc}") from exc
        for ref in refs:
            by_ref[ref].append(row)
            if grouped and (not positive(row.get("Quantity")) or int(row.get("Quantity")) != len(refs)):
                issues[ref].append(f"BOM 第 {row.line} 行数量与位号个数不符")
            for field, target in COLUMN_LABELS.items():
                if field in row.fields and row.get(field) != spec[target]:
                    issues[ref].append(f"第 {row.line} 行 {field} 与工单 {spec[target]!r} 不一致")
    return by_ref


def _pins(b, p, problems):
    """An absent count supplies no evidence. Compare supplied counts as integers."""
    count = None
    for label, row in (("BOM", b), ("坐标", p)):
        if not row or not (raw := row.get("Pins").strip()):
            continue
        if not positive(raw):
            problems.append(f"{label} 第 {row.line} 行 Pins 引脚数为零或无效 {raw!r}，需核实是否为标记")
        elif count is not None and count != int(raw):
            problems.append(f"Pins 引脚数冲突，BOM 第 {b.line} 行为 {count}，坐标第 {p.line} 行为 {raw}")
        else:
            count = int(raw)
    return count


def _reference(ref, bm, pp, spec, problems):
    b = bm[0] if bm else None
    p = pp[0] if pp else None
    item = {"ref": ref, "bom_lines": [r.line for r in bm], "pnp_lines": [r.line for r in pp],
            "part": b.get("Supplier Part") if b else "",
            "footprint": (b or p).get("Footprint") if b or p else "",
            "side": None, "metadata_source": {},
            "x_mm": None, "y_mm": None, "rotation": None, "issues": problems}
    # PnP metadata can expose a conflict even when that BOM cell is blank.
    # This fallback never applies to the Supplier Part identifier.
    for key, column in (("value", "Value"), ("mpn", "Manufacturer Part"), ("supplier", "Supplier")):
        values = {kind: row.get(column) for kind, row in (("bom", b), ("pnp", p))
                  if row and row.get(column).strip()}
        item[key] = next(iter(values.values()), "")
        item["metadata_source"][key] = list(values)
    if len(bm) > 1:
        problems.append(f"BOM 位号重复，涉及料号 {[r.get('Supplier Part') for r in bm]}")
    if len(pp) > 1:
        problems.append("坐标位号重复")
    if not b and not p:
        problems.append("排除清单中的位号在两表均未出现")
    if b and p:
        for field in ("Footprint", "Supplier Part", "Value", "Manufacturer Part", "Supplier"):
            left, right = b.get(field), p.get(field)
            if left and right and left != right:
                problems.append(f"{field} 冲突，BOM 为 {left!r}，坐标为 {right!r}")
    exclusion = spec.get("exclude", {}).get(ref)
    try:
        mounted = population(bm + pp)
        if mounted is False:
            exclusion = exclusion or "表内明确标为不装"
        if mounted is True and exclusion:
            problems.append("表内明确装配，与排除清单冲突")
    except ValueError as exc:
        problems.append(str(exc))
    if p:
        item["side"] = LAYERS.get(p.get("Layer").strip().lower())
    if b and (raw := b.get("Layer").strip()):
        side = LAYERS.get(raw.lower())
        if not side and not exclusion:
            problems.append(f"BOM 第 {b.line} 行 Layer 板面未知 {raw!r}")
        elif side and item["side"] and side != item["side"]:
            problems.append(f"Layer 板面冲突，BOM 第 {b.line} 行标注 {side}，"
                            f"坐标第 {p.line} 行标注 {item['side']}")
        elif not p:
            item["side"] = side
    # Capture the assembly decision before filtering by the scheduled face.
    item["_assembly"] = "不装或另行处理" if exclusion else "实装"
    item["_pins"] = None if exclusion else _pins(b, p, problems)
    if not exclusion:
        if not b:
            problems.append("坐标有位号，BOM 缺行")
        if not p:
            problems.append("BOM 有位号，坐标缺行，不能推断不装")
        if b:
            try:
                name(item["part"], "原始料号 Supplier Part")
                name(item["footprint"], "BOM 封装")
            except ValueError as exc:
                problems.append(str(exc))
        if p:
            if not p.get("Footprint").strip():
                problems.append("坐标封装为空")
            if not item["side"]:
                problems.append(f"板面未知 {p.get('Layer')!r}")
            elif item["side"] != spec["side"]:
                exclusion = f"位于 {item['side']}，本工单只做 {spec['side']}"
            if flag(p.get("SMD")) is not True:
                problems.append("非贴片或 SMD 标志未知，需明确装配工序")
            for column, key in (("Mid X", "x_mm"), ("Mid Y", "y_mm"), ("Rotation", "rotation")):
                try:
                    item[key] = number(p.get(column), mm=(key != "rotation"))
                except ValueError as exc:
                    problems.append(f"{column} {exc}")
    item["disposition"] = "review" if problems else ("exclude" if exclusion else "include")
    item["reason"] = "、".join(problems) if problems else (exclusion or "料号与贴片记录一致")
    return item


def _match(job, root):
    report = _metadata(job)
    tables, report["sources"] = _sources(job, root)
    issues = defaultdict(list)
    bom = _index(tables["bom"], True, job, issues)
    pnp = _index(tables["pnp"], False, job, issues)
    refs = set(bom) | set(pnp) | set(job.get("exclude", {}))
    report["records"] = [_reference(ref, bom[ref], pnp[ref], job, issues[ref]) for ref in sorted(refs)]
    return report


def _evidence(job_id, item, key):
    lines = []
    if item["bom_lines"]:
        lines.append(f"BOM 第 {item['bom_lines'][0]} 行")
    if item["pnp_lines"]:
        lines.append(f"坐标第 {item['pnp_lines'][0]} 行")
    return f"{job_id} / {item['ref']}（{'，'.join(lines)}）为 {item[key]!r}"


def _check_values(group, key, message):
    """Give each conflicting row one specific counterexample, even in a large batch."""
    def comparable(record):
        value = record[key]
        if key == "rotation" and value is not None:
            # Compare equivalent turns without changing the source angle in the report.
            return Fraction(str(value)) % 360
        return value

    witnesses = {}
    for job_id, item in group:
        value = comparable(item)
        if value not in (None, ""):
            witnesses.setdefault(value, (job_id, item))
            if len(witnesses) == 2:
                break
    if len(witnesses) < 2:
        return
    first, second = witnesses
    for job_id, item in group:
        value = comparable(item)
        if value in (None, ""):
            continue
        other = witnesses[second if value == first else first]
        item["issues"].append(f"{message}，{_evidence(job_id, item, key)}，{_evidence(*other, key)}")
        item["disposition"] = "review"
        item["reason"] = "、".join(item["issues"])


def _check_consistency(reports):
    by_design, by_part = defaultdict(list), defaultdict(list)
    for job in reports:
        design = tuple(job[key] for key in LABELS)
        for item in job["records"]:
            if item["disposition"] == "review":
                continue
            entry = (job["id"], item)
            by_design[design, item["ref"]].append(entry)
            if item["disposition"] == "include":
                by_part[item["part"]].append(entry)
    for (design, ref), group in by_design.items():
        if len(group) < 2:
            continue
        label = f"同板号、版次和配置 {' / '.join(design)} 的 {ref}"
        _check_values(group, "_assembly", f"{label} 装配状态冲突")
        _check_values(group, "side", f"{label} 板面冲突")
        fitted = [entry for entry in group if entry[1]["_assembly"] == "实装"]
        _check_values(fitted, "part", f"{label} 实装料号冲突")
        _check_values(fitted, "x_mm", f"{label} X 坐标冲突")
        _check_values(fitted, "y_mm", f"{label} Y 坐标冲突")
        _check_values(fitted, "rotation", f"{label} 旋转角冲突")
    for part, group in by_part.items():
        for key in ("footprint", "value", "mpn", "supplier", "_pins"):
            field = "Pins 引脚数" if key == "_pins" else key
            _check_values(group, key, f"同料号 {part!r} 出现多种 {field}")


def audit_batch(path) -> tuple[dict, dict | None]:
    """Return the audit and, only if there are no unresolved rows, a schedulable problem."""
    path = Path(path)
    batch = load_json(path)
    if not isinstance(batch, dict) or batch.get("schema") != "reelplan.batch.v1":
        raise ValueError("批次文件需要 schema 为 reelplan.batch.v1")
    if set(batch) - {"schema", "machine", "jobs", "title"}:
        raise ValueError("出现未知批次字段，请检查拼写")
    jobs = batch.get("jobs")
    if not isinstance(jobs, list) or not jobs:
        raise ValueError("批次至少需要一个工单")
    reports, errors = [], []
    for i, job in enumerate(jobs):
        try:
            reports.append(_match(job, path.parent))
        except (ValueError, OSError) as exc:
            errors.append(f"工单 {i + 1} 读取失败，{exc}")
    _check_consistency(reports)
    demand = []
    totals = Counter(include=0, review=0, exclude=0)
    for report in reports:
        needs, placements = Counter(), []
        for r in report["records"]:
            del r["_assembly"], r["_pins"]
            totals[r["disposition"]] += 1
            if r["disposition"] == "review":
                errors.append(f"{report['id']} / {r['ref']} · {r['reason']}")
            elif r["disposition"] == "include":
                needs[r["part"]] += report["quantity"]
                placements.append({k: v for k, v in r.items() if k not in {"reason", "issues", "disposition"}})
        if not placements:
            errors.append(f"{report['id']} 没有可确认的应贴位号")
        report["needs"] = dict(sorted(needs.items()))
        demand.append({**{key: report[key] for key in IDENTITY},
                       "needs": report["needs"], "placements": placements, "sources": report["sources"]})
    problem = {"schema": "reelplan.problem.v1", "machine": batch.get("machine"), "jobs": demand}
    if not errors:
        try:
            validate_problem(problem)
        except ValueError as exc:
            errors.append(str(exc))
    audit = {"schema": "reelplan.audit.v1", "ok": not errors,
             "jobs": reports, "counts": dict(totals), "errors": errors}
    return audit, None if errors else problem
