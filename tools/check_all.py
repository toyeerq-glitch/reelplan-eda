"""Run the standard-library release checks from any folder, without credentials or hardware."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TASKS = (
    ("回归测试", ["-m", "unittest", "discover", "-s", "tests", "-q"]),
    ("多板排程和动作复验", ["tools/check_demo.py"]),
    ("五份工程核对记录、试算输入和已保存追问", ["tools/check_desk.py"]),
    ("随附的手册检索向量", ["tools/check_models.py"]),
)


def main():
    for index, (title, args) in enumerate(TASKS, start=1):
        print(f"\n[{index}/{len(TASKS)}] {title}", flush=True)
        result = subprocess.run([sys.executable, "-B", "-E", "-X", "utf8", *args],
                                cwd=ROOT, stdin=subprocess.DEVNULL)
        if result.returncode:
            print(f"未通过第 {index} 组检查。请保留上面的错误信息。", file=sys.stderr)
            return 1
    print("\n全部复验通过。仅复验随库样本，不表示现场工单、实物或生产已通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
