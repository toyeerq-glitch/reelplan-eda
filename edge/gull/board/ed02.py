"""Independent two-layer ED-02 SPI learning board. Coordinates in mil. No four-pin display socket."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARDWARE = HERE.parents[1] / "hardware"
sys.path.insert(0, str(HARDWARE))
from design import pico, device, rect, pin, passive, switch, write
from routes import pts

SIGNALS = ["3V3", "GND", "SCLK", "MOSI", "LCD_CS", "LCD_DC", "LCD_RST", "LCD_BL"]
HEIGHTS = [510, 450, 420, 390, 360, 330, 270, 240]


def assembly():
    host = pico()
    for k, v in {
        14: "SCLK",
        15: "MOSI",
        16: "LCD_CS",
        17: "LCD_DC",
        19: "LCD_RST",
        20: "LCD_BL",
        26: "NC",
        27: "NC",
    }.items():
        host["pins"][str(k)] = v
    connector = device(
        "J2",
        "ED-SPI-8P",
        "SPI DISPLAY",
        "SPI_EXT_8P",
        [
            pin(i, net, 110, HEIGHTS[i - 1] - 380, 180, 36)
            for i, net in enumerate(SIGNALS, 1)
        ],
        [rect(-74, -163, 74, 158), rect(58, 126, 66, 134)],
        [[i, 0, 450 - i * 100, 68, 68, 42] for i in range(1, 9)],
        [-50, -400, 50, 400],
        SIGNALS,
    )
    return {
        "name": "EdgeDeskSPI",
        "pcbName": "GULL-ED-02",
        "sheetNames": ["GullDisplay"],
        "powers": {"3V3": "up", "GND": "down"},
        "board": {"width": 3000, "height": 2200, "layers": 2},
        "parts": [
            host,
            connector,
            passive("C1", ["3V3", "GND"]),
            switch("SW1", "KEY_A"),
            switch("SW2", "KEY_B"),
        ],
        "sch": {
            "place": {
                "U1": [650, 520, 0],
                "J2": [200, 380, 0],
                "C1": [940, 630, 270],
                "SW1": [1040, 260, 0],
                "SW2": [1140, 150, 0],
            }
        },
        "pcb": {
            "place": {
                "U1": [1100, 1190, 0],
                "J2": [170, 690, 0],
                "C1": [390, 1090, 270],
                "SW1": [1950, 430, 0],
                "SW2": [2640, 430, 0],
            }
        },
    }


def wired():
    d = assembly()
    wires = []
    flags = []

    def w(net, *xy):
        wires.append(dict(net=net, label=False, points=pts(xy)))

    def flag(net, x, y):
        flags.append(dict(net=net, kind=d["powers"][net], at=[x, y]))

    for signal, y in zip(SIGNALS[2:], HEIGHTS[2:]):
        w(signal, 310, y, 490, y)
    w("3V3", 310, 510, 360, 510, 360, 550)
    flag("3V3", 360, 550)
    w("GND", 490, 750, 430, 750, 430, 600, 430, 450, 310, 450)
    w("GND", 490, 600, 430, 600)
    w("GND", 490, 450, 430, 450)
    w("GND", 430, 600, 400, 600, 400, 570)
    flag("GND", 400, 570)
    w("GND", 490, 300, 430, 300)
    flag("GND", 430, 300)
    w("3V3", 810, 690, 940, 690, 940, 670)
    w("3V3", 940, 690, 940, 730)
    flag("3V3", 940, 730)
    w("GND", 940, 590, 940, 540)
    flag("GND", 940, 540)
    for y in [750, 450, 300]:
        w("GND", 810, y, 870, y)
        flag("GND", 870, y)
    w("KEY_A", 810, 270, 930, 270, 980, 270)
    w("KEY_A", 930, 270, 930, 250, 980, 250)
    w("KEY_B", 810, 240, 890, 240, 890, 160, 1030, 160, 1080, 160)
    w("KEY_B", 1030, 160, 1030, 140, 1080, 140)
    w("GND", 1100, 270, 1160, 270, 1160, 250, 1100, 250)
    w("GND", 1160, 250, 1160, 230)
    flag("GND", 1160, 230)
    w("GND", 1200, 160, 1260, 160, 1260, 140, 1200, 140)
    w("GND", 1260, 140, 1260, 120)
    flag("GND", 1260, 120)
    d["sch"].update(wires=wires, flags=flags)
    tracks = []

    def t(name, *xy, width=14):
        tracks.append(
            dict(net=name, points=pts(xy), layer=2 if name == "GND" else 1, width=width)
        )

    # The 1×8 pin order mirrors the six local signal positions. No change of signal layer.
    for net, y in zip(SIGNALS[2:6], [840, 740, 640, 540]):
        t(net, 170, y, 750, y)
    t("LCD_RST", 170, 440, 430, 440, 530, 340, 750, 340)
    t("LCD_BL", 170, 340, 370, 340, 470, 240, 750, 240)
    t("3V3", 1450, 1740, 1310, 1740, 1260, 1690, 900, 1690, width=22)
    t("3V3", 900, 1690, 600, 1690, width=12)
    t("3V3", 600, 1690, 390, 1480, 390, 1140, 270, 1140, 170, 1040, width=22)
    t("KEY_A", 1450, 340, 1643, 340, 1822, 519, 2078, 519)
    t("KEY_B", 1450, 240, 1570, 240, 1650, 160, 2153, 160, 2512, 519, 2768, 519)
    t("GND", 170, 940, 390, 940, 650, 940, 750, 940, width=22)
    t("GND", 390, 940, 390, 1040, width=22)
    t("GND", 750, 1940, 650, 1840, 650, 1440, 650, 940, 650, 540, 750, 440, width=22)
    t("GND", 650, 1440, 750, 1440, width=22)
    t("GND", 750, 1940, 1450, 1940, width=22)
    t("GND", 1450, 1940, 1330, 1820, 1330, 940, 1330, 560, 1450, 440, width=22)
    t("GND", 1330, 940, 1450, 940, width=22)
    t("GND", 1450, 440, 1723, 440, 1822, 341, 2078, 341, 2512, 341, 2768, 341, width=20)
    d["pcb"]["tracks"] = tracks
    return d


if __name__ == "__main__":
    write(Path(sys.argv[1]), assembly() if "--geometry" in sys.argv else wired())
