"""Offline evidence checks for the EdgeDesk entry. No UI, model calls, or uploads."""

import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "extension"
PAGE = ROOT / "docs" / "edgedesk"
TOPIC = "#嘉立创EDA AI生态热身赛"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def text(path):
    return path.read_text(encoding="utf-8")


def verify_sources():
    meta = json.loads(text(EXT / "extension.json"))
    version = meta["version"]
    binary = PAGE / f"EdgeDesk-{version}.eext"
    with zipfile.ZipFile(binary) as package:
        need(package.testzip() is None, "插件压缩包校验失败")
        need(meta == json.loads(package.read("extension.json")), "安装包清单与源码不符")
        need(TOPIC in package.read("README.md").decode("utf-8"), "扩展说明缺少话题")
    for path in (
        ROOT / "README.md",
        ROOT / "目标验收表.md",
        ROOT / "edge/README.md",
        ROOT / "edge/目标验收表.md",
        EXT / "README.md",
        EXT / "trace/README.md",
        ROOT / "edge/assistant/README.md",
        ROOT / "edge/agent/README.md",
        ROOT / "edge/edgedesk_mcp/README.md",
        ROOT / "edge/acceptance/mcp/README.md",
        ROOT / "edge/agent/模型实测.md",
        ROOT / "edge/acceptance/diagnostic/README.md",
        ROOT / "edge/acceptance/extra-deepseek/README.md",
        ROOT / "edge/gull/README.md",
        ROOT / "edge/gull/board/README.md",
        ROOT / "edge/six/README.md",
        ROOT / "edge/acceptance/skill/README.md",
        ROOT / "edge/acceptance/hands_on/README.md",
        ROOT / "edge/acceptance/limits/README.md",
        ROOT / "edge/acceptance/sections/README.md",
        ROOT / "edge/acceptance/package.md",
        ROOT / "edge/acceptance/phrases/README.md",
        ROOT / "edge/acceptance/phrases-models/方法.md",
        ROOT / "edge/acceptance/phrases-models/README.md",
        ROOT / "edge/acceptance/same-question/README.md",
        ROOT / "edge/acceptance/before_guard/README.md",
        ROOT / "docs/media/edgedesk.md",
        ROOT / "docs/reelplan-history.md",
    ):
        doc = text(path)
        if path.parent == ROOT or path.parent == ROOT / "edge":
            need(TOPIC in doc, f"{path.name} 缺少完整话题")
        for link in re.findall(r"\]\(([^)\s]+)\)", doc):
            if link.startswith(("https:", "http:", "#", "mailto:")):
                continue
            target = (path.parent / link.split("#", 1)[0]).resolve()
            need(
                target.is_relative_to(ROOT) and target.exists(),
                f"{path.name} 本地链接无效 {link}",
            )
    for generator in ("tools/site_lessons.py", "tools/site_harbor.py"):
        subprocess.run(
            [sys.executable, "-B", "-X", "utf8", generator, "--check"],
            cwd=ROOT, check=True,
        )
    for line in text(ROOT / "docs/media/edgedesk.sha256").splitlines():
        expected, file = line.split("  ", 1)
        need(
            Path(file).name == file
            and hashlib.sha256((ROOT / "docs/media" / file).read_bytes()).hexdigest()
            == expected,
            f"{file} 媒体摘要不符",
        )
    for line in text(PAGE / "SHA256SUMS.txt").splitlines():
        expected, file = line.split("  ", 1)
        need(
            Path(file).name == file
            and hashlib.sha256((PAGE / file).read_bytes()).hexdigest() == expected,
            f"{file} 摘要不符",
        )
    print(f"EdgeDesk {version} · 插件、中文说明、验收表及本地链接一致", flush=True)


def run():
    verify_sources()
    node = shutil.which("node")
    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
    need(
        node and npm and (EXT / "node_modules/jszip").is_dir(),
        "先安装 Node.js 22.14 或 24 系列，再运行 npm --prefix extension ci",
    )
    python = [sys.executable, "-B", "-X", "utf8"]
    steps = [
        ("新手包与离线入口", [*python, "tools/package_start.py", "--check"]),
        ("助教 MCP 分发包与实测摘要", [*python, "tools/package_mcp.py", "--check"]),
        ("助教 MCP 读板与配对边界", [*python, "edge/edgedesk_mcp/test_bridge.py"]),
        ("构建本机扩展", [npm, "--prefix", "extension", "run", "build"]),
        ("安装包结构", [npm, "--prefix", "extension", "run", "check:package"]),
        ("插件和样例", [npm, "--prefix", "extension", "test"]),
        ("固件与工程", [*python, "-m", "unittest", "discover", "-s", "edge/tests"]),
        (
            "海鸥彩屏与单色固件",
            [*python, "-m", "unittest", "discover", "-s", "edge/gull"],
        ),
        ("五份教学文件与脚序反例", [*python, "tools/check_lessons.py"]),
        ("两次制板文件导出的实际绘图指令", [*python, "edge/six/compare_exports.py"]),
        ("助教原始模型判断与练习实读", [*python, "edge/agent/replay_tutor.py"]),
        (
            "DeepSeek 同题独立补测回放",
            [
                *python,
                "edge/agent/replay_tutor.py",
                "--batch",
                "edge/acceptance/extra-deepseek",
            ],
        ),
        (
            "诊断题首次工具选择复算",
            [*python, "edge/agent/diagnostic_trial.py", "--check"],
        ),
        ("新手口语补测回放", [*python, "edge/agent/check_phrases.py", "--check"]),
        (
            "九份权重选课与追问的逐轮复算",
            [
                *python,
                "edge/agent/compare_phrases.py",
                "--check",
                "edge/acceptance/phrases-models",
            ],
        ),
        (
            "选用条件、口语和带练的同版核对",
            [*python, "tools/intake_report.py", "--check"],
        ),
        ("固定一句提问实读回放", [*python, "edge/agent/same_question.py", "--check"]),
        ("权重版本与同题实测结果", [*python, "tools/model_report.py", "--check"]),
        ("从原始记录复算交互页", [*python, "tools/build_readback.py", "--check"]),
        ("三款模型的 72 份原始建议", [*python, "edge/agent/replay.py"]),
        ("装配条件与工单复算", [node, "--test", "extension/trace/compare.test.mjs"]),
        ("两组已保存模型输出", [node, "edge/assistant/evaluate.mjs"]),
        (
            "页面与插件重新构建的一致性",
            [node, "extension/trace/publish.mjs", "--check"],
        ),
        ("原立项目标与回归", [*python, "tools/check_all.py"]),
    ]
    for i, (name, cmd) in enumerate(steps, 1):
        print(f"\n[{i}/{len(steps)}] {name}", flush=True)
        result = subprocess.run(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, check=False)
        need(result.returncode == 0, f"{name} 未通过，退出值 {result.returncode}")
    print("离线复核完成。未读取当前编辑器、重新推理、验证实物或提交作品。")


if __name__ == "__main__":
    try:
        run()
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as err:
        sys.exit("离线复核中止 · " + str(err))
