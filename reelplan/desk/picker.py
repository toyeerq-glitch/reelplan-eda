"""Optional desktop file picker. The HTTP client cannot supply a server-side path."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock

from .capture import capture
from .snapshot import LIMIT, _label

_lock = Lock()


def _dialog():
    import tkinter as tk
    from tkinter import filedialog

    window = tk.Tk()
    try:
        window.withdraw()
        window.attributes("-topmost", True)
        path = filedialog.askopenfilename(parent=window,
            title="换线尺 · 请选择本人有权读取的 folder 工程主文件（仅导出副本）",
            filetypes=[("嘉立创 EDA 专业版", "*.eprj3")])
        sys.stdout.buffer.write(path.encode("utf8"))
    finally:
        window.destroy()


def _choose():
    # Tk must be created and destroyed on its own main thread. Keep the dialog
    # in a short-lived child of this Python installation, not the HTTP thread.
    proc = subprocess.run([sys.executable, "-B", "-X", "utf8", "-m", "reelplan.desk.picker"],
                          shell=False, stdin=subprocess.DEVNULL, capture_output=True, timeout=300,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if proc.returncode:
        raise ValueError("无法打开系统文件选择器，请使用 CLI 取数后导入 JSON")
    choice = proc.stdout.decode("utf8")
    if not choice:
        raise ValueError("已取消工程选择")
    return Path(choice)


def pick(data):
    """A single local, explicit selection authorizes one snapshot, never a folder listing."""
    if not isinstance(data, dict) or set(data) != {"board", "revision"}:
        raise ValueError("需要板号和版次，不接受工程路径")
    board, revision = _label(data, "board"), _label(data, "revision")
    if not _lock.acquire(blocking=False):
        raise ValueError("已有取数在进行，请先完成本机选择")
    try:
        try:
            path = _choose()
        except (OSError, subprocess.SubprocessError, UnicodeError):
            raise ValueError("未能完成本机选择，请重试或改用 CLI 取数") from None
        with TemporaryDirectory(prefix="reelplan-operator-") as tmp:
            target = Path(tmp) / "snapshot.json"
            try:
                capture(path, target, board=board, revision=revision)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                # Do not forward EDA logs or local paths to the browser.
                raise ValueError("取数未完成。请确认专业版正在运行、只含一块板、文件已保存，"
                                 "并确认副本会话已关闭。可用 CLI 单独取数以定位原因。") from None
            if target.stat().st_size > LIMIT:
                raise ValueError("快照超过 12 MiB，请用 CLI 分板核对")
            return {"snapshot": target.read_text(encoding="utf-8")}
    finally:
        _lock.release()


if __name__ == "__main__":
    _dialog()
