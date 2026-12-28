"""Hand-authored silkscreen and schematic annotation."""

from boards import INK, MUTED, TEAL, WARM, path


def legends(append, key):
    def text(value, x, y, size=34, thickness=5):
        append(
            "STRING",
            dict(
                partitionId="",
                groupId=0,
                layerId=3,
                x=x,
                y=y,
                text=value,
                fontFamily="default",
                fontSize=size,
                strokeWidth=thickness,
                bold=False,
                italic=False,
                origin="LEFT_BOTTOM",
                angle=0,
                reverse=False,
                expansion=0,
                mirror=False,
                locked=False,
                zIndex=-1,
            ),
        )

    def line(x, y, u, v, width=5):
        append(
            "POLY",
            dict(
                partitionId="",
                groupId=0,
                layerId=3,
                netName="",
                polyType="NORMAL",
                path=[x, y, "L", u, v],
                width=width,
                locked=False,
                zIndex=-1,
            ),
        )

    # Double bend / tape feed mark.
    for dx in (0, 26):
        line(42 + dx, 568, 62 + dx, 548, 9)
        line(62 + dx, 548, 42 + dx, 528, 9)
    text("REELPLAN", 115, 521, 46, 7)
    line(410, 548, 523, 548)
    # Registration ticks for a quick visual distinction between the two boards.
    for idx in range(1 if key == "indicator" else 2):
        line(551 + idx * 18, 531, 551 + idx * 18, 565, 8)
    if key == "indicator":
        text("DUO", 617, 521, 45, 6)
        text("I / A1", 760, 526, 36)
        for value, y in [("3V3", 465), ("GND", 365), ("A", 265), ("B", 165)]:
            text(value, 151, y)
        text("LOW = ON", 172, 48)
        text("A  RED", 455, 48)
        text("B  AMBER", 689, 48)
        line(407, 44, 407, 82)
        line(643, 44, 643, 82)
        for y in [160, 340]:
            # Open bar on the cathode (left) side, with caps above and below the copper.
            line(705, y - 29, 705, y + 29, 7)
            line(705, y + 29, 718, y + 29)
            line(705, y - 29, 718, y - 29)
    else:
        text("NTC", 617, 521, 45, 6)
        text("S / A1", 760, 526, 36)
        for value, y in [("3V3", 415), ("GND", 315), ("ADC", 215)]:
            text(value, 151, y)
        text("IN", 773, 370)
        text("GND", 728, 265)
        text("HOST", 157, 63)
        text("PROBE", 723, 63)
        line(314, 82, 421, 82)
        line(550, 82, 661, 82)
        text("10K", 448, 63)


def annotations(append, key):
    indicator = key == "indicator"

    def label(value, x, y, size, bold=False, color=INK, align="LEFT_MIDDLE"):
        append(
            "TEXT",
            dict(
                groupId="",
                zIndex=200,
                yAxisDirection="up",
                locked=False,
                x=x,
                y=y,
                rotation=0,
                value=value,
                version="2.0",
                color=color,
                fillColor=None,
                fontFamily=None,
                fontSize=size,
                strikeout=False,
                underline=False,
                italic=False,
                fontWeight=bold,
                align=align,
            ),
        )

    def stroke(*points, color=TEAL, width=2):
        item = path(*points, width=width, color=color)["body"]
        append("POLY", dict(groupId="", zIndex=190, yAxisDirection="up", locked=False, **item))

    stroke((47, 70), (47, 760), (1097, 760), (1097, 70), (47, 70), color="#B3CCD4", width=1)
    for dx in (0, 18):
        stroke((92 + dx, 722), (107 + dx, 707), (92 + dx, 692), width=6)
    label("REELPLAN", 148, 707, 30, True, TEAL)
    label("双路指示灯" if indicator else "电阻探头转接板", 417, 707, 29, True)
    label("RP-I   /   A1" if indicator else "RP-S   /   A1", 1050, 707, 20, True, MUTED, "RIGHT_MIDDLE")
    stroke((92, 659), (1052, 659), width=2)
    stroke((92, 210), (1052, 210), width=2)
    footer = (
        [
            (93, "01    低电平点亮", "A_N 控制红灯，B_N 控制琥珀灯。"),
            (470, "02    限流", "R1、R2 共用一盘 1 kΩ 电阻。"),
            (797, "03    接线", "J1 为焊孔，1 脚接 3.3 V。"),
        ]
        if indicator
        else [
            (93, "01    外接探头", "J2 接无源电阻，R1 上拉至 3.3 V。"),
            (470, "02    滤波", "R2 与 C2 构成 ADC 输入低通。"),
            (797, "03    标称读数", "探头为 10 kΩ 时约 1.65 V。"),
        ]
    )
    for x, title, note in footer:
        label(title, x, 160, 19, True, TEAL)
        label(note, x, 119, 15)
    if indicator:
        label("红", 960, 380, 16, True, WARM)
        label("琥珀", 960, 280, 16, True, WARM)
