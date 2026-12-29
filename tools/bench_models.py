"""Exercise the optional note selector on identical, locally verified cases. No network downloads."""
import argparse
import contextlib
import gzip
import json
from datetime import datetime, timezone
from hashlib import sha256
import http.client
from pathlib import Path
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reelplan import __version__
from reelplan.explain import extract, assess, local_query, request_body, rank
from reelplan.files import fingerprint, load_json, write_json, sha
from reelplan.workflow import calculate

SERVER = ["--host", "127.0.0.1", "--offline", "--no-ui", "--no-mmproj", "--no-slots",
          "--ctx-size", "4096", "--parallel", "1", "--reasoning", "off", "--jinja",
          "--embedding", "--pooling", "mean"]
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def test_cases():
    """Expected chapters are fixed here, before any model answers are generated."""
    examples = ROOT / "examples"
    batch, exitcode = calculate(examples / "four/batch.json", scans=examples / "four/scans.json")
    layout, failure = calculate(examples / "middle.json", oracle_budget=2_000_000)
    if (exitcode, failure) != (0, 3):
        raise RuntimeError("前置案例状态与预期不符")
    cases = [extract(batch["problem"], batch["plan"], batch["scans"], f"Q-0{i}")
             for i in range(1, 5)]
    cases.append(extract(layout["problem"], layout["plan"]))
    if [e["category"] for e in cases] != ["material", "position", "missing", "match", "layout"]:
        raise RuntimeError("核验事实与手册章节不符")
    regression = [
        "封装同为 0603 但料号不符，哪些位号会受影响？",
        "两盘对调了位置，料都齐了还用管槽位吗？",
        "有个槽位漏扫了，能重复扫另一个盘来补吗？",
        "各槽盘码都一致，是否表示盘内实物肯定正确？",
        "已有两个空槽，为什么双槽供料器放不下？",
    ]
    field = [
        "板上要求 1k，扫码是另一盘 10k 电阻。封装相同，能直接替换吗？",
        "2 号槽和 3 号槽的两盘料位置互换，需要纠正吗？",
        "第 2 槽没有扫到盘码，漏扫怎么处理？",
        "本轮所有盘码匹配，检查通过以后还要核对实物吗？",
        "第 2 槽锁定，剩余空槽不连续，两槽宽的料盘能装吗？",
    ]
    paraphrases = [
        "电阻封装相同，物料编码不同可以替换吗？",
        "两卷带子放反了，站位错了怎么复位？",
        "有一个料盘读数缺失怎么办？",
        "上料通过能保证标签下面装的东西没错吗？",
        "锁了中间的位置，需要挨着放的宽盘该怎么办？",
    ]
    standard = [dict(e, suite=suite, question=q)
                for suite, group in [("regression", regression), ("field", field), ("paraphrase", paraphrases)]
                for e, q in zip(cases, group)]
    by_id = {e["case"]: e for e in cases}
    for source, suite in [("field_questions", "workshop"), ("blind_questions", "holdout")]:
        rows = load_json(ROOT / f"tools/{source}.json")
        standard.extend(dict(by_id[r["case"]], suite=suite, question=r["question"]) for r in rows)
    return standard


def version_digest():
    paths = [ROOT / "tools/bench_models.py", ROOT / "tools/models.json", ROOT / "tools/field_questions.json",
             ROOT / "tools/blind_questions.json", *(ROOT / "reelplan").glob("*.py"),
             *(ROOT / "reelplan/web").glob("*"), ROOT / "reelplan/eda_export.js",
             *(ROOT / "reelplan/desk").glob("*.py"), ROOT / "reelplan/desk/capture.js",
             *(ROOT / "reelplan/desk/web").glob("*"), *(ROOT / "examples/desk").glob("*.json"),
             *(ROOT / "examples/four").glob("*"),
             ROOT / "examples/middle.json"]
    return fingerprint({p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths if p.is_file()})


def check_file(path, item):
    if path.stat().st_size != item["size"]:
        raise ValueError("权重长度不符")
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != item["sha256"]:
        raise ValueError("权重 SHA-256 不符")


def ready(port):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        conn.request("GET", "/health")
        return conn.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def evaluate(cases, vectors):
    rankings = rank([e["question"] for e in cases], vectors)
    rows = [{"suite": e["suite"], "case": e["case"], "question": e["question"],
             "expected": e["category"], "rank": r, **assess(e, r)}
            for e, r in zip(cases, rankings)]
    standard = [r for r in rows if r["suite"] in {"regression", "field", "paraphrase"}]
    workshop = [r for r in rows if r["suite"] == "workshop"]
    held = [r for r in rows if r["suite"] == "holdout"]
    if len(standard) != 15 or len(held) != 10 or len(workshop) != 10:
        raise RuntimeError("共同测试集或独立压力题数量有误")
    return {"cases": rows, "passed": all(r["accepted"] for r in standard),
            "standard": sum(r["accepted"] for r in standard),
            "workshop": sum(r["accepted"] for r in workshop),
            "holdout": sum(r["accepted"] for r in held),
            "holdout_dense": sum(r["rank"]["dense_only"] == r["expected"] for r in held),
            "holdout_lexical": sum(r["rank"]["lexical_only"] == r["expected"] for r in held)}


@contextlib.contextmanager
def serve(exe, path, model, log, layers):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    args = [exe, *SERVER, "--port", str(port), "--alias", model, "--model", path, "-ngl", layers]
    start = time.perf_counter()
    with log.open("wb") as stream:
        server = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=stream,
                                  stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        try:
            while not ready(port):
                if server.poll() is not None or time.perf_counter() - start > 180:
                    raise RuntimeError("模型未就绪，详见本地日志")
                time.sleep(0.2)
            yield port, round(time.perf_counter() - start, 3)
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def run(args, cases, snapshot, row):
    model = row["id"]
    result = {"id": model, "model": row["model"], "vendor": row["vendor"],
              "sha256": row["sha256"], "version": __version__, "code_sha256": snapshot,
              "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "passed": False, "cases": []}
    weight = args.weights / row["filename"]
    try:
        check_file(weight, row)
        with serve(args.server, weight, model, args.out / f"{model}.log", args.layers) as (port, delay):
            result["startup_seconds"] = delay
            questions = [e["question"] for e in cases]
            query = request_body(questions, model)
            result["request_sha256"] = fingerprint(query)
            t = time.perf_counter()
            answer = local_query(port, query)
            result["inference_ms"] = round((time.perf_counter() - t) * 1000, 2)
            data = gzip.compress(json.dumps(answer, separators=(",", ":")).encode(), mtime=0)
            (args.out / (model + ".json.gz")).write_bytes(data)
            result["response_sha256"] = sha(data)
            result["dimensions"] = len(answer[0])
            result.update(evaluate(cases, answer))
        print(model, "standard", result["standard"], "/ 15", "workshop", result["workshop"],
              "/ 10", "holdout", result["holdout"], "/ 10",
              [(r["suite"], r["case"], r["rank"]["choice"], r["rank"]["margin"])
               for r in result["cases"] if not r["accepted"] and r["suite"] not in {"holdout", "workshop"}],
              flush=True)
    except (ValueError, OSError, RuntimeError) as exc:
        result["error"] = type(exc).__name__
        print(model, str(exc)[:100], flush=True)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--server", required=True, type=Path, help="llama-server 可执行文件")
    ap.add_argument("--weights", required=True, type=Path, help="按 models.json 中的文件名放置 GGUF")
    ap.add_argument("--out", required=True, type=Path, help="新结果文件夹，服务日志含本机信息请勿发布")
    ap.add_argument("--only", nargs="+", help="只验证给定 id")
    ap.add_argument("--layers", default="auto", help="llama.cpp -ngl，CPU 可用 0")
    args = ap.parse_args()
    args.server = args.server.resolve(strict=True)
    models = load_json(ROOT / "tools/models.json")
    if args.only:
        models = [row for row in models if row["id"] in args.only]
        if len(models) != len(set(args.only)):
            ap.error("存在未收录的模型 id")
    args.out.mkdir(parents=True, exist_ok=False)
    test = subprocess.run([args.server, "--version"], capture_output=True, timeout=20,
                          creationflags=NO_WINDOW, check=True)
    runtime = (test.stdout + test.stderr).decode("utf-8", "replace").strip().splitlines()
    cases = test_cases()
    snapshot = version_digest()
    config = {"version": __version__, "code_sha256": snapshot, "server_version": runtime,
              "server_options": SERVER + ["-ngl", args.layers],
              "request": request_body([e["question"] for e in cases], "<alias>"),
              "expected": cases, "models": [m["id"] for m in models]}
    write_json(args.out / "config.json", config)
    passed = []
    for m in models:
        r = run(args, cases, snapshot, m)
        write_json(args.out / (m["id"] + ".json"), r)
        if r["passed"]:
            passed.append(m["id"])
    if version_digest() != snapshot:
        raise RuntimeError("测试期间工作树代码发生变化，请在同一版本上重新验证")
    print(f"15 项共同测试全部通过 {len(passed)}/{len(models)}", ", ".join(passed))
    return 0 if len(passed) == len(models) else 1


if __name__ == "__main__":
    raise SystemExit(main())
