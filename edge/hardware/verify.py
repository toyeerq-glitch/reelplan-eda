"""Read back *one local EdgeDesk project* in an isolated Pro CLI copy. Python 3.10+."""

import argparse
import base64
import csv
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

from docio import parse

HERE = Path(__file__).resolve().parent
EXTS = (".eprj3", ".epcb2", ".esch2", ".ecfg", ".evar")
IMAGES = {"schPrint": "schematic.png", "pcbImage": "pcb.png", "preview": "preview.png"}
READY = """const p=eda.dmt_Project;
if (!await p.waitForReady(__CLI__.args.path,6000)) return false;
const info=await p.getCurrentProjectInfo();
return !!info?.uuid && (await p.getReadyState(info.uuid))==="ready";"""


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def save(path, doc):
    path.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n", "utf-8", newline="\n"
    )


def load(path):
    return json.loads(path.read_text("utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources(root):
    """Never copy adjacent projects, library caches or linked files."""
    files = []

    def reject(path):
        need(
            not path.is_symlink()
            and not getattr(path.lstat(), "st_file_attributes", 0) & 0x400,
            f"不接受符号链接或联接点 {path.name}",
        )

    reject(root)
    for ext in EXTS:
        folder = (
            root if ext == ".eprj3" else root / ("pcb" if ext == ".epcb2" else "sch")
        )
        reject(folder)
        candidates = list(folder.glob("*.eprj3")) if ext == ".eprj3" else []
        if ext != ".eprj3":
            for parent, dirs, names in os.walk(folder):
                for child in dirs:
                    reject(Path(parent) / child)
                candidates.extend(
                    Path(parent) / name for name in names if name.lower().endswith(ext)
                )
        # Single-variant Pro 4.1.140 imports may omit the empty .evar.
        # Observe the real file set. Never synthesize a missing document.
        if ext == ".evar" and not candidates:
            continue
        need(
            len(candidates) == 1,
            f"需单页、单板工程，预期 1 个 {ext}，找到 {len(candidates)}",
        )
        file = candidates[0]
        reject(file)
        need(file.is_file() and file.stat().st_size < 20000000, f"{ext} 文件异常")
        files.append(file)
    return files


def fingerprints(root):
    return {f.relative_to(root).as_posix(): digest(f) for f in sources(root)}


def eda_command(override=None):
    exe = override or os.environ.get("LCEDA_PRO_CLI") or shutil.which("lceda-pro")
    need(
        exe and Path(exe).expanduser().is_file(),
        "找不到嘉立创 EDA 专业版，请用 --eda 指定可执行文件",
    )
    exe = Path(exe).expanduser().resolve(strict=True)

    def run(*args):
        p = subprocess.run(
            [str(exe), *map(str, args)], capture_output=True, check=False, timeout=200
        )
        try:
            response = json.loads(p.stdout.decode("utf-8-sig"))
        except ValueError:
            raise RuntimeError(f"CLI {args[0]} 未返回 JSON，请检查专业版版本") from None
        if p.returncode or not response.get("ok"):
            raise RuntimeError(
                f"CLI {args[0]} 失败，" + str(response.get("error"))[:390]
            )
        return response["value"]

    return run


def session(root, cmd, script):
    project = next(root.glob("*.eprj3"))
    profile = load(project)["profile"]
    ids = {}
    for name, field in [("sch", "schematics"), ("page", "sheets"), ("pcb", "pcbs")]:
        need(len(profile[field]) == 1, "只支持单板单页")
        ids[name] = next(iter(profile[field]))
    opened = cmd("open", "--path", project, "--headless", "--mode", "offline")
    sid = opened["sessionId"]
    need(
        opened.get("headless") is True and Path(opened["path"]).resolve() == project,
        "意外的会话，未触碰该窗口，请检查 session list",
    )
    try:
        info = cmd("doctor")
        need(info["connected"] and info["versionMatch"], "请更新至配套 CLI 版本")
        end = time.monotonic() + 70
        while not cmd(
            "invoke",
            "--session",
            sid,
            "--args",
            json.dumps({"path": str(project)}),
            "--code",
            READY,
            "--timeout",
            "18000",
        ):
            need(time.monotonic() < end, "工程初始化超时")
            time.sleep(0.35)
        data = cmd(
            "invoke",
            "--session",
            sid,
            "--args",
            json.dumps(ids),
            "--code-file",
            HERE / script,
            "--timeout",
            "170000",
        )
        data["version"] = info["bridgeVersion"]
        data["mode"] = opened.get("mode", "offline")
        return data
    finally:
        need(
            cmd("session", "close", "--session", sid, "--destroy")["status"]
            == "closed",
            "请检查 CLI 会话",
        )


def check_format(root, cmd):
    out = {}
    for file in sources(root):
        if file.suffix not in (".epcb2", ".esch2", ".ecfg"):
            continue
        result = cmd("format", "validate", "--file", file)
        need(
            result["ok"] and not result["summary"]["warning"],
            str(result["problems"][:4]),
        )
        out[file.suffix] = result["summary"]
    return out


def contract(order):
    """Pin contract intentionally independent of the design generator and its route list."""
    need(order in ("GV", "VG"), "请按实物明确选择 GV 或 VG")
    u = [""] * 40
    for n in (3, 8, 13, 18, 23, 28, 38):
        u[n - 1] = "GND"
    u[35] = "3V3"
    u[25:27] = ["SDA", "SCL"]
    u[20:22] = ["KEY_B", "KEY_A"]
    j = (["GND", "3V3"] if order == "GV" else ["3V3", "GND"]) + ["SCL", "SDA"]
    return {
        "U1": (u, "ED_PICO_H_SOCKET_2x20", "ED-PICO-H", 580, 1190, 0),
        "J1": (j, "ED_OLED_" + order + "_4P", "ED-OLED-" + order, 2040, 1810, 0),
        "C1": (["3V3", "GND"], "ED_C_DTH_254", "ED-C100N-P254", 1320, 1690, 270),
        "R1": (["3V3", "SCL"], "ED_R_AXIAL_762", "ED-R4K7-P762", 1460, 2010, 0),
        "R2": (["SDA", "3V3"], "ED_R_AXIAL_762", "ED-R4K7-P762", 2440, 2010, 0),
        "SW1": (
            ["KEY_A", "KEY_A", "GND", "GND"],
            "ED_B3F_1000",
            "B3F-1000",
            1600,
            430,
            0,
        ),
        "SW2": (
            ["KEY_B", "KEY_B", "GND", "GND"],
            "ED_B3F_1000",
            "B3F-1000",
            2540,
            430,
            0,
        ),
    }


def read_table(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-16")), delimiter="\t"))


def pad_contract(ref, n):
    # Coordinates in mil from the module pitch and fixed ED-01A origins.
    if ref == "U1":
        x, y = (230, 2240 - 100 * n) if n <= 20 else (930, 240 + 100 * (n - 21))
    elif ref == "J1":
        x, y = 1790 + 100 * n, 1810
    elif ref == "C1":
        x, y = 1320, 1840 - 100 * n
    elif ref in ("R1", "R2"):
        x, y = (1310 if ref == "R1" else 2290) + 300 * (n - 1), 2010
    else:
        x, y = (
            (1600 if ref == "SW1" else 2540) + (128 if n % 2 == 0 else -128),
            519 if n <= 2 else 341,
        )
    size = 64 if ref in ("C1", "R1", "R2") else 68
    drill = 36 if size == 64 else 40 if ref.startswith("SW") else 42
    pad = (
        ["RECT", 68, 68, 4]
        if ref in ("U1", "J1") and n == 1
        else ["ELLIPSE", size, size]
    )
    return x, y, pad, ["ROUND", drill]


def check_pads(rows, order, *, parts=None, coords=pad_contract):
    parts = parts or contract(order)
    need(set(rows) == set(parts), "焊盘所属器件不符")
    total = 0
    for ref, (nets, *_) in parts.items():
        seen = set()
        for pin, x, y, net, shape, drill, layer, rotation in rows[ref]:
            n = int(pin)
            label = f"{ref}.{pin}"
            need(
                pin == str(n) and n not in seen and 1 <= n <= len(nets),
                label + " 焊盘编号错误",
            )
            seen.add(n)
            px, py, sh, hole = coords(ref, n)
            need((x, y) == (px, py), label + " 焊盘实际位置不符")
            need(net == nets[n - 1], label + " 物理焊盘网络不符")
            need(
                shape == sh and drill == hole and layer == 12,
                label + " 焊盘形状、孔径或层不符",
            )
            need(abs(rotation % 360 - parts[ref][-1]) < 0.0001, label + " 焊盘角度不符")
        need(len(seen) == len(nets), ref + " 焊盘不完整")
        total += len(seen)
    return total


def check_connectivity(data, order, layout, *, parts=None, expected_values=None):
    entries = parts or contract(order)
    need(data["schNet"] == data["pcbNet"], "原理图和 PCB 网表不同")
    need(set(data["pcbNet"]) == set(entries), "位号增减")
    values = expected_values or {
        "U1": "PICO H",
        "J1": "SSD1306 / " + order,
        "C1": "100nF",
        "R1": "4.7k",
        "R2": "4.7k",
        "SW1": "B3F-1000",
        "SW2": "B3F-1000",
    }
    connected = 0
    for ref, (pins, package, sku, *_) in entries.items():
        part = data["pcbNet"][ref]
        need(
            part["footprint"] == package
            and part["sku"] == sku
            and part["value"] == values[ref]
            and part["intoBom"] == "yes",
            ref + " 标称值、型号或封装不符",
        )
        need(len(part["pins"]) == len(pins), ref + " 引脚数量不符")
        for i, expected in enumerate(pins, 1):
            actual = part["pins"].get(str(i))
            need(
                actual == expected,
                f"{ref}.{i} 应接 {expected or 'NC'}，实际 {actual or 'NC'}",
            )
            if expected:
                connected += 1
    need(data["schDrc"] == [], "原理图有待处理项 " + str(data["schDrc"])[:220])
    if layout:
        need(
            data["rat"]["total"] > 0 and data["pours"] == [] and data["copper"] == [],
            "布局版应保留飞线、不含铜区",
        )
    else:
        need(data["pcbDrc"] == [], "PCB 有待处理项 " + str(data["pcbDrc"])[:240])
        need(data["rat"] == {"items": [], "hasMore": False, "total": 0}, "还有飞线")
        need(
            len(data["copper"]) == 1
            and data["pours"] == [[data["copper"][0], "GND", 2]],
            "底层 GND 铺铜未关联",
        )
    return connected


def check_tables(raw_bom, raw_positions, order, *, parts=None):
    parts = parts or contract(order)
    bom = {}
    for row in read_table(raw_bom):
        refs = row["Designator"].split(",")
        need(int(row["Quantity"]) == len(refs), "BOM 数量不符")
        for ref in refs:
            need(ref not in bom, ref + " 重复")
            bom[ref] = row["Supplier Part"]
    need(bom == {ref: row[2] for ref, row in parts.items()}, "导出 BOM 位号或料号不符")
    pos = read_table(raw_positions)
    need(
        sorted(row["Designator"] for row in pos) == sorted(parts), "导出坐标表位号不符"
    )
    for row in pos:
        ref = row["Designator"]
        pins, fp, _, x, y, a = parts[ref]
        need(
            row["SMD"] == "No" and row["Layer"] == "T" and row["Footprint"] == fp,
            ref + " 封装或装配类型不符",
        )
        need(int(row["Pins"]) == len(pins), ref + " 焊盘数不符")
        for field, mil in [("Mid X", x), ("Mid Y", y)]:
            need(
                abs(float(row[field].removesuffix("mm")) - mil * 0.0254) < 0.00051,
                ref + " 坐标变化",
            )
        need(float(row["Rotation"]) % 360 == a, ref + " 角度变化")
    return len(pos)


def shape_checks(root, order, layout):
    docs = {file.suffix: file for file in sources(root)}
    sch = parse(docs[".esch2"])[-1]
    pcb = parse(docs[".epcb2"])[-1]
    nc = {
        b["parentId"]
        for h, b in sch
        if h["type"] == "ATTR"
        and b
        and b["key"] == "NO_CONNECT"
        and b["value"] == "yes"
    }
    need(len(nc) == 28, "未使用的引脚应有 28 个未连接标记")
    paths = [
        b["path"]
        for h, b in pcb
        if h["type"] == "POLY" and b and b.get("polyType") == "BOARD_OUTLINE"
    ]
    need(paths == [["R", 0, 2200, 3000, 2200, 0, 0]], "板框已变更，请重新核实尺寸")
    legends = [
        b["text"] for h, b in pcb if h["type"] == "STRING" and b and b["layerId"] == 3
    ]
    need("01  /  " + order in legends, "丝印与选定的电源脚序不一致")
    traces = [b for h, b in pcb if h["type"] == "LINE" and b and b["layerId"] in (1, 2)]
    need((not traces) if layout else bool(traces), "走线与交付阶段不匹配")
    return {
        "widthMm": 76.2,
        "heightMm": 55.88,
        "noConnect": len(nc),
        "traces": len(traces),
    }


def check_manifest(folder, cfg, *, collect=False):
    """Detect mismatched files, without resolving arbitrary paths from an archive."""
    need(cfg["schema"] == "edgedesk.design/1", "未知工程包版本")
    need(cfg["stage"] in ("layout", "routed"), "未知工程阶段")
    need(cfg["physicalOrder"] == contract(cfg["order"])["J1"][0], "配置脚序不符")
    design = {
        k: cfg[k] for k in ("schema", "revision", "artVersion", "order", "profile")
    }
    if "rhythm" in cfg:
        design["rhythm"] = cfg["rhythm"]
    raw = json.dumps(
        design, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    need(
        hashlib.sha256(raw).hexdigest()[:12] == cfg["id"], "板号、屏幕内容或板型已变化"
    )
    names = {
        "profile.json",
        "先读我.md",
        "采购和装配.csv",
        "逐脚接线.tsv",
        "参考底板-BOM.tsv",
        "参考底板-坐标.tsv",
        "实物对照-原尺寸.html",
        "LICENSE.txt",
    }
    names.update("EDA/" + name for name in fingerprints(folder / "EDA"))
    names.update("verify/" + name for name in ("verify.py", "review.js", "docio.py"))
    if cfg["stage"] == "routed":
        names.add("首板点亮记录.html")
        names.update(
            "CIRCUITPY/" + name
            for name in (
                "boot.py",
                "code.py",
                "device.py",
                "oled.py",
                "packets.py",
                "rhythm.py",
                "skin.bin",
                "rhythm.bin",
            )
        )
    manifest = (folder / "SHA256SUMS.txt").read_text("utf-8").splitlines()
    sums = {}
    for line in manifest:
        value, name = line.split("  ", 1)
        need(name in names and name not in sums, "归档清单含未知或重复文件")
        sums[name] = value
    need(set(sums) == names, "归档清单缺少文件")
    for name in names:
        path = folder / name
        need(
            path.is_file()
            and path.resolve() == folder.resolve() / name
            and not path.is_symlink()
            and path.stat().st_size < 20000000
            and digest(path) == sums[name],
            "交付文件不匹配 " + name,
        )
    return sums if collect else len(names)


def decode_marks(marks):
    """Reconstruct physical 16×16 cells from EDA top silk, independent of the JS emitter."""
    mask = 0
    for x, y, op, end, y2 in marks:
        need(
            op == "L"
            and y == y2
            and all(type(v) in (int, float) and int(v) == v for v in (x, end, y)),
            "图案线段不符合水平像素行",
        )
        row, ry = divmod(int(595 - y), 22)
        left, lx = divmod(int(x - 1904), 22)
        right, rx = divmod(int(end - 1906), 22)
        need(
            not (ry or lx or rx) and 0 <= row < 16 and 0 <= left <= right < 16,
            "丝印偏离 16×16 指定区域",
        )
        for col in range(left, right + 1):
            bit = 1 << (255 - 16 * row - col)
            need(not mask & bit, "图案丝印重叠")
            mask |= bit
    need(mask != 0, "缺失个性图案")
    return mask


def check_skin(skin, ident, mask):
    need(
        len(skin) == 12 + 12 * 1028
        and skin[:12] == b"EDK1" + ident[:8].encode("ascii"),
        "屏幕文件长度或板号不符",
    )
    for page in range(12):
        pos = 12 + 1028 * page
        pixels = skin[pos : pos + 1024]
        need(
            zlib.adler32(pixels)
            == int.from_bytes(skin[pos + 1024 : pos + 1028], "little"),
            f"屏幕第 {page + 1} 帧校验失败",
        )
        observed = 0
        for row in range(16):
            for col in range(16):
                val = pixels[128 * (row // 8) + 2 + col]
                observed = (observed << 1) | ((val >> (row % 8)) & 1)
        need(observed == mask, f"屏幕第 {page + 1} 帧图案与板上丝印不一致")


def check_rhythm(raw, design):
    need(
        len(raw) == 28 and raw[:12] == b"EDR2" + design["id"][:8].encode("ascii"),
        "节奏模型长度或板号不符",
    )
    need(
        zlib.adler32(raw[:24]) == int.from_bytes(raw[24:], "little"), "节奏模型校验失败"
    )
    values = struct.unpack("<6H", raw[12:24])
    a, b = list(values[:3]), list(values[3:])
    need(
        min(values) > 0
        and sum(a) == sum(b) == 1024
        and sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) >= 390**2,
        "节奏模型非法或两类太近",
    )
    need(
        [a, b] == design.get("rhythm", [[628, 198, 198], [198, 198, 628]]),
        "节奏模型与本次定制不匹配",
    )


def artwork_proof(folder, cfg, data):
    proof = data["artwork"]
    tag = cfg["profile"]["tag"]
    need(proof["tags"] == [[230, 60, tag, 0, False]], "打开后的 PCB 板号或方向不符")
    mask = decode_marks(proof["marks"])
    motif = f"pix:{mask:064x}"
    need(cfg["motif"] == motif, "打开后的 PCB 图案与配置不符")
    if cfg["profile"]["icon"].startswith("pix:"):
        need(cfg["profile"]["icon"] == motif, "手绘记录不一致")
    routed = cfg["stage"] == "routed"
    if routed:
        check_skin((folder / "CIRCUITPY" / "skin.bin").read_bytes(), cfg["id"], mask)
        check_rhythm((folder / "CIRCUITPY" / "rhythm.bin").read_bytes(), cfg)
    return {
        "designId": cfg["id"],
        "tag": tag,
        "silkRuns": len(proof["marks"]),
        "pixels": mask.bit_count(),
        "skinFrames": 12 if routed else 0,
        "rhythm": ("personal" if "rhythm" in cfg else "default") if routed else None,
        "matched": True,
    }


def evaluate(root, out, order, layout, data, checks, files, package=None):
    dims = shape_checks(root, order, layout)
    pins = check_connectivity(data, order, layout)
    physical = check_pads(data["padInfo"], order)
    need(physical == pins + dims["noConnect"], "实际焊盘和引脚数量不一致")
    raw = {
        key: base64.b64decode(data.pop(key), validate=True)
        for key in ("bom", "pnp", *IMAGES)
    }
    n = check_tables(raw["bom"], raw["pnp"], order)
    for key, name in IMAGES.items():
        need(
            raw[key].startswith(b"\x89PNG\r\n\x1a\n") and len(raw[key]) > 10000,
            "未取得有效 PNG",
        )
        (out / name).write_bytes(raw[key])
    for key in ("bom", "pnp"):
        (out / (key + ".tsv")).write_bytes(raw[key])
    save(out / "readback.json", data)
    report = {
        "stage": "layout" if layout else "routed",
        "status": "LAYOUT_ONLY" if layout else "CHECKED_IN_EDA",
        "hardwareTested": False,
        "releaseAuthorized": False,
        "order": order,
        "version": data["version"],
        "mode": data["mode"],
        "pin1To4": contract(order)["J1"][0],
        "pads": pins + dims["noConnect"],
        "connectedPins": pins,
        "positions": n,
        "physicalPads": physical,
        "physicalOrderTested": False,
        **dims,
        "schDrc": len(data["schDrc"]),
        "pcbDrcGroups": len(data["pcbDrc"]),
        "ratlines": data["rat"]["total"],
        "bottomGndFills": len(data["copper"]),
        "sourceSHA256": files,
        "format": checks,
    }
    if package is not None:
        sums = check_manifest(root.parent, package, collect=True)
        report["checkedFiles"] = len(sums)
        report["packageSHA256"] = sums
        report["artwork"] = artwork_proof(root.parent, package, data)
    save(out / "report.json", report)
    return report


def audit(project, order, out, cmd, layout=False, package=None):
    root = project.parent
    need(project.is_file() and project.suffix == ".eprj3", "请选择 .eprj3 文件")
    need(not out.exists(), "请为本次复核指定新目录")
    files = fingerprints(root)
    with tempfile.TemporaryDirectory(prefix="edgeread-") as temp:
        path = Path(temp).resolve()
        for name in files:
            (path / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, path / name)
        need(fingerprints(path) == files, "工程副本哈希不符")
        checks = check_format(path, cmd)
        data = session(path, cmd, "review.js")
    need(files == fingerprints(root), "复核期间原工程发生了变化，请重新复核")
    out.mkdir(parents=True, exist_ok=False)
    return evaluate(root, out, order, layout, data, checks, files, package)


def main():
    ap = argparse.ArgumentParser(
        description="只读复核 EdgeDesk 本地工程，在临时副本运行专业版。"
    )
    ap.add_argument(
        "--project", type=Path, help="本地 .eprj3 路径，省略时读取解压包中的 EDA 文件夹"
    )
    ap.add_argument("--out", type=Path)
    ap.add_argument(
        "--order", choices=["GV", "VG"], help="面向屏幕，排针朝上，GV 表示 GND 在最左"
    )
    ap.add_argument("--eda")
    ap.add_argument(
        "--layout", action="store_true", help="只查未布线布局，不判定 PCB 通过"
    )
    args = ap.parse_args()
    cfg = None
    if not args.project:
        cfg = load(HERE.parent / "profile.json")
        args.project = next((HERE.parent / "EDA").glob("*.eprj3"))
        need(
            args.order,
            "请先按实物或原厂资料确定脚序，再明确指定 --order GV 或 --order VG。不可从文件推断。",
        )
        need(not args.layout or cfg["stage"] == "layout", "--layout 仅限未布线布局包")
        need(args.order == cfg["order"], "所选实物脚序与交付包冲突")
        need(
            args.layout or cfg["stage"] != "layout",
            "这是未布线布局包，请明确加 --layout。布局包不能用于打样。",
        )
        check_manifest(HERE.parent, cfg)
        need(
            cfg["files"] == fingerprints(args.project.parent),
            "下载包的 EDA 文件已变化。核对工程来源或用 --project 和 --order 独立检查。",
        )
    need(args.order, "请指定 --order GV 或 --order VG")
    out = args.out or args.project.parent.parent / time.strftime("review-%Y%m%d-%H%M%S")
    result = audit(
        args.project.absolute(),
        args.order,
        out,
        eda_command(args.eda),
        args.layout,
        cfg,
    )
    print(
        result["status"],
        args.order,
        result["pads"],
        "个引脚，飞线",
        result["ratlines"],
        "。输出路径",
        out,
    )
    if cfg:
        a = result["artwork"]
        print(
            f"板号 {a['tag']}，专业版读回 {a['silkRuns']} 段图案丝印、{a['pixels']} 个像素，屏幕比对 {a['skinFrames']} 帧。"
        )
    print(
        "未布线，仅用于布局讨论。"
        if args.layout
        else "工程级复核完成。仍需实物核对、供电检查和首板验证。"
    )


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        RuntimeError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        OSError,
        StopIteration,
        subprocess.TimeoutExpired,
    ) as exc:
        print("未通过 ·", str(exc) or "未找到工程文件", file=sys.stderr)
        sys.exit(1)
