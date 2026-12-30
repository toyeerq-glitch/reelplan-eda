"""Two deliberately routed variants of the Pico H socket carrier, dimensions in mil."""

from __future__ import annotations

import json
import sys
from pathlib import Path

INK = "#18334a"
TEAL = "#086b66"


def poly(*xy, width=2, closed=False):
    points = [{"x": x, "y": y} for x, y in zip(xy[::2], xy[1::2])]
    if closed:
        points.append(points[0])
    return {
        "type": "POLY",
        "body": {
            "points": points,
            "closed": closed,
            "strokeColor": INK,
            "strokeStyle": "SOLID",
            "strokeWidth": width,
            "fillColor": None,
            "fillStyle": "NONE",
        },
    }


def rect(x, y, X, Y):
    return poly(x, y, X, y, X, Y, x, Y, closed=True)


def pin(n, txt, x, y, angle, length=30):
    return {
        "num": str(n),
        "name": txt,
        "x": x,
        "y": y,
        "rotation": angle,
        "length": length,
    }


def device(ref, name, value, ident, pins, graphics, pads, box, nets):
    return {
        "id": ref,
        "name": name,
        "value": value,
        "symbol": {
            "name": "ED_" + ident,
            "designator": ref.rstrip("0123456789") + "?",
            "raw": True,
            "pins": pins,
            "graphics": graphics,
        },
        "footprint": {
            "name": "ED_" + ident,
            "designator": ref.rstrip("0123456789") + "?",
            "pads": pads,
            "outline": box,
        },
        "pins": {str(i): net for i, net in enumerate(nets, 1)},
    }


def pico():
    # Top view, USB up. Left numbered downwards, right numbered upwards.
    left = [
        "GP0",
        "GP1",
        "GND",
        "GP2",
        "GP3",
        "GP4",
        "GP5",
        "GND",
        "GP6",
        "GP7",
        "GP8",
        "GP9",
        "GND",
        "GP10",
        "GP11",
        "GP12",
        "GP13",
        "GND",
        "GP14",
        "GP15",
    ]
    right = [
        "GP16",
        "GP17",
        "GND",
        "GP18",
        "GP19",
        "GP20",
        "GP21",
        "GND",
        "GP22",
        "RUN",
        "GP26",
        "GP27",
        "AGND",
        "GP28",
        "ADC_REF",
        "3V3_OUT",
        "3V3_EN",
        "GND",
        "VSYS",
        "VBUS",
    ]
    mapping = {
        36: "3V3",
        27: "SCL",
        26: "SDA",
        21: "KEY_B",
        22: "KEY_A",
        **{k: "GND" for k in (3, 8, 13, 18, 23, 28, 38)},
    }
    pins = []
    pads = []
    for i, text in enumerate(left + right, 1):
        side, j = (-1, i - 1) if i <= 20 else (1, 40 - i)
        pins.append(pin(i, text, side * 160, 290 - 30 * j, 0 if side < 0 else 180, 36))
        pads.append([i, side * 350, 950 - j * 100, 68, 68, 42])
    return device(
        "U1",
        "ED-PICO-H",
        "PICO H",
        "PICO_H_SOCKET_2x20",
        pins,
        [
            rect(-124, -299, 124, 306),
            poly(-32, 306, -32, 281, 32, 281, 32, 306),
            rect(-110, 286, -102, 294),
        ],
        pads,
        [-413, -1004, 413, 1004],
        [mapping.get(i, "NC") for i in range(1, 41)],
    )


def display(order):
    roles = {"GV": ["GND", "3V3", "SCL", "SDA"], "VG": ["3V3", "GND", "SCL", "SDA"]}[
        order
    ]
    y = {"3V3": 160, "GND": 40, "SCL": -110, "SDA": -140}
    pins = [pin(i, k, -110, y[k], 0, 36) for i, k in enumerate(roles, 1)]
    return device(
        "J1",
        "ED-OLED-" + order,
        "SSD1306 / " + order,
        "OLED_" + order + "_4P",
        pins,
        [
            rect(-74, -158, 74, 180),
            rect(-57, -45, 56, 24),
            poly(
                -53,
                -29,
                -32,
                -29,
                -32,
                0,
                -10,
                0,
                -10,
                -10,
                0,
                -10,
                0,
                15,
                28,
                15,
                28,
                0,
                50,
                0,
            ),
        ],
        [[i, 100 * i - 250, 0, 68, 68, 42] for i in range(1, 5)],
        [-199, -48, 199, 48],
        roles,
    )


def switch(ref, signal):
    pins = [
        pin(1, "1", -60, 10, 0, 31),
        pin(2, "2", -60, -10, 0, 31),
        pin(3, "3", 60, 10, 180, 31),
        pin(4, "4", 60, -10, 180, 31),
    ]
    arr = [(-128, 89), (128, 89), (-128, -89), (128, -89)]
    return device(
        ref,
        "B3F-1000",
        "B3F-1000",
        "B3F_1000",
        pins,
        [
            poly(-29, 10, -29, -10),
            poly(29, 10, 29, -10),
            poly(-29, 0, -12, 0, 10, 12),
            poly(13, 0, 29, 0),
            poly(-5, 22, 5, 22),
        ],
        [[i, x, y, 68, 68, 40] for i, (x, y) in enumerate(arr, 1)],
        [-165, -128, 165, 128],
        [signal, signal, "GND", "GND"],
    )


def passive(ref, nets):
    cap = ref == "C1"
    art = (
        [poly(-5, -18, -5, 18, width=3), poly(5, -18, 5, 18, width=3)]
        if cap
        else [rect(-20, -7, 20, 7)]
    )
    span = 50 if cap else 150
    return device(
        ref,
        "ED-C100N-P254" if cap else "ED-R4K7-P762",
        "100nF" if cap else "4.7k",
        "C_DTH_254" if cap else "R_AXIAL_762",
        [
            pin(1, "1", -40, 0, 0, 35 if cap else 20),
            pin(2, "2", 40, 0, 180, 35 if cap else 20),
        ],
        art,
        [[1, -span, 0, 64, 64, 36], [2, span, 0, 64, 64, 36]],
        [-span - 36, -65, span + 36, 65],
        nets,
    )


def base(order):
    assert order in ("GV", "VG")
    return {
        "name": "EdgeDesk" + order,
        "pcbName": "EDGE-" + order + "-01",
        "sheetNames": ["EdgeDesk" + order],
        "powers": {"3V3": "up", "GND": "down"},
        "board": {"width": 3000, "height": 2200, "layers": 2},
        "parts": [
            pico(),
            display(order),
            passive("C1", ["3V3", "GND"]),
            passive("R1", ["3V3", "SCL"]),
            passive("R2", ["SDA", "3V3"]),
            switch("SW1", "KEY_A"),
            switch("SW2", "KEY_B"),
        ],
        "sch": {
            "place": {
                "U1": [350, 520, 0],
                "J1": [1140, 530, 0],
                "C1": [930, 630, 270],
                "R1": [710, 550, 270],
                "R2": [810, 550, 90],
                "SW1": [800, 260, 0],
                "SW2": [1140, 190, 0],
            }
        },
        "pcb": {
            "place": {
                "U1": [580, 1190, 0],
                "J1": [2040, 1810, 0],
                "C1": [1320, 1690, 270],
                "R1": [1460, 2010, 0],
                "R2": [2440, 2010, 0],
                "SW1": [1600, 430, 0],
                "SW2": [2540, 430, 0],
            }
        },
    }


def write(file, v):
    Path(file).write_text(
        json.dumps(v, ensure_ascii=False, indent=2) + "\n", "utf8", newline="\n"
    )


if __name__ == "__main__":
    write(sys.argv[2], base(sys.argv[1]))
