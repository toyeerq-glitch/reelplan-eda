"""Rebuild a six-layer teaching fixture in a new directory from the pinned two-layer layout."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path
from inspect_six import HERE, v, need

repo = HERE.parents[1]
from docio import parse, write as save_doc
from copy import deepcopy

# https://jlcpcb.com/impedance JLC06161H-1080A, nominal, not a controlled-impedance signoff.
cuts = [
    (1, 0.035, None),
    (361, 0.0764, "1080"),
    (15, 0.0152, None),
    (362, 0.6, "FR4"),
    (16, 0.0152, None),
    (363, 0.0918, "3313"),
    (17, 0.0152, None),
    (364, 0.6, "FR4"),
    (18, 0.0152, None),
    (365, 0.0764, "1080"),
    (2, 0.035, None),
]


def build(key, saved, target):
    base = repo / "edge/layouts" / key
    need(
        v.fingerprints(base)
        == v.load(repo / "edge/draft-evidence" / key / "report.json")["sourceSHA256"],
        "base differs",
    )
    shutil.copytree(base, target)
    dest = next(target.rglob("*.epcb2"))
    docs = parse(dest)
    doc = docs[-1]
    live = parse(next(saved.rglob("*.epcb2")))[-1]
    copper = [(h, b) for h, b in live if b and h["type"] in ("LINE", "POUR", "POURED")]
    need(len(copper) == 25, "Expected 19 lines plus three pours and three fills")
    actual = {b["layerId"]: b for h, b in live if b and h["type"] == "LAYER"}
    for h, b in doc:
        if h["type"] == "LAYER" and b["layerId"] in (15, 16, 17, 18):
            b.update(actual[b["layerId"]])
            need(b["use"], "layer disabled")
    index = max(h["ticket"] for h, b in doc)

    def add(t, i, b):
        nonlocal index
        index += 1
        doc.append(
            (
                dict(
                    type=t, id=json.dumps([t, i], separators=(",", ":")), ticket=index
                ),
                b,
            )
        )

    for i in range(362, 366):
        add(
            "LAYER",
            i,
            dict(actual[361], layerId=i, layerName="Dielectric" + str(i - 360)),
        )
    location = {json.loads(h["id"])[1]: b for h, b in doc if h["type"] == "LAYER_PHYS"}
    for num, (layer, mm, mat) in enumerate(cuts):
        # 4.1.140 round-trip getStackup() reports mil on this fixture. Confirm every value after reload.
        body = deepcopy(location[1 if not mat else 361])
        body.update(
            thickness=round(mm / 0.0254, 3),
            zIndex=1000 + num if layer != 2 else 9000,
            material=mat,
        )
        if mat:
            body.update(lossTangent=None, permittivity=None)
        if layer in location:
            location[layer].update(body)
        else:
            add("LAYER_PHYS", layer, body)
    for h, b in copper:
        index += 1
        doc.append((dict(h, ticket=index), b))
    save_doc(dest, docs)
    return dest


def run(key, out, cmd):
    base = repo / "edge/layouts" / key
    need(not out.exists(), "请用新目录")
    need(
        v.fingerprints(base)
        == v.load(repo / "edge/draft-evidence" / key / "report.json")["sourceSHA256"],
        "布局样例已改变",
    )
    routed = repo / "edge/templates" / key
    need(
        v.fingerprints(routed)
        == v.load(repo / "edge/evidence" / key / "report.json")["sourceSHA256"],
        "布线参考已改变",
    )
    src = parse(next(routed.rglob("*.epcb2")))[-1]
    lines = [
        [b[k] for k in ("netName", "startX", "startY", "endX", "endY", "width")]
        for h, b in src
        if h["type"] == "LINE"
        and b
        and b.get("netName") in ["SCL", "SDA", "KEY_A", "KEY_B"]
    ]
    need(len(lines) == 19, "信号线数量不符")
    with tempfile.TemporaryDirectory(prefix="edgedesk-6L-build-") as d:
        tmp = Path(d) / "EDA"
        shutil.copytree(base, tmp)
        script = Path(d) / "build.js"
        script.write_text(
            "const lines="
            + json.dumps(lines)
            + ";\n"
            + (HERE / "route.js").read_text("utf8"),
            "utf8",
        )
        status = v.session(tmp, cmd, script)
        need(
            status["rat"] == 0 and status["errors"] == 0 and status["lines"] == 19,
            "临时布线未通过检查",
        )
        build(key, tmp, out)
    print("已生成六层副本。下一步用 inspect_six.py 重新打开并检查物理叠层。")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--order", required=True, choices=("GV", "VG"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--eda")
    opt = ap.parse_args()
    run(opt.order, opt.out, v.eda_command(opt.eda))
