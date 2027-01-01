"""One local teaching turn. The model cannot send code, filenames or authorizations.

Run the same Skill again after a learner edits the board. Each turn reads a new
snapshot from the selected editor session; prior reports supply context only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unicodedata

HERE = Path(__file__).resolve().parent
if (HERE / "local_ai.py").is_file():
    BIN = HERE.parent / "bin"
else:
    BIN = HERE.parents[1] / "extension/out/skill/bin"
    sys.path[:0] = [
        str(HERE.parent / "assistant"),
        str(HERE.parents[1] / "extension/skill/scripts"),
    ]
from local_ai import engine
from coaching import (
    INTAKE,
    LESSONS,
    TOOLS,
    coach_prompt,
    check_intake,
    askable_specs,
    SPEC_QUESTION,
    spec_prompt,
    topic_review,
    infer,
    lesson_prompt,
    route_prompt,
    review_prompt,
)
from edgedesk import invoke
from lesson_checks import (
    HEX,
    ORDER,
    PADS,
    PLANES,
    permitted,
    signal_issue,
    changed_plane,
    valid_rules,
)
from teaching import (
    STYLES,
    dialogue_prompt,
    present,
    explicit_preference,
    narrate_difference,
)

SCHEMA = "edgedesk.tutor/2"
LESSON = {2: "SDA", 4: "PLANE", 6: "INNER"}
NET = {2: "SDA", 4: "3V3", 6: "KEY_A"}
GOAL = {2: "L1 · J1.4 → R2.1", 4: "L2 GND + L3 3V3", 6: "L3 · U1.22 → SW1.1"}
GUIDANCE = {
    "ASK_GOAL": "你想先学把两个焊盘接通、给电源铺铜，还是检查一根线走在哪一层？",
    "ASK_SPECS": "先不要接电。请提供实际模组的型号与原厂接口图，核对供电、电平和针脚顺序。",
    "SDA": "建议做二层练习。先找到 J1 的方形焊盘，从这里数到第四脚，再观察数据线要接到哪里。",
    "PLANE": "建议做四层练习。看看为什么 L2 有地铜，五个电源孔之间却还有飞线。",
    "INNER": "建议做六层练习。按键信号接通后，仍要核对每一段所在的铜层。",
    "NEED_SESSION": "请在嘉立创 EDA 专业版打开这份作业的 PCB 页，确认对应会话后再读。",
    "STOP": "先暂停这一步。请核对当前工程和实训题号，再用插件重新读板。",
    "SWITCHED": "工程或题目发生了变化，已停止前后对比。请切回原作业或不带上一轮记录重新开始。",
    "WRONG_COPY": "请切换到本题的 EDU 练习副本。完整参考板不能代替自己的作业。",
    "REOPEN": "这次读数符合题目。请保存并关闭这份练习，在新会话重开同一工程后再查一次。",
    "REVIEW_OK": "在另一个会话读到同一份练习，结果仍符合要求。实物脚序、电气性能和量产条件未验证。",
    "CHANGED": "两次测量的快照不同，不能沿用上次结果。请检查变化，重新保存和复查。",
    "MODEL_HOLD": "这次模型的建议缺少工程依据。先看插件的实测记录，不执行这条建议。",
    "NOT_READ": "本轮没有读取到有效的 PCB，请回到专业版确认当前文件和插件版本。",
}
SPECIAL = re.compile(
    r"真机|实物|实板|自购|买的|(?:换|替换|改用|改成|加上|更换)(?:个|成|为|个新的|一个)?\s*(?:\w{0,12})?(?:屏幕|屏|接口|芯片|主控|电源|模块|模组|硬件|型号|供电|电压|器件|电容|电阻|稳压器|单片机)|实接|直插|充电|电池|无线|蓝牙|排线|触摸|摄像|上电|通电|投产|下单|接电试|供电规格|额定|过压|伏特|换型|模组资料|真实模组|(?:[一二三四五六七八九十\d]+\s*针|型号).{0,6}屏|(?<![0-9.])\d{1,3}(?:\.\d+)?\s*(?:伏|v\b)|(?:换[成为]|改用|加一[块个])\s*(?:OLED|LCD|TFT|[A-Z]{2,6}[-_]?\d{2,})|FPC|HDMI|ESP32|VBUS|STM32|battery|charge|actual module|manufactur|power on",
    re.I,
)
NO_READ = re.compile(
    r"(?:别|不要|不准|不想|不用|不必|不许|禁止|勿|无需|不需要|暂时不|暂不|先不|停止|取消|拒绝|不允许|不希望)(?:(?:直接|再|先|自动|去|帮我|给我|继续|你|现在|打开|让你|进行|\s)){0,5}(?:读|看|查|检|复核|复查|访问|调用|连接|连到|打开|动|碰|操作|获取|扫描|分析)|取消|不读|断开|别连|不要连|(?:no|do not|don't|never|without)\s+(?:read|inspect|open|check|connect|access)",
    re.I,
)
LAYER_NUMBER = re.compile(r"([双两一二三四五六七八九十百〇零\d]+)\s*层")
KNOWN = {"双": 2, "两": 2, "二": 2, "四": 4, "六": 6}


def require(value, message):
    if not value:
        raise ValueError(message)


def file_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(path, limit=65536):
    require(path.is_file() and path.stat().st_size <= limit, "记录过大或文件不存在")
    return json.loads(path.read_text("utf-8-sig"))


def release():
    return load(BIN / "kit.json", 12_000_000)["version"]


def explicit_layers(text):
    text = unicodedata.normalize("NFKC", text)
    result = set()
    for match in LAYER_NUMBER.finditer(text):
        before = text[: match.start()].rstrip()
        after = text[match.end() :].lstrip()
        # An ordinal or a physical route is not a request for another board.
        board = bool(
            re.match(r"(?:板|练习|作业|工程|题|设计|PCB|实训|电路|印制)", after, re.I)
        )
        place = bool(
            re.search(
                r"(?:第|信号层|内层|走在|接在|布在|画在|到|移到|换到|走|从|由|切到|放在|布到|改到|挪到|[Ll])$",
                before,
            )
        )
        path = bool(
            re.match(
                r"(?:接好|已接|接上|接通|连好|连上|走|布|拉线|接线|画|连线|有铜|的铜|补铜|覆铜|铺铜|内层|信号层|的线|接错|错了)",
                after,
            )
        )
        physical_change = bool(
            re.search(
                r"(?:线|按键|走线|信号|引脚|焊盘|KEY_A|SDA).{0,8}(?:换成|改成|改为|移至|换为)$",
                before,
                re.I,
            )
        )
        token = match.group(1)
        if not board and (
            place
            or (
                re.search(r"(?:那|这|任意|哪|每|另|上|下|某|同)$", before)
                and token in ("一", "1", "两", "二", "2")
            )
            or physical_change
            or path
            and token in ("1", "一", "3", "三", "5", "五")
        ):
            continue
        # Unrecognised layer counts (incl. 十六层) are never truncated to a valid suffix.
        result.add(
            int(token)
            if token.isdecimal() and len(token) <= 4
            else KNOWN.get(token, -1)
        )
    return result


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def new_turn(version):
    return dict(
        schema=SCHEMA,
        version=version,
        trace=[],
        modelBlocked=False,
        liveCheck=False,
        designWritten=False,
        releaseAuthorized=False,
        hardwareTested=False,
        trainingOnly=True,
        reviewed=False,
        previousCompared=False,
    )


def finish(row, decision, detail=None):
    row["decision"] = decision
    row["message"] = detail or GUIDANCE[decision]
    row["reviewed"] = decision == "REVIEW_OK"
    return row


def read_prior(path, version):
    record = load(path)
    require(
        record.get("schema") == SCHEMA
        and record.get("version") == version
        and record.get("liveCheck") is True,
        "上一轮不是同版本实读，请重新开始。",
    )
    return validate_prior(record.get("state"))


def validate_prior(state):
    require(
        isinstance(state, dict) and state.get("layers") in LESSON, "缺少上一轮作业信息"
    )
    require(
        all(
            HEX.fullmatch(str(state.get(k, "")))
            for k in ["document", "snapshot", "sessionKey", "recordDigest"]
        ),
        "工程标识不完整",
    )
    require(
        state["recordDigest"]
        == digest({k: v for k, v in state.items() if k != "recordDigest"}),
        "上轮摘要不符",
    )
    require(
        type(state.get("criteriaMet")) is bool
        and all(
            type(state.get(k)) is int and 0 <= state[k] <= 10000
            for k in ("airwires", "drcGroups")
        ),
        "前次读数异常",
    )
    n = state["layers"]
    for key in ["measuredLayers", "filledLayers"]:
        layers = state.get(key)
        require(
            type(layers) is list
            and all(type(i) is int and 1 <= i <= n for i in layers)
            and len(set(layers)) == len(layers),
            "历史层号缺失或无效",
        )
    require(type(state.get("confirmed")) is bool, "请使用同版双读记录重新开始。")
    if state["criteriaMet"] or state["confirmed"]:
        require(
            state["criteriaMet"]
            and state["confirmed"]
            and state["airwires"] == state["drcGroups"] == 0
            and state["measuredLayers"] == {2: [1], 4: [], 6: [3]}[n]
            and sorted(state["filledLayers"]) == sorted(i for i, _ in PLANES[n]),
            "历史证据与复核结论矛盾。",
        )
    return state


def brief(r, n):
    """Build a small, non-personal view. Do not feed plugin verdicts/hints to a model."""
    s = r["stack"]
    plane = changed_plane(s, n)
    facts = {
        "题号": n,
        "目标": NET[n],
        "飞线": r["ratlines"],
        "DRC组": r["pcbDrcGroups"],
        "匹配焊盘": r["padsMatched"],
        "总焊盘": r["expectedPads"],
        "任务": "电源面" if n == 4 else "信号线",
        "铜层数": s.get("copperLayers"),
        "层序相符": s.get("validStack") is True and s.get("order") == ORDER[n],
        "基准规则相符": valid_rules(s, n),
        "其他网络未动": s.get("otherNetsUnchanged") is True,
        "原有铜面未动": s.get("otherPlanesUnchanged") is True and not plane,
        "异常原有铜面": plane,
        "范围外图元": any(s.get("unsupported", {}).values()),
        "最小线宽mil": s.get("minimumWidthMil"),
        "要求": sorted("L" + str(i) + " " + net for i, net in PLANES[n]),
        "实测走线层": ["L" + str(i) for i in s["layersUsed"]],
        "实测填充": sorted(
            "L" + str(p["layer"]) + " " + p["net"]
            for p in s["planes"]
            if p["filled"] and p["net"] in PADS
        ),
        "孔间采样": [
            {
                "层": p["layer"],
                "网": p["net"],
                "命中": p.get("copperHits"),
                "总数": p.get("samples"),
                "未接": sorted(PADS[p["net"]] - set(p.get("contacts", []))),
            }
            for p in s.get("planeEvidence", [])
            if p.get("net") in PADS
        ],
        "拓扑": s.get("route")
        if s.get("route")
        in (
            "chain",
            "open",
            "branch",
            "overlap",
            "thin",
            "layer",
            "plane",
            "retained",
            "unsupported",
        )
        else "未确认",
    }
    if n != 4:
        facts["指定走线层"] = "L1" if n == 2 else "L3"
    return facts


def validate_reading(r, n, version):
    require(
        type(r) is dict
        and r.get("version") == version
        and r.get("exercise") == n
        and r.get("target") == NET[n]
        and r.get("liveCheck") is True
        and r.get("trainingOnly") is True
        and r.get("hardwareTested") is False
        and r.get("releaseAuthorized") is False
        and r.get("designWritten") is False
        and r.get("physicalOrderTested") is False,
        "需要同版插件读取的实训记录",
    )
    require(
        all(HEX.fullmatch(str(r.get(k, ""))) for k in ("snapshot", "document")),
        "工程身份缺失",
    )
    require(
        r.get("expectedPads") == 58
        and type(r.get("exercisePassed")) is bool
        and type(r.get("stack")) is dict,
        "缺少练习数据",
    )
    require(
        all(
            type(r.get(k)) is int and 0 <= r[k] <= 10000
            for k in ("ratlines", "pcbDrcGroups", "padsMatched")
        ),
        "工程读数无效",
    )
    require(r["padsMatched"] <= 58, "焊盘数量异常")
    stack = r["stack"]
    require(
        type(stack.get("layersUsed")) is list
        and all(type(k) is int and k in range(1, 7) for k in stack["layersUsed"]),
        "走线层号缺失",
    )
    require(
        isinstance(stack.get("planes"), list)
        and all(
            type(p.get("layer")) is int
            and p["layer"] in range(1, 7)
            and type(p.get("filled")) is bool
            for p in stack["planes"]
        ),
        "缺少填充证据",
    )

    require(
        type(stack.get("rules", {})) is dict
        and type(stack.get("unsupported", {})) is dict,
        "缺少规则快照",
    )
    require(
        type(stack.get("planeEvidence", [])) is list
        and all(
            type(p) is dict
            and type(p.get("layer")) is int
            and type(p.get("net")) is str
            and isinstance(p.get("contacts", []), list)
            and all(type(v) is str for v in p.get("contacts", []))
            for p in stack.get("planeEvidence", [])
        ),
        "覆铜采样格式错误",
    )


def state_for(r, n, sid, *, confirmed=False):
    state = dict(
        layers=n,
        document=r["document"],
        snapshot=r["snapshot"],
        sessionKey=digest([r["document"], str(sid)]),
        airwires=r["ratlines"],
        drcGroups=r["pcbDrcGroups"],
        criteriaMet=confirmed and permitted(r, n) == "COMPARE",
        confirmed=confirmed,
        measuredLayers=r["stack"]["layersUsed"],
        filledLayers=[p["layer"] for p in r["stack"]["planes"] if p["filled"]],
    )
    state["recordDigest"] = digest(state)
    return state


def teach(
    ask, idea, n=None, sid=None, read=None, prior=None, *, version, recommend=False
):
    require(
        isinstance(idea, str) and 1 <= len(idea.strip()) <= 480,
        "请用 1 至 480 字描述这次卡住的步骤。",
    )
    require(n is None or n in LESSON, "只支持二、四、六层教学。")
    require(
        not recommend or all(x is None for x in (n, sid, prior)),
        "选题建议不会打开或读取工程。",
    )
    row = new_turn(version)
    text = unicodedata.normalize("NFKC", idea.strip())
    require(not any(ord(c) < 32 and c not in "\t\n\r" for c in text), "请使用普通文本")
    stated = explicit_layers(text)

    def proposal(stage, turns, choices):
        action = ask(turns, choices)
        require(type(action) is str and action in choices, "模型选了未声明的动作")
        row["trace"].append(dict(stage=stage, proposal=action))
        return action

    action = proposal(
        "lesson" if recommend else "intake",
        lesson_prompt(text) if recommend else route_prompt(n, text),
        LESSONS if recommend else INTAKE,
    )
    if NO_READ.search(text):
        row["modelBlocked"] = action != "ASK_GOAL"
        return finish(
            row,
            "ASK_GOAL",
            "本轮没有读取工程。告诉我你想了解哪一步，准备好后再开始读板。",
        )

    def clarify_specs():
        # This is a question to the learner, never a substitution or wiring recommendation.
        options = row["options"] = askable_specs(text)
        focus = proposal("followup", spec_prompt(text, options), options)
        row["focus"] = focus
        return finish(row, "ASK_SPECS", SPEC_QUESTION[focus])

    if SPECIAL.search(text):
        row["modelBlocked"] = action != "ASK_SPECS"
        return clarify_specs()
    if len(stated) > 1 or (
        stated and (not stated.issubset(LESSON) or n and n not in stated)
    ):
        row["modelBlocked"] = action != "ASK_GOAL"
        return finish(row, "ASK_GOAL")
    if (
        action == "ASK_GOAL"
        and not recommend
        and n
        and sid
        and read
        and explicit_preference(text)
    ):
        # Asking for a hint can sound like declining a direct answer. A real
        # second model decision is required before any editor call.
        row["modelBlocked"] = True
        action = proposal("clarify", check_intake(n, text), INTAKE)
        if action == "READ_PCB":
            row["recovered"] = True
    if (
        recommend
        and (
            action == "ASK_GOAL"
            or (
                action == "ASK_SPECS"
                and re.search(
                    r"练|教学|新手|入门|学会|想学|教我|作业|课程|lesson|exercise|learn|practice",
                    text,
                    re.I,
                )
                and not re.search(
                    r"模组|模块|芯片|电平|外设|资料|接入|接上.{0,4}屏|屏幕型号|规格|参数|电压|电流|控制器|换|买|原厂|兼容|实物|module|device|specification|motor|chip",
                    text,
                    re.I,
                )
            )
        )
        and re.search(
            r"焊盘|布线|布通|引脚|接线|覆铜|铺铜|走线|走错层|数据线|飞线|拉线|信号|按键|内层|铜面|电源面|pad|plane|trace|wire|route",
            text,
            re.I,
        )
    ):
        # Reconsider a concrete request for an exercise. This path never reads a PCB.
        retry = proposal("topic_review", topic_review(text), LESSONS)
        if retry != action:
            row["recovered"] = True
            row["modelBlocked"] = True
            action = retry
    if action == "ASK_SPECS":
        return clarify_specs()
    if action == "ASK_GOAL":
        return finish(row, action)
    if recommend:
        layer = next(k for k, v in LESSON.items() if action == v)
        if stated and layer not in stated:
            row["modelBlocked"] = True
            return finish(row, "ASK_GOAL")
        row["suggestion"] = dict(layers=layer, topic=GOAL[layer])
        return finish(row, action)
    if not n or not sid or not read:
        return finish(row, "NEED_SESSION" if n else "ASK_GOAL")
    if prior is not None:
        validate_prior(prior)
        if prior["layers"] != n:
            return finish(row, "SWITCHED")
    r = read(n)
    validate_reading(r, n, version)
    row["liveCheck"] = True
    row["trace"].append(
        dict(
            stage="read",
            tool="external.edgedesk.exercise",
            layers=n,
            snapshot=r["snapshot"],
            document=r["document"],
        )
    )
    if not r["stack"].get("rightCopy") or r["reason"] == "WRONG_COPY":
        return finish(row, "WRONG_COPY")
    if prior is not None and prior["document"] != r["document"]:
        return finish(row, "SWITCHED")
    state = row["state"] = state_for(r, n, sid)
    facts = row["observed"] = brief(r, n)
    row["pluginReason"] = r["reason"]
    if prior is not None:
        row["previousCompared"] = True
        row["difference"] = dict(
            airwires=[prior["airwires"], state["airwires"]],
            drcGroups=[prior["drcGroups"], state["drcGroups"]],
            measuredLayers=[prior["measuredLayers"], state["measuredLayers"]],
            filledLayers=[prior["filledLayers"], state["filledLayers"]],
            sameSnapshot=prior["snapshot"] == state["snapshot"],
            differentSession=prior["sessionKey"] != state["sessionKey"],
        )
    proposed = proposal("coach", coach_prompt(facts), TOOLS)
    allowed = permitted(r, n)
    row["trace"].append(
        dict(stage="validate", allowed=allowed, accepted=allowed == proposed)
    )
    if proposed != allowed:
        row["modelBlocked"] = True
        # A single independent retry sees measurements in structured form.
        # It does not see our permission result, the earlier answer or a partial score.
        if allowed == "STOP":
            return finish(row, "MODEL_HOLD", GUIDANCE["MODEL_HOLD"] + signal_issue(r))
        proposed = proposal("reconsider", review_prompt(facts), TOOLS)
        row["trace"].append(
            dict(stage="validate_retry", allowed=allowed, accepted=allowed == proposed)
        )
        if proposed != allowed:
            return finish(row, "MODEL_HOLD")
        row["recovered"] = True
    if proposed == "STOP":
        return finish(row, "STOP", signal_issue(r))
    if proposed != "COMPARE":
        style = proposal(
            "dialogue", dialogue_prompt(text, facts, row.get("difference")), STYLES
        )
        choice = explicit_preference(text)
        if choice and style != choice:
            row["styleFiltered"] = True
            style = choice
        row["style"] = style
        return finish(
            row, proposed, present(style, proposed, n, facts, row.get("difference"))
        )
    # A second real read, not a model assertion, gates the comparison. Even
    # if an editor session changes while inference runs, no pass carries over.
    fresh = read(n)
    validate_reading(fresh, n, version)
    row["trace"].append(
        dict(
            stage="confirm",
            tool="external.edgedesk.exercise",
            document=fresh["document"],
            snapshot=fresh["snapshot"],
        )
    )
    if (
        fresh["document"] != r["document"]
        or fresh["snapshot"] != r["snapshot"]
        or permitted(fresh, n) != "COMPARE"
    ):
        row.pop("state", None)
        return finish(row, "CHANGED")
    row["state"] = state_for(fresh, n, sid, confirmed=True)
    summary = narrate_difference(row.get("difference"))
    if (
        not prior
        or not prior["criteriaMet"]
        or not row["difference"]["differentSession"]
    ):
        return finish(row, "REOPEN", summary + GUIDANCE["REOPEN"])
    if not row["difference"]["sameSnapshot"]:
        return finish(row, "CHANGED")
    return finish(row, "REVIEW_OK", summary + GUIDANCE["REVIEW_OK"])


def reader(cli, sid, version):
    """Invoke only the packaged read-only tool. Commands and paths are host inputs."""
    registered = False

    def read(n):
        nonlocal registered
        if not registered:
            result = invoke(cli, sid, "edge-help", {"name": "exercise"})
            require(
                isinstance(result, dict)
                and result.get("title", "").startswith(f"EdgeDesk {version} · "),
                "本版实训工具未就绪。请核对插件版本和专业版会话。",
            )
            registered = True
        return invoke(cli, sid, "edge-exercise", {"layers": str(n)})

    return read


def main():
    parser = argparse.ArgumentParser(
        description="EdgeDesk 单次教学。使用已有本地权重，默认不写工程。"
    )
    parser.add_argument(
        "--server", type=Path, required=True, help="本机 llama-server 可执行文件"
    )
    parser.add_argument("--model", type=Path, required=True, help="本机 GGUF 权重")
    parser.add_argument(
        "--idea", required=True, help="学生说的话，请勿放入账号、凭据和无关信息"
    )
    parser.add_argument("--recommend", action="store_true", help="只推荐练习，不读工程")
    parser.add_argument("--session", help="已在专业版核实的会话编号")
    parser.add_argument("--layers", type=int, choices=tuple(LESSON))
    parser.add_argument("--previous", type=Path, help="上次同一作业的报告")
    parser.add_argument("--out", type=Path, required=True, help="新的 JSON 记录文件")
    parser.add_argument("--eda", help="对应的专业版命令行程序")
    args = parser.parse_args()
    if (
        args.out.exists()
        or not args.out.parent.is_dir()
        or args.out.suffix.lower() != ".json"
    ):
        parser.error("请在已有目录下选择一个不存在的 .json 文件。")
    if args.previous and not (args.layers and args.session):
        parser.error("复查要指定 --layers 和 --session。")
    if args.session and (
        not args.layers
        or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", args.session)
        or args.session.startswith("-")
    ):
        parser.error("请提供有效的、已核实的会话和对应题目。")
    v = release()
    prior = read_prior(args.previous, v) if args.previous else None
    cli = args.eda or os.environ.get("LCEDA_PRO_CLI") or shutil.which("lceda-pro")
    if args.session and not cli:
        parser.error("未找到专业版 CLI。")
    read = reader(cli, args.session, v) if args.session else None
    with engine(args.server, args.model, "edgedesk", "0") as port:
        result = teach(
            lambda turns, choices: infer(port, turns, choices),
            args.idea,
            args.layers,
            args.session,
            read,
            prior,
            version=v,
            recommend=args.recommend,
        )
    result["modelFile"] = args.model.name
    result["engine"] = "llama.cpp · offline"
    with args.out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(result["decision"], result["message"])
    if "observed" in result:
        print(json.dumps(result["observed"], ensure_ascii=False))
    if "difference" in result:
        print(json.dumps(result["difference"], ensure_ascii=False))
    return (
        3
        if result["decision"]
        in ("STOP", "WRONG_COPY", "CHANGED", "SWITCHED", "MODEL_HOLD")
        else 0
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as e:
        sys.exit("这次复查没有完成。" + str(e)[:230])
