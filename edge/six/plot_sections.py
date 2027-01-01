"""Plot the actual inner films exported from a second set of isolated EDU projects.

Uses the deliberately limited ED-01A parser. Only positive G1/G2 artwork with
the included fixed hole map is supported. Do not apply this to arbitrary boards.
"""

import argparse
import hashlib
import json
from pathlib import Path
import shapely
from shapely import geometry as sg

import validate_gerber as gerber

ACCEPT = Path(__file__).resolve().parents[1] / "acceptance"
OUT = ACCEPT / "sections"
TITLES = {
    "narrow": "窄铜条也接通了五个孔",
    "clean": "完整电源面",
    "partial": "漏掉一个电源孔",
    "crop": "原有地铜被裁小",
    "fold": "走线折返重叠",
    "spur": "多余的支线",
    "refresh6": "正常按键走线",
}
BLUE = "#132e3c"
AMBER = "#f1bd73"
WHITE = "#eff6f6"
FONT = "Microsoft YaHei, PingFang SC, Noto Sans CJK SC, sans-serif"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text("utf8"))


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def pins_for(n, holes):
    ref = ACCEPT / "skill" / ("four" if n == 4 else "first") / "evidence/readback.json"
    origin = read(ref)
    found = {}
    for refdes, row in origin["padInfo"].items():
        for pin, x, y, net, _, hole, layer, _ in row:
            label = f"{refdes}.{pin}"
            matches = [
                (a, b, r)
                for a, b, r in holes
                if abs(a - x * 0.0254) < 0.0001
                and abs(b - y * 0.0254) < 0.0001
                and abs(2 * r - hole[1] * 0.0254) < 0.0001
            ]
            need(
                len(matches) == 1
                and layer == 12
                and net == origin["schNet"][refdes]["pins"][pin],
                label,
            )
            found[label] = (*matches[0], net)
    need(
        len(found) == len(set(q[:2] for q in found.values())) == 58,
        "Unexpected drill map",
    )
    return found


def sample(plane, copper, net):
    bounds = (930, 2590, 1740, 2010) if net == "3V3" else (230, 2668, 341, 1940)
    x0, x1, y0, y1 = bounds
    points = []
    for row in range(9):
        for col in range(17):
            x = x0 + (col + 0.5) * (x1 - x0) / 17
            y = y1 - (row + 0.5) * (y1 - y0) / 9
            p = sg.Point(x * 0.0254, y * 0.0254)
            points.append((x, y, plane.covers(p), copper.covers(p)))
    return points


def join_map(copper, pins, net, missing):
    """Positive artwork, before drilling. Check for wrong-net contacts as well."""
    groups = []
    for p in gerber.pieces(copper):
        connected = sorted(
            l for l, (x, y, _, _) in pins.items() if p.contains(sg.Point(x, y))
        )
        if len(connected) > 1:
            groups.append(connected)
    expected = sorted(
        l for l, (_, _, _, want) in pins.items() if want == net and l not in missing
    )
    need(groups == [expected], f"Unexpected linked holes on {net}: {groups}")
    return expected


def diagram(key, meta, geometry, pads, pins, points):
    net = meta["net"]
    kind = "plane" if net != "KEY_A" else "track"
    left, right, bottom, top = {
        "3V3": (706, 2814, 1230, 2250),
        "GND": (-30, 3030, -20, 2220),
        "KEY_A": (778, 1882, 139, 689),
    }[net]
    # Fixed scale and window for all examples on the same net.
    scale = min(1110 / (right - left), 576 / (top - bottom))

    def X(x):
        return 600 + (x - (left + right) / 2) * scale

    def Y(y):
        return 401 - (y - (top + bottom) / 2) * scale

    def text(x, y, txt, s=31, col=WHITE, bold=400, anchor="start"):
        return f'<text x="{x:.1f}" y="{y:.1f}" fill="{col}" font-size="{s}" font-weight="{bold}" text-anchor="{anchor}">{txt}</text>'

    def circle(x, y, r, fill, stroke="none", w=0):
        return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"/>'

    def path(obj, fill):
        bits = []
        obj = obj.intersection(
            sg.box(left * 0.0254, bottom * 0.0254, right * 0.0254, top * 0.0254)
        )
        for p in gerber.pieces(obj):
            for ring in [p.exterior, *p.interiors]:
                bits.append(
                    "M"
                    + " ".join(
                        f"{X(x / 0.0254):.2f},{Y(y / 0.0254):.2f}"
                        for x, y in ring.coords
                    )
                    + "Z"
                )
        return f'<path fill="{fill}" fill-rule="evenodd" d="{"".join(bits)}"/>'

    top_label = f"L{meta['layer']}   /   {net}"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="862" viewBox="0 0 1200 862" font-family="{FONT}">',
        f"<title>{TITLES[key]} · {top_label} · Gerber 复算局部</title>",
        '<rect width="1200" height="862" fill="#102835"/>',
        text(48, 64, top_label, 38, "#77efd1", 700),
        text(1144, 64, TITLES[key], 35, WHITE, 700, "end"),
        '<rect x="37" y="98" width="1126" height="602" rx="12" fill="#081b27"/>',
        '<defs><clipPath id="box"><rect x="38" y="99" width="1124" height="600" rx="10"/></clipPath></defs>',
        '<g clip-path="url(#box)">',
        path(geometry, AMBER),
        path(pads, "#b98757"),
    ]
    if net == "GND":
        # Reference contour in this drawing is the exported copper extent,
        # not the original CAD pour boundary.
        x0, y0, x1, y1 = meta["referenceBoundsMil"]
        out.append(
            f'<rect x="{X(x0):.1f}" y="{Y(y1):.1f}" width="{(x1 - x0) * scale:.1f}" height="{(y1 - y0) * scale:.1f}" fill="none" stroke="#ff907d" stroke-dasharray="9 8" stroke-width="3"/>'
        )
    for name, (x, y, r, assigned) in pins.items():
        xx, yy = X(x / 0.0254), Y(y / 0.0254)
        out.append(circle(xx, yy, r / 0.0254 * scale, BLUE))
        if assigned == net:
            shade = "#f45443" if name not in meta["pins"] else "#006c62"
            out.append(circle(xx, yy, r / 0.0254 * scale + 2, "none", shade, 3))
            if net != "GND":
                dx, dy = {
                    "U1.36": (82, 98),
                    "R1.1": (0, -31),
                    "R2.2": (0, -31),
                    "C1.1": (10, 111),
                    "J1.2": (0, 101),
                    "SW1.1": (-7, -53),
                    "SW1.2": (0, -53),
                    "U1.22": (89, 68),
                }[name]
                # Keep all text out of the drill and sample points.
                width = len(name) * 18 + 24
                out.append(
                    f'<rect x="{xx + dx - width / 2:.1f}" y="{yy + dy - 30:.1f}" width="{width}" height="41" rx="5" fill="{shade}"/>'
                )
                out.append(text(xx + dx, yy + dy, name, 26, "white", 700, "middle"))
    for x, y, hit, _ in points:
        xx, yy = X(x), Y(y)
        if hit:
            out.append(circle(xx, yy, 4.65, "#63f7dc", "#053e46", 2))
        else:
            out.append(
                f'<path d="M{xx - 4.5:.2f},{yy - 4.5:.2f}l9 9m-9 0l9 -9" stroke="#ff8686" stroke-width="3" stroke-linecap="round"/>'
            )
    out.append("</g>")
    if kind == "plane":
        out.extend(
            [
                text(
                    46, 761, f"覆铜命中   {meta['fillHits']} / 153", 36, "#83f2d7", 700
                ),
                text(
                    1144,
                    761,
                    f"同一铜区连接到 {len(meta['pins'])} 个孔",
                    30,
                    WHITE,
                    400,
                    "end",
                ),
            ]
        )
        foot = (
            "虚线为原地铜外接框。采样没有覆盖整块板。"
            if net == "GND"
            else "圆点为命中，叉号为未命中。只计填充，焊盘单独绘制。"
        )
        out.append(text(46, 818, foot, 27, "#bad0d9"))
    else:
        tip = {
            "fold": "折返段叠成一条铜尾。重叠原因需结合原走线判断。",
            "refresh6": "三孔之间只有需要的连接。",
            "spur": "三孔接通后仍有一截伸出的铜尾。",
        }[key]
        out.extend(
            [
                text(46, 761, "同一铜区连接到 3 个孔", 36, "#83f2d7", 700),
                text(46, 818, tip, 27, "#bad0d9"),
            ]
        )
    out.extend(
        [
            text(1144, 818, meta["film"] + "   /   Gerber", 26, "#a4c4d3", 400, "end"),
            "</svg>",
        ]
    )
    return ("\n".join(out) + "\n").encode()


def compute(root, key):
    rec = read(root / (key + ".json"))
    obs = rec["observed"]
    for ext, expect in rec["layerSHA256"].items():
        need(sha(root / f"{key}.{ext}") == expect, "Unexpected film " + key)
    holes = gerber.drill((root / (key + ".DRL")).read_text("utf8"))
    pins = pins_for(obs["exercise"], holes)
    net = "KEY_A" if obs["exercise"] == 6 else ("GND" if key == "crop" else "3V3")
    film = "G1" if net == "GND" else "G2"
    rings = []
    data = (root / f"{key}.{film}").read_text("utf8")
    metal, pads, total = gerber.layer(data, training_regions=rings)
    need(total == len(holes) == 58, "Unexpected pad count")
    meta = dict(
        net=net,
        film=film,
        layer=2 if film == "G1" else 3,
        holes=len(holes),
        pins=join_map(metal, pins, net, ["R2.2"] if key == "partial" else []),
    )
    points = []
    if net == "KEY_A":
        need(
            not rings and obs["stack"]["layersUsed"] == [3],
            "Not the single-layer button exercise",
        )
        drawing = metal
    else:
        need(len(rings) == 1, "Ambiguous plane export")
        drawing = rings[0]
        points = sample(drawing, metal, net)
        original = next(p for p in obs["stack"]["planeEvidence"] if p["net"] == net)
        meta.update(
            fillHits=sum(p[2] for p in points),
            withPads=sum(p[3] for p in points),
            samples=len(points),
            grid=[
                "".join("1" if p[2] else "0" for p in points[i : i + 17])
                for i in range(0, 153, 17)
            ],
        )
        need(meta["pins"] == sorted(original["contacts"]), f"{key} contacts differ")
        need(
            meta["fillHits"] == original["copperHits"]
            and len(points) == original["samples"],
            f"{key} sample differences",
        )
        if key == "crop":
            ref = []
            gerber.layer((root / "clean.G1").read_text("utf8"), training_regions=ref)
            need(len(ref) == 1 and ref[0].area > drawing.area, "No ground loss")
            meta["referenceBoundsMil"] = [round(q / 0.0254, 2) for q in ref[0].bounds]
    return meta, diagram(key, meta, drawing, pads, pins, points)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=OUT)
    p.add_argument("--case", choices=list(TITLES), action="append")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    print("Shapely", shapely.__version__)
    for key in a.case or TITLES:
        meta, svg = compute(a.input, key)
        meta["svgSHA256"] = hashlib.sha256(svg).hexdigest()
        data = (json.dumps(meta, indent=2, ensure_ascii=False) + "\n").encode()
        for suffix, raw in [(".svg", svg), (".proof.json", data)]:
            f = a.input / (key + suffix)
            if a.write:
                f.write_bytes(raw)
            need(raw == f.read_bytes(), key + suffix + " differs")
        print(
            key,
            meta["net"],
            len(meta["pins"]),
            "hits",
            meta.get("fillHits"),
            "with pads",
            meta.get("withPads"),
            flush=True,
        )


if __name__ == "__main__":
    main()
