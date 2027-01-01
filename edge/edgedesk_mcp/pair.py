"""Interactive local choice. No programmatic picking or listing via MCP."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unicodedata

from lesson_bridge import DEFAULT_PAIR, GOALS, SID, save_pair


def visible(items):
    return [x for x in items if isinstance(x, dict)
            and x.get("status") == "alive" and x.get("headless") is False
            and isinstance(x.get("sessionId"), str) and SID.fullmatch(x["sessionId"])]


def title(row):
    label = row.get("title") or Path(row.get("path") or "").name or "未命名窗口"
    return "".join(c for c in str(label) if unicodedata.category(c)[0] != "C")[:80]


def choose(cli, binding, ask=input):
    p = subprocess.run([str(cli), "session", "list"], capture_output=True,
                       check=True, timeout=25)
    response = json.loads(p.stdout.decode("utf-8-sig"))
    if not response.get("ok"):
        raise ValueError()
    items = visible(response["value"])
    if not items:
        print("没有可见的练习窗口。请先在专业版打开 EDU 作业，切到 PCB 页。")
        return 1
    print("以下为本机专业版窗口。请选择自己的 EDU 副本，勿选择生产工程。")
    for i, row in enumerate(items, 1):
        print(f"{i}. {title(row)}  [{row['sessionId'][:8]}]")
    answer = ask("输入窗口序号，回车取消 > ").strip()
    if answer not in {str(i) for i in range(1, len(items) + 1)}:
        print("已取消，保留原配对。")
        return 1
    sid = items[int(answer) - 1]["sessionId"]
    answer = ask("允许读取该练习一小时，请输入作业层数 2 / 4 / 6，回车取消 > ").strip()
    if answer not in {str(n) for n in GOALS}:
        print("已取消，保留原配对。")
        return 1
    save_pair(binding, cli, sid, int(answer))
    print(f"已配对 EDU-0{answer}。保存并重开后，重新运行配对再让同一助教复查。")
    return 0


def main():
    parser = argparse.ArgumentParser(description="在本机选择 EdgeDesk 练习副本")
    parser.add_argument("--eda", type=Path, default=shutil.which("lceda-pro"))
    parser.add_argument("--binding", type=Path, default=DEFAULT_PAIR)
    parser.add_argument("--disconnect", action="store_true")
    args = parser.parse_args()
    if args.disconnect:
        if args.binding != DEFAULT_PAIR:
            parser.error("仅可直接解除默认配对。")
        DEFAULT_PAIR.unlink(missing_ok=True)
        print("已解除本机默认配对。")
        return 0
    if not args.eda or not Path(args.eda).is_file():
        print("未找到专业版 CLI，请使用 --eda 指定 lceda-pro 的绝对路径。")
        return 1
    try:
        return choose(args.eda, args.binding)
    except (Exception, KeyboardInterrupt):
        print("未建立新配对。请检查窗口、题号、插件版本和 CLI 连接，必要时先解除旧配对。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
