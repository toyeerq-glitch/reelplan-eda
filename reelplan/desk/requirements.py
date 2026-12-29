"""Small, explicit evidence rules. A part match never proves functionality."""

import re

from .snapshot import brief, finding

# Conservative part-family allowlists. No fuzzy match on a customer's comment.
TIMER = re.compile(r"^(?:NE|SE|NA|LM|SA|LMC|TLC|ICM7|TS|CSS|LTC|MC1|755)?555(?:[A-Z][\w/.+-]*)?$", re.I)
TYPEC = re.compile(r"(?<![A-Z0-9])(?:USB[-_ ]?(?:TYPE[-_ ]?)?C|TYPE[-_ ]?C)(?![A-Z])", re.I)
CHARGER = re.compile(r"^(?:MCP7383[12]|TP405[67]|TP4054|BQ2407[024579]|CN3065|ETA4054|IP5306)"
                     r"(?:$|[A-Z][A-Z0-9/._+-]*$|[-_/])", re.I)
LED = re.compile(r"(^|[_-])(?:LED|LIGHT[-_]?EMITTING)(?:[0-9_-]|$)", re.I)
WANT_TIMER = re.compile(r"(?<![A-Z0-9])(?:NE|TLC|LMC|LM|TS|SA|SE|ICM7|MC1)?555(?!\d)", re.I)
WANT_C = re.compile(r"(?:type|usb)[ \-‐‑–—_]*(?:type[ \-]*)?c(?![a-z])", re.I)
WANT_LIGHT = re.compile(r"呼吸|发光|指示灯|闪烁|(?<![a-z])led(?![a-z])", re.I)
WANT_CHARGE = re.compile(r"充电|锂电池?|电池|li[- ]?ion|battery|charg(?:e|ing)", re.I)
LOCK = re.compile(r"(?<![A-Za-z0-9_.-])([A-Za-z]+[0-9]+[A-Za-z0-9_.-]*)\s*(?:=|＝)\s*"
                  r"([A-Za-z0-9][A-Za-z0-9._+/#-]{0,94})(?![A-Za-z0-9._+/#-])")
BOUNDARY = {"unspecified": "待客户明确", "onboard": "客户要求板载", "external": "允许外置模块"}


def _pick(rows, test):
    return [r for r in rows.values() if r["disposition"] != "exclude" and test(r)]


def _refs(items):
    return [r["ref"] for r in items]


def _labels(items):
    return "、".join(f"{r['ref']} {r['mpn'] or r['footprint'] or r['part']}" for r in items[:5])


def _fact(key, title, detail, records, question="", *, status="seen", topic="requirement",
          owner="跟单", source="客户需求 · 制造表"):
    return finding("need:" + key, "need", status, title, detail, _refs(records),
                   question=question, owner=owner, source=source, topic=topic)


def _ambiguous(line):
    return bool(re.search(r"不|无需|禁止|免装|无须|取消|去掉|移除|排除|除外|不得|避免|严禁|禁用|未装|未定|暂缓|"
                          r"without|\bno\b|\bnot\b|\bor\b|可选|或者|或是|二选一|[或否]", line, re.I))


def requirements(rows, text, boundary="unspecified", evidence=""):
    """Extract a very limited set of checks, preserving all other language for humans."""
    if not isinstance(text, str) or len(text) > 4000:
        raise ValueError("需求应为不超过 4000 字的文本")
    if not isinstance(evidence, str) or len(evidence) > 500:
        raise ValueError("外置交付说明最多 500 字")
    if not isinstance(boundary, str) or boundary not in BOUNDARY:
        raise ValueError("未知的供电交付范围")
    facts, tokens, rest, locks = [], set(), [], {}
    explicit = set()
    lines = re.split(r"[。；;\n，,！!？?]+", text.strip())
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if _ambiguous(line):
            rest.append(line)
            continue
        for ref, part in LOCK.findall(line):
            locks.setdefault(ref, set()).add(part)
        tail = LOCK.sub("", line)
        if "呼吸" in tail:
            tokens.add("breathing")
        if re.search("充电|charg(?:e|ing)", tail, re.I):
            tokens.add("charging")
        if WANT_C.search(tail) or WANT_CHARGE.search(tail):
            for label, term in (("onboard", "板载"), ("external", "外置")):
                if re.search(r"(?:必须|要求|只能|务必)\s*" + term, tail):
                    explicit.add(label)
        for key, regex in [("timer", WANT_TIMER), ("light", WANT_LIGHT), ("typec", WANT_C),
                           ("charge", WANT_CHARGE)]:
            if regex.search(tail):
                tokens.add(key)
                tail = regex.sub("", tail)
        # Never hide a second condition just because one phrase on the same line matched.
        tail = re.sub(r"做一块|请做|设计|实现|单节|供电|支持|要能|采用|需要|配备|电路|锁定|原料号|料号|"
                      r"板载|外置|必须|能用|接口|使用|要求|必须|保留|增加|一块|[的板灯要能需和带用与由有可为及接上电源"
                      r"、：: \t/()+（）：。]+", "", tail)
        if tail:
            rest.append(line)
    if len(locks) > 150:
        raise ValueError("锁定料号最多 150 项")
    for ref, wanted in locks.items():
        row = rows.get(ref)
        names = "、".join(sorted(wanted))
        actual = (row["part"] or "空料号") if row else "未找到该位号"
        success = (len(wanted) == 1 and row and actual in wanted and row["disposition"] == "include")
        status = "seen" if success else "block"
        facts.append(_fact("lock:" + ref, f"{ref} 锁定料号" if success else f"{ref} 锁料需核实",
                           f"需求 {names}，本版 {actual}。" + (" 同一位号存在互斥要求。" if len(wanted) > 1 else ""),
                           [row] if row else [], "" if success else
                           f"请确认 {ref} 的指定料号为 {names} 吗？当前记录为 {actual}，请确认版次与装配范围。",
                           status=status, topic="lock", owner="采购"))
    if "timer" in tokens:
        chips = _pick(rows, lambda r: TIMER.fullmatch(r["mpn"].strip()))
        solid = [r for r in chips if r["disposition"] == "include"
                 and r["in_pcb"] and r["in_sch"] and len(r["pins"]) >= 8]
        facts.append(_fact("timer", "找到 555 定时器" if solid else "555 型号待确认",
                           (_labels(solid) + "。两份网表均有此位号，仅核对型号与脚位记录。") if solid else
                           "尚无同时具备明确型号、可核对引脚和装配记录的 555 候选。",
                           solid or chips, "" if solid else "请给出 555 的型号及对应位号。",
                           status="seen" if solid else "ask", owner="工程", topic="timer"))
    if "light" in tokens:
        lights = _pick(rows, lambda r: LED.search(r["footprint"]))
        detail = (f"LED 封装候选有 {_labels(lights)}。" if lights else "未识别到已知 LED 封装。")
        breathing = "breathing" in tokens
        facts.append(_fact("light", "呼吸效果待实测" if breathing else "灯光效果待实测",
                           detail + " 网表和封装无法证明实际亮度或变化曲线。", lights,
                           "请确认呼吸周期与亮度验收条件，并补充样机记录。" if breathing else
                           "请确认发光验收条件，并补充样机记录。", status="ask", topic="light", owner="测试"))
    if tokens.intersection({"charge", "typec"}):
        has_c = "typec" in tokens
        has_chg = "charging" in tokens
        ports = _pick(rows, lambda r: any(TYPEC.search(r[f]) for f in ("mpn", "footprint", "device")))
        chargers = _pick(rows, lambda r: CHARGER.match(r["mpn"].strip()))
        connectors = _pick(rows, lambda r: re.match("^(J|CN|P)[0-9]", r["ref"], re.I))
        selected = ports + chargers + [r for r in connectors if r not in ports][:5]
        notes = []
        if has_c:
            notes.append(("接口候选 " + _labels(ports)) if ports else "未识别到板上 Type-C 接口")
        if has_chg:
            notes.append(("充电芯片候选 " + _labels(chargers)) if chargers else "未识别到规则覆盖的充电芯片")
        if connectors:
            first = connectors[0]
            pin_text = "、".join(f"{p} 脚 {v or '未命名'}" for p, v in list(first["pins"].items())[:5])
            notes.append(f"{first['ref']} 为 {first['mpn'] or first['footprint']}" +
                         (f"（{pin_text}）" if pin_text else ""))
        missing = (has_c and not ports) or (has_chg and not chargers)
        topic = "charge" if has_chg else "supply"
        problem = ("Type-C 充电" if has_c and has_chg else "Type-C 接口" if has_c else
                   "充电功能" if has_chg else "电池供电")
        if len(explicit) == 1 and boundary == "unspecified":
            boundary = next(iter(explicit))
            notes.append("需求原文明确写有" + ("板载" if boundary == "onboard" else "外置") + "要求")
        if boundary == "onboard":
            topic = "onboard"
            title = f"{problem}缺少板载依据" if missing else f"{problem}需核实连接"
            question = f"请在同版图纸上标出{problem}对应的器件与连接，能提供相关验证记录吗？"
            status = "block" if missing else "ask"
        elif boundary == "external":
            title = "外置模块资料待复核" if evidence.strip() else "外置模块交付物待补齐"
            question = ("请复核模块清单与本版连接关系，并提供可复查的验证记录。" if evidence.strip()
                        else "外置模块、线束和电池由谁提供？请补充配套清单及连接说明。")
            status, topic = "ask", "external"
            notes.append(("人工说明（未验证）" + evidence.strip()) if evidence.strip()
                         else "本板制造表没有证明外置件已随货提供")
        else:
            title = f"{problem}的交付范围待确认"
            question = f"请确认，{problem}必须集成在本板，还是允许使用外置模块？如允许外置，请说明配套清单和供货方。"
            status = "ask"
        if len(explicit) > 1 or (explicit and boundary not in explicit):
            title = "供电交付范围存在冲突"
            topic = "supply"
            question = "需求原文或所选条件存在冲突，能提供最终确认的交付范围吗？"
            notes.append("所选范围或文字中的明确要求互相冲突")
            status = "block"
        notes.append("只检索封装和型号，不能证明充电功能、电池适配或安全性")
        facts.insert(0, _fact("power", title, "。".join(notes) + "。", selected, question,
                              status=status, topic=topic, source="客户需求 · 接口与网表"))
    if rest or not (locks or tokens):
        snippet = brief(" / ".join(rest) or "未输入可核对的需求")
        facts.append(_fact("rest", "保留人工核对项", snippet,
                           [], "请确认未被规则覆盖的要求及其验收方式。", status="ask",
                           topic="requirement", source="客户原话"))
    return facts
