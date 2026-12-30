"""Human-readable signal path definitions. All components are on the top, Y up."""

import sys

from design import base, write


def pts(points):
    return [list(p) for p in zip(points[::2], points[1::2], strict=True)]


def sheet(d):
    wires = []
    flags = []

    def wire(net, *points):
        wires.append({"net": net, "label": False, "points": pts(points)})

    def flag(net, x, y):
        flags.append({"net": net, "kind": d["powers"][net], "at": [x, y]})

    wire("3V3", 510, 690, 620, 690, 710, 690, 810, 690, 930, 690, 1030, 690)
    wire("3V3", 620, 690, 620, 730)
    flag("3V3", 620, 730)
    wire("3V3", 710, 690, 710, 590)
    wire("3V3", 810, 690, 810, 590)
    wire("3V3", 930, 690, 930, 670)
    wire("GND", 930, 590, 930, 570, 1030, 570)
    wire("GND", 930, 570, 930, 510)
    flag("GND", 930, 510)
    wire("SCL", 510, 420, 710, 420, 1030, 420)
    wire("SCL", 710, 510, 710, 420)
    wire("SDA", 510, 390, 810, 390, 1030, 390)
    wire("SDA", 810, 510, 810, 390)
    wire("GND", 190, 750, 130, 750, 130, 600, 130, 450, 130, 300, 130, 230)
    for y in [600, 450, 300]:
        wire("GND", 130, y, 190, y)
    flag("GND", 130, 230)
    for y in [750, 450, 300]:
        wire("GND", 510, y, 560, y)
        flag("GND", 560, y)
    wire("KEY_A", 510, 270, 670, 270, 740, 270)
    wire("KEY_A", 670, 270, 670, 250, 740, 250)
    wire("KEY_B", 510, 240, 600, 240, 600, 190, 1020, 190, 1020, 200, 1080, 200)
    wire("KEY_B", 1020, 190, 1020, 180, 1080, 180)
    wire("GND", 860, 270, 920, 270, 920, 250, 860, 250)
    wire("GND", 920, 250, 920, 230)
    flag("GND", 920, 230)
    wire("GND", 1200, 200, 1260, 200, 1260, 180, 1200, 180)
    wire("GND", 1260, 180, 1260, 160)
    flag("GND", 1260, 160)
    d["sch"].update(wires=wires, flags=flags)


def copper(d, order):
    routes = []

    def t(k, *points, w=14):
        routes.append(
            {
                "net": k,
                "points": pts(points),
                "layer": 2 if k == "GND" else 1,
                "width": w,
            }
        )

    # Direct ground copper on layer 2 keeps connectivity independent of filling a zone.
    t("GND", 230, 1940, 130, 1840, 130, 1440, 130, 940, 130, 540, 230, 440, w=24)
    t("GND", 130, 1440, 230, 1440, w=24)
    t("GND", 130, 940, 230, 940, w=24)
    t("GND", 230, 1940, 930, 1940, w=24)
    t("GND", 930, 1940, 810, 1820, 810, 940, 810, 560, 930, 440, w=24)
    t("GND", 810, 940, 930, 940, w=24)
    t("GND", 930, 1940, 1020, 1940, 1320, 1640, 1720, 1640, w=24)
    t("GND", 930, 440, 1373, 440, 1472, 341, 1728, 341, 2412, 341, 2668, 341, w=20)
    t("3V3", 930, 1740, 1180, 1740, 1320, 1740, 1720, 1740, w=22)
    t(
        "3V3",
        1180,
        1740,
        1310,
        1870,
        1310,
        2010,
        1310,
        2080,
        1370,
        2140,
        2530,
        2140,
        2590,
        2080,
        2590,
        2010,
        w=18,
    )
    # Swapping VCC and GND changes both traces as well as symbol and connector pins.
    if order == "GV":
        t("GND", 1720, 1640, 1890, 1810, w=22)
        t("3V3", 1720, 1740, 1920, 1740, 1990, 1810, w=22)
    elif order == "VG":
        t("GND", 1720, 1640, 1820, 1640, 1990, 1810, w=22)
        t("3V3", 1720, 1740, 1820, 1740, 1890, 1810, w=22)
    else:
        raise ValueError("The OLED pin order is required")
    t("SCL", 930, 840, 1200, 840, 2090, 1730, 2090, 1810)
    t("SCL", 1610, 2010, 2010, 2010, 2090, 1930, 2090, 1810)
    t("SDA", 930, 740, 1230, 740, 2190, 1700, 2190, 1810, 2190, 1910, 2290, 2010)
    t("KEY_A", 930, 340, 1293, 340, 1472, 519, 1728, 519)
    t("KEY_B", 930, 240, 1060, 240, 1170, 130, 2023, 130, 2412, 519, 2668, 519)
    d["pcb"].update(tracks=routes)


def design(order):
    d = base(order)
    sheet(d)
    copper(d, order)
    return d


if __name__ == "__main__":
    write(sys.argv[2], design(sys.argv[1]))
