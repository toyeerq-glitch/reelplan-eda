"""Recheck the engineering desk examples and recorded drafts with no credentials or model."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import lab_input
from reelplan.desk import assistant, localdraft
from reelplan.desk.app import render_kit
from reelplan.desk.review import EXAMPLES, review, verify_record
from reelplan.files import dump_json, fingerprint, load_json, parse_json


def require(test, reason):
    if not test:
        raise ValueError(reason)


def check_capture(repeat, *, final=False):
    code = repeat["case"]
    require(code in ("indicator", "sensor", "airlight"), "未知的复采案例")
    a = load_json(ROOT / ("examples/desk/" + code + ".json"))
    require(fingerprint(a) == repeat["original_digest"], "原始快照不同")
    lines = a["ipc"].splitlines(keepends=True)
    require([i["line"] for i in repeat["raw_ipc_changes"]] == [5], "IPC 差异范围不同")
    for item in repeat["raw_ipc_changes"]:
        i = item["line"] - 1
        require(lines[i].rstrip("\r\n") == item["old"] and item["old"].startswith("C  Time:")
                and item["new"].startswith("C  Time:") and item["old"] != item["new"], "复采时间记录不同")
        lines[i] = lines[i].replace(item["old"], item["new"])
    b = dict(a, source=repeat["source"], ipc="".join(lines))
    require(fingerprint(b) == repeat["repeat_digest"], "复采快照摘要不同")
    require(b["source"]["project_sha256"] == a["source"]["project_sha256"], "复采源工程不同")
    opts = EXAMPLES[code][3] if final else dict(need="R1=RP-R0603-1K", separate={"J1": "单列手焊"})
    pair = review(dict(previous=a, current=b, options=opts))
    delta = pair["delta"]
    require(pair["status"] == ("ask" if code == "airlight" else "record") and not delta["changes"]
            and delta["geometry"]["status"] == delta["net"]["status"] == "match"
            and delta["same_coordinates"] and delta["same_bom"], "同版复采对照不一致")
    if final:
        require(pair["review_id"] == repeat["review_id"], "复采对照的核对编号不同")


def main():
    records = ROOT / "evidence/desk"
    model = next(m for m in load_json(ROOT / "tools/models.json") if m["id"] == "deepseek")
    for code in ("airlight", "change", "mismatch"):
        request = {"sample": code}
        r = review(request)
        entry = load_json(records / (code + ".json"))
        require(entry["sample"] == code and entry["review_id"] == verify_record(request, r), "核对记录不同")
        require((entry["model"], entry["model_sha256"]) == (model["filename"], model["sha256"]),
                "模型声明与清单不一致")
        rows = localdraft.inputs(r)
        require(rows == entry["inputs"] and localdraft.local_prompt(rows) == entry["prompt"] and
                localdraft.grammar(rows) == entry["grammar"], "模型输入或结构约束不同")
        result = assistant.validate_draft(r, dump_json(entry["response"]))
        require(result == entry["draft"], "问题或证据绑定不一致")
        done = sorted(k for x in result for k in x["keys"])
        require(done == sorted(i["key"] for i in r["items"] if i["question"]), "追问原始依据遗漏或重复")
        print(f"{code:12} {len(done)} 项依据 → {len(result)} 组追问，编号及记录一致")
    rejected = load_json(records / "rejected.json")
    try:
        assistant.validate_draft(review({"sample": rejected["sample"]}), dump_json(rejected["response"]))
    except ValueError as exc:
        require(str(exc) == rejected["reason"], "拒绝原因不同")
    else:
        raise ValueError("不应采纳未覆盖料号主题的回答")
    print("不合题反例仍被拒绝")
    check_capture(load_json(records / "recapture.json"))
    repeats = load_json(records / "recapture-final.json")["captures"]
    require(sorted(v["case"] for v in repeats) == ["airlight", "indicator", "sensor"], "复采样本不完整")
    for data in repeats:
        check_capture(data, final=True)
    print("桌面导入和三板复采已复核。IPC 时间不同，位号、连接与受检引脚字段一致。")
    require(lab_input.DEST.read_bytes() == lab_input.source().encode(), "浏览器试算的输入与原始资料不同")
    print("试算页两版 BOM、坐标、旧单及扫码输入与源文件一致。")
    expected = render_kit()
    public = (ROOT / "docs/desk/index.html").read_bytes()
    require(public == expected.encode("utf8"), "离线页面与重跑结果不一致")
    content = expected.split('id="saved">', 1)[1].split("</script>", 1)[0]
    bundle = parse_json(content)
    require(len(bundle["records"]) == 5, "离线报告数量不对")
    for item in bundle["records"]:
        view = parse_json(item["json"])
        verify_record({"sample": view["sample"]}, view)
    print("五份工程记录均由当前源码重新计算，离线网页逐字节一致。")
    print("以上检查只复核留存数据，未启动模型或 EDA 客户端。")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, AttributeError, IndexError, KeyError, StopIteration, TypeError, OSError) as exc:
        print(f"复核失败，{exc}", file=sys.stderr)
        raise SystemExit(1)
