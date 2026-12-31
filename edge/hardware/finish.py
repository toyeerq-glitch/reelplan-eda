"""Add readable names, polarity keys, labels and intentional open-pin markers."""

import sys
from hashlib import sha256
from pathlib import Path

from design import INK, TEAL, poly
from docio import encode, parse, title, write
from routes import design


def silk(add, order, custom=None):
    def mark(t, x, y, size=40, w=6):
        add(
            "STRING",
            {
                "partitionId": "",
                "groupId": 0,
                "layerId": 3,
                "x": x,
                "y": y,
                "text": t,
                "fontFamily": "default",
                "fontSize": size,
                "strokeWidth": w,
                "bold": False,
                "italic": False,
                "origin": "LEFT_BOTTOM",
                "angle": 0,
                "reverse": False,
                "expansion": 0,
                "mirror": False,
                "locked": False,
                "zIndex": -1,
            },
        )

    def line(x, y, X, Y, w=6):
        add(
            "POLY",
            {
                "partitionId": "",
                "groupId": 0,
                "netName": "",
                "layerId": 3,
                "polyType": "NORMAL",
                "path": [x, y, "L", X, Y],
                "width": w,
                "locked": False,
                "zIndex": -1,
            },
        )

    def box(x, y, X, Y, w=5):
        for a, b, u, v in ((x, y, X, y), (X, y, X, Y), (X, Y, x, Y), (x, Y, x, y)):
            line(a, b, u, v, w)

    def corner(x, y, dx, dy):
        line(x, y, x + dx, y, 8)
        line(x, y, x, y + dy, 8)

    if custom:
        return custom["silk"](mark, box, line, corner)
    for x in [230, 930]:
        box(x - 50, 184, x + 50, 2186)
    # Pin one pointer. The Pico plugs into two 1x20 sockets.
    line(148, 2115, 177, 2140)
    line(177, 2140, 148, 2165)
    line(148, 2165, 148, 2115)
    mark("1", 86, 2110, 39)
    mark("40", 1018, 2110, 36)
    mark("USB", 483, 2028, 57, 8)
    line(575, 2104, 575, 2170, 9)
    line(547, 2142, 575, 2170, 9)
    line(603, 2142, 575, 2170, 9)
    mark("PICO H", 412, 1240, 69, 9)
    mark("2 x 20", 461, 1130, 46)
    mark("3V3", 1014, 1717, 37)
    mark("CL", 1014, 822, 33)
    mark("DA", 1014, 722, 33)
    mark("A", 1014, 322, 33)
    mark("B", 1014, 222, 33)
    # Four header positions follow the physical module, display side facing viewer.
    box(1837, 1758, 2243, 1861)
    for i, t in enumerate([*order, "CL", "DA"]):
        mark(t, 1890 + 100 * i - (16 if i < 2 else 29), 1885, 35, 5)
    line(1821, 1797, 1821, 1825, 9)
    line(1821, 1825, 1833, 1810, 7)
    line(1821, 1797, 1833, 1810, 7)
    mark("1", 1778, 1789, 33, 5)
    for x, dx in ((1490, 90), (2590, -90)):
        corner(x, 1905, dx, -90)
        corner(x, 740, dx, 90)
    mark("OLED", 1825, 1370, 108, 13)
    mark("128 x 64   /   I2C", 1687, 1234, 49, 6)
    mark(
        "GND  3V3  SCL  SDA" if order == "GV" else "3V3  GND  SCL  SDA",
        1690,
        1084,
        44,
        6,
    )
    for x in [1460, 2440]:
        box(x - 93, 1956, x + 93, 2064)
        line(x - 116, 2010, x - 93, 2010)
        line(x + 93, 2010, x + 116, 2010)
        mark("4K7", x - 57, 1990, 36, 5)
    box(1260, 1590, 1380, 1788)
    for center in (1600, 2540):
        box(center - 82, 313, center + 82, 547)
        line(center - 52, 430, center + 52, 430, 7)
        line(center, 378, center, 482, 7)
    mark("A / TAP", 1432, 603, 43)
    mark("B / MODE", 2354, 603, 43)
    line(1148, 60, 1148, 645)
    line(1252, 86, 1340, 86, 9)
    line(1252, 86, 1252, 156, 9)
    mark("EDGEDESK", 1343, 95, 66, 9)
    mark("01  /  " + order, 2440, 92, 52, 7)
    # A fixed-width personalization zone on the bottom of the component face.
    mark("MY-LAB", 230, 60, 65, 8)
    mark("RP", 60, 60, 53, 7)
    line(170, 50, 170, 146)
    for a, b in [(1980, 360), (2050, 302), (2120, 384), (2190, 330)]:
        line(a, b, a, 860 - b, 15)
    box(62, 1023, 103, 1290)
    mark("I2C", 2715, 1860, 47)
    mark("3V3", 2715, 1788, 47)
    mark("ONLY", 2715, 1717, 44)
    line(2706, 1679, 2910, 1679)
    mark("01", 2740, 784, 76, 10)


def notes(add, order, custom=None):
    def label(t, x, y, n, bold=False, c=INK, align="LEFT_MIDDLE"):
        add(
            "TEXT",
            {
                "groupId": "",
                "zIndex": 240,
                "yAxisDirection": "up",
                "locked": False,
                "x": x,
                "y": y,
                "rotation": 0,
                "value": t,
                "version": "2.0",
                "color": c,
                "fillColor": None,
                "fontFamily": None,
                "fontSize": n,
                "strikeout": False,
                "underline": False,
                "italic": False,
                "fontWeight": bold,
                "align": align,
            },
        )

    def line(x, y, x2, y2, w=2, c=TEAL):
        add(
            "POLY",
            dict(
                poly(x, y, x2, y2, width=w)["body"],
                groupId="",
                zIndex=235,
                yAxisDirection="up",
                locked=False,
                strokeColor=c,
            ),
        )

    if custom:
        return custom["notes"](label, line)
    for y in (884, 123):
        line(66, y, 1318, y)
    for y in (997, 24):
        line(66, y, 1318, y, 1, "#9DB9C7")
    label("EDGEDESK", 85, 942, 36, True, TEAL)
    label("离线节奏名牌   /   首板连接图", 420, 942, 29, True)
    label(
        "ED–01    " + order + "   •   1 / 1", 1294, 942, 21, True, INK, "RIGHT_MIDDLE"
    )
    label("01   主控与插座", 94, 842, 17, True, TEAL)
    label("02   显示屏与总线上拉", 658, 841, 17, True, TEAL)
    label("4.7 kΩ  ×  2     /     100 kHz", 658, 798, 17)
    legend = "GND   3V3   SCL   SDA" if order == "GV" else "3V3   GND   SCL   SDA"
    label("面向屏幕，排针在上", 1047, 812, 15, True)
    label(legend, 1047, 781, 15, True, "#A34421")
    label("03   按键接地触发", 679, 356, 17, True, TEAL)
    label("按键使用内部上拉", 270, 161, 16, False, INK)
    label("USB 单路供电", 90, 92, 16, True, TEAL)
    label("通过 Pico H 的板载接口接入。", 90, 58, 14)
    label("断电检查方向", 527, 92, 16, True, TEAL)
    label("J1 方焊盘为 1 脚。核对屏幕电压和标识。", 527, 58, 14)
    label("端侧学习", 1020, 92, 16, True, TEAL)
    label("GP17 敲击，GP16 切换。", 1020, 58, 14)


def align_symbol(doc, name, custom=None):
    anchors = {h["id"]: b for h, b in doc if h["type"] == "PIN"}
    for h, b in doc:
        if h["type"] != "ATTR" or not b or b["parentId"] not in anchors:
            continue
        p = anchors[b["parentId"]]
        n = b["key"] == "Pin Number"
        if not n and b["key"] != "Pin Name":
            continue
        if "PICO" in name or "OLED_" in name or "SPI_EXT" in name:
            sign = 1 if p["x"] > 0 else -1
            x = sign * (abs(p["x"]) - 18) if n else sign * (abs(p["x"]) - 78)
            b.update(
                valueVisible=True,
                align="CENTER_MIDDLE",
                x=x,
                y=p["y"] + (8 if n else 0),
                fontSize=(10 if n else 13),
                fontWeight=not n
                and b["value"]
                in (
                    custom["activePins"]
                    if custom
                    else ("GP20", "GP21", "GP16", "GP17", "3V3_OUT")
                ),
            )
        elif "B3F" in name:
            b.update(
                valueVisible=n,
                align="CENTER_MIDDLE",
                x=p["x"] * 0.76,
                y=p["y"] + (7 if p["y"] > 0 else -7),
                fontSize=9,
            )
        else:
            b.update(valueVisible=False)


def group_wires(rows, custom=None):
    names = {
        b["parentId"]: b["value"]
        for h, b in rows
        if h["type"] == "ATTR" and b and b["key"] == "NET"
    }
    legs = {id_: set() for id_ in names}
    for h, b in rows:
        if h["type"] == "LINE" and b and b.get("lineGroup") in legs:
            legs[b["lineGroup"]].update(
                [(b["startX"], b["startY"]), (b["endX"], b["endY"])]
            )
    primary = {}
    for k, ns in names.items():
        primary[k] = next(
            (primary[j] for j in primary if names[j] == ns and legs[j] & legs[k]), k
        )
    labels = {
        "SCL": (606, 434),
        "SDA": (606, 377),
        "KEY_A": (601, 284),
        "KEY_B": (620, 204),
        "3V3": (780, 705),
    }
    if custom:
        labels = custom["nets"]
    out = []
    for h, b in rows:
        if not b:
            continue
        if h["type"] == "WIRE" and primary[h["id"]] != h["id"]:
            continue
        if h["type"] == "LINE" and b.get("lineGroup") in primary:
            b["lineGroup"] = primary[b["lineGroup"]]
        if h["type"] == "ATTR" and b["parentId"] in primary:
            k = b["parentId"]
            if primary[k] != k:
                continue
            if b["key"] == "NET" and names[k] in labels:
                x, y = labels[names[k]]
                b.update(
                    x=x,
                    y=y,
                    align="LEFT_MIDDLE",
                    fontSize=13,
                    fontWeight=True,
                    valueVisible=True,
                    color=TEAL,
                )
        if h["type"] == "ATTR" and b["key"] == "Name" and b["value"] == "3V3":
            b.update(align="CENTER_BOTTOM", fontSize=13, fontWeight=True, color=TEAL)
        out.append((h, b))
    return out


def enrich(root, order, custom=None):
    d = custom["design"] if custom else design(order)
    parts = {p["name"]: p for p in d["parts"]}
    byRef = {p["id"]: p for p in d["parts"]}
    canonical = {}
    nc = []
    for suffix in (".esch2", ".epcb2"):
        file = next(root.rglob("*" + suffix))
        docs = parse(file)
        main = docs.pop()
        lib = []
        sheet = suffix == ".esch2"
        for doc in docs:
            name = title(doc)
            ty = doc[0][1]["docType"]
            if name == "Drawing-Symbol_A4" and ty == "SYMBOL":
                # Generated stock title blocks can reference an absent logo BLOB.
                # The template has no logo. Keep only the native frame geometry.
                doc = [(h, b) for h, b in doc if h["type"] != "OBJ"]
            if name == "Drawing-Symbol_A4" and ty == "DEVICE":
                next(b for h, b in doc if h["type"] == "META")["attributes"].update(
                    Width="1380", Height="1020", Company="EdgeDesk"
                )
            if ty == "DEVICE" and name in parts:
                if name not in canonical:
                    part = parts[name]
                    attrs = next(b for h, b in doc if h["type"] == "META")["attributes"]
                    attrs.update(
                        {
                            "Name": part["value"],
                            "Value": part["value"],
                            "Supplier": "EdgeDesk REF",
                            "Supplier Part": name,
                            "Add into BOM": "yes",
                            "Convert to PCB": "yes",
                        }
                    )
                    canonical[name] = doc
                doc = canonical[name]
            if ty == "SYMBOL" and name.startswith("ED_"):
                align_symbol(doc, name, custom)
                if sheet and "PICO_H" in name:
                    anchors = {h["id"]: b for h, b in doc if h["type"] == "PIN"}
                    for h, b in doc:
                        if (
                            h["type"] == "ATTR"
                            and b
                            and b["key"] == "Pin Number"
                            and byRef["U1"]["pins"][b["value"]] == "NC"
                        ):
                            nc.append((b["parentId"], anchors[b["parentId"]]))
            if ty == "FOOTPRINT" and (
                "OLED" in name or "PICO_H" in name or "SPI_EXT" in name
            ):
                for h, b in doc:
                    if h["type"] == "PAD" and b and str(b["num"]) == "1":
                        b["defaultPad"].update(padType="RECT", radius=4)
            if doc not in lib:
                lib.append(doc)
        frame_ids = {
            h["id"]
            for h, b in main
            if h["type"] == "COMPONENT" and "Drawing-Symbol_A4" in str(b)
        }
        # Keep the true sheet dimensions in the frame library, render our own
        # title and key. A frame instance triggers a spurious Import Changes
        # in Pro 4.1.140 even when the two exported pin maps are identical.
        main = [
            (h, b)
            for h, b in main
            if h.get("id") not in frame_ids
            and (not b or b.get("parentId") not in frame_ids)
        ]
        tick = max(h.get("ticket", 0) for h, b in main)

        def append(ty, record, atom=None, *, suffix=suffix, main=main):
            nonlocal tick
            tick += 1
            uid = atom or sha256((order + suffix + str(tick)).encode()).hexdigest()[:16]
            main.append(({"type": ty, "id": uid, "ticket": tick}, record))

        ids = {
            b["parentId"]: b["value"]
            for h, b in main
            if h["type"] == "ATTR"
            and b
            and b["key"] == "Designator"
            and b["parentId"] not in frame_ids
        }
        silkpos = {
            "U1": (500, 1370),
            "J1": (2280, 1794),
            "C1": (1144, 1630),
            "R1": (1116, 1992),
            "R2": (2730, 1992),
            "SW1": (1380, 220),
            "SW2": (2370, 220),
        }
        labels = {
            "U1": (350, 855, 200),
            "J1": (1140, 745, 339),
            "SW1": (800, 303, 216),
            "SW2": (1140, 233, 147),
        }
        if custom:
            labels, silkpos = custom["labels"], custom["silkpos"]
        for h, b in main:
            ty = h["type"]
            if not b:
                continue
            if ty == "PRIMITIVE":
                # Pro 4.1.148 validates optional color as a string when present.
                # Keep the native inherited color on the five aggregate display filters.
                if h["id"].startswith('["PRIMITIVE","ALL",') and b.get("color") is None:
                    b.pop("color", None)
                b.setdefault("display", True)
                if "RATLINE" in h.get("id", ""):
                    b.update(display=True, pick=True)
            if ty == "PREFERENCE":
                b.setdefault("preferenceConfig", "")
            if ty == "LAYER" and b["layerId"] in (1, 2, 11):
                b.update(
                    activeColor={1: "#FA6647", 2: "#154466", 11: "#50B7C2"}[
                        b["layerId"]
                    ]
                )
            if ty == "COMPONENT" and h["id"] in ids:
                p = byRef[ids[h["id"]]]
                b["attrs"]["DeviceName"] = encode(
                    {
                        "name": p["name"],
                        "uuid": canonical[p["name"]][0][1]["uuid"],
                        "source": "",
                    }
                )
                if not sheet:
                    b["attrs"].update(
                        {
                            "Channel ID": "$1I"
                            + b["attrs"]["Unique ID"].removeprefix("gge"),
                            "Convert to PCB": "yes",
                        }
                    )
            if ty == "ATTR" and b["parentId"] in ids:
                ref = ids[b["parentId"]]
                p = byRef[ref]
                k = b["key"]
                if k == "Device":
                    b["value"] = canonical[p["name"]][0][1]["uuid"]
                if k == "Name":
                    b["value"] = p["value"]
                if not sheet and k == "Designator":
                    x, y = silkpos[ref]
                    b.update(
                        x=x,
                        y=y,
                        angle=0,
                        fontSize=37,
                        strokeWidth=6,
                        origin="LEFT_BOTTOM",
                    )
                if sheet and k in ("Name", "Designator"):
                    isid = k == "Designator"
                    if ref in labels:
                        x, y1, y2 = labels[ref]
                        b.update(x=x, y=y1 if isid else y2, align="CENTER_MIDDLE")
                    else:
                        x, y, _ = d["sch"]["place"][ref]
                        b.update(
                            x=x + (25 if ref == "C1" else 18),
                            y=y + (11 if isid else -11),
                            align="LEFT_MIDDLE",
                        )
                    b.update(
                        fontSize=16 if isid else 14, fontWeight=isid, valueVisible=True
                    )
        if sheet:
            append(
                "CANVAS", {"originX": 0, "originY": 0, "yAxisDirection": "up"}, "CANVAS"
            )
            uid = next(k for k, v in ids.items() if v == "U1")
            for pi, p in nc:
                append(
                    "ATTR",
                    {
                        "x": d["sch"]["place"]["U1"][0] + p["x"],
                        "y": d["sch"]["place"]["U1"][1] + p["y"],
                        "rotation": 0,
                        "color": None,
                        "fontFamily": None,
                        "fontSize": None,
                        "fontWeight": None,
                        "italic": None,
                        "underline": None,
                        "strikeout": None,
                        "align": "LEFT_BOTTOM",
                        "value": "yes",
                        "keyVisible": False,
                        "valueVisible": True,
                        "key": "NO_CONNECT",
                        "fillColor": None,
                        "parentId": uid + "-" + pi,
                        "zIndex": 210,
                        "locked": False,
                        "yAxisDirection": "up",
                    },
                )
            notes(append, order, custom)
            main = group_wires(main, custom)
        else:
            silk(append, order, custom)
        write(file, lib + [main])


if __name__ == "__main__":
    enrich(Path(sys.argv[1]).resolve(), sys.argv[2])
