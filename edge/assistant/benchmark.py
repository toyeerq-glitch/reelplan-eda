"""Run saved extraction prompts against one explicitly selected local GGUF."""

import argparse
import json
import time
from pathlib import Path

import local_ai

HERE = Path(__file__).resolve().parent


def run(server, weight, model, dest):
    cases = json.loads((HERE / "cases.json").read_text("utf8"))
    result = {"model": weight.name, "results": []}
    with local_ai.engine(server, weight, model) as port:
        for c in cases:
            start = time.monotonic()
            answer = local_ai.infer(port, model, "plan", c["idea"])
            exact = c["expected"] == answer["candidate"]
            result["results"].append(
                {
                    **c,
                    "observed": answer,
                    "exact": exact,
                    "durationSec": round(time.monotonic() - start, 3),
                }
            )
        result["note"] = local_ai.infer(
            port, model, "note", "帮我的工作台说一句早安，今天要焊第一块板。"
        )
    with dest.open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(
        weight.name,
        sum(x["exact"] for x in result["results"]),
        "/",
        len(cases),
        "原文摘录匹配",
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", required=True, type=Path)
    ap.add_argument("--gguf", required=True, type=Path)
    ap.add_argument("--model", default="edgedesk")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    if a.out.exists():
        ap.error("请使用新文件")
    run(a.server, a.gguf, a.model, a.out)
