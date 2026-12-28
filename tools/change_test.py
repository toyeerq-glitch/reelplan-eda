"""Change one demonstration SKU only, in temporary copies. Run from the repo root."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reelplan.eda import executable, export, invoke, project_hash, session_for_copy, working_copy
from reelplan.files import load_json, write_json
from reelplan.ingest import audit_batch

SAMPLE = ROOT / "hardware" / "indicator" / "Indicator.eprj3"
SOURCES = ROOT / "examples" / "boards"
CHANGE = Path(__file__).with_name("change_indicator.js")
OLD, NEW = "RP-R0603-1K", "RP-R0603-1K-ALT"


def check(a, b, message):
    if a != b:
        raise ValueError(f"{message} 预期 {a!r}，实际 {b!r}")


def changed_batch(out):
    config = load_json(SOURCES / "batch.json")
    job = config["jobs"][0]
    config["jobs"] = [job]
    config["machine"]["feeders"][NEW] = {"width": 1, "code": "R-1K-ALT"}
    job.update(variant="ALT", bom="BOM.csv", pnp="PickAndPlace.tsv", source="source.json")
    write_json(out / "batch.json", config)
    before_audit, before = audit_batch(SOURCES / "batch.json")
    after_audit, after = audit_batch(out / "batch.json")
    if not before or not after:
        raise ValueError(str(before_audit["errors"] + after_audit["errors"]))
    def table(problem):
        return {p["ref"]: p["part"] for p in problem["jobs"][0]["placements"]}
    left, right = table(before), table(after)
    check(OLD, left["R1"], "原始 R1")
    check(dict(left, R1=NEW), right, "仅 R1 应改变")
    check(OLD, right["R2"], "R2 应保持原料号")
    check((SOURCES / "indicator/PickAndPlace.tsv").read_bytes(),
          (out / "PickAndPlace.tsv").read_bytes(), "贴片文件应逐字节相同")
    return {"before": left, "after": right, "changed_refs": ["R1"], "same_pnp_bytes": True,
            "demand_before": before["jobs"][0]["needs"], "demand_after": after["jobs"][0]["needs"]}


def main(out, cli):
    original = project_hash(SAMPLE)
    baseline = load_json(SOURCES / "indicator/source.json")
    check(baseline["project_sha256"], original, "需要未修改的 Indicator 参赛工程")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError("请使用空的实验输出目录")
    profile = load_json(SAMPLE)["profile"]
    ids = {}
    for key, kind in (("page", "sheets"), ("pcb", "pcbs"), ("sch", "schematics")):
        check(1, len(profile[kind]), "需要单页单板样例")
        ids[key] = next(iter(profile[kind]))
    with TemporaryDirectory(prefix="rp-variant-") as temp:
        copy = working_copy(SAMPLE, Path(temp).resolve())
        with session_for_copy(cli, copy) as (session, _, _):
            result = invoke(cli, session, ids, script=CHANGE)
            check({"before": OLD, "after": NEW}, result, "改动核对")
        print("副本原理图 R1 已改并同步到 PCB，关闭后重新打开导出", flush=True)
        export(copy, out, board="RP-I", revision="A1", variant="ALT", eda=cli)
    check(original, project_hash(SAMPLE), "源文件应保持不变")
    summary = changed_batch(out)
    summary["original_unchanged"] = True
    write_json(out / "difference.json", summary)
    print("仅 R1 料号变化，R2 不变，贴片文件逐字节相同，源工程未改动")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--eda")
    args = parser.parse_args()
    main(args.out, executable(args.eda))
