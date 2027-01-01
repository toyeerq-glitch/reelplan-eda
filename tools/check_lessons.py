"""Repeat local file checks on the five published lessons and cross-check live records."""

import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LESSONS = ROOT / "edge/acceptance/skill"
CHECKS = ROOT / "docs/edgedesk"
VERSION = json.loads((ROOT / "extension/extension.json").read_text("utf8"))["version"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text("utf8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exercise(skill, output, *args):
    subprocess.run(
        ["node", skill / "bin/agent.cjs", *args, "--out", output],
        stdout=subprocess.PIPE,
        timeout=60,
        check=True,
    )
    result = read(output / "result.json")
    require(
        not result["hardwareTested"]
        and not result["releaseAuthorized"]
        and not result["orderConfirmed"],
        "教学文件包含错误的批准状态",
    )
    return result


def six(base, proof):
    require(
        proof["schNetEqualsPcbNet"]
        and proof["copperIds"] == [1, 15, 16, 17, 18, 2]
        and len(proof["physicalIds"]) == len(proof["mm"]) == 11,
        "叠层或网络变动",
    )
    with zipfile.ZipFile(base / "evidence/ED-6L-lab.zip") as bundle:
        require(not bundle.testzip(), "Gerber 压缩包损坏")
        digests = proof["gerberSHA256"]
        for ext, expected in digests.items():
            names = [s for s in bundle.namelist() if s.endswith(ext)]
            require(
                len(names) == 1
                and hashlib.sha256(bundle.read(names[0])).hexdigest() == expected,
                f"Gerber 内容变动 {ext}",
            )
    groups = read(base / "gerber.json")
    require(
        groups["verifiedPTH"] == 58
        and groups["physicalGroups"] == 34
        and groups["connectedPins"] == 30
        and not groups["hardwareTested"],
        "连通性存档错误",
    )
    rpc = read(base / "inspector.json")
    require(
        rpc["version"] == VERSION
        and rpc["sourceUnchanged"]
        and rpc["transport"] == "external via CLI"
        and rpc["installedEntry"] is True
        and rpc["injectedEntry"] is False
        and rpc["packageSHA256"] == sha(CHECKS / f"EdgeDesk-{VERSION}.eext")
        and rpc["locate"]["selected"]
        and rpc["locate"]["zoomed"]
        and rpc["locate"]["ref"] == "J1",
        "定位核对失败",
    )
    for name, count in [("mismatch", 56), ("matching", 58)]:
        result = rpc[name]
        require(
            result["padsMatched"] == count
            and result["ratlines"] == 0
            and result["pcbDrcGroups"] == 0
            and result["stack"]["copperLayers"] == 6
            and result["order"]
            == (proof["order"] if count == 58 else proof["order"][::-1])
            and result["reason"] == ("PCB_MATCH" if count == 58 else "POWER_HOLD"),
            "专业版实读存档与对照关系不同",
        )


def review(skill, temp, name, stage, marks, count, drc):
    base = LESSONS / name
    entry = read(base / "result.json")
    lesson = entry["lesson"]
    live = entry["live"]
    proof = read(base / "evidence/report.json")
    archive = base / lesson["filename"]
    require(
        lesson["stage"] == stage
        and lesson["educational"]
        and not lesson["hardwareTested"]
        and sha(archive) == lesson["archive"],
        f"{name} 练习文件不同",
    )
    require(
        live["ok"]
        and live["mode"] == proof["mode"] == "OFFLINE"
        and live["version"] == proof["version"]
        and entry["version"] == VERSION
        and not proof["hardwareTested"]
        and not proof["releaseAuthorized"]
        and proof["sourceSHA256"] == lesson["sources"]
        and live["reportSHA256"] == sha(base / "evidence/report.json"),
        f"{name} 工程证据与来源不符",
    )
    for key, value in [
        ("pads", 58),
        ("ratlines", count),
        ("pcbDrcGroups", drc),
        ("schDrc", 0),
    ]:
        require(live[key] == proof[key] == value, name + " / " + key)
    args = ["--pcb", archive]
    if marks:
        args.extend(["--markings", marks])
    check = exercise(skill, temp / name, *args)
    require(
        check["status"] == ("LAYOUT_ONLY" if name == "layout" else "FILE_MATCH")
        and check["check"]["matched"] == 58
        and check["inputSHA256"] == lesson["archive"],
        name,
    )
    if stage == "six":
        six(base, proof)
    if stage == "four":
        data = read(base / "gerber.json")
        layers = {layer["layer"]: layer["nets"] for layer in data["layers"]}
        require(
            not data["hardwareTested"]
            and data["verifiedPTH"] == 58
            and data["physicalGroups"] == 34
            and data["connectedPins"] == 30
            and len(data["layers"]) == 4
            and set(layers) == {"GTL", "G1", "G2", "GBL"}
            and set(layers["GTL"]) == {"KEY_A", "SDA", "SCL"}
            and set(layers["GBL"]) == {"KEY_B"}
            and len(layers["G1"]["GND"]) == 13
            and set(layers["G2"]["3V3"]) == {"C1.1", "R1.1", "R2.2", "U1.36", "J1.2"},
            "四层制板文件复算与参考板不符",
        )
        require(
            proof["status"] == "FOUR_LAYER_LAB_CHECKED"
            and proof["schNetEqualsPcbNet"]
            and proof["traces"] == 19
            and proof["copperIds"] == [1, 15, 16, 2]
            and proof["physicalIds"] == [1, 361, 15, 362, 16, 363, 2],
            "四层参考板的原理图或层序不同",
        )
    if stage == "color":
        require(
            [pin["net"] for pin in check["check"]["j2"]]
            == proof["pin1To8"]
            == ["3V3", "GND", "SCLK", "MOSI", "LCD_CS", "LCD_DC", "LCD_RST", "LCD_BL"],
            "ED-02 的 J2 顺序有变化",
        )
    print(
        name,
        check["status"],
        "58/58，实读存档飞线",
        count,
        "PCB DRC 组",
        drc,
        flush=True,
    )
    return lesson


def main():
    with tempfile.TemporaryDirectory(prefix="edgedesk-examples-") as scratch:
        temp = Path(scratch)
        path = CHECKS / f"edgedesk-skill-{VERSION}.zip"
        skill = temp / "edgedesk"
        with zipfile.ZipFile(path) as kit:
            for item in kit.namelist():
                require(
                    (temp / item).resolve().is_relative_to(skill.resolve()),
                    "Skill 目录异常",
                )
            kit.extractall(temp)
        gv, vg = "GND VCC SCL SDA", "VCC GND SCL SDA"
        first = review(skill, temp, "first", "six", gv, 0, 0)
        second = review(skill, temp, "second", "six", vg, 0, 0)
        review(skill, temp, "layout", "practice", gv, 24, 1)
        review(skill, temp, "color", "color", "", 0, 0)
        review(skill, temp, "four", "four", gv, 0, 0)
        ref = LESSONS / "first" / first["filename"]
        inverse = exercise(skill, temp / "swapped", "--pcb", ref, "--markings", vg)
        hold = read(LESSONS / "contrast/result.json")
        require(
            inverse["inputSHA256"]
            == hold["inputSHA256"]
            == first["archive"]
            == sha(ref)
            and inverse["status"] == hold["status"] == "POWER_HOLD"
            and inverse["check"]["matched"] == hold["check"]["matched"] == 56
            and {x["key"] for x in inverse["check"]["misses"]} == {"J1.1", "J1.2"},
            "反向示例未定位到两个供电脚",
        )
        diff = read(LESSONS / "second/result.json")["diff"]
        require(
            diff["changedCopper"]
            and diff["unchangedGeometry"] == 58
            and diff["unchangedPlacements"] == 7
            and diff["changedNets"]
            == [
                {"slot": "J1.1", "from": "GND", "to": "3V3"},
                {"slot": "J1.2", "from": "3V3", "to": "GND"},
            ]
            and diff["from"] == first["order"] == "GV"
            and diff["to"] == second["order"] == "VG",
            "对照记录错误",
        )
        installation = read(ROOT / "edge/acceptance/installed.json")
        package = CHECKS / f"EdgeDesk-{VERSION}.eext"
        cases = installation["cases"]
        require(
            installation["version"] == VERSION
            and installation["packageSHA256"] == sha(package)
            and installation["fileSize"] == package.stat().st_size
            and installation["installedEntry"] is True
            and installation["injectedEntry"] is False
            and installation["sourceUnchanged"] is True
            and installation["hardwareTested"] is False
            and [(c["reason"], c["padsMatched"], c["mismatchedJ1"]) for c in cases]
            == [("PCB_MATCH", 58, []), ("POWER_HOLD", 56, [1, 2])]
            and all(
                c["liveCheck"] and c["ratlines"] == c["pcbDrcGroups"] == 0
                for c in cases
            )
            and cases[1]["selected"] == "J1",
            "安装入口实测记录与发布包或两个脚序结果不匹配",
        )
        frames = read(ROOT / "edge/gull/frames.json")
        expected_pages = {
            "unconfigured",
            "harbor-auto",
            "harbor-day",
            "harbor-dawn",
            "harbor-dark",
            "harbor-sunset",
            "harbor-models",
            "harbor-wellness",
            "harbor-low",
            "harbor-empty",
            "harbor-over",
            "alarm-eye",
            "alarm-stand",
            "alarm-water",
            "mono-alarm",
        }
        expected_pages.update(
            f"{theme}-{mode}"
            for theme in ("coast", "dawn", "night", "porcelain", "mono")
            for mode in ("clock", "models", "wellness")
        )
        require(
            frames["transport"] == "simulated"
            and frames["hardwareTested"] is False
            and len(frames["frames"]) == len(expected_pages)
            and {f["page"] for f in frames["frames"]} == expected_pages,
            "模拟传输页数或场景不匹配",
        )
        digests = {}
        for f in frames["frames"]:
            mono = f["page"].startswith("mono-")
            require(
                f["format"] == ("mono1" if mono else "RGB565")
                and f["pixels"] == (8192 if mono else 76800)
                and f["packets"] == (1 if mono else 24)
                and f["payloadBytes"] == (1024 if mono else 153600)
                and f["wireBytes"] == (1032 if mono else 153888)
                and f["differentPixels"] == 0
                and len(f["payloadSHA256"]) == 64
                and all(c in "0123456789abcdef" for c in f["payloadSHA256"]),
                "帧格式或像素差异检查失败 " + f["page"],
            )
            digests[f["page"]] = f["payloadSHA256"]
        require(
            digests["harbor-auto"] == digests["harbor-day"]
            and len({digests[f"harbor-{k}"] for k in ("dawn", "day", "sunset", "dark")})
            == 4
            and len({digests[f"harbor-{k}"] for k in ("low", "empty", "over")}) == 3,
            "灯塔自动时段或预算状态不能区分",
        )
        print("五份单文件与反例已重读。真实 EDA、制板连接及像素传输使用已有存档。")


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        KeyError,
        zipfile.BadZipFile,
        subprocess.SubprocessError,
    ) as err:
        sys.exit("复核中止 · " + str(err))
