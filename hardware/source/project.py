"""Post-process the fresh, single-sheet output of easyeda-eprj3-skill 2.2.13."""

from __future__ import annotations

import json
import secrets

from art import annotations, legends
from boards import design


def parse(path):
    docs = []
    for line in path.read_text("utf-8-sig").splitlines():
        if not line:
            continue
        h, b = line.removesuffix("|").split("||", 1)
        h, b = json.loads(h), json.loads(b) if b else None
        if h["type"] == "DOCHEAD":
            docs.append([])
        docs[-1].append((h, b))
    return docs


def title(d):
    return next((b["title"] for h, b in d if h["type"] == "META" and b.get("title")), "?")


def encode(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def write(file, docs):
    records = [
        encode(h) + "||" + (encode(b) if b is not None else "") + "|" for doc in docs for h, b in doc
    ]
    file.write_bytes(("\n".join(records) + "\n").encode("utf-8"))


def enrich(root, key):
    """Align the generated layers, documents and component identities with Pro 4.1.140."""
    spec = design(key)
    parts = {p["name"]: p for p in spec["parts"]}
    refs = {p["id"]: p for p in spec["parts"]}
    canonical = {}
    for suffix in (".esch2", ".epcb2"):
        source = next(root.rglob("*" + suffix))
        docs = parse(source)
        main = docs.pop()
        is_sch = suffix == ".esch2"
        lib = []
        # Keep one device per SKU, using the same UUID for both views.
        # Drop the default frame, its image reference and the instance below.
        for doc in docs:
            name = title(doc)
            if name == "Drawing-Symbol_A4":
                continue
            if doc[0][1]["docType"] == "DEVICE" and name in parts:
                if name not in canonical:
                    part = parts[name]
                    meta = next(b for h, b in doc if h["type"] == "META")
                    attrs = meta["attributes"]
                    attrs.update(properties(part))
                    canonical[name] = doc
                doc = canonical[name]
            if name.startswith("RP_Lands") and doc[0][1]["docType"] == "SYMBOL":
                anchors = {h["id"]: b for h, b in doc if h["type"] == "PIN"}
                for h, b in doc:
                    if h["type"] != "ATTR" or b["parentId"] not in anchors:
                        continue
                    pin = anchors[b["parentId"]]
                    side = 1 if pin["x"] > 0 else -1
                    if b["key"] == "Pin Number":
                        b.update(
                            valueVisible=True,
                            x=side * 54,
                            y=pin["y"] + 9,
                            fontSize=10,
                            align="CENTER_MIDDLE",
                        )
                    if b["key"] == "Pin Name":
                        b.update(valueVisible=True, x=0, y=pin["y"], fontSize=13, align="CENTER_MIDDLE")
            if name.startswith("RP_WIRE_") and doc[0][1]["docType"] == "FOOTPRINT":
                for h, b in doc:
                    if h["type"] == "PAD" and b["num"] == "1":
                        b["defaultPad"].update(padType="RECT", radius=4)
            if doc not in lib:
                lib.append(doc)
        removed = {
            h["id"]
            for h, b in main
            if h["type"] == "COMPONENT" and "Drawing-Symbol_A4" in (b["attrs"].get("DeviceName") or "")
        }
        main = [
            (h, b)
            for h, b in main
            if h.get("id") not in removed and (not b or b.get("parentId") not in removed)
        ]
        tick = max(h.get("ticket", 0) for h, b in main)

        def append(ty, record, atom_id=None):
            nonlocal tick
            tick += 1
            main.append((dict(type=ty, ticket=tick, id=atom_id or secrets.token_hex(8)), record))

        if is_sch:
            append("CANVAS", dict(originX=0, originY=0, yAxisDirection="up"), "CANVAS")
        ids = {
            b["parentId"]: b["value"]
            for h, b in main
            if h["type"] == "ATTR" and b and b["key"] == "Designator"
        }
        silk = (
            {
                "J1": (54, 48),
                "C1": (299, 285),
                "R1": (515, 390),
                "D1": (740, 390),
                "R2": (515, 210),
                "D2": (740, 210),
            }
            if key == "indicator"
            else {
                "J1": (54, 63),
                "J2": (835, 135),
                "C1": (394, 345),
                "C2": (394, 206),
                "R1": (525, 440),
                "R2": (525, 125),
            }
        )
        for h, b in main[:]:
            if not b:
                continue
            ty = h["type"]
            if ty == "LAYER":
                if b["layerId"] == 2:
                    b.update(activeColor="#154466", inactiveColor="#11304B")
                if b["layerId"] == 1:
                    b.update(activeColor="#FA6647", inactiveColor="#8D331B")
                if b["layerId"] == 11:
                    b.update(activeColor="#50B7C2", inactiveColor="#306871")
            if ty == "PRIMITIVE" and "RATLINE" in h["id"]:
                b.update(display=True, pick=True)
            if ty == "PREFERENCE":
                b.setdefault("preferenceConfig", "")
            if ty == "PRIMITIVE":
                b.setdefault("display", True)
            if ty == "COMPONENT" and h["id"] in ids:
                part = refs[ids[h["id"]]]
                device = canonical[part["name"]][0][1]["uuid"]
                b["attrs"]["DeviceName"] = encode(dict(name=part["name"], uuid=device, source=""))
                if not is_sch:
                    # Same single-sheet channel identifiers as importChanges().
                    b["attrs"]["Channel ID"] = "$1I" + b["attrs"]["Unique ID"].removeprefix("gge")
                    b["attrs"]["Convert to PCB"] = "yes"
            if ty == "ATTR" and b["parentId"] in ids:
                ref = ids[b["parentId"]]
                part = refs[ref]
                if b["key"] == "Device":
                    b["value"] = canonical[part["name"]][0][1]["uuid"]
                if b["key"] == "Name":
                    b["value"] = part["value"]
                if b["key"] == "Designator" and not is_sch:
                    x, y = silk[ref]
                    b.update(x=x, y=y, angle=0, fontSize=34, strokeWidth=5, origin="LEFT_BOTTOM")
                if is_sch and b["key"] in ("Name", "Designator"):
                    x, y, rotation = spec["sch"]["place"][ref]
                    is_id = b["key"] == "Designator"
                    if ref.startswith("J"):
                        x0, y0 = {"J1": (160, 625 if key == "indicator" else 609), "J2": (970, 609)}[ref]
                        b.update(
                            x=x0,
                            y=y0
                            if is_id
                            else y0 - ((380 if key == "indicator" else 360) if ref == "J1" else 238),
                            align="CENTER_MIDDLE",
                        )
                    elif rotation:
                        b.update(x=x + 27, y=y + (12 if is_id else -12), align="LEFT_MIDDLE")
                    else:
                        b.update(
                            x=x,
                            y=y + ((42 if ref.startswith("D") else 28) if is_id else -28),
                            align="CENTER_MIDDLE",
                        )
                    b.update(fontSize=16 if is_id else 15, fontWeight=is_id)
        if is_sch:
            annotations(append, key)
            main = grouped(main, key)
        else:
            legends(append, key)
        write(source, lib + [main])


def properties(part):
    if part["id"].startswith("J"):
        return {
            "Name": part["value"],
            "Value": part["value"],
            "Add into BOM": "no",
            "Convert to PCB": "yes",
        }
    return {
        "Name": part["value"],
        "Value": part["value"],
        "Supplier": "ReelPlan",
        "Supplier Part": part["name"],
        "Add into BOM": "yes",
        "Convert to PCB": "yes",
    }


def grouped(rows, key):
    """Give connected branches one WIRE and one visible label per node."""
    groups = {b["parentId"]: b["value"] for h, b in rows if h["type"] == "ATTR" and b and b["key"] == "NET"}
    if key == "sensor":
        # Right-hand ground terminal is joined by its own power flag.
        separate = next(b["lineGroup"] for h, b in rows if h["type"] == "LINE" and b["startX"] == 900)
        groups[separate] = "J2.GND"
    primary = {}
    for source, net in groups.items():
        primary.setdefault(net, source)
    positions = dict(
        A_N=(280, 395), B_N=(280, 295), K_RED=(620, 395), K_AMB=(620, 295), ADC=(280, 325), SENSE=(800, 565)
    )
    positions["3V3"] = (280, 595 if key == "indicator" else 565)
    positions["GND"] = (280, 495 if key == "indicator" else 445)
    positions["J2.GND"] = (855, 445)

    keep = []
    for h, b in rows:
        ty = h["type"]
        if ty == "WIRE" and primary[groups[h["id"]]] != h["id"]:
            continue
        if ty == "LINE":
            b["lineGroup"] = primary[groups[b["lineGroup"]]]
        if ty == "ATTR" and b and b["parentId"] in groups:
            net = groups[b["parentId"]]
            if primary[net] != b["parentId"]:
                continue
            if b["key"] == "NET":
                x, y = positions[net]
                b.update(
                    x=x,
                    y=y,
                    fontSize=13,
                    align="LEFT_MIDDLE",
                    fontWeight=True,
                    valueVisible=True,
                    color="#087D79",
                )
        if ty == "ATTR" and b and b["key"] == "Name" and b["value"] == "3V3":
            b.update(fontSize=12, fontWeight=True, color="#087D79", align="CENTER_BOTTOM")
        if b:
            keep.append((h, b))
    return keep


def copy_ground_plane(master, saved):
    """Copy only the client's validated ground geometry, omitting session metadata."""
    which = next(master.rglob("*.epcb2"))
    a = parse(which)
    b = parse(saved / which.relative_to(master))
    copper = [(h, v) for h, v in b[-1] if h["type"] in ("POUR", "POURED") and v]
    if [h["type"] for h, v in copper] != ["POUR", "POURED"]:
        raise ValueError("Expected exactly one region and one linked fill")
    (contour, region), (fill_id, fill) = copper
    if region["layerId"] != 2 or region["netName"] != "GND":
        raise ValueError("Wrong layer or net")
    if json.loads(fill_id["id"]) != ["POURED", contour["id"]] or not fill["pourFill"]:
        raise ValueError("Unlinked or empty copper fill")
    if any(h["type"] in ("POUR", "POURED") for h, v in a[-1]):
        raise ValueError("The destination already has a copper pour")
    a[-1].extend(copper)
    write(which, a)
