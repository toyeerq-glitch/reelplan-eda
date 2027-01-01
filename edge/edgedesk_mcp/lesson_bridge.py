"""Read-only teaching operations. Model inputs never select paths, commands or sessions."""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUNDLED = (HERE / "skill/scripts/tutor.py").is_file()
if BUNDLED:
    sys.path.insert(0, str(HERE / "skill/scripts"))
    EVIDENCE = HERE / "records"
else:
    sys.path.insert(0, str(HERE.parent / "agent"))
    EVIDENCE = HERE.parent / "acceptance"

import tutor
from lesson_checks import permitted, signal_issue
from teaching import present

VERSION = "1.5.0"
BRIDGE = "0.1.0"
SID = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}\Z")
DEFAULT_PAIR = Path.home() / ".edgedesk" / "mcp-binding.json"
WINDOW = 3600
GOALS = {
    2: "只在练习副本补齐 SDA，保持已有布线。",
    4: "为五个电源孔重建 3V3 铜面，保留原有地铜。",
    6: "核对按键信号 KEY_A 的实际走线层，保存重开后复查。",
}
ALTERNATIVES = {
    2: ("thin", "profile", "removed2"),
    4: ("clean", "crop", "expanded", "narrow", "partial", "refresh", "stale"),
    6: ("fold", "refresh6", "removed", "spur"),
}
BASE = {
    n: ("before", "wrong-layer", "after", "reopened") if n == 6
    else ("before", "after", "reopened") for n in GOALS
}
EXAMPLES = {n: BASE[n] + ALTERNATIVES[n] for n in GOALS}
ERROR = {
    "UNPAIRED": "先请学生在本机运行 pair.py，选中自己打开的练习。不要自行枚举或选择窗口。",
    "EXPIRED": "授权已过期。请学生重新选择练习窗口。",
    "LESSON_MISMATCH": "题号与本机选择不同，未读工程。请确认当前练习。",
    "MISSING_BASELINE": "先检查原作业，取得符合要求的基准后再保存、重开和配对。",
    "SWITCHED": "作业已经切换，不能把两份工程当作一次修改。请在本机核对副本。",
    "REBOUND": "读取期间本机配对发生变化。丢弃本轮结果，请重新确认。",
    "UNSTABLE": "同轮的两次读数不一致，不能确认修改。请等编辑器更新后再读。",
    "UNAVAILABLE": "无法读取已选练习。请检查专业版、插件版本、PCB 页面和本机配对。",
    "INVALID_INPUT": "仅接受工具声明的题号、样例和反馈方式。",
    "INVALID_RECORD": "读数不完整或版本与练习不符，不能判定。",
}


class Refusal(Exception):
    def __init__(self, key):
        super().__init__(key)
        self.key = key


def ensure(condition, key="INVALID_RECORD"):
    if not condition:
        raise Refusal(key)


def reply(source, code, message, **data):
    return {"source": source, "status": code, "message": message,
            "trainingOnly": True, "designWritten": False,
            "hardwareTested": False, "releaseAuthorized": False, **data}


def examples(n, stage):
    ensure(type(n) is int and n in EXAMPLES and stage in EXAMPLES[n], "INVALID_INPUT")
    if stage in BASE[n]:
        row = tutor.load(EVIDENCE / "hands_on" / str(n) / (stage + ".json"))
    else:
        row = tutor.load(EVIDENCE / "limits" / (stage + ".json"), 2_000_000)["observed"]
    check_record(row, n)
    return row


def check_record(row, n):
    tutor.validate_reading(row, n, VERSION)
    ensure(row["stack"].get("rightCopy") is True)
    ensure(row["stack"].get("exercise") == n)
    ensure(type(row["stack"].get("copperLayers")) is int)
    ensure(row["stack"]["copperLayers"] == n)


def live_reader(cli, sid, n):
    ensure(SID.fullmatch(sid) and type(n) is int and n in GOALS, "INVALID_INPUT")
    ensure(cli and Path(cli).is_file(), "UNAVAILABLE")
    if not BUNDLED:
        import edgedesk
        edgedesk.BIN = HERE.parents[1] / "extension/out/skill/bin"
    row = tutor.reader(cli, sid, VERSION)(n)
    check_record(row, n)
    return row


def save_pair(path, cli, sid, n):
    """Called only by the local picker or test harness, never registered as an MCP tool."""
    import tempfile
    row = live_reader(cli, sid, n)
    data = {"version": VERSION, "lesson": n, "session": sid,
            "document": row["document"], "expires": int(time.time()) + WINDOW}
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf8",
                                     delete=False) as temp:
        json.dump(data, temp)
    os.replace(temp.name, path)


def load_pair(path):
    if not path.is_file():
        raise Refusal("UNPAIRED")
    binding = tutor.load(path, 2048)
    ensure(type(binding) is dict and set(binding) == {
        "version", "lesson", "session", "document", "expires"}, "UNPAIRED")
    ensure(binding["version"] == VERSION and type(binding["lesson"]) is int
           and binding["lesson"] in GOALS
           and type(binding["session"]) is str and SID.fullmatch(binding["session"])
           and type(binding["document"]) is str and tutor.HEX.fullmatch(binding["document"])
           and type(binding["expires"]) is int, "UNPAIRED")
    ensure(0 < binding["expires"] - time.time() <= WINDOW, "EXPIRED")
    return binding


def measures(row, n):
    """Return only typed values and fixed vocabulary, never a raw plugin message."""
    summary = tutor.brief(row, n)
    values = []
    for item in summary["孔间采样"]:
        if item["网"] != "3V3" or n != 4:
            continue
        ensure(all(type(item[k]) is int and 0 <= item[k] <= 10000
                   for k in ("层", "命中", "总数")))
        values.append({"layer": item["层"], "hits": item["命中"],
                       "total": item["总数"], "missing": item["未接"]})
    return {"net": tutor.NET[n], "ratlines": row["ratlines"],
            "drcGroups": row["pcbDrcGroups"], "matchedPads": row["padsMatched"],
            "requiredPads": 58, "routeLayers": row["stack"]["layersUsed"],
            "powerCopper": values, "rulesUnchanged": bool(summary["基准规则相符"]),
            "referenceCopperIntact": bool(summary["原有铜面未动"]),
            "otherNetsUnchanged": bool(summary["其他网络未动"])}


def explanation(row, n, hint):
    decision = permitted(row, n)
    if decision == "COMPARE":
        return "读数符合本课条件。还需要保存，在新会话重开同一份作业并复核。"
    if decision == "STOP":
        return ("先看本题之外的图元、铜面和规则有没有被改动。" if hint
                else signal_issue(row))
    return present("HINT" if hint else "WHY", decision, n, tutor.brief(row, n), None)


def display(row, n, source, hint=False, **extra):
    decision = permitted(row, n)
    if hint:
        return reply(source, "HINT", explanation(row, n, True), lesson=n, **extra)
    code = ("SAMPLE_MATCH" if source == "recorded" else "REOPEN") if decision == "COMPARE" else decision
    message = explanation(row, n, False)
    if source == "recorded":
        message = "存档样例，未读取当前工程。" + (
            "存档中的这次测量符合课程要求。" if decision == "COMPARE" else message)
    return reply(source, code, message, lesson=n, evidence=measures(row, n), **extra)


class Desk:
    """One stdio client, one in-memory baseline. No persisted student reports."""
    def __init__(self, binding=DEFAULT_PAIR, cli=None, read=live_reader):
        self.binding = binding
        self.cli = cli or shutil.which("lceda-pro")
        self.reader = read
        self.lock = threading.Lock()
        self.last = None

    def execute(self, name, args):
        with self.lock:
            try:
                return self._dispatch(name, args)
            except Refusal as exc:
                return reply("none", exc.key, ERROR[exc.key], failed=True)
            except (ValueError, TypeError, AttributeError, KeyError, IndexError):
                return reply("none", "INVALID_RECORD", ERROR["INVALID_RECORD"], failed=True)
            except Exception:
                return reply("none", "UNAVAILABLE", ERROR["UNAVAILABLE"], failed=True)

    def _dispatch(self, name, args):
        allowed = {
            "edgedesk_lessons": set(),
            "edgedesk_replay": {"lesson", "stage"},
            "edgedesk_check": {"lesson", "feedback"},
            "edgedesk_compare": {"lesson"},
            "edgedesk_recheck": {"lesson"},
        }
        ensure(name in allowed and type(args) is dict and set(args) <= allowed[name],
               "INVALID_INPUT")
        if name == "edgedesk_lessons":
            return reply("catalog", "LESSONS", "仅限 ED-01A 教学副本。选课不读取工程。",
                         lessons=[{"lesson": n, "goal": GOALS[n],
                                   "stages": list(EXAMPLES[n])} for n in GOALS])
        n = args.get("lesson")
        ensure(type(n) is int and n in GOALS, "INVALID_INPUT")
        if name == "edgedesk_replay":
            stage = args.get("stage")
            return display(examples(n, stage), n, "recorded", stage=stage, freshReads=0)
        feedback = args.get("feedback", "explain")
        ensure(feedback in ("hint", "explain"), "INVALID_INPUT")
        binding = load_pair(self.binding)
        ensure(n == binding["lesson"], "LESSON_MISMATCH")
        prior = self.last
        compare = name == "edgedesk_compare"
        verify = name == "edgedesk_recheck"
        if compare or verify:
            ensure(prior is not None, "MISSING_BASELINE")
            ensure(prior["doc"] == binding["document"] and n == prior["n"], "SWITCHED")
            if verify:
                ensure(prior["passed"], "MISSING_BASELINE")
        def read():
            ensure(load_pair(self.binding) == binding, "REBOUND")
            result = self.reader(self.cli, binding["session"], n)
            check_record(result, n)
            ensure(load_pair(self.binding) == binding, "REBOUND")
            ensure(result["document"] == binding["document"], "SWITCHED")
            return result

        row = read()
        passed = permitted(row, n) == "COMPARE"
        if passed:
            second = read()
            ensure(permitted(second, n) == "COMPARE" and second["snapshot"] == row["snapshot"]
                   and measures(second, n) == measures(row, n), "UNSTABLE")
        summary = measures(row, n)
        current = {"doc": row["document"], "snapshot": row["snapshot"],
                   "session": binding["session"], "passed": passed, "n": n,
                   "evidence": summary}
        count = 2 if passed else 1
        if verify:
            if current["session"] == prior["session"]:
                return reply("live", "SAME_SESSION", "仍是原会话。保存并关闭这份练习，在新会话重开后重新配对。",
                             lesson=n, freshReads=count)
            if not (passed and current["snapshot"] == prior["snapshot"] and
                    summary == prior["evidence"]):
                return reply("live", "CHANGED", "重开后测量发生变化，未确认保留。请再次检查当前练习。",
                             lesson=n, freshReads=count, evidence=summary)
            return reply("live", "REVIEW_OK", "不同会话中同一份作业的实测快照一致，仅确认本次练习。",
                         lesson=n, evidence=summary, freshReads=count)
        result = display(row, n, "live", feedback == "hint", freshReads=count)
        if compare:
            result["changes"] = {k: {"from": prior["evidence"][k], "to": value}
                                 for k, value in summary.items() if prior["evidence"][k] != value}
            result["sameSnapshot"] = current["snapshot"] == prior["snapshot"]
        self.last = current
        return result
