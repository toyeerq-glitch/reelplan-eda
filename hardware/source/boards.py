"""Original geometry for the two ReelPlan examples. No external parts library."""

from __future__ import annotations

TEAL = "#087D79"
INK = "#193C53"
MUTED = "#44617A"
WARM = "#AD5119"


def path(*points, closed=False, width=2, color=INK, fill=None):
    if closed and points[-1] != points[0]:
        points += (points[0],)
    return dict(
        type="POLY",
        body=dict(
            points=[dict(x=x, y=y) for x, y in points],
            closed=closed,
            strokeColor=color,
            strokeStyle="SOLID",
            strokeWidth=width,
            fillColor=fill,
            fillStyle="SOLID" if fill else "NONE",
        ),
    )


def box(x0, y0, x1, y1):
    return path((x0, y0), (x1, y0), (x1, y1), (x0, y1), closed=True)


def pin(n, name, x, y, rot, length):
    return dict(num=str(n), name=name, x=x, y=y, rotation=rot, length=length)


def chip(ref, value, sku, nets):
    kind = ref[0]
    if kind == "R":
        graphics = [box(-16, -6, 16, 6)]
        pins = [pin(1, "1", -30, 0, 0, 14), pin(2, "2", 30, 0, 180, 14)]
    elif kind == "C":
        graphics = [path((-4, -13), (-4, 13), width=3), path((4, -13), (4, 13), width=3)]
        pins = [pin(1, "1", -30, 0, 0, 26), pin(2, "2", 30, 0, 180, 26)]
    else:
        # Pin 1 is the cathode. The two outward arrows indicate emission.
        graphics = [
            path((-10, -12), (-10, 12)),
            path((-10, 0), (10, 11), (10, -11), closed=True),
            path((-4, 14), (5, 23), color=TEAL),
            path((0, 23), (5, 23), (5, 18), color=TEAL),
            path((6, 14), (15, 23), color=TEAL),
            path((10, 23), (15, 23), (15, 18), color=TEAL),
        ]
        pins = [pin(1, "K", -30, 0, 0, 20), pin(2, "A", 30, 0, 180, 20)]
    label = dict(R="R", C="C", D="LED")[kind]
    symbol = dict(name=f"RP_{label}", designator=kind + "?", raw=True, pins=pins, graphics=graphics)
    footprint = dict(
        name=f"RP_{label}0603",
        designator=kind + "?",
        pads=[[1, -30, 0, 34, 38], [2, 30, 0, 34, 38]],
        outline=[-32, -16, 32, 16],
    )
    part = dict(
        id=ref,
        name="RP-" + sku,
        value=value,
        symbol=symbol,
        footprint=footprint,
        pins={str(i): v for i, v in enumerate(nets, 1)},
    )
    if kind == "D":
        part["polarity"] = {"1": "-", "2": "+"}
    return part


def contacts(ref, names, pitch, side):
    n = len(names)
    direction = 1 if side == "left" else -1
    half = (n - 1) * pitch // 2
    pins = [
        pin(i + 1, net, direction * 70, half - i * pitch, 180 if direction == 1 else 0, 30)
        for i, net in enumerate(names)
    ]
    symbol = dict(
        name=f"RP_Lands{n}",
        designator="J?",
        raw=True,
        pins=pins,
        graphics=[
            path((-40, -half - 22), (-40, half + 22)),
            path((-40, half + 22), (40, half + 22)),
            path((40, half + 22), (40, -half - 22)),
            path((40, -half - 22), (-40, -half - 22)),
        ],
    )
    footprint = dict(
        name=f"RP_WIRE_1x{n}",
        designator="J?",
        pads=[[i + 1, 0, (n - 1) * 50 - i * 100, 68, 68, 38] for i in range(n)],
        outline=[-36, -(n - 1) * 50 - 36, 36, (n - 1) * 50 + 36],
    )
    return dict(
        id=ref,
        name=f"RP-WIRE-{n}",
        value=f"1x{n}",
        symbol=symbol,
        footprint=footprint,
        pins={str(i): v for i, v in enumerate(names, 1)},
    )


def indicator():
    return dict(
        name="Indicator",
        pcbName="RP-I-A1",
        parts=[
            contacts("J1", ["3V3", "GND", "A_N", "B_N"], 100, "left"),
            chip("C1", "100nF", "C0603-100N", ["3V3", "GND"]),
            chip("R1", "1k", "R0603-1K", ["A_N", "K_RED"]),
            chip("D1", "RED", "LED0603-RED", ["K_RED", "3V3"]),
            chip("R2", "1k", "R0603-1K", ["B_N", "K_AMB"]),
            chip("D2", "AMBER", "LED0603-AMB", ["K_AMB", "3V3"]),
        ],
        expect={"valueRange": [dict(ref=r, min="1k", max="1k") for r in ("R1", "R2")]},
        sch=dict(
            place=dict(
                J1=[160, 430, 0],
                C1=[390, 530, 270],
                R1=[540, 380, 0],
                D1=[760, 380, 0],
                R2=[540, 280, 0],
                D2=[760, 280, 0],
            )
        ),
        pcb=dict(
            place=dict(
                J1=[90, 300, 0],
                C1=[330, 400, 270],
                R1=[545, 340, 0],
                D1=[770, 340, 0],
                R2=[545, 160, 0],
                D2=[770, 160, 0],
            )
        ),
    )


def sensor():
    return dict(
        name="Sensor",
        pcbName="RP-S-A1",
        parts=[
            contacts("J1", ["3V3", "GND", "ADC"], 120, "left"),
            contacts("J2", ["SENSE", "GND"], 120, "right"),
            chip("C1", "100nF", "C0603-100N", ["3V3", "GND"]),
            chip("C2", "100nF", "C0603-100N", ["ADC", "GND"]),
            chip("R1", "10k", "R0603-10K", ["3V3", "SENSE"]),
            chip("R2", "1k", "R0603-1K", ["ADC", "SENSE"]),
        ],
        expect={"valueRange": [dict(ref="R1", min="10k", max="10k"), dict(ref="R2", min="1k", max="1k")]},
        sch=dict(
            place=dict(
                J1=[160, 430, 0],
                J2=[970, 490, 0],
                C1=[390, 490, 270],
                C2=[390, 370, 90],
                R1=[610, 550, 0],
                R2=[610, 310, 0],
            )
        ),
        pcb=dict(
            place=dict(
                J1=[90, 300, 0],
                J2=[870, 300, 0],
                C1=[330, 370, 270],
                C2=[330, 230, 90],
                R1=[555, 400, 0],
                R2=[555, 200, 0],
            )
        ),
    )


def wire(net, *points):
    """Alternating x, y in sheet units of 10 mil each."""
    if len(points) % 2:
        raise ValueError("A wire needs complete points")
    return dict(net=net, label=False, points=list(zip(points[::2], points[1::2])))


def trace(net, *points, layer=1, width=14):
    """PCB coordinates, pad dimensions and widths are mil, Y up."""
    if len(points) % 2:
        raise ValueError("A track needs complete points")
    return dict(net=net, layer=layer, width=width, points=list(zip(points[::2], points[1::2])))


def indicator_routes():
    wires = [
        wire("3V3", 230, 580, 390, 580, 920, 580, 920, 380, 920, 280, 790, 280),
        wire("3V3", 390, 580, 390, 560),
        wire("3V3", 390, 580, 390, 610),
        wire("3V3", 920, 380, 790, 380),
        wire("GND", 230, 480, 390, 480, 390, 500),
        wire("GND", 390, 480, 390, 460),
        wire("A_N", 230, 380, 510, 380),
        wire("K_RED", 570, 380, 730, 380),
        wire("B_N", 230, 280, 510, 280),
        wire("K_AMB", 570, 280, 730, 280),
    ]
    tracks = [
        trace("3V3", 90, 450, 330, 450, 815, 450, 865, 400, 865, 340, 865, 225, 800, 160, width=18),
        trace("3V3", 330, 450, 330, 430, width=18),
        trace("3V3", 865, 340, 800, 340, width=18),
        trace("GND", 90, 350, 310, 350, 330, 370, width=18),
        trace("A_N", 90, 250, 340, 250, 430, 340, 515, 340),
        trace("K_RED", 575, 340, 740, 340),
        trace("B_N", 90, 150, 340, 150, 350, 160, 515, 160),
        trace("K_AMB", 575, 160, 740, 160),
    ]
    return wires, tracks


def sensor_routes():
    wires = [
        wire("3V3", 230, 550, 390, 550, 580, 550),
        wire("3V3", 390, 550, 390, 520),
        wire("GND", 230, 430, 390, 430, 510, 430),
        wire("GND", 390, 460, 390, 430, 390, 400),
        wire("GND", 900, 430, 840, 430, 840, 410),
        wire("GND", 510, 430, 510, 410),
        wire("3V3", 390, 550, 390, 590),
        wire("SENSE", 640, 550, 770, 550, 900, 550),
        wire("SENSE", 770, 550, 770, 310, 640, 310),
        wire("ADC", 230, 310, 390, 310, 580, 310),
        wire("ADC", 390, 310, 390, 340),
    ]
    tracks = [
        trace("3V3", 90, 400, 330, 400, 525, 400, width=18),
        trace("GND", 90, 300, 330, 300, width=18),
        trace("GND", 330, 340, 330, 300, 330, 260, width=18),
        trace("GND", 90, 300, 645, 300, 695, 250, 870, 250, layer=2, width=24),
        trace("ADC", 90, 200, 330, 200, 525, 200),
        trace("SENSE", 585, 400, 640, 400, 690, 350, 870, 350),
        trace("SENSE", 690, 350, 690, 250, 640, 200, 585, 200),
    ]
    return wires, tracks


def design(which):
    d = {"indicator": indicator, "sensor": sensor}[which]()
    d.update(
        board=dict(width=960, height=600, layers=2),
        powers={"3V3": "up", "GND": "down"},
        sheetNames=[d["name"]],
    )
    d["sch"]["wires"], d["pcb"]["tracks"] = indicator_routes() if which == "indicator" else sensor_routes()
    d["sch"]["flags"] = [
        {"net": net, "kind": d["powers"][net], "at": [x, y]}
        for net, x, y in (
            [("3V3", 390, 610), ("GND", 390, 460)]
            if which == "indicator"
            else [("3V3", 390, 590), ("GND", 510, 410), ("GND", 840, 410)]
        )
    ]
    return d
