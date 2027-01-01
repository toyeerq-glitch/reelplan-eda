"""Prepare a bounded, local EdgeDesk workflow through the official CLI. No writes to EDA."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
BIN = HERE / "bin"


def invoke(cli, sid, entry, params):
    result = subprocess.run(
        [
            str(cli),
            "invoke",
            "--session",
            str(sid),
            "--code-file",
            str(BIN / (entry + ".js")),
            "--args",
            json.dumps(params),
            "--timeout",
            "150000",
        ],
        capture_output=True,
        timeout=175,
        check=False,
    )
    try:
        data = json.loads(result.stdout.decode("utf-8-sig"))
    except ValueError:
        raise ValueError("专业版未返回有效 JSON，检查 CLI、会话和应用版本") from None
    if result.returncode or not data.get("ok"):
        raise ValueError(str(data.get("error", "调用失败"))[:320])
    value = data["value"]
    if isinstance(value, dict) and value.get("outcome") == "ERROR":
        raise ValueError(value.get("issue", "API 调用失败"))
    return value


def handoff(path, idea, candidate):
    """Pass text only. Open this new file on the user's machine to complete physical confirmations."""
    template = (BIN / "panel.html").read_text("utf8")
    data = json.dumps({"idea": idea, "candidate": candidate}, ensure_ascii=True)
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    mark = "/*REQUEST*/null"
    if template.count(mark) != 1:
        raise ValueError("面板与脚本版本不一致")
    with path.open("x", encoding="utf8", newline="\n") as f:
        f.write(template.replace(mark, data))
    return str(path.absolute())


def main():
    ap = argparse.ArgumentParser(
        description="EdgeDesk • 在指定官方会话注册和运行工具。仅 panel 可无客户端运行。"
    )
    ap.add_argument(
        "action",
        choices=(
            "plan",
            "panel",
            "open",
            "check",
            "checkScreen",
            "exercise",
            "locate",
            "init",
            "help",
        ),
    )
    ap.add_argument("--session")
    ap.add_argument("--eda")
    ap.add_argument("--idea")
    ap.add_argument(
        "--candidate", type=Path, help="可选的纯文本建议 JSON，不接受硬件参数"
    )
    ap.add_argument("--order", choices=("GV", "VG"))
    ap.add_argument("--markings", help="屏幕正面的四个标记，空格分隔")
    ap.add_argument("--layers", choices=("2", "4", "6"), help="仅限教学副本 exercise")
    ap.add_argument("--snapshot")
    ap.add_argument("--ref")
    ap.add_argument(
        "--name",
        choices=("plan", "check", "checkScreen", "exercise", "locate", "open"),
        default="plan",
    )
    ap.add_argument("--out", type=Path, help="plan 或 panel 可写入新的 HTML 文件")
    a = ap.parse_args()
    cmd = a.action
    payload = {}
    if a.out and cmd not in ("panel", "plan"):
        ap.error("--out 仅供 plan 或 panel 生成新页面")
    if cmd == "exercise":
        if not a.layers or any([a.idea, a.candidate, a.markings, a.order, a.snapshot, a.ref]):
            ap.error("exercise 只接收 --layers 2、4、6 及对应专业版会话。")
        payload = {"layers": a.layers}
    elif a.layers:
        ap.error("--layers 只用于 exercise")
    if cmd in ("plan", "panel", "open"):
        if not a.idea or not 1 <= len(a.idea.strip()) <= 700:
            ap.error("请给出需求原文 --idea")
        payload["idea"] = a.idea
        if a.candidate:
            if a.candidate.stat().st_size > 4096:
                ap.error("候选文件过大")
            s = json.loads(a.candidate.read_text("utf-8-sig"))
            if not isinstance(s, dict) or not all(
                k in ("name", "tag", "a", "b", "icon")
                and isinstance(v, str)
                and len(v) <= 8
                for k, v in s.items()
            ):
                ap.error("候选仅接受 name、tag、a、b、icon 五个短文本字段")
            payload["candidate"] = s
    if cmd in ("check", "locate"):
        if not a.order:
            ap.error("需要本人已确认的 --order GV 或 VG")
        payload["order"] = a.order
    if cmd == "checkScreen":
        if not a.markings or not 1 <= len(a.markings.strip()) <= 90 or a.order:
            ap.error("请单独提供本人抄录的 --markings，不能与 --order 混用")
        payload["markings"] = a.markings
    if cmd == "locate":
        if not a.ref or not a.snapshot:
            ap.error("请用上次 check 给出的 --snapshot 和要定位的 --ref")
        payload.update(ref=a.ref, snapshot=a.snapshot)
    if cmd == "panel":
        if not a.out:
            ap.error("请给出 --out 新页面.html")
        ret = {"status": "PANEL_ONLY", "connected": False, "designWritten": False}
    else:
        if not a.session:
            ap.error("未指定已核实的 --session，不自动选取用户工程")
        cli = a.eda or os.environ.get("LCEDA_PRO_CLI") or shutil.which("lceda-pro")
        if not cli:
            ap.error("未找到 lceda-pro，请指定 --eda")
        registration = invoke(cli, a.session, "register", {}) if cmd not in ("open", "exercise") else None
        if cmd == "help":
            payload = {"name": a.name}
        ret = (
            registration
            if cmd == "init"
            else invoke(cli, a.session, "edge-" + cmd, payload)
        )
    if a.out:
        if a.out.suffix.lower() != ".html":
            ap.error("输出必须是新的 .html")
        ret["localPanel"] = handoff(a.out, a.idea, payload.get("candidate"))
    print(json.dumps(ret, ensure_ascii=False, indent=2))
    return 3 if ret.get("outcome") == "HOLD" or ret.get("next") == "NEED_SPECS" else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        RuntimeError,
        KeyError,
        ValueError,
        OSError,
        subprocess.TimeoutExpired,
    ) as e:
        print("停止 ·", str(e), file=sys.stderr)
        sys.exit(1)
