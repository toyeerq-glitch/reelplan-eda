"""Validate only the three EdgeDesk EDU fixtures. These are not manufacturing rules."""

import math
import re

ORDER = {2: [1, 2], 4: [1, 15, 16, 2], 6: [1, 15, 16, 17, 18, 2]}
PLANES = {
    2: {(2, "GND")},
    4: {(2, "GND"), (3, "3V3")},
    6: {(2, "GND"), (4, "3V3"), (5, "GND")},
}
PADS = {
    "GND": set(
        "U1.3 U1.8 U1.13 U1.18 U1.23 U1.28 U1.38 C1.2 J1.1 SW1.3 SW1.4 SW2.3 SW2.4".split()
    ),
    "3V3": set("U1.36 C1.1 J1.2 R1.1 R2.2".split()),
}
J1 = {"1": "GND", "2": "3V3", "3": "SCL", "4": "SDA"}
RULE_BASELINE = {
    2: "e712f9990c655ccc5975f2578a8e8d869f86bb299a90670c1a6eb76ecfbe5acf",
    4: "5e458e7e71a3f7654b5a8f7ea1444a1a53c4fe2ea99c48c2cc97d1b80f859a01",
    6: "5e458e7e71a3f7654b5a8f7ea1444a1a53c4fe2ea99c48c2cc97d1b80f859a01",
}
NET_RULES = "740949f7accc79c038d1e1d5eb8aee64ce1b496eb2577de3640a54a4b2ccd611"
FIXED = {
    "GND": "589fab45196cd29e9204291252147937942b2f57b38a1581d7ce08c2a4a7652d",
    "3V3": "cc84a43a85869ad0e0d0e12b4fc34fb1757ae502bbc2b5cb79916e64ae27ac80",
}


def changed_plane(s, n):
    """Verify the expected non-exercise planes independently of the plugin flag."""
    for layer, net in sorted(PLANES[n] - ({(3, "3V3")} if n == 4 else set())):
        planes = [
            p
            for p in s.get("planeEvidence", [])
            if p.get("layer") == layer and p.get("net") == net
        ]
        if len(planes) != 1 or planes[0].get("geometryDigest") != FIXED[net]:
            return f"L{layer} {net}"
    return ""


UNSUPPORTED = {"Via", "Arc", "Fill", "Region", "Polyline", "Pad"}
HEX = re.compile(r"[a-f0-9]{64}\Z")


def valid_j1(r):
    pads = r.get("j1Pads")
    return (
        r.get("order") == "GV"
        and r.get("J1") == J1
        and type(pads) is list
        and len(pads) == 4
        and all(
            type(p) is dict
            and p.get("pin") == i
            and p.get("exact") is True
            and p.get("placementOK") is True
            and all(p.get(k) == J1[str(i)] for k in ["expected", "actual", "padNet"])
            for i, p in enumerate(pads, 1)
        )
    )


def filled_ok(p):
    """Recheck counts, coverage and contacts rather than relying on the plugin's ok bit."""
    net = p.get("net")
    samples, hits = p.get("samples"), p.get("copperHits")
    contacts = p.get("contacts")
    return (
        net in PADS
        and p.get("ok") is True
        and p.get("actualFill") is True
        and p.get("frameConsistent") is True
        and p.get("style") == "solid"
        and p.get("reason") == "observed"
        and p.get("missing") == []
        and isinstance(contacts, list)
        and len(contacts) == len(PADS[net]) == p.get("count")
        and all(type(c) is str for c in contacts)
        and set(contacts) == PADS[net]
        and type(samples) is int
        and samples == 153
        and type(hits) is int
        and 60 * samples <= 100 * hits <= 100 * samples
        and p.get("coveragePct") == math.floor(1000 * hits / samples + 0.5) / 10
        and HEX.fullmatch(str(p.get("geometryDigest", ""))) is not None
    )


def valid_copper(s, expected):
    planes, proof = s.get("planes"), s.get("planeEvidence")
    return (
        type(planes) is list
        and type(proof) is list
        and len(planes) == len(proof) == len(expected)
        and all(type(p) is dict and p.get("filled") is True for p in planes)
        and all(type(p) is dict and filled_ok(p) for p in proof)
        and all(
            {(p.get("layer"), p.get("net")) for p in data} == expected
            for data in [planes, proof]
        )
    )


def valid_rules(s, n):
    rules = s.get("rules")
    return (
        type(rules) is dict
        and rules.get("matched") is True
        and rules.get("configuration") == RULE_BASELINE[n]
        and rules.get("assignment") == NET_RULES
        and rules.get("expected")
        == ("Two Layers Board" if n == 2 else "Multiple Layers Board")
    )


def usable(r, n):
    s = r["stack"]
    extras = s.get("unsupported")
    width = s.get("minimumWidthMil")
    return (
        s.get("rightCopy") is True
        and s.get("exercise") == n
        and s.get("copperLayers") == s.get("physicalLayers") == n
        and s.get("order") == ORDER[n]
        and s.get("validStack") is True
        and s.get("impedanceValidated") is False
        and r.get("padsMatched") == r.get("expectedPads") == 58
        and valid_j1(r)
        and s.get("otherNetsUnchanged") is True
        and s.get("otherPlanesUnchanged") is True
        and not changed_plane(s, n)
        and valid_rules(s, n)
        and HEX.fullmatch(str(s.get("geometryDigest"))) is not None
        and type(extras) is dict
        and set(extras) == UNSUPPORTED
        and all(type(v) is int and v == 0 for v in extras.values())
        and type(width) in (int, float)
        and math.isfinite(width)
        and width >= 9.999
        and (
            s.get("widthMil") is None
            if n == 4
            else (
                type(s.get("widthMil")) in (int, float)
                and width <= s["widthMil"] < 10000
            )
        )
    )


def permitted(r, n):
    """A second, conservative decision for a single tool. Never approve hardware."""
    s = r["stack"]
    if not usable(r, n):
        return "STOP"
    reason = r.get("reason")
    expected = PLANES[n]
    layers = s.get("layersUsed")
    target = 1 if n == 2 else 3
    route = s.get("route")
    if n == 4 and (layers != [] or route != "plane"):
        return "STOP"
    pending = not r["exercisePassed"] and r.get("outcome") == "HOLD"
    if (
        n == 4
        and pending
        and reason == "WORK_PENDING"
        and r["ratlines"] > 0
        and valid_copper(s, {(2, "GND")})
    ):
        return "POUR"
    if (
        not valid_copper(s, expected)
        or s.get("ground") is not True
        or r.get("ground") is not True
    ):
        return "STOP"
    if n != 4 and pending:
        if reason == "LAYER_HOLD" and route == "layer" and set(layers) - {target}:
            return "MOVE_LAYER"
        if (
            reason == "WORK_PENDING"
            and route == "open"
            and layers == [target]
            and r["ratlines"] > 0
        ):
            return "ROUTE"
    if (
        reason == "TASK_CHECKED"
        and r["exercisePassed"] is True
        and r.get("outcome") == "PCB_CHECKED"
        and r["ratlines"] == r["pcbDrcGroups"] == 0
        and r.get("issues") == []
        and s.get("notes") == []
        and (n == 4 or (layers == [target] and route == "chain"))
    ):
        return "COMPARE"
    return "STOP"


def signal_issue(r):
    """Show a bounded diagnostic from measurements even if the model is stopped."""
    s = r["stack"]
    if not valid_j1(r) or r.get("padsMatched") != 58:
        return (
            "请先对照教学板核对 58 个焊盘和 J1 的四脚网络。不要按未核实的资料接实物。"
        )
    if s.get("validStack") is not True or s.get("order") != ORDER.get(
        r.get("exercise")
    ):
        return "工程层序或厚度与本题不符。请先核实物理叠层与题号。"
    if not valid_rules(s, r["exercise"]):
        return "规则配置或网络分配已偏离作业基准。请对照新副本检查规则，不能靠放宽规则消除报错。"
    if s.get("otherNetsUnchanged") is not True:
        return "目标网之外的走线发生了变化。请与原始作业对照，先找出误改的位置。"
    plane = changed_plane(s, r["exercise"])
    if plane:
        return f"{plane} 原有覆铜已变化或缺失。请对照新副本还原这一层的边界和填充，重建后复查。"
    if s.get("otherPlanesUnchanged") is not True:
        return "无法确认其他层的覆铜。请确认只有指定层和网络，检查重复的覆铜，再用同版插件重新读取。"
    if any(s.get("unsupported", {}).values()):
        return (
            "检测到本题未覆盖的图元。请检查新增过孔、圆弧或填充，改用题目支持的直线段。"
        )
    width = s.get("minimumWidthMil")
    if type(width) in (float, int) and width < 9.999:
        return f"实测最窄 {width:g} mil，低于本题 10 mil 的练习要求。请检查线宽属性，参考走线为 14 mil。"
    if s.get("route") in ("branch", "overlap", "loop", "path"):
        return "目标网有多余分支、急折返、交叠或回环。请从刚画的折点向两端检查，保留题目原有短线。"
    if r["exercise"] == 4 and s.get("layersUsed"):
        return "3V3 出现额外走线。请检查是否用线代替了题目要求的整片电源铜。"
    for p in s.get("planeEvidence", []):
        if p.get("net") not in PADS:
            continue
        net = p["net"]
        if p.get("reason") in ("empty", "stale") or p.get("frameConsistent") is False:
            return f"{net} 的实铜为空或与边框不一致。请重新铺铜，重建后复查实际填充。"
        missing = sorted(PADS[net] - set(p.get("contacts", [])))
        if missing:
            return f"{net} 尚未确认 {'、'.join(missing)} 的接入。检查边界是否包含这些孔及热焊盘的连接，重建覆铜后复查。"
        hits, samples = p.get("copperHits"), p.get("samples")
        if (
            type(hits) is int
            and type(samples) is int
            and samples > 0
            and 100 * hits < 60 * samples
        ):
            return f"{net} 孔间采样只命中 {hits}/{samples}（{100 * hits / samples:.1f}%）。本题门槛是 60%。请展开铜面并重建，不能只看飞线是否归零。"
    if r["exercise"] == 4 and r["ratlines"] > 0:
        return "仍有电源飞线。请在实际填充视图逐个核对五个电源孔，确认已重建覆铜。"
    return "这份读数不足以继续。请在 PCB 实训中查看工程依据，核对题号、改动和未解决的检查项。"
