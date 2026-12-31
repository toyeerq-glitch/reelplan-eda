"""Read the actual Pro documents and compare a separate ED-02 pin contract."""

import argparse
import base64
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hardware"))
import verify as v
from verify import need
from docio import parse


def contract():
    pico = [""] * 40
    for n in (3, 8, 13, 18, 23, 28, 38):
        pico[n - 1] = "GND"
    pico[35] = "3V3"
    pico[13:17] = ["SCLK", "MOSI", "LCD_CS", "LCD_DC"]
    pico[18:22] = ["LCD_RST", "LCD_BL", "KEY_B", "KEY_A"]
    return {
        "U1": (pico, "ED_PICO_H_SOCKET_2x20", "ED-PICO-H", 1100, 1190, 0),
        "J2": (
            ["3V3", "GND", "SCLK", "MOSI", "LCD_CS", "LCD_DC", "LCD_RST", "LCD_BL"],
            "ED_SPI_EXT_8P",
            "ED-SPI-8P",
            170,
            690,
            0,
        ),
        "C1": (["3V3", "GND"], "ED_C_DTH_254", "ED-C100N-P254", 390, 1090, 270),
        "SW1": (
            ["KEY_A", "KEY_A", "GND", "GND"],
            "ED_B3F_1000",
            "B3F-1000",
            1950,
            430,
            0,
        ),
        "SW2": (
            ["KEY_B", "KEY_B", "GND", "GND"],
            "ED_B3F_1000",
            "B3F-1000",
            2640,
            430,
            0,
        ),
    }


def pad(ref, n):
    if ref == "J2":
        return (
            170,
            1140 - 100 * n,
            ["RECT", 68, 68, 4] if n == 1 else ["ELLIPSE", 68, 68],
            ["ROUND", 42],
        )
    x, y, shape, hole = v.pad_contract(ref, n)
    dx, dy = {"U1": (520, 0), "C1": (-930, -600), "SW1": (350, 0), "SW2": (100, 0)}[ref]
    return x + dx, y + dy, shape, hole


def check(root, raw):
    parts = contract()
    expected = {
        "U1": "PICO H",
        "J2": "SPI DISPLAY",
        "C1": "100nF",
        "SW1": "B3F-1000",
        "SW2": "B3F-1000",
    }
    pins = v.check_connectivity(
        raw, "SPI", False, parts=parts, expected_values=expected
    )
    count = v.check_pads(raw["padInfo"], "SPI", parts=parts, coords=pad)
    read = lambda suffix: parse(next(root.rglob("*" + suffix)))[-1]
    nc = {
        b["parentId"]
        for h, b in read(".esch2")
        if h["type"] == "ATTR"
        and b
        and b["key"] == "NO_CONNECT"
        and b["value"] == "yes"
    }
    need(pins == 34 and count == 58 and len(nc) == 24, "引脚标记数异常")
    pcb = read(".epcb2")
    paths = [
        b["path"]
        for h, b in pcb
        if h["type"] == "POLY" and b and b.get("polyType") == "BOARD_OUTLINE"
    ]
    need(paths == [["R", 0, 2200, 3000, 2200, 0, 0]], "板框变化")
    traces = [b for h, b in pcb if h["type"] == "LINE" and b and b["layerId"] in (1, 2)]
    need(
        traces and not any(h["type"] == "VIA" and b for h, b in pcb), "需检查走线与过孔"
    )
    need(
        {b["netName"] for b in traces if b["layerId"] == 2} == {"GND"}, "底层仅用于接地"
    )
    need(
        {b["netName"] for b in traces if b["layerId"] == 1}
        == set(parts["J2"][0]) - {"GND"} | {"KEY_A", "KEY_B"},
        "顶层走线网络变化",
    )
    marks = {
        (b["text"], b["x"], b["y"])
        for h, b in pcb
        if h["type"] == "STRING" and b and b["layerId"] == 3
    }
    for i, name in enumerate(["3V3", "GND", "SCLK", "MOSI", "CS", "DC", "RST", "BL"]):
        need(
            (name, 275 if i else 490, 1020 - i * 100) in marks, f"J2.{i + 1} 丝印不一致"
        )
    return {
        "board": "ED-02",
        "pads": count,
        "connectedPins": pins,
        "noConnect": len(nc),
        "pin1To8": parts["J2"][0],
        "widthMm": 76.2,
        "heightMm": 55.88,
        "traces": len(traces),
        "ratlines": raw["rat"]["total"],
        "pcbDrcGroups": len(raw["pcbDrc"]),
        "schDrc": len(raw["schDrc"]),
        "bottomGndFills": len(raw["copper"]),
        "mode": raw["mode"],
        "version": raw["version"],
        "hardwareTested": False,
        "releaseAuthorized": False,
    }


def audit(root, out, cmd):
    files = v.fingerprints(root)
    with tempfile.TemporaryDirectory(prefix="ed02-") as d:
        tmp = Path(d).resolve()
        for name in files:
            (tmp / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, tmp / name)
        need(v.fingerprints(tmp) == files, "临时副本不匹配")
        fmt = v.check_format(tmp, cmd)
        raw = v.session(tmp, cmd, "review.js")
    need(files == v.fingerprints(root), "原文档在复核期间发生变化")
    out.mkdir(exist_ok=False, parents=True)
    for k in ("bom", "pnp", *v.IMAGES):
        payload = base64.b64decode(raw.pop(k), validate=True)
        if k in v.IMAGES:
            need(payload.startswith(b"\x89PNG\r\n\x1a\n"), "缺少截图")
        (out / v.IMAGES.get(k, k + ".tsv")).write_bytes(payload)
    v.save(out / "readback.json", raw)
    report = check(root, raw)
    n = v.check_tables(
        (out / "bom.tsv").read_bytes(),
        (out / "pnp.tsv").read_bytes(),
        "SPI",
        parts=contract(),
    )
    report.update(status="CHECKED_IN_EDA", sourceSHA256=files, positions=n, format=fmt)
    v.save(out / "report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--project", type=Path, required=True, help="含 .eprj3 的工程目录"
    )
    parser.add_argument("--out", type=Path, required=True, help="新建证据目录")
    parser.add_argument("--eda")
    args = parser.parse_args()
    print(audit(args.project.absolute(), args.out.absolute(), v.eda_command(args.eda)))
