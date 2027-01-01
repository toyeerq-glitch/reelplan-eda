"""Independent connectivity check, strictly limited to the included ED-01A Gerber dialect."""

import math
import re
import json
import zipfile
import argparse
from pathlib import Path
from math import pi, atan2, cos, sin, ceil
import shapely.geometry as sg
import shapely.ops as ops
from shapely.geometry.polygon import orient

if not __debug__:
    raise ValueError("Please run without -O")
U = ops.unary_union


def poly(x):
    return sg.Polygon(x)


def circle(x, y, r):
    return sg.Point(x, y).buffer(r, quad_segs=20)


def arc(a, v):
    x1, y1 = a
    x2, y2 = v["X"], v["Y"]
    xc = x1 + v["I"]
    yc = y1 + v["J"]
    r = math.hypot(x1 - xc, y1 - yc)
    start = atan2(y1 - yc, x1 - xc)
    end = atan2(y2 - yc, x2 - xc)
    sign = -1 if v["G"] == 2 else 1
    w = ((end - start) * sign) % (pi * 2)
    if w < 1e-7:
        w = 2 * pi
    n = max(3, ceil(w * 11))
    return [
        (xc + cos(start + sign * w * i / n) * r, yc + sin(start + sign * w * i / n) * r)
        for i in range(1, n)
    ] + [(x2, y2)]


def layer(f, silk=False, *, training_regions=None):
    """Decode this board family's positive films.

    Normal reference checks require complete, full-size pours. Classroom
    counterexamples deliberately contain partial pours. A caller collecting
    the individual regions must check their location and coverage separately.
    """
    assert "%MOMM*%" in f and "%FSLAX45Y45*%" in f
    apertures = {}
    polygons = []
    pads = []
    regions = None
    track = []
    pos = None
    ad = None

    def endline():
        if track:
            assert ad and ad[0] == "C"
            polygons.append(
                sg.LineString(track).buffer(ad[1] / 2, quad_segs=8 if silk else 15)
            )
            track.clear()

    for t in f.splitlines():
        t = t.strip()
        if not t or t.startswith(
            ("G04", "%AMRoundRect", "%MOMM", "%FSLAX", "G75", "M02")
        ):
            continue
        m = re.fullmatch(r"%ADD(\d+)(RoundRect|C),([.X\d-]+)\*%", t)
        if m:
            apertures[int(m[1])] = (m[2], *[float(a) for a in m[3].split("X")])
            continue
        if t == "G36*":
            endline()
            regions = []
            continue
        if t == "G37*":
            assert regions and len(regions) > 3
            shape = poly(regions).buffer(0)
            if training_regions is None:
                assert len(regions) > 1000
                assert 3450 < shape.area < 4110, shape.area
            else:
                assert not silk and sg.box(0, 0, 76.21, 55.89).covers(shape)
                assert not shape.is_empty and 0 < shape.area < 4110
                training_regions.append(shape)
            polygons.append(shape)
            regions = None
            continue
        m = re.fullmatch(r"G54D(\d+)\*", t)
        if m:
            endline()
            ad = apertures[int(m[1])]
            continue
        if not re.fullmatch(r"G0[123]X-?\d+Y-?\d+(?:I-?\d+J-?\d+)?D0[123]\*", t):
            raise ValueError(t)
        v = {
            k: int(b) / (1 if k in "GD" else 100000)
            for k, b in re.findall(r"([GXYIJD])(-?\d+)", t)
        }
        p = (v["X"], v["Y"])
        if v["D"] == 1:
            points = [p] if v["G"] == 1 else arc(pos, v)
            if regions is not None:
                regions.extend(points)
            else:
                if not track:
                    track.append(pos)
                track.extend(points)
        elif v["D"] == 3:
            endline()
            if ad[0] == "RoundRect":
                r, x1, y1, x2, y2 = ad[1:]
                assert x1 == -x2 and y1 == y2
                shape = sg.box(p[0] + x1, p[1] - y2, p[0] + x2, p[1] + y2).buffer(
                    r / 2, quad_segs=12
                )
            else:
                shape = circle(*p, ad[1] / 2)
            pads.append(shape)
            polygons.append(shape)
        else:
            endline()
            if regions is not None:
                assert not regions
                regions.append(p)
        pos = p
    endline()
    assert regions is None
    result = U(polygons)
    if not result.is_valid:
        raise ValueError("invalid polygon")
    return result, U(pads), len(pads)


def drill(f):
    assert "METRIC,LZ,0000.00000" in f and ";TYPE=PLATED" in f
    sizes = {k: float(v) for k, v in re.findall(r"T(\d+)C([\d.]+)", f)}
    holes = []
    for s in f.splitlines():
        if re.fullmatch("T[0-9]+", s):
            r = sizes[s[1:]] / 2
        if s.startswith("X"):
            x, y = map(float, s[1:].split("Y"))
            holes.append([x, y, r])
    assert len(holes) == 58
    return holes


def pieces(g):
    if g.is_empty:
        return
    if g.geom_type == "Polygon":
        if g.area > 1e-7:
            yield orient(g)
    elif hasattr(g, "geoms"):
        for a in g.geoms:
            yield from pieces(a)


def verify(zpath, proof, count=6):
    if not __debug__:
        raise RuntimeError("此复核器使用断言，请关闭 python -O")
    if count not in (2, 4, 6):
        raise ValueError("仅支持 ED-01A 的二、四、六层工程")
    wanted = {
        2: {"GTL": ["SCL", "SDA", "KEY_A", "KEY_B", "3V3"], "GBL": ["GND"]},
        4: {
            "GTL": ["SCL", "SDA", "KEY_A"],
            "G1": ["GND"],
            "G2": ["3V3"],
            "GBL": ["KEY_B"],
        },
        6: {
            "GTL": ["SCL", "SDA"],
            "G1": ["GND"],
            "G2": ["KEY_A"],
            "G3": ["3V3"],
            "G4": ["GND"],
            "GBL": ["KEY_B"],
        },
    }[count]
    data = json.loads(proof.read_text("utf8"))
    assert (
        data["pcbNet"] == data["schNet"]
        and data["pcbDrc"] == data["schDrc"] == []
        and data["rat"]["total"] == 0
    )
    z = zipfile.ZipFile(zpath)

    def read(ext):
        return z.read(next(i for i in z.namelist() if i.endswith("." + ext))).decode()

    holes = drill(read("DRL"))
    pairs = []
    for ref, group in data["padInfo"].items():
        for pad in group:
            num, x, y, net, _, drillinfo, li, rot = pad
            assert li == 12 and net == data["schNet"][ref]["pins"][num]
            ids = [
                j
                for j, (a, b, r) in enumerate(holes)
                if abs(a - x * 0.0254) < 0.0001
                and abs(b - y * 0.0254) < 0.0001
                and abs(2 * r - drillinfo[1] * 0.0254) < 0.0001
            ]
            assert len(ids) == 1
            pairs.append((ids[0], ref + "." + num, net))
    pairs.sort()
    assert [i for i, ref, net in pairs] == list(range(58))
    parent = list(range(58))

    def find(i):
        if parent[i] != i:
            parent[i] = find(parent[i])
        return parent[i]

    def join(a, b):
        parent[find(a)] = find(b)

    info = []
    films = [
        i.rsplit(".", 1)[-1]
        for i in z.namelist()
        if re.search(r"\.(?:GTL|GBL|G\d+)$", i, re.I)
    ]
    assert sorted(films) == sorted(wanted), "缺失、多余或重复的铜层"
    for k, expected in wanted.items():
        obj, _, n = layer(read(k))
        assert n == 58
        groups = {}
        for p in pieces(obj):
            ids = [j for j, (x, y, r) in enumerate(holes) if p.contains(sg.Point(x, y))]
            if len(ids) > 1:
                name = pairs[ids[0]][2]
                assert name and name in expected and name not in groups
                assert ids == [i for i, ref, net in pairs if net == name]
                for pid in ids[1:]:
                    join(ids[0], pid)
                groups[name] = [pairs[j][1] for j in ids]
        assert set(groups) == set(expected)
        info.append(dict(layer=k, nets=groups))
    for i, r, n in pairs:
        for j, t, m in pairs:
            assert (find(i) == find(j)) == (n == m and bool(n) or i == j), (i, j, n, m)
    return dict(
        verifiedPTH=len(pairs),
        physicalGroups=len(set(map(find, range(58)))),
        connectedPins=sum(bool(n) for i, r, n in pairs),
        layers=info,
        hardwareTested=False,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="仅复核指定格式的 ED-01A 教学板制版导出。")
    ap.add_argument("evidence", type=Path)
    ap.add_argument("--layers", type=int, choices=(2, 4, 6), default=6)
    args = ap.parse_args()
    path = args.evidence.resolve(strict=True)
    result = verify(
        path / f"ED-{args.layers}L-lab.zip", path / "readback.json", args.layers
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
