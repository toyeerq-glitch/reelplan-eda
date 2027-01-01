"""Explicit local installation only. No edits to editor or MCP host settings."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def main():
    if sys.version_info < (3, 11):
        sys.exit("请使用 Python 3.11 或更新版。")
    manifest = HERE / "SHA256SUMS.txt"
    for line in manifest.read_text("utf8").splitlines():
        digest, name = line.split("  ", 1)
        path = (HERE / name).resolve()
        if (not path.is_relative_to(HERE) or
                hashlib.sha256(path.read_bytes()).hexdigest() != digest):
            sys.exit("文件校验失败。请从项目发布页重新下载并完整解压。")
    py = HERE / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if not py.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(HERE / ".venv")], check=True)
    subprocess.run([str(py), "-m", "pip", "install", "--only-binary=:all:",
                    "-r", str(HERE / "requirements.txt")], check=True)
    args = [str(py), "-B", "-X", "utf8"]
    subprocess.run([*args, str(HERE / "smoke.py")], check=True)
    data = subprocess.check_output([*args, str(HERE / "server.py"), "--print-config"])
    json.loads(data)
    (HERE / "client.example.json").write_bytes(data)
    print("已通过自检。打开本目录 client.example.json，合并 edgedesk 到你的 MCP 客户端。")
    print("配置含本机路径，请勿分享。没有修改你的客户端或 EDA 设置。")


if __name__ == "__main__":
    main()
