"""Retrieve one operator note from checked evidence. The model cannot change any decision."""
import argparse
from collections import Counter
import http.client
import json
import math
from pathlib import Path
import re
import sys

from .files import dump_json, load_json, name, parse_json
from .oracle import oracle
from .scan import inspect_scans

# Each query searches the same catalogue. No input-derived category reaches the model.
GUIDES = {
    "match": ("盘码一致", "本轮只核对了盘码与槽号。保留复查编号，核对剩余工单。盘内实物、极性与余量需另查。", [
        "扫码通过能确认盘内的实物吗？", "所有盘码都和工单一致", "盘码一致能否保证元件正确？",
        "标识都正确，下一步如何记录这次结果？", "上料核验通过能证明标签下的东西没问题吗？",
        "全数核对成功后还需要检查什么？", "复扫各站都对上了，能直接开机吗？",
        "每卷盘签都没有差异，能确认物料本身合格吗？", "上料单核完全部吻合，能放行生产吗？"]),
    "material": ("料号不符", "先停用不符的料盘，按工单、版次和坐标复核下列位号。即使封装相同也要核实原始料号，换对后整轮重扫。", [
        "同封装物料能换成别的料号吗？", "如果错把另一种电阻贴上了要追查哪些位号？",
        "实际料号不符，怎么查受影响的位号？", "同是 0603 的 1k 和 10k 贴片电阻能通用吗？",
        "封装相同但物料编码不同可以替代吗？", "扫出错料，怎么确定受影响的板子和元件？",
        "盘签上的规格与需求对不上，能不能代用？", "封装一样但阻值不对，板上哪些位置要返查？",
        "电容的容量不一致，怎么查到具体零件？"]),
    "position": ("槽位不符", "料盘出现在其他起始槽。逐一比对盘码和计划位置，纠正所有错槽后重扫整单。料号齐全也不能跳过位置核对。", [
        "两盘料互相调换了位置，怎样复查？", "物料齐全却放错槽位", "已经上齐但槽位对调",
        "槽号和供料器位置不一致，需要挪回原位吗？", "两卷料带的站位颠倒，装反了怎样恢复？",
        "两只料盘互换槽号了，会影响上料吗？", "两个槽位的料盘位置互换，要纠正吗？",
        "左右两个供料器装反了，需要重新扫码吗？", "两卷都在，位置跟站位表相反，怎么办？"]),
    "missing": ("扫码缺失", "检查未读到的起始槽，保留本轮待核记录，另起一轮完整重扫。重复读取其他槽的盘码无法补齐缺项。", [
        "漏扫了一个槽位怎么补？", "扫码读数缺失时能否用重复记录代替？", "一个盘码还没读到",
        "扫描时一槽没扫，另一槽扫了两次，能通过吗？", "漏读一卷料带，能接着扫吗？",
        "读数缺了一项，该如何重新扫描？", "供料器跳过扫码，还有一站没过枪，能继续吗？",
        "上料记录有空白项，盘码未读取，能交班吗？", "扫码枪只读到了部分槽位，这单算完成了吗？"]),
    "layout": ("槽位布局不可行", "逐盘核对占宽、锁定、允许起始槽及分区。宽盘需在同一区内连续占位，调整经确认的机台配置后重新排程。", [
        "为什么两个空槽不能放双槽料盘？", "中间被锁定，占宽需要连续槽位",
        "供料器太宽放不下，应该怎么改计划？", "分区边界两侧都有空位，可以跨区安装吗？",
        "锁了中间的槽，宽盘需要相邻的位置", "剩余空位不挨着，宽供料器怎么装？",
        "两边空着，中间固定，双槽供料器架不进去怎么办？", "常驻料不能挪，剩下的站位被隔开了",
        "一把供料器占两格，可用机位分散怎么排？"]),
}
HINTS = {"wrong_part": "material", "wrong_slot": "position", "missing": "missing"}
LIBRARY = [(key, text) for key, (_, _, prompts) in GUIDES.items() for text in prompts]
MAX_BYTES = 12 * 1024 * 1024


def extract(problem, plan, scans=None, round_id=None):
    """Recompute from evidence. A stored summary is never trusted."""
    if not isinstance(plan, dict) or not isinstance(problem, dict):
        raise ValueError("缺少工程或计划")
    if plan.get("status") == "infeasible":
        if round_id:
            raise ValueError("无解的批次没有上料轮次")
        proof = oracle(problem)
        if proof["status"] != "infeasible":
            raise ValueError("没有独立证明无解，本次不调用模型")
        m = problem["machine"]
        locks = [str(x["slot"]) for x in m.get("initial", []) if x.get("locked")]
        summary = f"{m['slots']} 槽，锁定 {', '.join(locks) or '无'}。{proof['reason']}"
        return {"case": "layout", "category": "layout", "context": summary}
    report = inspect_scans(problem, plan, scans)
    check = next((c for c in report["history"] if c["id"] == round_id), None)
    if not check:
        raise ValueError("请选择 checks.json 中存在的轮次 --round")
    issues = {code for row in check["rows"] for code in row["issues"]}
    if not issues:
        category = "match"
    elif len(issues) == 1 and next(iter(issues)) in HINTS:
        category = HINTS[next(iter(issues))]
    else:
        raise ValueError("复合异常或未登记盘码请查看逐槽记录，本次不调用模型")
    details = []
    for row in check["rows"]:
        if row["issues"]:
            refs = "、".join(f"{p['ref']} ({p['x_mm']:g}, {p['y_mm']:g}) mm" for p in row["placements"])
            read = "、".join(p["code"] for p in row["observed"]) or "缺失"
            details.append(f"槽 {row['slot']} 需 {row['expected_code']}，实扫 {read}"
                           + (f"，涉及 {refs}" if refs else "，无对应装配点"))
    tags = [check[k] for k in ("job", "board", "revision", "variant", "side", "id") if check[k]]
    summary = " · ".join(tags) + " · " + ("。".join(details) or "各槽标识一致")
    return {"case": round_id, "category": category, "context": summary}


def _search_text(text):
    """Normalize workshop vocabulary for retrieval only, never changing the raw evidence."""
    word = r"[0-9一二三四五六七八九十]+"
    ordinal = rf"(?:第\s*{word}\s*号?|{word}\s*号)\s*(?:槽位?|站位?|位)"
    text = re.sub(ordinal, "槽位", text)
    text = re.sub(r"槽位\s*(?:和|跟|与|、)\s*槽位", "两个槽位", text)
    text = re.sub(r"飞达|飞打|feeder", "供料器", text, flags=re.I)
    for source, dest in [("过了枪", "扫码"), ("过枪", "扫码"), ("盘签", "标签"), ("卷标", "标签"),
                         ("盘号", "盘码"), ("料站", "槽位"), ("站位", "槽位"), ("双位", "双槽"),
                         ("两格", "两槽"), ("两头", "两边"), ("常驻料", "锁定料")]:
        text = text.replace(source, dest)
    return text


def request_body(questions, model):
    if not 1 <= len(questions) <= 64:
        raise ValueError("需提供 1 至 64 个问题")
    for q in questions:
        if len(name(q, "操作问题")) > 240:
            raise ValueError("请将问题缩短到 240 个字符")
    return {"model": name(model, "本地模型别名"), "encoding_format": "float",
            "input": [_search_text(s) for _, s in LIBRARY] + [_search_text(q) for q in questions]}


def local_query(port, body):
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("端口应为 1 至 65535")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=90)
    try:
        conn.request("POST", "/v1/embeddings", json.dumps(body).encode(),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"本地模型返回 HTTP {response.status}")
        data = parse_json(response.read(MAX_BYTES + 1))
        if data["model"] != body["model"]:
            raise ValueError("服务返回了不同的模型别名")
        rows = sorted(data["data"], key=lambda r: r["index"])
        if ([r["index"] for r in rows] != list(range(len(body["input"])))
                or any(type(r["index"]) is not int for r in rows)):
            raise ValueError("模型返回的索引重复或缺失")
        return [r["embedding"] for r in rows]
    except (KeyError, IndexError, TypeError, http.client.HTTPException) as exc:
        raise RuntimeError("本地模型响应格式无效") from exc
    finally:
        conn.close()


def _unit(values):
    length = math.hypot(*values)
    if length <= 1e-12 or not math.isfinite(length):
        raise ValueError("空向量或无效模型输出")
    return [n / length for n in values]


def _center(vectors, n):
    if not vectors or not isinstance(vectors[0], list) or not 2 <= len(vectors[0]) <= 32768:
        raise ValueError("模型返回的维度无效")
    for row in vectors:
        if (not isinstance(row, list) or len(row) != len(vectors[0])
                or not all(type(x) in (int, float) and abs(x) < 1e12 for x in row)):
            raise ValueError("向量维度不一致或数据无效")
    # The queries do not influence each other. Only the reference library fixes the origin.
    mean = [sum(col) / n for col in zip(*vectors[:n])]
    return [_unit([x - m for x, m in zip(row, mean)]) for row in vectors]


def _features(text):
    terms = Counter()
    for word in re.findall("[a-z0-9]+|[\u4e00-\u9fff]+", text.casefold()):
        if word.isascii():
            terms[word] += 1
        else:
            for char in word:
                terms[char] += 0.65
            terms.update(a + b for a, b in zip(word, word[1:]))
    return terms


def _lexical(texts, n):
    rows = [_features(t) for t in texts]
    freq = Counter(key for row in rows[:n] for key in row)
    keys = sorted({k for row in rows for k in row})
    weights = [1 + math.log((n + 1) / (freq[k] + 1)) for k in keys]
    return [_unit([row[k] * w for k, w in zip(keys, weights)]) for row in rows]


def _scores(matrix, query, *, neighbours):
    scores = {key: [] for key in GUIDES}
    for j, (key, _) in enumerate(LIBRARY):
        cosine = sum(x * y for x, y in zip(matrix[j], matrix[query]))
        scores[key].append(cosine)
    return {key: sum(sorted(values, reverse=True)[:neighbours]) / neighbours
            for key, values in scores.items()}


def rank(questions, vectors):
    """Predict without seeing the expected category, round, plan or other evidence."""
    n = len(LIBRARY)
    texts = [_search_text(s) for _, s in LIBRARY] + [_search_text(q) for q in questions]
    if len(texts) != len(vectors):
        raise ValueError("模型返回的向量数量不符")
    dense = _center(vectors, n)
    sparse = _lexical(texts, n)
    results = []
    for i in range(n, len(texts)):
        # Two supporting examples damp single accidental neighbours in a pooled LM.
        d = _scores(dense, i, neighbours=2)
        s = _scores(sparse, i, neighbours=1)
        h = {k: 0.25 * d[k] + 0.75 * s[k] for k in GUIDES}
        first, second, *_ = sorted(h, key=h.get, reverse=True)
        margin = h[first] - h[second]
        results.append({"choice": first, "score": round(h[first], 6), "margin": round(margin, 6),
                        "confident": h[first] >= 0.12 and margin >= 0.015,
                        "dense_only": max(d, key=d.get), "lexical_only": max(s, key=s.get),
                        "scores": {k: [round(d[k], 6), round(s[k], 6), round(h[k], 6)] for k in h}})
    return results


def assess(evidence, ranking):
    choice = ranking["choice"]
    ok = ranking["confident"] and choice == evidence["category"]
    return {"accepted": ok, "context": evidence["context"],
            "chapter": GUIDES[choice][0] if ok else None,
            "note": GUIDES[choice][1] if ok else None,
            "status": "章节与核验记录相符" if ok else "检索结果未采纳，请按原始记录复查"}


def main(argv=None):
    ap = argparse.ArgumentParser(description="按现场问题检索操作手册，须与已核实的证据相符")
    ap.add_argument("folder", type=Path, help="run 的输出目录")
    ap.add_argument("--round", help="复查编号。已证无解的小例无需指定")
    ap.add_argument("--question", required=True, help="现场问题，勿输入个人或保密信息")
    ap.add_argument("--model", required=True, help="本机 llama-server --alias 名称")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--show-request", action="store_true", help="只查看发给本机服务的文本")
    args = ap.parse_args(argv)
    try:
        def read(filename):
            return load_json(args.folder / (filename + ".json"))
        plan = read("plan")
        evidence = extract(read("problem"), plan, None if isinstance(plan, dict)
                           and plan.get("status") == "infeasible" else read("scans"), args.round)
        questions = [args.question]
        body = request_body(questions, args.model)
        if args.show_request:
            print(dump_json(body), end="")
            return 0
        result = rank(questions, local_query(args.port, body))[0]
        decision = assess(evidence, result)
        print(dump_json({"model": args.model, "retrieval": result, **decision}), end="")
        return 0 if decision["accepted"] else 1
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, RecursionError) as exc:
        print(f"模型说明不可用，排程与复核未改动。{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
