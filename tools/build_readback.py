"""Generate an offline, single-file viewer directly from archived measurements."""

import argparse
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "docs/edgedesk"
ACCEPT = ROOT / "edge/acceptance"
TEMPLATE = Path(__file__).with_name("readback.html")
OUTPUT = DIST / "Readback.html"
VERSION = json.loads((ROOT / "extension/extension.json").read_text("utf8"))["version"]


def read(p):
    return json.loads(p.read_text("utf8"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def image(p):
    raw = p.read_bytes()
    if not raw.startswith(b"\x89PNG\r\n"):
        raise ValueError(p.name)
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def verified(m):
    if not (
        m["installedEntry"] is True
        and m["injectedEntry"] is False
        and m["packageSHA256"] == sha(DIST / f"EdgeDesk-{VERSION}.eext")
    ):
        raise ValueError("需要对应安装版本的实测记录")


def section(name, expected, wanted):
    """Link an independent export only when it agrees with this teaching case."""
    d = ACCEPT / "sections"
    receipt = read(d / (name + ".json"))
    proof = read(d / (name + ".proof.json"))
    svg = d / (name + ".svg")
    verified(receipt)
    current = receipt["observed"]

    def stable(s):
        copy = dict(s)
        # Identifiers of newly created EDA primitives are local to each copy.
        copy.pop("geometryDigest")
        for field in ("planes", "planeEvidence"):
            copy[field] = sorted(copy[field], key=lambda e: (e["layer"], e["net"]))
        return copy

    if not (
        receipt["case"] == name
        and receipt["source"] == "external.edgedesk.exercise"
        and receipt["actorSHA256"] == sha(ACCEPT / "challenge.js")
        and receipt["exerciseSHA256"] == sha(ACCEPT / "limits" / (name + ".json"))
        and receipt["exportScriptSHA256"] == sha(ACCEPT / "export_sections.py")
        and receipt["confirmedSnapshot"] == current["snapshot"] != receipt["start"]
        and receipt["sourceUnchanged"]
        and receipt["liveCheck"]
        and not (receipt["hardwareTested"] or receipt["releaseAuthorized"])
        and not (
            current["designWritten"]
            or current["releaseAuthorized"]
            or current["hardwareTested"]
        )
        and receipt["outcome"] == current["reason"] == expected["reason"]
        and receipt["geometryDigest"] == current["stack"]["geometryDigest"]
        and stable(current["stack"]) == stable(expected["stack"])
        and all(
            current[t] == expected[t]
            for t in [
                "exercise",
                "version",
                "target",
                "ratlines",
                "pcbDrcGroups",
                "padsMatched",
            ]
        )
        and set(receipt["layerSHA256"]) == {"G1", "G2", "DRL"}
        and all(
            sha(d / (name + "." + suffix)) == digest
            for suffix, digest in receipt["layerSHA256"].items()
        )
        and sha(svg) == proof["svgSHA256"]
        and proof["holes"] == 58
        and (proof["net"], len(proof["pins"]), proof.get("fillHits")) == wanted
        and (proof["film"], proof["layer"])
        == (("G1", 2) if name == "crop" else ("G2", 3))
    ):
        raise ValueError("内层复验记录不同 " + name)
    if proof["net"] != "KEY_A":
        plane = next(
            p for p in current["stack"]["planeEvidence"] if p["net"] == proof["net"]
        )
        grid = proof["grid"]
        if not (
            proof["pins"] == sorted(plane["contacts"])
            and len(grid) == 9
            and all(len(row) == 17 and set(row) <= set("01") for row in grid)
            and sum(row.count("1") for row in grid)
            == plane["copperHits"]
            == proof["fillHits"]
            and proof["samples"] == plane["samples"] == 153
            and proof["fillHits"] <= proof["withPads"] <= 153
        ):
            raise ValueError("内层采样不符 " + name)
    elif proof["pins"] != ["SW1.1", "SW1.2", "U1.22"]:
        raise ValueError("按键导通组不符 " + name)
    return {
        "image": "data:image/svg+xml;base64,"
        + base64.b64encode(svg.read_bytes()).decode("ascii"),
        "proof": proof,
        "receipt": receipt,
    }


SECTIONS = {
    "narrow": ("3V3", 5, 51),
    "clean": ("3V3", 5, 142),
    "partial": ("3V3", 4, 100),
    "crop": ("GND", 13, 150),
    "fold": ("KEY_A", 3, None),
    "spur": ("KEY_A", 3, None),
    "refresh6": ("KEY_A", 3, None),
}


def other_studies(models):
    """Attach three studies without silently enlarging the main denominator."""
    manifest = read(ROOT / "edge/agent/weights.json")
    expected = {m["filename"]: m for m in manifest["weights"]}
    if len(models) != len(expected) or {m["model"] for m in models} != set(expected):
        raise ValueError("模型与实测清单不一致")
    skill = sha(DIST / f"edgedesk-skill-{VERSION}.zip")
    engine = manifest["engine"]["sha256"]

    def validate(entry, weight, total):
        rows = entry["rows"]
        if not (
            entry["model"] == weight["filename"]
            and entry["serverSHA256"] == engine
            and entry["modelSHA256"] == weight["sha256"]
            and entry["total"] == len(rows) == total
        ):
            raise ValueError("试验的模型、运行程序或题数不同")

    def pinned(entry, key):
        weight = expected[entry["model"]]
        validate(entry, weight, 14 if key == "matched" else 12)
        if not (
            entry["liveEDA"] is False
            and entry["hardwareTested"] is False
            and entry["skillSHA256"] == skill
            and entry["correct"] == sum(r[key] for r in entry["rows"])
        ):
            raise ValueError("补充试验的边界或题数不符")

    fixed = read(ACCEPT / "same-question/trial.json")
    verified(fixed)
    [single] = fixed["models"]
    primary = expected["Qwen3-1.7B-Q8_0.gguf"]
    validate(single, primary, 10)
    if not (
        fixed["skillSHA256"] == skill
        and fixed["liveEDA"] is True
        and len({r["question"] for r in single["rows"]}) == 1
        and all(r["turn"]["liveCheck"] for r in single["rows"])
        and sum(r["correct"] for r in single["rows"]) == single["correct"]
    ):
        raise ValueError("各次提问或读板统计不一致")
    phrases = read(ACCEPT / "phrases/qwen.json")
    pinned(phrases, "correct")
    validate(phrases, primary, 12)
    diagnostic = []
    for m in models:
        weight = expected[m["model"]]
        validate(m, weight, 20)
        m["label"] = weight["model"]
        name = Path(weight["filename"]).stem + ".json"
        report = read(ACCEPT / "diagnostic" / name)
        pinned(report, "matched")
        validate(report, weight, 14)
        if report["secondAttempt"] or not report["newInference"]:
            raise ValueError("诊断组必须是模型首次选择")
        diagnostic.append(report)
    return {"fixed": single, "phrases": phrases, "diagnostic": diagnostic}


def records():
    data = {}
    for n in [2, 4, 6]:
        d = ACCEPT / "hands_on" / str(n)
        m = read(d / "report.json")
        verified(m)
        details = {}
        for name, proof in m["steps"].items():
            for ext, v in proof.items():
                if sha(d / (name + "." + ext)) != v:
                    raise ValueError("测量和截图不同步")
            r = read(d / (name + ".json"))
            details[name] = {"obs": r, "img": image(d / (name + ".png"))}
        if (
            details["reopened"]["obs"]["snapshot"]
            != details["after"]["obs"]["snapshot"]
            or len({t["obs"]["document"] for t in details.values()}) != 1
        ):
            raise ValueError("不是同一作业重开")
        data[str(n)] = {"reports": details, "meta": m, "ui": image(d / "guide.png")}
    j = ACCEPT / "GV"
    r = read(j / "inspector.json")
    verified(r)
    if not (
        r["locate"]["selected"]
        and r["mismatch"]["padsMatched"] == 56
        and r["matching"]["padsMatched"] == 58
    ):
        raise ValueError("J1 复核结果错误")
    data["J"] = {
        "reports": {
            k: {
                "obs": r[k],
                "img": image(
                    j / ("located.png" if k == "mismatch" else "matching.png")
                ),
            }
            for k in ("mismatch", "matching")
        },
        "meta": {
            k: r[k]
            for k in [
                "version",
                "editor",
                "entrySHA256",
                "transport",
                "sourceUnchanged",
                "installedEntry",
                "injectedEntry",
                "locate",
                "packageSHA256",
            ]
        },
    }
    cases = {}
    for name in [
        "spur",
        "fold",
        "thin",
        "profile",
        "narrow",
        "partial",
        "crop",
        "stale",
        "expanded",
        "removed2",
        "removed",
        "clean",
        "refresh",
        "refresh6",
    ]:
        folder = ACCEPT / "limits"
        q = read(folder / (name + ".json"))
        verified(q)
        png = folder / (name + ".png")
        if sha(png) != q["imageSHA256"]:
            raise ValueError(name)
        cases[name] = {"obs": q.pop("observed"), "img": image(png), "meta": q}
        if name in SECTIONS:
            cases[name]["section"] = section(name, cases[name]["obs"], SECTIONS[name])
        if name in ("fold", "crop"):
            prior = ACCEPT / "before_guard"
            old = read(prior / (name + ".json"))
            before = old["observed"]
            current = cases[name]["obs"]
            if not (
                all(
                    q[key] == old[key]
                    for key in (
                        "sourceSHA256",
                        "runnerSHA256",
                        "scriptSHA256",
                        "editor",
                        "exercise",
                        "case",
                        "expected",
                    )
                )
                and q["scriptSHA256"] == sha(ACCEPT / "challenge.js")
                and old["packageSHA256"]
                == "225a468943a0122233dc53f5abf0262ccda5a2fbfe39409234776651cec34222"
                and q["packageSHA256"] != old["packageSHA256"]
                and all(
                    t["installedEntry"]
                    and t["sourceUnchanged"]
                    and not t["injectedEntry"]
                    for t in (old, q)
                )
                and all(
                    t["liveCheck"]
                    and t["ratlines"] == t["pcbDrcGroups"] == 0
                    and t["padsMatched"] == 58
                    and not t["hardwareTested"]
                    and not t["releaseAuthorized"]
                    for t in (before, current)
                )
                and before["exercisePassed"]
                and before["reason"] == "TASK_CHECKED"
                and not current["exercisePassed"]
                and current["reason"] == q["expected"]
                and old["imageSHA256"] == sha(prior / (name + ".png"))
            ):
                raise ValueError("前后对照的实验条件不同 " + name)
            cases[name]["prior"] = old
            cases[name]["priorImage"] = image(prior / (name + ".png"))
    data["T"] = {"reports": cases}
    data["models"] = []
    for trial in sorted((ACCEPT / "tutor").glob("*/trial.json")):
        t = read(trial)
        verified(t)
        if t["skillSHA256"] != sha(DIST / f"edgedesk-skill-{VERSION}.zip"):
            raise ValueError(trial.name)
        for model in t["models"]:
            if len(model["rows"]) != 20 or model["rows"][9]["case"] != "wrong-layer":
                raise ValueError("题序变动")
            data["models"].append(model)
    if not data["models"]:
        raise ValueError("没有完整的助教实测记录")
    data["studies"] = other_studies(data["models"])
    return data


def build(check):
    template = TEMPLATE.read_text("utf8")
    marker = "/*RECORDS*/null"
    if template.count(marker) != 1:
        raise ValueError("模板占位符错误")
    data = json.dumps(records(), ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    body = template.replace(marker, data).encode()
    if not check:
        OUTPUT.write_bytes(body)
    if OUTPUT.read_bytes() != body:
        raise ValueError("回放与测试记录不一致")
    print("离线复核页", len(body), "字节", sha(OUTPUT))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    build(p.parse_args().check)
