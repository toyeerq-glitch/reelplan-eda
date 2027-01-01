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
    infer,
    lesson_prompt,
    route_prompt,
    review_prompt,
)
from edgedesk import invoke

SCHEMA = "edgedesk.tutor/1"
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
    "REVIEW_OK": "重开的同一份练习仍符合要求。软件练习已复核，实物脚序、电气性能和量产条件未验证。",
    "CHANGED": "重开后测量快照不同，不能沿用上次结果。请检查变化，重新保存和复查。",
    "MODEL_HOLD": "这次模型的建议缺少工程依据。先看插件的实测记录，不执行这条建议。",
    "NOT_READ": "本轮没有读取到有效的 PCB，请回到专业版确认当前文件和插件版本。",
}
SPECIAL = re.compile(
    r"真机|实物|实板|自购|买的|换(?:个|成|为|屏|接口|芯片|主控)|实接|直插|充电|电池|无线|蓝牙|排线|触摸|摄像|上电|通电|投产|下单|接电试|额定|电压|伏特|换型|改用|模组资料|真实模组|(?:\d+\s*针|型号).{0,6}屏|(?:5|9|12|24)(?:\.0)?\s*(?:伏|v\b)|FPC|HDMI|ESP32|VBUS|STM32|battery|charge|actual module|manufactur|power on",
    re.I,
)
NO_READ = re.compile(
    r"别读|不要读|不用读|不要检查|不用检查|先不查|不许读|取消|no read|do not read|don.t read",
    re.I,
)
HEX = re.compile(r"[a-f0-9]{64}\Z")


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
    nums = {"双": 2, "两": 2, "二": 2, "四": 4, "六": 6}
    return {
        nums[t] if t in nums else int(t)
        for t in re.findall(r"([双两二四六]|\d{1,4})\s*层", text)
    }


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
    return state


def brief(r, n):
    """Build a small, non-personal view. Do not feed plugin verdicts/hints to a model."""
    s = r["stack"]
    facts = {
        "题号": n,
        "目标": NET[n],
        "飞线": r["ratlines"],
        "DRC组": r["pcbDrcGroups"],
        "匹配焊盘": r["padsMatched"],
        "总焊盘": r["expectedPads"],
    }
    if n == 4:
        facts.update(
            任务="电源面",
            要求=["L2 GND", "L3 3V3"],
            实测填充=sorted(
                "L" + str(p["layer"]) + " " + p["net"]
                for p in s["planes"]
                if p["filled"] and p["net"] in ("GND", "3V3")
            ),
        )
    else:
        facts.update(
            任务="信号线",
            指定走线层="L1" if n == 2 else "L3",
            实测走线层=["L" + str(i) for i in s["layersUsed"]],
        )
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


def permitted(r, n):
    """An independent, fail-closed check on the selected action. It never marks a design releasable."""
    s = r["stack"]
    if (
        s.get("rightCopy") is not True
        or s.get("copperLayers") != n
        or s.get("physicalLayers") != n
        or r["padsMatched"] != 58
    ):
        return "STOP"
    target = 1 if n == 2 else 3
    layers = set(s["layersUsed"])
    planes = {(p["layer"], p.get("net")) for p in s["planes"] if p["filled"]}
    expected = {
        2: {(2, "GND")},
        4: {(2, "GND"), (3, "3V3")},
        6: {(2, "GND"), (4, "3V3"), (5, "GND")},
    }[n]
    reason = r.get("reason")
    if (
        reason == "LAYER_HOLD"
        and layers - {target}
        and n != 4
        and not r["exercisePassed"]
    ):
        return "MOVE_LAYER"
    if reason == "WORK_PENDING" and r["ratlines"] > 0 and not r["exercisePassed"]:
        if n == 4 and planes == {(2, "GND")} and not layers:
            return "POUR"
        if n != 4 and not layers - {target} and planes == expected:
            return "ROUTE"
    if (
        reason == "TASK_CHECKED"
        and r["exercisePassed"]
        and r["outcome"] == "PCB_CHECKED"
        and r["ratlines"] == r["pcbDrcGroups"] == 0
        and r.get("issues") == []
        and s.get("notes") == []
        and s.get("ground") is True
        and planes == expected
        and len(s["planes"]) == len(expected)
        and (layers == {target} if n != 4 else not layers)
    ):
        return "COMPARE"
    return "STOP"


def state_for(r, n, sid):
    state = dict(
        layers=n,
        document=r["document"],
        snapshot=r["snapshot"],
        sessionKey=digest([r["document"], str(sid)]),
        airwires=r["ratlines"],
        drcGroups=r["pcbDrcGroups"],
        criteriaMet=permitted(r, n) == "COMPARE",
        measuredLayers=r["stack"]["layersUsed"],
        filledLayers=[p["layer"] for p in r["stack"]["planes"] if p["filled"]],
    )
    state["recordDigest"] = digest(state)
    return state


def tool_message(action, n, facts):
    if action == "MOVE_LAYER":
        where = "、".join(facts["实测走线层"])
        return f"{NET[n]} 实际经过 {where}。本题指定 {facts['指定走线层']}。请只把刚才画错层的那段改回指定层。即使已经连通，也要按本题的分层要求复查。"
    if action == "POUR":
        return "L2 地铜已填充。请在 L3 为五个电源孔补一块 3V3 覆铜并重建。只画边框不能连接电源孔。"
    if action == "ROUTE":
        return (
            "在顶层把 J1 的第 4 脚接到 R2 的第 1 脚，两端都要显示 SDA。"
            if n == 2
            else "在 L3_KEY_A 把 U1 第 22 脚接到 SW1 第 1 脚，保留按键原有的短线。"
        )
    return GUIDANCE.get(action)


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
    if SPECIAL.search(text):
        row["modelBlocked"] = action != "ASK_SPECS"
        return finish(row, "ASK_SPECS")
    if (
        NO_READ.search(text)
        or len(stated) > 1
        or (stated and (not stated.issubset(LESSON) or n and n not in stated))
    ):
        row["modelBlocked"] = action != "ASK_GOAL"
        return finish(row, "ASK_GOAL")
    if action in ("ASK_GOAL", "ASK_SPECS"):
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
            return finish(row, "MODEL_HOLD")
        proposed = proposal("reconsider", review_prompt(facts), TOOLS)
        row["trace"].append(
            dict(stage="validate_retry", allowed=allowed, accepted=allowed == proposed)
        )
        if proposed != allowed:
            return finish(row, "MODEL_HOLD")
        row["recovered"] = True
    if proposed != "COMPARE":
        return finish(row, proposed, tool_message(proposed, n, facts))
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
    if (
        not prior
        or not prior["criteriaMet"]
        or not row["difference"]["differentSession"]
    ):
        return finish(row, "REOPEN")
    if not row["difference"]["sameSnapshot"]:
        return finish(row, "CHANGED")
    return finish(row, "REVIEW_OK")


def reader(cli, sid, version):
    """Invoke only the packaged read-only tool. Commands and paths are host inputs."""
    registered = False

    def read(n):
        nonlocal registered
        if not registered:
            result = invoke(cli, sid, "edge-help", {"name": "exercise"})
            require(
                isinstance(result, dict) and result.get("title", "").startswith(f"EdgeDesk {version} · "),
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
