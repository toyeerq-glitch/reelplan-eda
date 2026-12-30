"""Edit only our own locally generated EasyEDA project documents."""

import json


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
    return next(
        (b["title"] for h, b in d if h["type"] == "META" and b.get("title")), "?"
    )


def encode(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def write(file, docs):
    records = [
        encode(h) + "||" + (encode(b) if b is not None else "") + "|"
        for doc in docs
        for h, b in doc
    ]
    file.write_bytes(("\n".join(records) + "\n").encode("utf-8"))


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
