"""Run the built extension's checks in a temporary, offline EasyEDA Pro session."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "hardware"))
from verify import READY, eda_command, fingerprints, load, need

ACTIVATE = """
const ed=eda.dmt_EditorControl, uid=__CLI__.args.pcb;
const tab=await ed.openDocument(uid);
if(!tab || !await ed.activateDocument(tab) || !await ed.waitForDocumentReady(tab,30000))return false;
const active=await eda.dmt_SelectControl.getCurrentDocumentInfo();
return active?.uuid===uid && active.documentType===3;
"""
EXAMPLE_PINS = {"GV": "GND VCC SCL SDA", "VG": "VCC GND SCL SDA"}


def sample(label, output):
    folder = HERE / label
    report = load(folder / "report.json")
    docs = report["sourceSHA256"]
    need(len(docs) == 5, "样例报告不完整")
    with zipfile.ZipFile(next(folder.glob("*.zip"))) as source:
        for relative, sha in docs.items():
            need(
                re.fullmatch(r"[-a-zA-Z0-9_./]+", relative)
                and ".." not in relative
                and not relative.startswith("/"),
                "样例路径错误",
            )
            item = source.getinfo("EDA/" + relative)
            need(item.file_size <= 20000000, "文件过大")
            body = source.read(item)
            need(hashlib.sha256(body).hexdigest() == sha, "样例摘要不符")
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as file:
                file.write(body)
    need(fingerprints(output) == docs, "工程复制不完整")
    return next(output.glob("*.eprj3")), report["order"]


def trial(label, eext, cmd, isolated=False):
    with tempfile.TemporaryDirectory(prefix="edgedesk-check-") as temporary:
        root = Path(temporary).resolve()
        project, order = sample(label, root / "EDA")
        with zipfile.ZipFile(eext) as z:
            entry = z.read("dist/index.js")
        runner = root / "check.js"
        channel = "preview." if isolated else ""
        if isolated:
            bootstrap = (HERE / "preview.js").read_bytes()
            runner.write_bytes(
                bootstrap + b"\nreturn await (async (eda)=>{\n" + entry
                + b"\nreturn await edaEsbuildExportName.activate();\n})(inPreview(eda));\n"
            )
        else:
            runner.write_bytes(entry + b"\nreturn await edaEsbuildExportName.activate();\n")
        pcb = next(iter(load(project)["profile"]["pcbs"]))
        session = cmd("open", "--path", project, "--headless", "--mode", "offline")
        need(
            session.get("headless") is True
            and Path(session["path"]).resolve() == project,
            "返回的会话与临时工程不符，未操作它",
        )
        sid = session["sessionId"]

        def invoke(code, payload, file=False):
            return cmd(
                "invoke",
                "--session",
                sid,
                "--timeout",
                "120000",
                "--args",
                json.dumps(payload, ensure_ascii=False),
                "--code-file" if file else "--code",
                code,
            )

        def inspect(marks):
            return invoke(
                f"return await eda.sys_MessageBus.rpcCall('{channel}edgedesk.screen.v1',__CLI__.args,90000);",
                {"markings": marks},
            )

        try:
            health = cmd("doctor")
            need(health["connected"] and health["versionMatch"], "请检查配套 CLI")
            for _ in range(10):
                if invoke(READY, {"path": str(project)}):
                    break
            else:
                raise RuntimeError("示例工程未就绪")
            need(invoke(ACTIVATE, {"pcb": pcb}), "活动 PCB 不符")
            tools = invoke(runner, {}, True)
            need("checkScreen" in tools["tools"], "未找到新版自检工具")
            bad_input = inspect("GND VCC SDA SCL")
            need(
                bad_input["reason"] == "NEED_MARKINGS" and not bad_input["liveCheck"],
                "应先核实标记",
            )
            wrong = inspect(EXAMPLE_PINS[order[::-1]])
            need(
                wrong["reason"] == "POWER_HOLD" and wrong["padsMatched"] == 56,
                "未检出供电颠倒",
            )
            sel = invoke(
                f"return await eda.sys_MessageBus.rpcCall('{channel}edgedesk.pick.v1',__CLI__.args,90000);",
                {"ref": "J1", "order": wrong["order"], "snapshot": wrong["snapshot"]},
            )
            need(sel["selected"] and sel["ref"] == "J1", "没有选中 J1")
            correct = inspect(EXAMPLE_PINS[order])
            draft = label == "layout"
            need(correct["padsMatched"] == 58, "焊盘比对结果不符")
            need(
                correct["reason"] == ("UNROUTED" if draft else "PCB_MATCH"),
                "检查结论不符",
            )
            need(correct["ratlines"] == (24 if draft else 0), "飞线数不符")
            need(correct["pcbDrcGroups"] == (1 if draft else 0), "DRC 分组数不符")
            print(
                label,
                tools["version"],
                "反例 56/58，已定位 J1。对照组",
                correct["reason"],
                "58/58，飞线",
                correct["ratlines"],
                "DRC 组数",
                correct["pcbDrcGroups"],
            )
        finally:
            need(
                cmd("session", "close", "--session", sid, "--destroy")["status"]
                == "closed",
                "本次临时会话未关闭，请查看专业版的会话列表",
            )


def main():
    opts = argparse.ArgumentParser(
        description="在离线副本通过专业版运行 EdgeDesk 扩展的自检入口。"
    )
    opts.add_argument("--sample", choices=("GV", "VG", "layout", "all"), default="GV")
    opts.add_argument("--eda")
    opts.add_argument("--isolated", action="store_true", help="旧版已安装时使用临时测试名称")
    args = opts.parse_args()
    manifest = load(ROOT / "extension/extension.json")
    pkg = ROOT / "extension/out" / f"{manifest['name']}-v{manifest['version']}.eext"
    need(pkg.is_file(), "请在 extension 目录先运行 npm ci 和 npm run build")
    cmd = eda_command(args.eda)
    for label in ["GV", "layout", "VG"] if args.sample == "all" else [args.sample]:
        trial(label, pkg, cmd, args.isolated)


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        RuntimeError,
        KeyError,
        ValueError,
        StopIteration,
        subprocess.TimeoutExpired,
        zipfile.BadZipFile,
    ) as error:
        sys.exit("验证未通过 · " + str(error))
