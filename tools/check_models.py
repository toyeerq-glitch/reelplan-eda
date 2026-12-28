"""Re-score saved local-model embeddings without starting a server or downloading weights."""
import argparse
import gzip
from pathlib import Path
import sys
from bench_models import (ROOT, SERVER, __version__, evaluate, fingerprint, load_json, request_body,
                          sha, test_cases, version_digest)
from reelplan.files import parse_json
from reelplan.explain import MAX_BYTES


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def check(folder):
    config = load_json(folder / "config.json")
    active = version_digest()
    tests = test_cases()
    questions = [e["question"] for e in tests]
    require(config["version"] == __version__ and config["code_sha256"] == active, "源码或样例版本不同")
    require(config["expected"] == tests, "验收事实变化")
    require(config["request"] == request_body(questions, "<alias>"), "问题或语料变化")
    require(config["server_options"][:-1] == SERVER + ["-ngl"], "服务启动选项不同")
    models = {m["id"]: m for m in load_json(ROOT / "tools/models.json")}
    keys = config["models"]
    require(keys and len(keys) == len(set(keys)) and set(keys) <= set(models), "模型列表不合法")
    if folder.resolve() == (ROOT / "evidence/models").resolve():
        require(set(keys) == set(models), "随库证据缺少模型")
    passed = []
    print("模型别名       标准题  车间题  新题  新题纯向量  新题纯词项")
    for k in keys:
        record = load_json(folder / f"{k}.json")
        require(all(record[f] == models[k][f] for f in ("id", "vendor", "model", "sha256")), k + " 权重声明变化")
        require(record["version"] == __version__ and record["code_sha256"] == active, k + " 代码版本不同")
        require(record["request_sha256"] == fingerprint(request_body(questions, k)), k + " 请求摘要不符")
        path = folder / f"{k}.json.gz"
        require(path.stat().st_size < MAX_BYTES and record["response_sha256"] == sha(path.read_bytes()),
                k + " 向量文件摘要不符")
        with gzip.open(path, "rb") as f:
            data = f.read(MAX_BYTES + 1)
        require(len(data) <= MAX_BYTES, k + " 数据过长")
        vectors = parse_json(data)
        require(len(vectors[0]) == record["dimensions"], k + " 向量维度不同")
        computed = evaluate(tests, vectors)
        require(all(record[field] == result for field, result in computed.items()), k + " 排名或判定重算不一致")
        print(f"{k:14s} {computed['standard']:2d}/15   {computed['workshop']:2d}/10  "
              f"{computed['holdout']:2d}/10   {computed['holdout_dense']:2d}/10       "
              f"{computed['holdout_lexical']:2d}/10")
        if computed["passed"]:
            passed.append(k)
    print(f"重算一致 {len(keys)} 份，标准题全部通过 {len(passed)} 份。")
    print("离线核对只证明保存的向量、分数和结论相符。实测模型请用 bench_models.py。")
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=ROOT / "evidence/models")
    try:
        check(parser.parse_args().folder)
    except (KeyError, IndexError, TypeError, ValueError, OSError, EOFError, RuntimeError) as exc:
        print(f"模型记录未通过检查，{exc}", file=sys.stderr)
        raise SystemExit(1)
