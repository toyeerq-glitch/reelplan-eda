"""Read a JLCEDA Pro folder project through a private, offline client session."""

import argparse
import base64
from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .. import eda
from ..files import dump_json, fingerprint, load_json, name, parse_json, sha
from ..tabular import read_table
from .snapshot import SCHEMA, _check_rows, _label, _net_index

SCRIPT = Path(__file__).with_suffix(".js").resolve()


def _targets(project):
    if project.suffix.lower() != ".eprj3" or not project.is_file() or eda._linked(project):
        raise ValueError("需要本地 .eprj3 工程文件，不能是链接")
    manifest = load_json(project)
    if not isinstance(manifest, dict) or manifest.get("format") != "folder":
        raise ValueError("需要 folder 格式的 .eprj3")
    profile = manifest.get("profile")
    if not isinstance(profile, dict):
        raise ValueError("缺少工程清单")

    def entries(key, title, single=True):
        group = profile.get(key)
        if not isinstance(group, dict) or not group or (single and len(group) != 1):
            raise ValueError(f"需要{'唯一的' if single else '至少一个'}{title}")
        for uid, data in group.items():
            if not isinstance(data, dict) or data.get("uuid") != name(uid, title):
                raise ValueError(f"{title}标识不一致")
        return group

    board = next(iter(entries("boards", "板")))
    pcb, layout = next(iter(entries("pcbs", "PCB").items()))
    schematic, drawing = next(iter(entries("schematics", "原理图").items()))
    pages = entries("sheets", "原理图图页", single=False)
    if drawing.get("board") != board or layout.get("board") != board:
        raise ValueError("原理图和 PCB 必须属于同一块板")
    if any(page.get("schematic_uuid") != schematic for page in pages.values()):
        raise ValueError("原理图图页归属不一致")
    if len({board, pcb, schematic, *pages}) != len(pages) + 3:
        raise ValueError("工程中有重复的文档标识")
    files = [p.suffix.lower() for p in eda.project_files(project)]
    if files.count(".epcb2") != 1 or files.count(".esch2") != len(pages):
        raise ValueError("PCB 或原理图文件数量与工程清单不符")
    return {"pcb": pcb, "schematic": schematic, "pages": sorted(pages)}


def _owned(cli, sid, copy, *, after_close=False):
    records = eda._call(cli, "session", "list")
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise RuntimeError("无法读取客户端会话清单")
    matches = [r for r in records if r.get("sessionId") == sid]
    if not matches and after_close:
        return
    if len(matches) != 1:
        raise RuntimeError("无法唯一识别工程副本会话")
    record = matches[0]
    if (record.get("origin") != "cli" or record.get("headless") is not True
            or not isinstance(record.get("path"), str) or Path(record["path"]).resolve() != copy):
        raise RuntimeError("会话不属于当前工程副本，停止操作")
    if (record.get("status") == "closed") != after_close:
        raise RuntimeError("工程副本会话状态不符，请用 session list 核实")


@contextmanager
def _session(cli, copy):
    opened = eda._call(cli, "open", "--path", copy.as_posix(), "--headless", "--mode", "offline")
    if not isinstance(opened, dict):
        raise RuntimeError("未收到工程副本会话信息")
    sid = name(opened.get("sessionId"), "CLI 会话")
    try:
        _owned(cli, sid, copy)
        if (opened.get("mode") != "OFFLINE" or opened.get("headless") is not True
                or not isinstance(opened.get("path"), str) or Path(opened["path"]).resolve() != copy):
            raise RuntimeError("需要匹配工程副本的离线隐藏会话")
        doctor = eda._call(cli, "doctor")
        if (not isinstance(doctor, dict) or doctor.get("connected") is not True
                or doctor.get("versionMatch") is not True):
            raise RuntimeError("客户端未连接或版本不匹配")
        yield sid, name(doctor.get("bridgeVersion"), "客户端版本")
    finally:
        _owned(cli, sid, copy)
        closed = eda._call(cli, "session", "close", "--session", sid, "--destroy")
        if not isinstance(closed, dict) or closed.get("status") != "closed":
            raise RuntimeError("工程副本会话未确认关闭，请用 session list 核实")
        _owned(cli, sid, copy, after_close=True)


def _read(cli, copy, targets):
    with _session(cli, copy) as (sid, version):
        args = {"projectPath": copy.as_posix(), **targets}
        for _ in range(10):
            if eda.invoke(cli, sid, args, code=eda.READY) is True:
                break
        else:
            raise RuntimeError("工程树未就绪")
        data = eda._call(cli, "invoke", "--session", sid, "--args", json.dumps(args),
                         "--code-file", SCRIPT.as_posix(), "--timeout", "140000")
        if (not isinstance(data, dict) or data.get("ready") is not True
                or any(data.get(key) != value for key, value in targets.items())):
            raise RuntimeError("导出数据与目标工程不匹配")
    return data, version


def _file(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"缺少 {key} 文件")
    return base64.b64decode(value, validate=True)


def _netlist(raw):
    # Parse the original JSON here so duplicate keys, including pin numbers, fail closed.
    obj = parse_json(raw)
    parts = obj.get("components") if isinstance(obj, dict) else None
    if not isinstance(parts, dict) or not parts:
        raise ValueError("未取得有效网表器件清单")
    rows = []
    for item in parts.values():
        if (not isinstance(item, dict) or not isinstance(item.get("props"), dict)
                or not isinstance(item.get("pinInfoMap"), dict)):
            raise ValueError("网表器件缺少属性或引脚映射")
        props = item["props"]
        ref = name(props.get("Designator"), "网表位号")
        row = {"ref": ref, "fp": props.get("FootprintName", ""),
               "part": props.get("Supplier Part", ""), "model": props.get("Manufacturer Part", ""),
               "value": props.get("Value", "")}
        if not all(isinstance(v, str) for v in row.values()):
            raise ValueError(f"{ref} 网表属性类型无效")
        pins = {}
        for pin, info in item["pinInfoMap"].items():
            if not isinstance(info, dict) or not isinstance(info.get("net"), str):
                raise ValueError(f"{ref} 引脚 {pin} 缺少有效的网络字段")
            pins[name(pin, "网表引脚")] = info["net"]
        rows.append({**row, "pins": pins})
    return sorted(rows, key=lambda r: r["ref"])


def _checks(data):
    count = data.get("ratlines")
    if type(count) is not int or count < 0:
        raise ValueError("飞线总数无效")
    checks = {"ratlines": count}
    for key in ("schDrc", "pcbDrc"):
        items = data.get(key)
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise ValueError(f"{key} 需要详细检查结果列表")
        checks[key] = items
    # Keep the rule, severity and device names. Internal page and primitive IDs are not needed.
    for item in checks["schDrc"]:
        if isinstance(item.get("primitives"), list):
            for primitive in item["primitives"]:
                if isinstance(primitive, dict):
                    primitive.pop("sheet", None)
                    primitive.pop("primitiveId", None)
    return checks


def _snapshot(data, version, digest, board, revision):
    checks = _checks(data)
    source = {"client": version, "editor": name(data.get("runtime"), "编辑器版本"),
              "mode": "OFFLINE", "project_sha256": digest,
              "original_unchanged": True, "session_closed": True,
              "checks_sha256": fingerprint(checks)}
    result = {"schema": SCHEMA, "board": board, "revision": revision, **checks, "source": source}
    for key in ("bom", "pnp", "ipc"):
        raw = _file(data, key)
        if key == "ipc":
            text = raw.decode("utf-8-sig")
            lines = text.splitlines()
            if (not lines or lines[-1].rstrip(" ") != "999"
                    or not any(line.split() == ["P", "VER", "IPC-D-356A"] for line in lines)):
                raise ValueError("未取得完整的 IPC-D-356A 文件")
        else:
            rows, metadata = read_table(raw, key)
            if not rows or metadata["delimiter"] != "tab":
                raise ValueError(f"{key} 需要带数据行的制表符文本")
            _check_rows(rows, key == "bom")
            text = raw.decode(metadata["encoding"])
        result[key] = text
        source[key + "_sha256"] = sha(text.encode("utf-8"))
        source[key + "_raw_sha256"] = sha(raw)
    for key in ("schNet", "pcbNet"):
        result[key] = _netlist(_file(data, key))
        _net_index(result, key)
        source[key + "_sha256"] = fingerprint(result[key])
    return result


def capture(project, out, *, board, revision, eda_path=None):
    """Create one new snapshot. The EDA client never receives the source path."""
    labels = {"board": board, "revision": revision}
    for key in labels:
        _label(labels, key)
    project = Path(project).absolute()
    targets = _targets(project)
    out = Path(out).absolute()
    if out.suffix.lower() != ".json" or out.resolve().is_relative_to(project.parent.resolve()):
        raise ValueError("请将 .json 快照写在原工程目录之外")
    if out.is_symlink() or out.exists():
        raise ValueError("输出文件已存在，请使用新文件名")
    cli = eda.executable(eda_path)
    before = eda.project_hash(project)
    with TemporaryDirectory(prefix="reelplan-desk-") as temp:
        copy = eda.working_copy(project, Path(temp).resolve())
        if eda.project_hash(copy) != before or _targets(copy) != targets:
            raise RuntimeError("复制时工程发生变化，请保存后重试")
        data, version = _read(cli, copy, targets)
    if eda.project_hash(project) != before:
        raise RuntimeError("导出期间原工程发生变化，请重新导出")
    result = _snapshot(data, version, before, board, revision)
    encoded = dump_json(result).encode("utf-8")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("xb") as stream:
        stream.write(encoded)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="通过嘉立创 EDA 专业版的离线副本导出工程核对快照")
    parser.add_argument("project", type=Path, help="folder 工程中的 .eprj3 文件")
    parser.add_argument("--board", required=True, help="板号标签")
    parser.add_argument("--revision", required=True, help="版本标签")
    parser.add_argument("--out", type=Path, required=True, help="新建 .json 文件")
    parser.add_argument("--eda", type=Path, help="lceda-pro 可执行文件路径")
    args = parser.parse_args(argv)
    try:
        result = capture(args.project, args.out, board=args.board, revision=args.revision,
                         eda_path=args.eda)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.error(str(exc))
    print(f"{args.board} / {args.revision} 已取数，原理图 {len(result['schNet'])} 个器件，"
          f"PCB {len(result['pcbNet'])} 个器件，飞线 {result['ratlines']} 条。"
          f"副本会话已关闭，原工程摘要未变。{args.out}")


if __name__ == "__main__":
    main()
