"""Readable schematic legend and a pin-by-pin harness guide on top silk."""

from design import INK, TEAL


def silk(mark, box, line, corner):
    for x in (750, 1450):
        box(x - 50, 187, x + 50, 2188)
    line(655, 2165, 682, 2140)
    line(682, 2140, 655, 2115)
    mark("USB", 1008, 2060, 60, 9)
    mark("PICO H", 910, 1300, 72, 10)
    mark("3V3 ONLY", 885, 1152, 54, 8)
    mark("U1.1", 520, 2150, 33)
    mark("1", 45, 1022, 36)
    mark("8", 45, 322, 36)
    box(120, 290, 220, 1090)
    for i, t in enumerate(["3V3", "GND", "SCLK", "MOSI", "CS", "DC", "RST", "BL"]):
        mark(t, 490 if i == 0 else 275, 1020 - i * 100, 40, 6)
    line(90, 1040, 111, 1040, 8)
    mark("100n", 270, 1230, 39)
    mark("SPI", 100, 150, 50)
    mark("3V3", 415, 150, 50)
    for x in [1950, 2640]:
        corner(x - 205, 262, 44, 44)
        corner(x - 205, 598, 44, -44)
        corner(x + 205, 262, -44, 44)
        corner(x + 205, 598, -44, -44)
    mark("A   PAGE", 1755, 688, 58, 8)
    mark("B   MODEL", 2400, 688, 58, 8)
    mark("ACK", 1910, 150, 39)
    mark("TIMER", 2575, 150, 39)
    mark("EDGEDESK", 1655, 1880, 107, 15)
    line(1655, 1780, 2840, 1780, 11)
    mark("GULL", 1655, 1460, 199, 22)
    mark("02", 2630, 1480, 100, 13)
    mark("SPI    /    320 x 240", 1655, 1270, 62, 9)
    mark("J2   1-8   WIRE BY NAME", 1655, 1040, 48, 7)
    line(1655, 940, 2840, 940, 6)


def notes(label, line):
    for y in (900, 57):
        line(65, y, 1315, y)
    for y in (997, 6):
        line(65, y, 1315, y, 1, "#9DB9C7")
    label("EDGEDESK", 85, 949, 35, True, TEAL)
    label("海鸥  /  SPI 彩屏转接板", 438, 949, 27, True)
    label("ED–02   •   1 / 1", 1290, 949, 21, True, INK, "RIGHT_MIDDLE")
    label("01   逐线转接", 102, 836, 20, True, TEAL)
    label("J2 方焊盘为 1 脚", 102, 773, 16, True)
    label("只接 3.3 V 模组", 102, 738, 16, True, "#A34421")
    label("不要对插原厂排线", 102, 703, 16)
    label("不接触摸或 MISO", 102, 668, 16)
    label("02   显示侧去耦", 915, 836, 20, True, TEAL)
    label("USB 单路供电", 1014, 731, 16, True)
    label("03   按键接地触发", 960, 447, 19, True, TEAL)
    label("GP17  翻页 / 确认", 960, 396, 16, True)
    label("GP16  模型 / 计时", 960, 361, 16, True)
    label("J2 连接器  •  从 1 到 8", 100, 155, 15, True, TEAL)
    label("3V3   GND   SCLK   MOSI   CS   DC   RST   BL", 100, 111, 15, True)
    label(
        "教学参考    /    使用 Pico H 板载 USB     /     背光脚仅作逻辑控制，断电逐线核对后再接入",
        83,
        31,
        14,
        True,
    )


def profile(d):
    return dict(
        design=d,
        activePins=["GP" + str(n) for n in range(10, 18)] + ["3V3_OUT"],
        silk=silk,
        notes=notes,
        labels={
            "U1": (650, 854, 184),
            "J2": (200, 575, 194),
            "SW1": (1040, 310, 217),
            "SW2": (1140, 199, 100),
        },
        silkpos={
            "U1": (1045, 1802),
            "J2": (115, 1149),
            "C1": (332, 1325),
            "SW1": (1720, 150),
            "SW2": (2390, 150),
        },
        nets={
            "KEY_A": (814, 283),
            "KEY_B": (816, 227),
            "SCLK": (330, 432),
            "MOSI": (330, 402),
            "LCD_CS": (330, 372),
            "LCD_DC": (330, 342),
            "LCD_RST": (330, 282),
            "LCD_BL": (330, 252),
        },
    )
