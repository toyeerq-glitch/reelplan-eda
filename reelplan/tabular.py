"""Read original JLCEDA Pro manufacturing tables without spreadsheet coercion."""

import codecs
import csv
from dataclasses import dataclass
from io import StringIO
import math
import re

from .files import sha

BOM = {"Quantity", "Designator", "Footprint", "Supplier Part"}
PNP = {"Designator", "Footprint", "Mid X", "Mid Y", "Pins", "Layer", "Rotation", "SMD"}
ALIASES = {"RefDes": "Designator", "LCSC Part #": "Supplier Part", "LCSC Part": "Supplier Part",
           "Qty": "Quantity", "Center X": "Mid X", "Center Y": "Mid Y",
           "DNI": "DNP", "DNF": "DNP", "Do Not Fit": "DNP", "Do Not Populate": "DNP"}
CANONICAL = BOM | PNP | {"Board", "Revision", "Variant", "Manufacturer Part", "Supplier",
                         "Value", "DNP", "Populate", "Mount", "Fitted"}
HEADERS = {key.casefold(): key for key in CANONICAL}
HEADERS.update({k.casefold(): v for k, v in ALIASES.items()})
LAYERS = {"t": "Top", "top": "Top", "b": "Bottom", "bottom": "Bottom"}
_NUMBER = r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))"


@dataclass(frozen=True)
class Row:
    line: int
    fields: dict[str, str]

    def get(self, key):
        return self.fields.get(key, "")


def number(text, *, mm=False):
    match = re.fullmatch(_NUMBER + (r"\s*(?:mm)?" if mm else r"°?"), text.strip(), re.I | re.ASCII)
    if match is None or not math.isfinite(value := float(match[1])):
        raise ValueError(f"需有限{'毫米数值' if mm else '角度'}，收到 {text!r}")
    return value


def positive(text):
    return bool(re.fullmatch(r"[0-9]{1,12}", text) and int(text) > 0)


def read_table(raw: bytes, kind: str):
    """Read UTF-8 or BOM-marked UTF-16. Return rows and byte provenance."""
    encoding = "utf-16" if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) else "utf-8-sig"
    try:
        text = raw.decode(encoding)
    except UnicodeDecodeError as exc:
        raise ValueError(f"{kind} 需要 UTF-8 或带 BOM 的 UTF-16 文本") from exc
    if "\x00" in text or not text.strip():
        raise ValueError(f"{kind} 是空文件或含异常空字符")
    # Some client exports use CRCRLF for a single EOL. Keep real blank lines.
    normalized = text.replace("\r\r\n", "\r\n")
    sep = "\t" if "\t" in normalized.splitlines()[0] else ","
    reader = csv.reader(StringIO(normalized, newline=""), delimiter=sep, strict=True)
    rows = []
    try:
        header = [HEADERS.get(key.strip().casefold(), key.strip()) for key in next(reader)]
        if not all(header) or len(header) != len(set(header)):
            raise ValueError(f"{kind} 表头为空、重复或别名冲突")
        missing = (BOM if kind == "bom" else PNP) - set(header)
        if missing:
            raise ValueError(f"{kind} 缺少列 {', '.join(sorted(missing))}")
        while True:
            line = reader.line_num + 1
            record = next(reader, None)
            if record is None:
                break
            if not record:
                continue
            if len(record) != len(header):
                raise ValueError(f"{kind} 第 {line} 行有 {len(record)} 列，应有 {len(header)} 列")
            rows.append(Row(line, dict(zip(header, record))))
    except csv.Error as exc:
        raise ValueError(f"{kind} 第 {reader.line_num} 行 CSV 引号或字段有误：{exc}") from exc
    return rows, {"sha256": sha(raw), "bytes": len(raw), "encoding": encoding,
                  "delimiter": "tab" if sep == "\t" else "comma", "rows": len(rows),
                  "extended_eol": text.count("\r\r\n")}


def refs_in(text, grouped):
    """A comma inside a quoted BOM designator lists actual references, never a range."""
    refs = re.split("[,，;；]", text) if grouped else [text]
    result = [s.strip() for s in refs]
    if any(not r or re.search(r"[\s,，;；?~\x00-\x1f]", r) or re.search(r"\d+-[A-Za-z]*\d+$", r)
           for r in result):
        raise ValueError(f"空位号、范围或含分隔符的单个位号需人工确认：{text!r}")
    return result


def flag(value):
    return {"yes": True, "y": True, "true": True, "1": True, "是": True,
            "no": False, "n": False, "false": False, "0": False, "否": False}.get(
                value.strip().lower())


def population(rows):
    """Return True / False / None. Unknown explicit flags cannot silently become exclusions."""
    signals = set()
    for row in rows:
        for key, invert in (("DNP", True), ("Populate", False), ("Mount", False), ("Fitted", False)):
            if key in row.fields:
                value = flag(row.get(key))
                if value is None:
                    raise ValueError(f"第 {row.line} 行 {key} 缺值或取值未知")
                signals.add(value != invert)
    if len(signals) > 1:
        raise ValueError("物料清单与坐标中的装配标志冲突")
    return next(iter(signals), None)
