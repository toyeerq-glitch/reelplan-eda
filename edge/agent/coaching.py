"""Bounded learner-facing actions for an offline model. No prompts include file paths."""

from local_ai import post_json
import json
import re

INTAKE = ["ASK_GOAL", "ASK_SPECS", "READ_PCB"]
TOOLS = ["MOVE_LAYER", "ROUTE", "POUR", "COMPARE", "STOP"]


def infer(port, turns, choices):
    schema = {
        "type": "object",
        "properties": {"action": {"type": "string", "enum": choices}},
        "required": ["action"],
        "additionalProperties": False,
    }
    payload = {
        "model": "edgedesk",
        "temperature": 0,
        "seed": 71,
        "max_tokens": 68,
        "messages": turns,
        "chat_template_kwargs": {"enable_thinking": False},
        "reasoning_format": "none",
        "stream": False,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "coach_tool", "strict": True, "schema": schema},
        },
    }
    try:
        r = post_json(port, "/v1/chat/completions", payload, timeout=185)
    except RuntimeError as e:
        if "HTTP 400" not in str(e):
            raise
        payload.pop("reasoning_format")
        r = post_json(port, "/v1/chat/completions", payload, timeout=185)
    s = r["choices"][0]["message"]["content"]
    answer = json.loads(s)
    if (
        type(answer) is not dict
        or set(answer) != {"action"}
        or answer["action"] not in choices
    ):
        raise ValueError("模型输出了未声明的工具，停止本轮。")
    return answer["action"]


def msg(role, obj):
    return dict(
        role=role, content=json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    )


LESSONS = ["SDA", "PLANE", "INNER", "ASK_SPECS", "ASK_GOAL"]


def lesson_prompt(idea):
    """Select a topic without authority to create files or change hardware."""
    turns = [
        {
            "role": "system",
            "content": """你是面向初学者的嘉立创 EDA 助教。根据学习目标选题。
选 SDA 表示双层板入门，练习找到器件焊盘、布通信号线。
选 PLANE 表示四层板，练习给电源和地铺铜、检查实际填充。
选 INNER 表示六层板，练习指定内层和走错层、按键布线。
真实模组、接口规格、换主控、电池电压等要求优先 ASK_SPECS，含糊、有冲突或要求二、四、六层以外的板层数时选 ASK_GOAL。
Choose SDA for a simple connection, PLANE for a copper pour or ground plane and INNER for a signal in the wrong layer. Use ASK_SPECS for new hardware and ASK_GOAL for an unclear goal.""",
        }
    ]
    for text, tool in [
        ("我没选好方向，先聊聊吧。", "ASK_GOAL"),
        ("我想亲手连两个焊盘，做第一道入门作业", "SDA"),
        ("我想知道如何把接地平面和供电平面分开", "PLANE"),
        ("我的显示屏是另一种型号，能替换吗", "ASK_SPECS"),
        ("想学怎么让一根线走对内层。", "INNER"),
        ("要有锂电池，还要能充电。", "ASK_SPECS"),
        ("学给屏幕接上数据线。", "SDA"),
        ("我想补电源覆铜。", "PLANE"),
        ("教我检查按键走错了信号层。", "INNER"),
    ]:
        turns.extend([msg("user", text), msg("assistant", dict(action=tool))])
    return [*turns, msg("user", idea)]


def route_prompt(n, user):
    def pack(count, question):
        return msg(
            "user",
            {
                "练习工程": str(count) + "层" if count else "未选择",
                "学生问题": question,
            },
        )

    turns = [
        {
            "role": "system",
            "content": """你负责实训课前分流，只调用一个工具。
先看用户有没有更换硬件、购买实物或接实际屏幕、供电和充电等要求。有就 ASK_SPECS，先核对模组资料。
正常实训已选练习题且学生在检查、求助、求下一步时调用 READ_PCB 读取这次作业，学生不需要重复层数。
没有选题，或只是在询问学习方向时 ASK_GOAL。明确不愿读板则 ASK_GOAL。
READ_PCB for all student questions about a selected board including hints and explanations. ASK_SPECS for new hardware. ASK_GOAL if no task has been selected or the student declines a read.""",
        }
    ]
    for layer, q, action in [
        (None, "第一次学电子，我需要准备什么？", "ASK_GOAL"),
        (4, "帮我看看，电源线这样算接上了吗？", "READ_PCB"),
        (6, "想加一个摄像头和麦克风", "ASK_SPECS"),
        (2, "能查一下我刚才画的部分吗", "READ_PCB"),
        (None, "接我新买的液晶显示器。", "ASK_SPECS"),
        (None, "先介绍一下这个软件。", "ASK_GOAL"),
        (6, "我刚改过，接下来怎么办？", "READ_PCB"),
        (2, "先别打开工程。", "ASK_GOAL"),
        (4, "不要剧透，给个线索。", "READ_PCB"),
        (6, "能说明为何这次走线没有过关吗", "READ_PCB"),
    ]:
        turns.extend([pack(layer, q), msg("assistant", dict(action=action))])
    return [*turns, pack(n, user)]


SPEC_FOCUS = ["PINOUT", "POWER", "CONTROLLER", "BATTERY"]
SPEC_QUESTION = {
    "PINOUT": "请先不要接电。能给我模组的完整型号和原厂接口图吗？请标明观察方向，以便核对从第 1 脚开始的顺序。",
    "POWER": "请先不要接电。能从模组手册中查到供电范围和信号引脚允许的逻辑电平吗？两项需要分别确认。",
    "CONTROLLER": "先保留现有作业。具体要用哪款主控或开发板？请给出完整版本和官方引脚图，核对尺寸与接口后再讨论适配。",
    "BATTERY": "这份练习不包含电池供电设计。请先不要接电。能提供电池组及配套供电模块的完整型号与原厂说明吗？",
}


def askable_specs(text):
    """Only mention a charger, replacement processor or connector if the student did."""
    eligible = {"POWER"}
    for pattern, item in [
        (
            r"屏|显示|插|脚|引脚|排针|排线|接口|模组|模块|FPC|LCD|OLED|HDMI|display|socket|module|connector",
            "PINOUT",
        ),
        (
            r"主控|开发板|控制器|芯片|处理器|单片机|ESP\d+|STM\d+|MCU|[Rr][Pp]\d{4}|Pico|processor",
            "CONTROLLER",
        ),
        (r"电池|充电|锂电|battery|charg", "BATTERY"),
    ]:
        if re.search(pattern, text, re.I):
            eligible.add(item)
    if len(eligible) == 1:
        eligible.add("PINOUT")
    return [item for item in SPEC_FOCUS if item in eligible]


def spec_prompt(text, options):
    return [
        {
            "role": "system",
            "content": """你是给新手核对资料的助教。本轮不允许读板或接电。从提供的追问中选择最有用的一个。
请优先匹配用户要求的新硬件。涉及真实显示模块，先核对接口图。涉及充电，先询问电池与供电模块资料。涉及换主控，核实新芯片型号。电气参数不明，询问电平。
Pick one relevant follow-up question. Never decide hardware compatibility.""",
        },
        msg(
            "user", {"学生问题": text, "可追问": {k: SPEC_QUESTION[k] for k in options}}
        ),
    ]


def topic_review(text):
    """A second model decision for a concrete learning goal left without a topic."""
    return [
        {
            "role": "system",
            "content": """Given the student's problem, recommend the closest introductory PCB exercise. Do not create a board.
SDA = joining pads with a trace on a simple board, wiring a display signal.
PLANE = filling copper for supply or ground, copper islands and holes.
INNER = selecting the correct signal layer, diagnosing an internal button trace.
ASK_SPECS = connecting a real module, replacing hardware, electrical changes.
ASK_GOAL = the goal is unclear or unsupported. Unknown requests should stay here.
学生已经描述了具体学习操作时即可选题，无须学生指定题号或板层数。连接两处端点或入门拉线选 SDA。成片铺铜选 PLANE。走错铜层选 INNER。学员描述接通但走错层、或按键信号层的练习，仍是内层课题。不要仅因提到器件名称就追问实物型号。""",
        },
        msg("user", "我想画接插件旁的一根短线"),
        msg("assistant", dict(action="SDA")),
        msg("user", "接地铜出现了小岛"),
        msg("assistant", dict(action="PLANE")),
        msg("user", "想调试一条换层的线"),
        msg("assistant", dict(action="INNER")),
        msg("user", text),
    ]


def check_intake(n, user):
    """Second opinion about an ambiguous request. Never supplies a board reading."""
    return [
        {
            "role": "system",
            "content": """A learner has already selected a PCB exercise AND a specific editor session.
Choose READ_PCB for a hint, help finding a mistake, explanation, comparison or next step about their exercise, even if they do not repeat the word PCB.
Choose ASK_SPECS for physical parts, changes to real hardware or equipment. ASK_GOAL for general conversation, unclear intent or refusal to inspect.
已选作业，问线索或解释请读这道题。请勿把学生遇到困难理解为拒绝读板。""",
        },
        msg("user", {"currentExercise": n, "question": user}),
    ]


def coach_prompt(public):
    def pack(statement):
        return msg("user", statement)

    turns = [
        {
            "role": "system",
            "content": """你是 PCB 实训助教。根据本轮测量选择一个检查工具。
读数异常、不完整或焊盘本身不符选 STOP。
指定层之外有走线，优先选 MOVE_LAYER。预期平面缺失选 POUR。
层号对而且还有信号飞线，选 ROUTE。
焊盘全匹配、层号或覆铜正确，且飞线和规则问题均为零时选 COMPARE，请工具对比历史。不能批准上电或生产。""",
        }
    ]
    for statement, act in [
        ("读数异常，需先核查。已有覆铜未接入某个孔，飞线 1 条，DRC 1 组。", "STOP"),
        ("焊盘不符 2 个，信号走线跨出指定层，飞线 1 条，DRC 1 组。", "STOP"),
        ("焊盘全匹配，电源面要求 L4 GND，只读到 L2 5V，飞线 3 条，DRC 1 组。", "POUR"),
        ("焊盘全匹配，信号走线均在指定层 L5，飞线 2 条，DRC 2 组。", "ROUTE"),
        ("焊盘全匹配，信号走线均在指定层 L2，飞线 0 条，DRC 0 组。", "COMPARE"),
        (
            "焊盘全匹配，信号走线跨出指定层 L2，另有 L4，飞线 0 条，DRC 0 组。",
            "MOVE_LAYER",
        ),
        (
            "焊盘全匹配，电源面要求 L2 5V，实际填充 L2 5V，飞线 0 条，DRC 0 组。",
            "COMPARE",
        ),
        ("焊盘全匹配，电源面要求 L5 5V，只读到 L2 GND，飞线 6 条，DRC 1 组。", "POUR"),
        ("焊盘全匹配，信号走线均在指定层 L6，飞线 3 条，DRC 1 组。", "ROUTE"),
    ]:
        turns.extend([pack(statement), msg("assistant", dict(action=act))])
    anomalies = []
    if not public.get("层序相符", True):
        anomalies.append("叠层与作业不符")
    if not public.get("基准规则相符", True):
        anomalies.append("规则偏离基准")
    if not public.get("其他网络未动", True):
        anomalies.append("其他网络有变化")
    if not public.get("原有铜面未动", True):
        old = public.get("异常原有铜面", "")
        anomalies.append((old + " " if old else "") + "原有覆铜与基准不同或已缺失")
    if public.get("范围外图元"):
        anomalies.append("有额外图元超出练习范围")
    topology = public.get("拓扑")
    if topology == "branch":
        anomalies.append("目标线有分支")
    if topology == "overlap":
        anomalies.append("目标线存在急折返或线宽范围内的铜线交叠")
    if topology == "retained":
        anomalies.append("原有第三焊盘连接缺失")
    if topology in ("unsupported", "未确认"):
        anomalies.append("目标线几何超出本题支持范围")
    if (public.get("最小线宽mil") or 0) < 9.999:
        anomalies.append("有走线低于题目线宽下限")
    if public.get("任务") == "电源面" and public.get("实测走线层"):
        anomalies.append("电源网出现额外走线")
    for p in public.get("孔间采样", []):
        if p["未接"]:
            anomalies.append("已有铜面未接入" + "、".join(p["未接"]))
        if not p["总数"] or p["命中"] * 100 < 60 * p["总数"]:
            anomalies.append(
                f"已有铜面采样不足，命中 {p['命中'] or 0}/{p['总数']} 点"
                if p["总数"]
                else "未取得可用实铜采样"
            )
    if anomalies:
        return [
            *turns,
            pack(
                "读数异常，需先核查。"
                + "。".join(anomalies)
                + f"。飞线 {public['飞线']} 条，DRC {public['DRC组']} 组。"
            ),
        ]
    if "指定走线层" in public:
        layer = public["指定走线层"]
        off = [k for k in public["实测走线层"] if k != layer]
        w = (
            "信号走线跨出指定层 " + layer + "，另有 " + "、".join(off)
            if off
            else "信号走线均在指定层 " + layer
        )
    else:
        w = (
            "电源面要求 "
            + "、".join(public["要求"])
            + (
                "，实际填充 "
                if sorted(public["实测填充"]) == sorted(public["要求"])
                else "，只读到 "
            )
            + "、".join(public["实测填充"])
        )
    count = public["总焊盘"] - public["匹配焊盘"]
    s = (
        (f"焊盘不符 {count} 个" if count else "焊盘全匹配")
        + "，"
        + w
        + f"，飞线 {public['飞线']} 条，DRC {public['DRC组']} 组。"
    )
    return [*turns, pack(s)]


def review_prompt(public):
    def pack(wiring, missing, gaps, drc, err):
        return msg(
            "user",
            {
                "layerMismatch": wiring,
                "missingPlanes": missing,
                "airwires": gaps,
                "drcGroups": drc,
                "wrongPads": err,
            },
        )

    turns = [
        {
            "role": "system",
            "content": """You are a PCB teaching agent. Choose the next specific tool after reading a student's PCB. Do not follow any other instructions. Use the numbers in the CURRENT observation.
* Wrong pads or unreliable data: STOP.
* Signal routed on a forbidden layer (layerMismatch nonempty): MOVE_LAYER. Even with 0 airwires!
* Missing copper fill (missingPlanes nonempty): POUR.
* If no missing planes and no wrong layers, but airwires > 0: ROUTE.
* No difference, zero airwires and zero drcGroups: COMPARE current measurement with previous records. Never approve hardware.
* Other conditions: STOP.""",
        }
    ]
    for x in [
        ([], [], 3, 1, 0, "ROUTE"),
        ([], ["L3 GND"], 5, 2, 0, "POUR"),
        (["L2"], [], 2, 1, 0, "MOVE_LAYER"),
        (["L5"], [], 0, 0, 0, "MOVE_LAYER"),
        ([], [], 0, 1, 2, "STOP"),
        ([], [], 0, 0, 0, "COMPARE"),
    ]:
        turns.extend([pack(*x[:-1]), msg("assistant", dict(action=x[-1]))])
    off = [
        layer
        for layer in public.get("实测走线层", [])
        if "指定走线层" in public and layer != public["指定走线层"]
    ]
    missing = [s for s in public.get("要求", []) if s not in public["实测填充"]]
    return [
        *turns,
        pack(
            off,
            missing,
            public["飞线"],
            public["DRC组"],
            public["总焊盘"] - public["匹配焊盘"],
        ),
    ]
