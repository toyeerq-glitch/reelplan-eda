"""One reproducible run. Stale outputs must not masquerade as a successful plan."""

from pathlib import Path
import re
import time

from . import __version__
from .files import atomic_write, dump_json, fingerprint, load_json, sha, write_json
from .ingest import audit_batch
from .machine import validate_problem
from .oracle import oracle
from .replay import replay
from .scan import inspect_scans, trace_by_part
from .solver import solve

STRATEGIES = ("input", "greedy", "multistart", "joint")
ASSETS = {"audit.json", "problem.json", "plan.json", "comparison.json", "replay.json",
          "oracle.json", "scans.json", "checks.json", "report.html", "summary.json", "actions.csv"}


def _read(path):
    data = load_json(path)
    if isinstance(data, dict) and data.get("schema") == "reelplan.batch.v1":
        return audit_batch(path)
    validate_problem(data)
    for job in data["jobs"]:
        trace_by_part(job)
    return None, data


def _selected(plans):
    """Choose among replayed candidates, even if another search exhausted its budget."""
    if set(plans) != set(STRATEGIES) or any(
            p["strategy"] != key or p["status"] not in ("optimal", "feasible", "infeasible", "unknown")
            for key, p in plans.items()):
        raise ValueError("策略名称或状态不符")
    feasible = [k for k in reversed(STRATEGIES) if plans[k]["status"] in ("optimal", "feasible")]
    impossible = [k for k in reversed(STRATEGIES) if plans[k]["status"] == "infeasible"]
    if not feasible:
        return impossible[0] if impossible else "joint"
    if impossible:
        raise ValueError("策略之间的可行性结论冲突")
    winner = min(feasible, key=lambda k: (plans[k]["totals"]["loads"], plans[k]["status"] != "optimal"))
    if any(plans[k]["status"] == "optimal"
           and plans[k]["totals"]["loads"] != plans[winner]["totals"]["loads"] for k in feasible):
        raise ValueError("策略之间的最优性结论冲突")
    return winner


def _compare(problem, budget):
    plans, checked = {}, {}
    for strategy in STRATEGIES:
        plan = solve(problem, strategy, budget=budget)
        plans[strategy] = plan
        if plan["status"] in ("optimal", "feasible"):
            check = replay(problem, plan)
            if not check["ok"]:
                raise RuntimeError(f"{strategy} 动作单回放失败，{check['message']}")
            checked[strategy] = check
    return {"schema": "reelplan.comparison.v1", "plans": plans, "replayed": checked,
            "selected": _selected(plans)}


def _proof(problem, plan, oracle_budget):
    answer = oracle(problem, budget=oracle_budget)
    status = answer["status"]
    if status == "unknown" or plan["status"] == "unknown":
        return answer
    if (status == "infeasible") != (plan["status"] == "infeasible"):
        raise RuntimeError("穷举和排程的可行性不符")
    if status == "optimal":
        if plan["totals"]["loads"] < answer["loads"] or plan["lower_bound"] > answer["loads"]:
            raise RuntimeError("计划或下界超出独立穷举结果")
        if plan["status"] == "optimal" and answer["loads"] != plan["totals"]["loads"]:
            raise RuntimeError("最优值与独立穷举结果不符")
    return answer


def calculate(path, *, scans=None, budget=200_000, oracle_budget=None, require_all=False,
              require_bound=False):
    """Collect immutable inputs, decisions and independent checks before writing."""
    if require_all and scans is None:
        raise ValueError("--require-all 需配合 --scans")
    if require_bound and scans is None:
        raise ValueError("--require-bound 需配合 --scans")
    audit, problem = _read(path)
    artifacts = {"audit": audit} if audit is not None else {}
    if problem is None:
        return artifacts, 2
    artifacts["problem"] = problem
    comparison = _compare(problem, budget)
    winner = comparison["selected"]
    plan = comparison["plans"][winner]
    artifacts.update(plan=plan, comparison=comparison)
    if oracle_budget is not None:
        artifacts["oracle"] = _proof(problem, plan, oracle_budget)
    if plan["status"] == "infeasible":
        return artifacts, 3
    if plan["status"] == "unknown":
        return artifacts, 4
    artifacts["replay"] = comparison["replayed"][winner]
    if scans is not None:
        events = load_json(scans)
        check = inspect_scans(problem, plan, events)
        if require_bound and check["binding"] != "paired":
            raise ValueError("扫码输入未绑定当前需求和动作单，请使用 record 记录的日志")
        artifacts.update(scans=events, checks=check)
        if not check["checked_jobs_ok"] or (require_all and not check["all_jobs_ok"]):
            return artifacts, 1
    return artifacts, 0


def _check_manifest(folder: Path):
    if (folder / "run.json").is_symlink():
        raise ValueError("不能使用链接作为运行清单")
    manifest = load_json(folder / "run.json")
    if not isinstance(manifest, dict) or manifest.get("schema") != "reelplan.run.v1":
        raise ValueError("运行清单版本或文件类型不符")
    files = manifest.get("files")
    if not isinstance(files, dict) or not files or set(files) - ASSETS:
        raise ValueError("运行清单文件名无效")
    for filename, digest in files.items():
        path = folder / filename
        if path.is_symlink() or not path.is_file() or sha(path.read_bytes()) != digest:
            raise ValueError(f"{filename} 已改变或丢失，请检查证据或换用新输出目录")
    return manifest


def publish(folder, artifacts, code, *, html=None, csv=None, protect=(), require_all=False,
            require_bound=False):
    """Only replace unchanged, previously generated assets. Keep unrelated files."""
    out = Path(folder).resolve()
    files = {key + ".json": dump_json(value).encode("utf-8") for key, value in artifacts.items()}
    if html is not None:
        files["report.html"] = html.encode("utf-8")
    if csv is not None:
        files["actions.csv"] = csv.encode("utf-8-sig")
    if set(files) - ASSETS:
        raise ValueError("含未定义的结果文件")
    paths = {Path(p).resolve() for p in protect if p}
    if any((out / f).resolve() in paths for f in ASSETS | {"run.json"}):
        raise ValueError("拒绝覆盖输入文件，请另选输出目录")
    out.mkdir(parents=True, exist_ok=True)
    meta = out / "run.json"
    owned = set(_check_manifest(out)["files"]) if meta.exists() else set()
    for f in ASSETS - owned:
        if (out / f).exists() or (out / f).is_symlink():
            raise ValueError(f"输出目录已有非本次生成的 {f}，请另选目录")
    manifest = {"schema": "reelplan.run.v1", "version": __version__, "exit": code,
                "require_all": require_all, "require_bound": require_bound,
                "files": {key: sha(data) for key, data in sorted(files.items())}}
    for f in owned - set(files):
        (out / f).unlink()
    for f, data in files.items():
        atomic_write(out / f, data)
    write_json(meta, manifest)
    return manifest


def verify(folder):
    """Malformed evidence is a validation error, never a partial success."""
    try:
        return _verify(folder)
    except (KeyError, AttributeError, TypeError, IndexError, OverflowError) as exc:
        raise ValueError("复验记录字段缺失或类型无效") from exc


def _verify(folder):
    root = Path(folder)
    meta = _check_manifest(root)
    payload = {Path(f).stem: load_json(root / f) for f in meta["files"] if f.endswith(".json")}
    if not {"problem", "plan", "replay", "comparison"} <= set(payload):
        raise ValueError("此批没有可独立回放的完整动作单")
    problem, plan = payload["problem"], payload["plan"]
    validate_problem(problem)
    for job in problem["jobs"]:
        trace_by_part(job)
    if not replay(problem, plan)["ok"]:
        raise ValueError("独立回放失败")
    compare = payload["comparison"]
    winner = _selected(compare["plans"])
    if compare.get("selected", winner) != winner or compare["plans"][winner] != plan:
        raise ValueError("动作单和策略比较不符")
    if set(compare["replayed"]) != {k for k, p in compare["plans"].items()
                                     if p["status"] in ("optimal", "feasible")}:
        raise ValueError("已回放策略与可执行方案不一致")
    for key, candidate in compare["plans"].items():
        if candidate["status"] in ("optimal", "feasible"):
            result = replay(problem, candidate)
            if not result["ok"] or result != compare["replayed"].get(key):
                raise ValueError(f"策略 {key} 回放结果不一致")
    if payload["replay"] != compare["replayed"][winner]:
        raise ValueError("回放记录与动作不一致")
    require_all = meta.get("require_all", False)
    require_bound = meta.get("require_bound", False)
    if type(require_all) is not bool or type(require_bound) is not bool:
        raise ValueError("扫码覆盖范围标志无效")
    expected_exit = 0
    if "scans" in payload or "checks" in payload or require_all or require_bound:
        checks = inspect_scans(problem, plan, payload.get("scans"))
        if require_bound and checks["binding"] != "paired":
            raise ValueError("扫码记录未同时绑定需求与动作单")
        if checks != payload.get("checks"):
            raise ValueError("复查历史与扫描输入不符")
        expected_exit = int(not checks["all_jobs_ok" if require_all else "checked_jobs_ok"])
    if type(meta.get("exit")) is not int or meta["exit"] != expected_exit:
        raise ValueError("运行清单退出码与复查判定不符")
    if "oracle" in payload:
        bound = payload["oracle"]["stats"]["budget"]
        if _proof(problem, plan, bound) != payload["oracle"]:
            raise ValueError("独立穷举结果与记录不符")
    if "actions.csv" in meta["files"]:
        from .sheet import action_csv
        if action_csv(problem, plan).encode("utf-8-sig") != (root / "actions.csv").read_bytes():
            raise ValueError("动作 CSV 与回放通过的方案不符")
    if "report.html" in meta["files"] and meta.get("version") == __version__:
        from .report import render
        html = render(payload, expected_exit, require_all=require_all, require_bound=require_bound)
        if html.encode("utf-8") != (root / "report.html").read_bytes():
            raise ValueError("报告与当前版本重建结果不符，请用生成时的源码版本复验")
    return {"ok": True, "files": len(meta["files"]), "exit": meta["exit"], "selected": winner,
            "all_jobs_scanned_ok": payload.get("checks", {}).get("all_jobs_ok"),
            "scan_binding": payload.get("checks", {}).get("binding"),
            "loads": plan["totals"]["loads"], "problem_sha256": fingerprint(problem)}


def append_round(path, problem, plan, job, identity, raw):
    """Serialize the entire read/validate/append/replace operation across processes."""
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    lock = dest.with_name("." + dest.name + ".lock")
    until = time.monotonic() + 3
    while True:
        try:
            lock.touch(mode=0o600, exist_ok=False)
            break
        except FileExistsError as exc:
            if time.monotonic() >= until:
                raise ValueError(f"扫码日志忙，未写入。请稍后重试或检查 {lock.name}") from exc
            time.sleep(0.025)
    try:
        return _append_locked(dest, problem, plan, job, identity, raw)
    finally:
        lock.unlink(missing_ok=True)


def _append_locked(dest, problem, plan, job, identity, raw):
    """Persist full observations only after validating the accumulated history."""
    if dest.is_symlink():
        raise ValueError("扫码记录不可为链接")
    events = {"schema": "reelplan.scans.v1",
              "problem_sha256": fingerprint(problem), "plan_sha256": fingerprint(plan), "checks": []}
    if dest.exists():
        previous = load_json(dest)
        inspect_scans(problem, plan, previous)
        if any(previous.get(k) != events[k] for k in ("problem_sha256", "plan_sha256")):
            raise ValueError("已有记录未绑定同一批次与动作单，不能追加")
        events = previous
    rows = []
    for token in raw:
        slot, sep, code = token.partition("=")
        if not sep or not re.fullmatch("[0-9]+", slot):
            raise ValueError("请按 槽号=盘码 录入，例如 3=TR-A")
        rows.append({"slot": int(slot), "code": code})
    events["checks"].append({"id": identity, "job": job, "readings": rows})
    result = inspect_scans(problem, plan, events)
    write_json(dest, events)
    return result["history"][-1]
