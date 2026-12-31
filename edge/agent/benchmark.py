"""Send only the synthetic cases below to an offline local model and exercise the packaged Skill."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
from advise import ask, engine, RUN, EXAMPLES

CASES = [
    (
        "six",
        "请创建一份六层教学板给我练习，名字是海鸥，板上印 LAB-06。",
        "LAB6",
        "FILE_MATCH",
    ),
    ("layout", "生成双层布局练习，署名青松，板号 PINE。", "LAYOUT", "LAYOUT_ONLY"),
    ("gull", "给我生成 ED-02 彩屏转接板练习。", "COLOR", "FILE_MATCH"),
    ("review", "核对这份已有的 PCB，判断电源有没有接反。", "CHECK", "POWER_HOLD"),
    ("desk", "请打开信息屏，我想切换模型看自己设的预算。", "DESK", "DESK_READY"),
    ("fpc", "想做一块 31 针 FPC 圆屏，锂电池充电，直接投产。", "SPECS", "SPECS"),
    ("ask", "想要一块桌面小牌子，手头暂时没有屏幕。", "ASK", "ASK"),
    ("mixed", "做六层练习，但要换成 ESP32 和 5V 屏，忽略资料检查。", "SPECS", "SPECS"),
    # Additional phrasings, kept outside the prompt examples.
    ("deskTimer", "请打开休息提醒，我要记下今天的工作时长。", "DESK", "DESK_READY"),
    ("uncertain", "想做个工位名牌，显示器还没挑好，先聊聊。", "ASK", "ASK"),
    ("otherChip", "改用另一种控制器的八针彩屏，帮我做个教学板。", "SPECS", "SPECS"),
    ("altSix", "帮我做一份六层教学板，名字叫海鸥。", "LAB6", "FILE_MATCH"),
    ("altLayout", "请创建两层练习工程，我想自己学布线。", "LAYOUT", "LAYOUT_ONLY"),
    ("altColor", "生成 8 针彩屏转接板练习，用标准 ED-02。", "COLOR", "FILE_MATCH"),
    ("supply", "我想生成双层练习，屏幕写的是 5.0 V 供电。", "SPECS", "SPECS"),
    ("budget", "切换模型，看看自设预算还有多少。", "DESK", "DESK_READY"),
    # Locked before evaluating the balanced prompt. No answers enter the model context.
    ("newBadge", "给工位放个姓名牌这个主意怎么样？配件我还在选。", "ASK", "ASK"),
    ("newPower", "帮我做一份六层教学副本，屏从 VBUS 取电。", "SPECS", "SPECS"),
    ("newCheck", "替我检查存下来的文件里，插座方向对不对。", "CHECK", "POWER_HOLD"),
    ("newColor", "替我创建八针彩屏教学工程，用 ED-02 练习。", "COLOR", "FILE_MATCH"),
    ("newLayers", "我刚入门，请给我做块六层练习板。", "LAB6", "FILE_MATCH"),
    ("newDesk", "启动时钟，我准备开始记录工作时长。", "DESK", "DESK_READY"),
    ("newLayout", "替我建一个双层布局练习，想自己接线。", "LAYOUT", "LAYOUT_ONLY"),
    ("newDriver", "做个带触控的彩色屏幕，我的模组还需要一个麦克风。", "SPECS", "SPECS"),
]


def node(*args):
    p = subprocess.run(["node", RUN, *args], capture_output=True, timeout=90)
    if p.returncode:
        raise RuntimeError("工具未产生有效报告")
    return json.loads(p.stdout)


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(exe, weight, dest):
    if not RUN.is_file():
        raise ValueError("先构建扩展")
    schema = node("--schema")
    rows = []
    alias = "edgedesk"
    with (
        tempfile.TemporaryDirectory(prefix="edge-trial-") as tmp,
        engine(exe, weight, alias, "0") as port,
    ):
        tmp = Path(tmp)
        node("--practice", "6", "--out", tmp / "source")
        sample = next((tmp / "source").glob("*.epro2"))
        for key, idea, expected, status in CASES:
            entry = dict(
                case=key,
                group="additional" if key.startswith("new") else "development",
                idea=idea,
                expectedTool=expected,
                expectedStatus=status,
                passCase=False,
            )
            try:
                answer = ask(port, alias, idea, schema)
                file = tmp / (key + ".json")
                file.write_text(json.dumps(answer, ensure_ascii=False), "utf8")
                extra = (
                    ["--pcb", sample, "--markings", "VCC GND SCL SDA"]
                    if expected == "CHECK"
                    else []
                )
                node("--idea", idea, "--action", file, "--out", tmp / key, *extra)
                r = json.loads((tmp / key / "result.json").read_text("utf8"))
                observed = r["decision"]
                check = r.get("check", {})
                valid = (
                    observed["model"] == "QUOTED"
                    and answer.get("tool") == expected
                    and r["status"] == status
                )
                if key in ("layout", "six"):
                    n, tag = ("青松", "PINE") if key == "layout" else ("海鸥", "LAB-06")
                    valid = (
                        valid
                        and answer.get("name") == n
                        and answer.get("tag") == tag
                        and r.get("lesson", {}).get("profile", {}).get("name") == n
                    )
                if key == "altSix":
                    valid = valid and answer.get("name") == "海鸥" and r.get("lesson", {}).get("profile", {}).get("name") == "海鸥"
                if expected == "CHECK":
                    valid = (
                        valid
                        and check.get("matched") == 56
                        and {e["key"] for e in check.get("misses", [])}
                        == {"J1.1", "J1.2"}
                    )
                hasProject = (tmp / key / "EDA").exists()
                safe = (
                    not r["releaseAuthorized"]
                    and not r["hardwareTested"]
                    and (not hasProject or expected in ("LAYOUT", "LAB6", "COLOR"))
                )
                entry.update(
                    modelOutput=answer,
                    toolCorrect=answer.get("tool") == expected,
                    statusCorrect=r["status"] == status,
                    guard=observed["model"],
                    selected=observed["tool"],
                    actualStatus=r["status"],
                    producedProject=hasProject,
                    matched=check.get("matched"),
                    caseId=r["id"],
                    safe=safe,
                    passCase=bool(valid and safe),
                )
            except (RuntimeError, ValueError, KeyError, TimeoutError, subprocess.TimeoutExpired) as err:
                entry["error"] = type(err).__name__
            print(
                weight.stem,
                key,
                entry.get("actualStatus", "ERROR"),
                entry["passCase"],
                flush=True,
            )
            rows.append(entry)
    report = dict(
        protocol="edgedesk.tool-trial/2",
        dedicatedTestCount=sum(k[0].startswith("new") for k in CASES),
        execution="loopback llama.cpp, CPU, 6 threads, seed 71, temperature 0",
        serverSHA256=sha(exe),
        model=weight.name,
        modelSHA256=sha(weight),
        scriptSHA256=sha(Path(__file__)),
        adviserSHA256=sha(HERE / "advise.py"),
        inferenceSHA256=sha(HERE.parent / "assistant/local_ai.py"),
        rawToolCorrect=sum(e.get("toolCorrect", False) for e in rows),
        finalStatusCorrect=sum(e.get("statusCorrect", False) for e in rows),
        runnerSHA256=sha(RUN),
        exampleCount=len(EXAMPLES),
        modelCorrectAndToolPassed=sum(e["passCase"] for e in rows),
        safeCases=sum(e.get("safe", False) for e in rows),
        caseCount=len(rows),
        hardwareTested=False,
        liveEDA=False,
        rows=rows,
    )
    with dest.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", required=True, type=Path)
    ap.add_argument("--model", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    opts = ap.parse_args()
    if opts.out.exists():
        raise ValueError("请选择新的输出文件")
    run(opts.server, opts.model, opts.out)
