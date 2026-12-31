"""Compare the two archived ED-01A exports made with Pro v4.1.148.

Only this project's metric, one-command-per-line export syntax is supported.
Resolve selection commands to the actual aperture definitions. Ignore the
timestamp field and definitions never selected, keep every drawing command.
This is an additional repeatability check, not a general Gerber evaluator.
"""

from pathlib import Path
from zipfile import ZipFile
import re

ROOT = Path(__file__).resolve().parents[1] / "acceptance/skill"


def normalise(data):
    apertures = {}
    selected = set()
    output = []
    dates = 0
    for line in data.decode("ascii").splitlines():
        # Retain the application version. Accept no other comment changes.
        stamp = re.fullmatch(
            r"(G04 EasyEDA Pro v4\.1\.148, |;EasyEDA Pro Client v4\.1\.148, )"
            r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(\*?)",
            line,
        )
        if stamp:
            dates += 1
            output.append(("generated", stamp[1], stamp[2]))
            continue
        spec = re.fullmatch(
            r"%ADD([1-9]\d+)([a-zA-Z][a-zA-Z0-9_]*(?:,[^*]+)?)\*%", line
        )
        select = re.fullmatch(r"G54D([1-9]\d+)\*", line)
        if spec:
            if spec[1] in apertures:
                raise ValueError("重复光圈编号")
            apertures[spec[1]] = spec[2]
        elif select:
            selected.add(select[1])
            output.append(("aperture", apertures[select[1]]))
        elif line.startswith(("%ADD", "G54D")) or re.search(r"D[1-9]\d+\*", line):
            raise ValueError("无法按样例格式解析光圈")
        else:
            output.append(("raw", line))
    if dates != 1:
        raise ValueError("版本或时间字段与样例格式不符")
    return output, len(set(apertures) - selected)


def compare(left, right):
    with ZipFile(left) as a, ZipFile(right) as b:
        if (
            sorted(a.namelist()) != sorted(b.namelist())
            or len(a.namelist()) != 15
            or not {"FlyingProbeTesting.json", "PCB下单必读.txt"}.issubset(
                set(a.namelist())
            )
            or len(set(a.namelist())) != 15
        ):
            raise ValueError("两组导出文件的成员不一致")
        ignored = [0, 0]
        for name in a.namelist():
            if name in ("FlyingProbeTesting.json", "PCB下单必读.txt"):
                if a.read(name) != b.read(name):
                    raise ValueError(name + " 附件已改变")
                continue
            x, i = normalise(a.read(name))
            y, j = normalise(b.read(name))
            if x != y:
                raise ValueError(f"{name} 的绘制指令或实际使用的光圈已改变")
            ignored[0] += i
            ignored[1] += j
        return len(a.namelist()), ignored


if __name__ == "__main__":
    for stage in ("first", "second"):
        directory = ROOT / stage
        n, ignored = compare(
            directory / "repeat.zip", directory / "evidence/ED-6L-lab.zip"
        )
        print(stage, n, "个文件的指令复算一致。未选中的光圈定义条数", ignored)
