"""Give a student an observation, a reason, a comparison or one next step.

The local model picks the approach using this turn and the real measurement.
All numbers and identifiers displayed to a learner are drawn from measured data
or the exercise definition. No model text can turn a lesson into approval.
"""

import re
from coaching import msg

STYLES = ["HINT", "WHY", "CHANGE", "NEXT"]


def requested_hint(text):
    return bool(
        re.search(
            r"只(?:给|想要|需要|要).{0,8}(?:提示|线索|观察)|点拨|(?:别|不要|不许|不用|不想|不准).{0,9}(?:剧透|答案|走法|目标层|说破|揭晓|层号)|不剧透|hint only|no spoiler",
            text,
            re.I,
        )
    )


def explicit_preference(text):
    """Only enforce an explicit learner request. No inferred action is authorized here."""
    if requested_hint(text):
        return "HINT"
    hits = [
        name
        for name, pattern in [
            ("NEXT", r"带我做|一步一步|手把手|只教我一步|只告诉我下一步"),
            (
                "WHY",
                r"解释(?:一下)?原因|讲(?:一下|讲)?原理|想理解|想知道为什么|说说原因",
            ),
            ("CHANGE", r"帮我对比|请比较|只看变化|看看改了哪里"),
        ]
        if re.search(pattern, text)
    ]
    return hits[0] if len(hits) == 1 else None


def dialogue_prompt(text, facts, difference):
    """Ask for a teaching strategy, not for an electrical decision."""
    turns = [
        {
            "role": "system",
            "content": """你是 PCB 实训助教。已读到学生当前的作业，根据学生原话和本轮工程选择一种合适的反馈。
想自己发现、不想剧透、只要一个观察线索，选 HINT。想听原理、原因、为什么有矛盾，选 WHY。想看和上次比改变了什么，选 CHANGE。希望手把手继续、只要求检查、其他情况选 NEXT。
Prefer HINT for no spoilers, WHY for explanation, CHANGE for comparison requests and NEXT for a step. The user's learning preference is more important than a board change by itself. Never perform edits.""",
        }
    ]
    for query, style in [
        ("接下来点哪儿？", "NEXT"),
        ("我能不能自己找出来？别揭晓，给个线索。", "HINT"),
        ("讲清楚这一步的道理好吗？", "WHY"),
        ("我想知道和刚才那版有哪些不同", "CHANGE"),
        ("请你检查一下我现在的操作。", "NEXT"),
        ("先不要告诉我接哪儿。给一点提示就行", "HINT"),
        ("解释一下怎么会有这种现象。", "WHY"),
        ("请带着我操作。一次教我一步。", "NEXT"),
    ]:
        turns.extend(
            [msg("user", {"学生": query}), msg("assistant", {"action": style})]
        )
    evidence = {
        "信号": facts["目标"],
        "走线": facts["实测走线层"],
        "铜面": facts["实测填充"],
        "飞线": facts["飞线"],
        "DRC": facts["DRC组"],
    }
    if difference:
        evidence["前后飞线"] = difference["airwires"]
        evidence["前后走线层"] = difference["measuredLayers"]
    return [*turns, msg("user", {"本轮实测": evidence, "学生": text})]


def layer_text(numbers):
    return "、".join("L" + str(v) for v in numbers) or "无"


def narrate_difference(delta):
    if not delta:
        return ""
    parts = []
    for key, name in [
        ("airwires", "飞线"),
        ("drcGroups", "DRC 组数"),
        ("measuredLayers", "走线层"),
        ("filledLayers", "填充层"),
    ]:
        a, b = delta[key]
        if a == b:
            continue
        if type(a) is list:
            a, b = layer_text(a), layer_text(b)
        parts.append(f"{name} {a} → {b}")
    if parts:
        return "与上次相比，" + "，".join(parts) + "。"
    if delta["sameSnapshot"]:
        return (
            "新会话读到的工程快照一致。"
            if delta["differentSession"]
            else "和上轮读数相同，仍是当前会话。"
        )
    return "飞线、DRC 组数和层号都未变，但工程快照有变化。"


def present(style, action, n, facts, delta):
    net = facts["目标"]
    where = "、".join(facts["实测走线层"]) or "未读到走线"
    counts = f"当前飞线 {facts['飞线']} 条，DRC {facts['DRC组']} 组。"
    if action == "MOVE_LAYER":
        specified = facts["指定走线层"]
        hint = f"选中 {net} 最近增加的线段，和原有短线逐段对照属性。它们的铜层相同吗？"
        observation = f"{net} 实测经过 {where}，本题指定 {specified}。"
        explain = "飞线反映待连接关系，当前 DRC 也没有替你判断这项课程要求。让网络连通与把它留在指定铜层是两项检查。"
        check = "点选刚加的那一段，它的层名与原有短线是否一致？"
        next_step = f"只把画错层的那段移回 {specified}，再复查。保留原有短线。"
    elif action == "POUR":
        hint = "把板切到实际填充视图，跟着尚未消失的飞线找一找，五个孔属于同一网络吗？"
        observation = "已读到 L2 GND 填充，尚未读到 L3 3V3 电源面。"
        explain = "覆铜的边界只定义区域。重建后，实际生成的铜才可能让同一网络的孔接通。"
        check = "重建后，五个电源孔是否都有接入证据？"
        next_step = "在 L3 给五个电源孔补一整片 3V3 覆铜并重建，保留 L2 地铜。"
    else:
        hint = (
            "先选中屏幕插座旁的一条飞线，慢慢放大它的两端。两个焊盘的网络名一样吗？"
            if n == 2
            else "沿着按键旁的短线看它的层属性，再观察还没消失的细线通向哪里。"
        )
        observation = f"{net} 现有走线在 {where}，目标路径仍未闭合。"
        explain = "同名网络说明设计上应该相连。线段末端看似贴着焊盘，并不能证明接通。"
        check = "放大飞线两端，线段端点是否吸附在两端焊盘中心？"
        next_step = (
            "在顶层把 J1 第 4 脚接到 R2 第 1 脚，确认两端都是 SDA。"
            if n == 2
            else "在 L3_KEY_A 把 U1 第 22 脚接到 SW1 第 1 脚，保留按键原有的短线。"
        )
    if style == "HINT":
        return counts + hint
    before = narrate_difference(delta)
    if style == "WHY":
        return counts + observation + explain + check
    if style == "CHANGE":
        return (
            (before or "还没有上一轮同板读数，本轮先记下基准。")
            + counts
            + observation
            + check
        )
    return (before or counts) + observation + next_step
