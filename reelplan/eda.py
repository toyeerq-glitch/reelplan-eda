"""Read manufacturing files from a private working copy of a folder-format .eprj3."""

import base64
import contextlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import time

from .files import atomic_write, fingerprint, load_json, name, sha, write_json
from .tabular import read_table

SCRIPT = Path(__file__).with_name("eda_export.js").resolve()
READY = """const p=eda.dmt_Project;
if(!await p.waitForReady(__CLI__.args.projectPath,4500))return false;
const info=await p.getCurrentProjectInfo();
return !!info?.uuid && (await p.getReadyState(info.uuid))==="ready";"""


def executable(override=None):
    selected = override or os.environ.get("LCEDA_PRO_CLI") or shutil.which("lceda-pro")
    if not selected:
        raise ValueError("未找到专业版客户端，请指定 --eda 或设置 LCEDA_PRO_CLI")
    found = Path(selected).expanduser().resolve(strict=True)
    if not found.is_file():
        raise ValueError("请指定专业版可执行文件")
    return found


def _call(exe, *args):
    try:
        result = subprocess.run([str(exe), *args], capture_output=True, timeout=165, check=False)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"EDA {args[0]} 超时，请用 session list 核实会话") from exc
    try:
        envelope = json.loads(result.stdout.decode("utf-8-sig"))
    except ValueError as exc:
        raise RuntimeError(f"EDA {args[0]} 未返回 JSON，请检查客户端版本和 --help") from exc
    if not isinstance(envelope, dict) or not envelope.get("ok") or result.returncode:
        error = envelope.get("error") if isinstance(envelope, dict) else "响应无效"
        raise RuntimeError(f"EDA {args[0]} 失败，{str(error)[:400]}")
    return envelope["value"]


def _linked(path):
    # is_junction is available from Python 3.12. On older Windows, inspect reparse points.
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & 0x400)


def project_files(project):
    """Do not copy the entire parent folder: only standard companion design files."""
    root = project.parent
    allowed = {".esch2", ".epcb2", ".evar", ".ecfg", ".epan2", ".esym", ".efoo",
               ".edev", ".eblob", ".eobj", ".emod", ".esym2", ".efoo2"}
    files = [project]
    for folder in ("sch", "pcb", "panel", "lib", "panels", "symbol", "footprint", "device"):
        path = root / folder
        if path.is_symlink() or (path.exists() and _linked(path)):
            raise ValueError(f"不复制链接目录 {folder}")
        if not path.is_dir():
            continue
        for parent, dirs, names in os.walk(path):
            for child in dirs + names:
                src = Path(parent) / child
                if _linked(src):
                    raise ValueError(f"不复制链接 {child}")
                if child in names and src.suffix.lower() in allowed:
                    files.append(src)
    if not any(p.suffix.lower() == ".epcb2" for p in files):
        raise ValueError("工程缺少 pcb/*.epcb2，需使用本地文件夹格式")
    return sorted(files)


def project_hash(project):
    return fingerprint({p.relative_to(project.parent).as_posix(): sha(p.read_bytes())
                        for p in project_files(project)})


def _profile(project, pcb_name):
    if project.suffix.lower() != ".eprj3" or not project.is_file() or _linked(project):
        raise ValueError("需要一个本地 .eprj3 工程文件")
    data = load_json(project)
    if not isinstance(data, dict) or data.get("format") != "folder":
        raise ValueError("当前只支持 folder 版 .eprj3 工程")
    profile = data.get("profile")
    pcbs = profile.get("pcbs") if isinstance(profile, dict) else None
    if not isinstance(pcbs, dict) or not pcbs or not all(isinstance(p, dict) for p in pcbs.values()):
        raise ValueError("工程没有有效的 PCB 清单")
    matches = [(uid, p.get("title")) for uid, p in pcbs.items()
               if pcb_name is None or pcb_name in (uid, p.get("title"))]
    if len(matches) != 1:
        raise ValueError("请用 --pcb 指定唯一的 PCB 标题或 UUID")
    uid, title = matches[0]
    return name(uid, "PCB UUID"), name(title, "PCB 标题")


def invoke(exe, session, values, *, code=None, script=None):
    if (script is None) == (code is None):
        raise ValueError("只允许一种调用方式")
    method = ["--code-file", str(Path(script).resolve())] if script else ["--code", code]
    return _call(exe, "invoke", "--session", session, "--args", json.dumps(values),
                 *method, "--timeout", "140000")


@contextlib.contextmanager
def session_for_copy(exe, project):
    """Open exactly one headless session. Only dispose one we own."""
    opened = _call(exe, "open", "--path", str(project), "--headless", "--mode", "half_offline")
    sid = name(opened.get("sessionId"), "CLI 会话")
    if opened.get("headless") is not True or Path(opened.get("path", "")).resolve() != project:
        raise RuntimeError("客户端返回的会话与工程副本不匹配，已中止，请检查 session list")
    try:
        doctor = _call(exe, "doctor")
        if not doctor.get("connected") or not doctor.get("versionMatch"):
            raise RuntimeError("EDA CLI 连接或版本检查失败")
        for attempt in range(10):
            if invoke(exe, sid, {"projectPath": str(project)}, code=READY) is True:
                break
            time.sleep(0.35)
        else:
            raise RuntimeError("未等到工程树就绪，停止导出")
        yield sid, doctor["bridgeVersion"], opened.get("mode")
    finally:
        closed = _call(exe, "session", "close", "--session", sid, "--destroy")
        if closed.get("status") != "closed":
            raise RuntimeError("工程副本会话未确认关闭，请用 session list 检查")


def working_copy(project, target):
    for file in project_files(project):
        dest = target / file.relative_to(project.parent)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, dest)
    return target / project.name


def export(project, out, *, board, revision, variant, pcb=None, eda=None):
    for field, value in (("board", board), ("revision", revision), ("variant", variant)):
        name(value, field)
    project = Path(project).absolute()
    uid, title = _profile(project, pcb)
    out = Path(out).resolve()
    if out.is_relative_to(project.resolve().parent):
        raise ValueError("请把结果输出到工程目录之外")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError("请使用新目录，保留历次原始导出")
    cli = executable(eda)
    before = project_hash(project)
    with TemporaryDirectory(prefix="reelplan-") as scratch:
        copy = working_copy(project, Path(scratch).resolve())
        if project_hash(copy) != before:
            raise RuntimeError("复制期间工程发生变化，请保存后重试")
        with session_for_copy(cli, copy) as (sid, version, mode):
            data = invoke(cli, sid, {"projectPath": str(copy), "pcb": uid}, script=SCRIPT)
            if not isinstance(data, dict) or not data.get("ready") or data.get("pcb") != uid:
                raise RuntimeError("目标 PCB 未就绪或不一致")
    if before != project_hash(project):
        raise RuntimeError("导出期间源工程发生变化，请重新导出")
    info = {"schema": "reelplan.export.v1", "board": board, "revision": revision,
            "variant": variant, "client": version, "mode": mode, "pcb_title": title,
            "ready": True, "session_closed": True, "original_unchanged": True,
            "project_sha256": before, "exported_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    files = {}
    for key, filename in (("bom", "BOM.csv"), ("pnp", "PickAndPlace.tsv")):
        if not isinstance(data.get(key), str):
            raise RuntimeError(f"未收到 {key} 文件")
        raw = base64.b64decode(data[key], validate=True)
        rows, source = read_table(raw, key)
        if not rows:
            raise ValueError(f"{key} 没有数据行")
        info[key + "_sha256"] = source["sha256"]
        info[key + "_rows"] = len(rows)
        files[filename] = raw
    out.mkdir(parents=True, exist_ok=True)
    for filename, data in files.items():
        atomic_write(out / filename, data)
    write_json(out / "source.json", info)
    return info
