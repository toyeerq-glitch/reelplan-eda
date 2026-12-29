"""Run a local GGUF model only when a person requests questions.

Executable and weights are chosen by the desktop operator at launch. No web
request can supply a command, a file path or arbitrary text to that command.
"""

import json
from pathlib import Path
import subprocess
import tempfile
import threading

from .assistant import INSTRUCTION, request_rows, validate_draft

LOCAL = "local-gguf"
_lock = threading.Lock()


def inputs(report):
    jobs, _ = request_rows(report)
    if not jobs or len(jobs) > 25:
        raise ValueError("本次没有待核问题或分组过多")
    return sorted(jobs, key=lambda j: j["priority"] != "优先处理")


def local_prompt(rows):
    return ("<｜User｜>" + INSTRUCTION +
            "\n只生成追问，不作说明。用词自然，写明每项需要对方提供的材料或决定，"
            "不要添加任何无依据的假设。请按给出的顺序逐项回答。\n" +
            json.dumps(rows, ensure_ascii=False) +
            "\n<｜Assistant｜><think>\n\n</think>\n\n")


def grammar(rows):
    """Only fixes the JSON frame and IDs. The model writes the Chinese questions."""
    parts = [json.dumps('{"questions":[')]
    for i, row in enumerate(rows):
        prefix = ("," if i else "") + '{"id":"' + row["id"] + '","ask":"'
        parts += [json.dumps(prefix), 'sentence', json.dumps('"}')]
    parts.append(json.dumps(']}'))
    return ('root ::= ' + ' '.join(parts) + '\n' +
            'sentence ::= [一-龥，、]{9,60} "？"\n')


def configured(binary, weights):
    if not binary and not weights:
        return None
    if not binary or not weights:
        raise ValueError("请同时指定 --llama-completion 和 --gguf")
    exe = Path(binary).resolve(strict=True)
    gguf = Path(weights).resolve(strict=True)
    if not exe.is_file() or not gguf.is_file() or gguf.suffix.casefold() != ".gguf":
        raise ValueError("请指定 llama-completion 可执行文件和 GGUF 权重")
    if exe.name.lower() not in ("llama-completion", "llama-completion.exe"):
        raise ValueError("请选用 llama.cpp 的 llama-completion 程序")
    return exe, gguf


def run(report, runtime):
    if not runtime:
        raise ValueError("未在启动时配置本地模型")
    if not _lock.acquire(blocking=False):
        raise ValueError("本地模型正在生成上一份草案")
    try:
        return _generate(report, runtime)
    finally:
        _lock.release()


def _generate(report, runtime):
    rows = inputs(report)
    exe, model = runtime
    with tempfile.TemporaryDirectory(prefix="reelplan-draft-") as tmp:
        path = Path(tmp)
        (path / "input.txt").write_text(local_prompt(rows), encoding="utf-8", newline="\n")
        (path / "questions.gbnf").write_text(grammar(rows), encoding="utf-8", newline="\n")
        cmd = [str(exe), "--offline", "--model", str(model), "--ctx-size", "4096",
               "--device", "none", "--n-gpu-layers", "0", "--threads", "4",
               "--no-conversation", "--no-display-prompt", "--no-escape", "--simple-io",
               "--no-warmup", "--no-perf", "--seed", "27", "--temp", "0",
               "--n-predict", str(min(2200, 90 * len(rows) + 36)),
               "--grammar-file", "questions.gbnf", "--file", "input.txt"]
        try:
            result = subprocess.run(cmd, cwd=path, stdin=subprocess.DEVNULL,
                                    capture_output=True, timeout=270, shell=False,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("本地推理未完成，请检查可执行文件、资源和超时") from None
    if result.returncode:
        raise ValueError("本地推理程序退出，检查 llama.cpp 及 GGUF 版本")
    text = result.stdout.decode("utf-8-sig").strip()
    # llama-completion may append the EOS diagnostic to stdout.
    if text.endswith("[end of text]"):
        text = text[:-len("[end of text]")].strip()
    draft = validate_draft(report, text)
    return {"review_id": report["review_id"], "model": model.name, "draft": draft}
