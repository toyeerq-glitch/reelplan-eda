"""Pro 4.1.14x ED-01A four- and six-copper-layer labs. A successful run is NOT a release."""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import shutil
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
HW = HERE.parent / "hardware"
sys.path.insert(0, str(HW))
import verify as v

# JLC06161H-1080A nominal reference from https://jlcpcb.com/impedance
COPPER = [1, 15, 16, 17, 18, 2]
PHYSICAL = [1, 361, 15, 362, 16, 363, 17, 364, 18, 365, 2]
MM = [
    0.035,
    0.0764,
    0.0152,
    0.600,
    0.0152,
    0.0918,
    0.0152,
    0.600,
    0.0152,
    0.0764,
    0.035,
]
TRACKS = {(1, "SCL"): 6, (1, "SDA"): 5, (16, "KEY_A"): 3, (2, "KEY_B"): 5}
PLANES = [(15, "GND"), (17, "3V3"), (18, "GND")]
LAYERS = [".GTL", ".G1", ".G2", ".G3", ".G4", ".GBL"]
need = v.need


def check(data, key, hashes, archive, count=6):
    need(count in (4, 6), "不支持的练习层数")
    four = count == 4
    expected_ids = [1, 15, 16, 2] if four else COPPER
    physical = [1, 361, 15, 362, 16, 363, 2] if four else PHYSICAL
    expected_mm = [0.035, 0.2104, 0.0152, 1.065, 0.0152, 0.2104, 0.035] if four else MM
    expected_tracks = (
        {(1, "SCL"): 6, (1, "SDA"): 5, (1, "KEY_A"): 3, (2, "KEY_B"): 5}
        if four
        else TRACKS
    )
    planes = [(15, "GND"), (16, "3V3")] if four else PLANES
    films = [".GTL", ".G1", ".G2", ".GBL"] if four else LAYERS
    design = v.contract(key)
    need(data["schNet"] == data["pcbNet"], "原理图与 PCB 网表不一致")
    need(set(data["schNet"]) == set(design), "缺失或多余的器件")
    for ref, (nets, fp, sku, *_) in design.items():
        item = data["pcbNet"][ref]
        need(item["footprint"] == fp and item["sku"] == sku, ref + " 封装或型号不符")
        need(
            item["pins"] == {str(i): n for i, n in enumerate(nets, 1)},
            ref + " 引脚网络不符",
        )
    pads = v.check_pads(data["padInfo"], key)
    parts = v.check_tables(
        base64.b64decode(data["bom"]), base64.b64decode(data["pnp"]), key
    )
    need(pads == 58 and parts == 7, "焊盘或导出表数量不同")
    need(data["rat"] == {"total": 0, "items": [], "hasMore": False}, "仍有飞线")
    need(data["schDrc"] == data["pcbDrc"] == [], "专业版规则检查有待处理项")
    stack = data["stack"]
    need(stack["unit"] in ("mil", "mm"), "无法识别叠层单位")
    unit = 0.0254 if stack["unit"] == "mil" else 1
    rows = [x for x in stack["layers"] if x["kind"] in ("dielectric", "copper")]
    need(sorted(data["activeLayers"]) == sorted(expected_ids), "启用铜层数量或编号不符")
    need([x["layerId"] for x in rows] == physical, "物理叠层与启用图层不符")
    need(
        all(a["zIndex"] < b["zIndex"] for a, b in zip(rows, rows[1:])),
        "物理层次重复或逆序",
    )
    for i, (row, expected) in enumerate(zip(rows, expected_mm, strict=True)):
        kind = "dielectric" if i % 2 else "copper"
        need(
            row["kind"] == kind and abs(row["thickness"] * unit - expected) <= 0.0001,
            f"第 {i + 1} 项材料类型或厚度不符",
        )
    need(
        Counter(map(tuple, data["lines"])) == expected_tracks,
        "信号线层别、网络或段数不符",
    )
    pours = data["pours"]
    need(
        sorted((layer, net) for _, net, layer in pours) == planes, "地层或 3V3 铺铜不符"
    )
    ids = [a[0] for a in pours]
    need(
        len(set(ids)) == len(planes) and Counter(data["copper"]) == Counter(ids),
        "缺少关联填充",
    )
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        need(z.testzip() is None, "制版导出校验失败")
        gerbers = {}
        for suffix in films + [".DRL"]:
            (item,) = [v for v in z.infolist() if v.filename.upper().endswith(suffix)]
            need(item.file_size > 200, "制版图层为空 " + suffix)
            gerbers[suffix] = hashlib.sha256(z.read(item)).hexdigest()
    return {
        "schema": "edgedesk.four/1" if four else "edgedesk.six/1",
        "version": data["version"],
        "mode": data["mode"],
        "status": "FOUR_LAYER_LAB_CHECKED" if four else "SIX_LAYER_LAB_CHECKED",
        "order": key,
        "pads": pads,
        "parts": parts,
        "tags": [x[2] for x in data["artwork"]["tags"]],
        "schNetEqualsPcbNet": True,
        "traces": len(data["lines"]),
        "ratlines": data["rat"]["total"],
        "pcbDrcGroups": len(data["pcbDrc"]),
        "schDrc": len(data["schDrc"]),
        "copperIds": expected_ids,
        "physicalIds": physical,
        "unit": stack["unit"],
        "readThickness": [round(x["thickness"], 6) for x in rows],
        "mm": [round(x["thickness"] * unit, 6) for x in rows],
        "totalWithMaskMm": round(stack["totalThickness"] * unit, 6),
        "fills": planes,
        "sourceSHA256": hashes,
        "gerberSHA256": gerbers,
        "hardwareTested": False,
        "impedanceValidated": False,
        "releaseAuthorized": False,
    }


def projected_pads(rows):
    return [
        [f"{ref}.{pad[0]}", *pad[1:4], pad[4][0], pad[4][1], pad[5][1]]
        for ref in sorted(rows)
        for pad in sorted(rows[ref], key=lambda p: int(p[0]))
    ]


def snapshot(root):
    docs = v.sources(root)
    hashes = {f.relative_to(root).as_posix(): v.digest(f) for f in docs}
    return hashes


def run(root, key, out, cmd, count=6):
    hashes = snapshot(root)
    with tempfile.TemporaryDirectory(prefix="edgedesk-read-") as t:
        temp = Path(t)
        target = temp / "EDA"
        for rel, sha in hashes.items():
            f = target / rel
            f.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(root / rel, f)
            need(v.digest(f) == sha, "复制期间工程已变化")
        js = (HW / "review.js").read_text("utf8")
        extra = (HERE / "probe.js").read_text("utf8")
        need(
            js.count("const previewTab =") == js.count("  padInfo,") == 1,
            "复验脚本版本不匹配",
        )
        js = js.replace("const previewTab =", extra + "\nconst previewTab =")
        js = js.replace("  padInfo,", "  stack, activeLayers, lines, gerber, padInfo,")
        entry = temp / "read.js"
        entry.write_text(js, "utf8")
        v.check_format(target, cmd)
        data = v.session(target, cmd, entry)
        need(hashes == snapshot(root), "复核期间源工程已变化")
    blob = base64.b64decode(data.pop("gerber"))
    report = check(data, key, hashes, blob, count)
    out.mkdir(parents=True, exist_ok=False)
    for field in ("pcbImage", "preview", "schPrint"):
        (out / (field + ".png")).write_bytes(base64.b64decode(data.pop(field)))
    (out / f"ED-{count}L-lab.zip").write_bytes(blob)
    v.save(out / "projection.json", projected_pads(data["padInfo"]))
    v.save(out / "report.json", report)
    v.save(out / "readback.json", data)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="在副本中重新打开四层或六层练习板，核对真实叠层、网络、铺铜与制版导出"
    )
    ap.add_argument("--project", required=True, type=Path, help="本地 EDA 文件夹")
    ap.add_argument("--order", required=True, choices=("GV", "VG"))
    ap.add_argument("--out", required=True, type=Path, help="新目录")
    ap.add_argument("--layers", type=int, choices=(4, 6), default=6)
    ap.add_argument("--eda")
    args = ap.parse_args()
    report = run(
        args.project.resolve(strict=True),
        args.order,
        args.out,
        v.eda_command(args.eda),
        args.layers,
    )
    print(json.dumps(report, ensure_ascii=False))
