"""Local file and JSON conventions. Never execute or upload project content."""

import hashlib
import json
import math
import os
from pathlib import Path
import tempfile


def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"JSON 键重复，不能决定哪项有效：{key!r}")
        out[key] = value
    return out


def _finite(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"不是有限数值：{text!r}")
    return value


def parse_json(data: bytes | str):
    if isinstance(data, bytes):
        data = data.decode("utf-8-sig")
    value = json.loads(data, object_pairs_hook=_unique, parse_constant=_finite, parse_float=_finite)
    # Avoid escaped, unpaired surrogates reaching reports, paths or terminal output.
    dump_json(value).encode("utf-8")
    return value


def load_json(path):
    return parse_json(Path(path).read_bytes())


def dump_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def atomic_write(path, data: bytes | str):
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode("utf-8")
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.close()
            os.replace(temp, dest)
        finally:
            temp.unlink(missing_ok=True)


def write_json(path, value):
    atomic_write(path, dump_json(value))


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fingerprint(value) -> str:
    return sha(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                          separators=(",", ":")).encode("utf-8"))


def name(value, field):
    if (not isinstance(value, str) or not value or value != value.strip()
            or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)):
        raise ValueError(f"{field} 应为非空字符串，不能有首尾空白或控制字符")
    return value


def local_file(base: Path, rel: str) -> Path:
    """Resolve a declared input within the batch folder, even for symlinks."""
    name(rel, "输入文件名")
    path = Path(rel)
    if path.anchor or path.drive or ".." in path.parts or ":" in rel or "\\" in rel:
        raise ValueError(f"请使用批次目录内的相对路径并用 / 分隔：{rel!r}")
    full = (base / path).resolve()
    if not full.is_relative_to(base.resolve()) or not full.is_file():
        raise ValueError(f"批次目录内找不到文件：{rel!r}")
    return full
