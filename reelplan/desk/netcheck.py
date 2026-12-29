"""Compare the partitions of exported component pins. No inference about copper."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import re

from ..files import name


_LABEL = {"sch": "原理图", "pcb": "PCB", "ipc": "IPC-D-356A"}
_Pin = tuple[str, str]


class _Invalid(ValueError):
    def __init__(self, message: str, ref: str = ""):
        super().__init__(message)
        self.refs = [ref] if ref else []


def _identifier(value, field: str, ref: str = "") -> str:
    try:
        name(value, field).encode("utf-8")
    except ValueError:
        raise _Invalid(f"{field} 缺失或格式无效，请核对导出数据。", ref) from None
    return value


@dataclass
class _Index:
    source: str
    pins: dict[_Pin, str]
    nets: dict[str, list[_Pin]]
    lines: dict[_Pin, int] = field(default_factory=dict)

    @property
    def label(self):
        return _LABEL[self.source]

    @property
    def location(self):
        return "在原理图中" if self.source == "sch" else f"在 {self.label} 中"


def _index(source: str, pins: dict[_Pin, str]) -> _Index:
    nets = defaultdict(list)
    for pin in sorted(pins):
        if pins[pin]:
            nets[pins[pin]].append(pin)
    if not nets:
        raise _Invalid(f"{_LABEL[source]} 没有带网络名的引脚，无法核实连接分组。")
    return _Index(source, pins, dict(nets))


def _read(source: str, rows) -> _Index:
    label = "原理图网表" if source == "sch" else "PCB 网表"
    if not isinstance(rows, list) or not rows:
        raise _Invalid(f"{label}缺失、为空或列表格式无效。")
    seen = {}
    pins = {}
    for i, row in enumerate(rows, 1):
        where = f"{label}第 {i} 行"
        if not isinstance(row, dict):
            raise _Invalid(f"{where} 不是器件记录。")
        ref = _identifier(row.get("ref"), f"{where} 的位号")
        if ref in seen:
            raise _Invalid(f"{where} 的位号 {ref} 与第 {seen[ref]} 行重复，无法唯一定位。", ref)
        seen[ref] = i
        mapping = row.get("pins")
        if not isinstance(mapping, dict) or not mapping:
            raise _Invalid(f"{where} 的 {ref} 缺少有效引脚表。", ref)
        for number, net in mapping.items():
            _identifier(number, f"{where} 的 {ref} 脚号", ref)
            if net != "":
                _identifier(net, f"{where} 的 {ref}.{number} 网络名", ref)
            pins[ref, number] = net
    return _index(source, pins)


# Deliberately limited to the fixed-column records observed in the JLCEDA export.
# Never split identifiers on whitespace or guess offsets for overflowing fields.
_CONTACT = re.compile(
    r"(317|327)(.{14})   (.{6})-(.{4}) (D[0-9]{4}|     )PA[0-9]{2}"
    r"X[ +\-][0-9]{6}Y[ +\-][0-9]{6}X[0-9]{4}Y(?:[0-9]{4}R[0-9]{3}| {8}) S[0-3]"
)


def _read_ipc(text) -> tuple[_Index, int]:
    if not isinstance(text, str) or not text:
        raise _Invalid("IPC-D-356A 导出文本缺失或为空。")
    rows = text.removeprefix("\ufeff").splitlines()
    if not rows or rows[-1].rstrip(" ") != "999":
        raise _Invalid("IPC-D-356A 缺少末尾 999 记录，文件可能不完整。")
    pins, lines, vias, version = {}, {}, 0, False
    for i, raw in enumerate(rows[:-1], 1):
        line = raw.rstrip(" ")
        where = f"IPC-D-356A 第 {i} 行"
        if raw.startswith("C  "):
            continue
        if raw.startswith("P  "):
            tokens = line.split()
            if tokens[1:2] == ["VER"]:
                if version or tokens[2:] != ["IPC-D-356A"]:
                    raise _Invalid(f"{where} 版本声明重复或不受支持。")
                version = True
            continue
        if not version:
            raise _Invalid(f"{where} 前缺少 IPC-D-356A 版本声明。")
        if line.startswith(("378", "078", "389")):
            # Trace coordinates and board outline carry no component pin identifiers.
            continue
        match = _CONTACT.fullmatch(line)
        if not match:
            raise _Invalid(f"{where} 格式不受支持或记录不完整，请检查导出文件。")
        kind, net, ref, number, drill = (s.rstrip(" ") for s in match.groups())
        if (kind == "317") != bool(drill):
            raise _Invalid(f"{where} 孔型与记录类型不符。")
        if kind == "317" and ref == "VIA" and not number:
            vias += 1
            continue
        _identifier(ref, f"{where} 的位号")
        _identifier(number, f"{where} 的 {ref} 脚号", ref)
        _identifier(net, f"{where} 的 {ref}.{number} 网络名", ref)
        if net == "N/C":
            raise _Invalid(f"{where} 的 {ref}.{number} 使用 N/C，无法确认网络含义。", ref)
        pin = ref, number
        if pin in pins:
            raise _Invalid(f"{where} 的 {ref}.{number} 与第 {lines[pin]} 行重复。", ref)
        pins[pin], lines[pin] = net, i
    result = _index("ipc", pins)
    result.lines = lines
    return result, vias


def _display(pin: _Pin) -> str:
    if "." in pin[0] or "." in pin[1]:
        return f"位号「{pin[0]}」的「{pin[1]}」脚"
    return f"{pin[0]}.{pin[1]}"


def _net_label(net: str) -> str:
    return f"「{net}」" if net else "空网络"


def _issue(left: _Index, right: _Index, code: str, title: str, detail: str, *pins: _Pin):
    lines = left.lines or right.lines
    line_numbers = [lines[pin] for pin in pins if pin in lines]
    if line_numbers:
        detail += "见 IPC-D-356A 第 " + "、".join(map(str, line_numbers)) + " 行。"
    return {
        "code": code,
        "refs": sorted({pin[0] for pin in pins}),
        "title": title,
        "detail": detail,
        "endpoints": [
            {"ref": pin[0], "pin": pin[1], left.source: left.pins.get(pin),
             right.source: right.pins.get(pin), **({"ipc_line": lines[pin]} if pin in lines else {})}
            for pin in pins
        ],
    }


def _group_differences(source: _Index, other: _Index, code: str, title: str):
    """One counterexample per changed group, without enumerating pairs."""
    for net, members in source.nets.items():
        groups = {}
        for pin in members:
            if pin in other.pins:
                # An unassigned pin is isolated, never joined to other blank pins.
                groups.setdefault(other.pins[pin] or pin, pin)
        if len(groups) > 1:
            witnesses = iter(groups.values())
            a, b = next(witnesses), next(witnesses)
            assignments = (_net_label(other.pins[a]), _net_label(other.pins[b]))
            detail = (f"{_display(a)} 和 {_display(b)} {source.location}同属「{net}」，"
                      f"{other.location}分别为{assignments[0]}和{assignments[1]}。"
                      f"该网的共有引脚{other.location}分为 {len(groups)} 组。")
            yield _issue(source, other, code, title, detail, a, b)


def _compare(left: _Index, right: _Index, counts: dict) -> tuple[list, list]:
    issues = []
    for pin in sorted(left.pins.keys() | right.pins.keys()):
        if pin not in left.pins or pin not in right.pins:
            present, absent = (left, right) if pin in left.pins else (right, left)
            detail = (f"{_display(pin)} {present.location}为{_net_label(present.pins[pin])}，"
                      f"{absent.location}找不到该脚。")
            issues.append(_issue(left, right, f"missing_{absent.source}_pin",
                                 f"{absent.location}找不到引脚", detail, pin))
        elif bool(left.pins[pin]) != bool(right.pins[pin]):
            detail = (f"{_display(pin)} {left.location}为{_net_label(left.pins[pin])}，"
                      f"{right.location}为{_net_label(right.pins[pin])}。")
            issues.append(_issue(left, right, "net_assignment", "引脚网络分配不同", detail, pin))

    issues.extend(_group_differences(left, right, "net_split", f"{right.label} 中网络拆分"))
    issues.extend(_group_differences(right, left, "net_merge", f"{right.label} 中网络合并"))
    renames = []
    for net, members in left.nets.items():
        other = right.pins.get(members[0])
        if other and other != net and members == right.nets[other]:
            renames.append({left.source: net, right.source: other, "pins": len(members)})
    by_code = Counter(i["code"] for i in issues)
    counts.update({
        "shared_pins": len(left.pins.keys() & right.pins.keys()),
        "missing_" + left.source: by_code[f"missing_{left.source}_pin"],
        "missing_" + right.source: by_code[f"missing_{right.source}_pin"],
        "assignments": by_code["net_assignment"],
        "splits": by_code["net_split"], "merges": by_code["net_merge"],
        "renamed": len(renames),
    })
    return issues, renames


def _record(counts: dict, source: str, index: _Index | None):
    counts[source + "_pins"] = len(index.pins) if index else 0
    counts[source + "_nets"] = len(index.nets) if index else 0
    counts[source + "_blank"] = sum(not net for net in index.pins.values()) if index else 0


def _error(source: str, exc: _Invalid):
    return {"code": "invalid_" + source, "refs": exc.refs,
            "title": f"{_LABEL[source]} 网表不可用", "detail": str(exc)}


def _cross_check(result: dict, pcb: _Index | None, ipc):
    counts, renames = {}, []
    status = "unavailable"
    _record(counts, "pcb", pcb)
    try:
        exported, counts["ipc_vias"] = _read_ipc(ipc)
    except _Invalid as exc:
        exported = None
        result["issues"].append(_error("ipc", exc))
    _record(counts, "ipc", exported)
    if pcb and exported:
        issues, renames = _compare(pcb, exported, counts)
        status = "review" if issues else "match"
        for issue in issues:
            if issue["code"] != "missing_ipc_pin":
                issue["code"] = "ipc_" + issue["code"]
            result["issues"].append(issue)
    result["ipc"] = {"status": status, "counts": counts, "renames": renames}
    result["counts"].update({k: v for k, v in counts.items() if k.startswith("ipc_")})
    if status == "unavailable" or result["status"] == "match":
        result["status"] = status


def compare_nets(sch, pcb, ipc=None) -> dict:
    """Check logical connectivity across the supplied exports without modifying them."""
    indexes, counts, issues, renames = {}, {}, [], []
    for source, rows in (("sch", sch), ("pcb", pcb)):
        try:
            indexes[source] = _read(source, rows)
        except _Invalid as exc:
            issues.append(_error(source, exc))
        _record(counts, source, indexes.get(source))
    status = "unavailable"
    if not issues:
        issues, renames = _compare(indexes["sch"], indexes["pcb"], counts)
        status = "review" if issues else "match"
    result = {"status": status, "sch_pcb_status": status, "counts": counts,
              "issues": issues, "renames": renames}
    if ipc is not None:
        _cross_check(result, indexes.get("pcb"), ipc)
    return result
