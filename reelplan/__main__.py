"""python -m reelplan · offline changeover planning and traceable reel checks."""

import argparse
from pathlib import Path
import sys

from . import __version__
from .files import dump_json, load_json
from .report import render
from .sheet import action_csv
from .workflow import STRATEGIES, append_round, calculate, publish, verify

LABELS = dict(input="原始顺序", greedy="单起点贪心", multistart="多起点贪心", joint="联合排程")
STATUS = dict(infeasible="不可行", unknown="未决", feasible="可行", optimal="已证最优",
              passed="本工单通过", blocked="拦截", pending="待核")


def _show_check(check):
    print(f"  {check['id']}  工单 {check['job']}  {STATUS[check['status']]}")
    for row in check["rows"]:
        if not row["issues"]:
            continue
        scanned = ", ".join(p["code"] for p in row["observed"]) or "未扫"
        print(f"    槽 {row['slot']}  应为 {row['expected_code'] or '空'}  读到 {scanned}  {row['message']}")
        for p in row["placements"]:
            print(f"      {check['board']} / {check['revision']} / {check['variant']} / {p['side']}"
                  f"  {p['ref']} ({p['x_mm']:g}, {p['y_mm']:g}) mm")


def _summarize(a):
    if "audit" in a:
        c = a["audit"]["counts"]
        print(f"位号核对  应贴 {c['include']}  排除 {c['exclude']}  待核 {c['review']}")
        for message in a["audit"]["errors"]:
            print("  ×", message)
    if "plan" not in a:
        return
    for strategy in STRATEGIES:
        p = a["comparison"]["plans"][strategy]
        order = " → ".join(s["job"] for s in p["steps"])
        cost = f"{p['totals']['loads']} 次" if p["totals"] else "—"
        print(f"{LABELS[strategy]}  {cost}  {STATUS[p['status']]}  {order}")
    if "replay" in a:
        print("采用方案  " + LABELS[a["plan"]["strategy"]])
    print(a["plan"]["reason"])
    if "replay" in a:
        print(f"独立回放  通过  装入 {a['replay']['totals']['loads']} 次")
    if "oracle" in a:
        truth = a["oracle"]
        value = f"  最少 {truth['loads']} 次" if truth["status"] == "optimal" else ""
        print(f"微型穷举  {STATUS[truth['status']]}{value}  {truth['reason']}")
    if "checks" in a:
        print("扫码来源  " + ("已绑定需求与动作单" if a["checks"]["binding"] == "paired"
                              else "未绑定的演示输入，不能证明本次实扫"))
        for check in a["checks"]["history"]:
            _show_check(check)
        if a["checks"]["unscanned"]:
            print("其余工单未扫码  " + "、".join(a["checks"]["unscanned"]))


def _run(args):
    items, code = calculate(args.input, scans=args.scans, budget=args.budget,
                            oracle_budget=args.oracle_budget if args.oracle else None,
                            require_all=args.require_all, require_bound=args.require_bound)
    csv = action_csv(items["problem"], items["plan"]) if "replay" in items else None
    html = render(items, code, require_all=args.require_all, require_bound=args.require_bound)
    publish(args.out, items, code, csv=csv, html=html, protect=[args.input, args.scans],
            require_all=args.require_all, require_bound=args.require_bound)
    _summarize(items)
    print(f"输出  {args.out / 'run.json'}")
    print(f"报告  {args.out / 'report.html'}")
    return code


def _record(args):
    problem, plan = load_json(args.problem), load_json(args.plan)
    result = append_round(args.log, problem, plan, args.job, args.id, args.read)
    _show_check(result)
    return 0 if result["status"] == "passed" else 1


def _verify(args):
    result = verify(args.folder)
    print(dump_json(result), end="")
    return 0


def _export(args):
    from .eda import export
    print(f"工程副本  {args.project.name}  ·  {args.board} / {args.revision} / {args.variant}", flush=True)
    info = export(args.project, args.out, board=args.board, revision=args.revision,
                  variant=args.variant, pcb=args.pcb, eda=args.eda)
    print(f"专业版 {info['client']}  {info['mode']}  PCB {info['pcb_title']}")
    print(f"BOM {info['bom_rows']} 行  坐标 {info['pnp_rows']} 行  会话已关闭  源工程未改动")
    print(f"输出  {args.out / 'source.json'}")
    return 0


def parser():
    root = argparse.ArgumentParser(prog="reelplan", description="换线尺 · 单机混产排程和上料复查")
    root.add_argument("--version", action="version", version="ReelPlan " + __version__)
    subs = root.add_subparsers(dest="command", required=True)
    export_cmd = subs.add_parser("export", help="通过嘉立创 EDA 专业版导出工程副本的 BOM 和坐标")
    export_cmd.add_argument("project", type=Path, help="本地 .eprj3 工程文件")
    export_cmd.add_argument("--out", type=Path, required=True, help="全新的输出目录")
    export_cmd.add_argument("--board", required=True, help="板号")
    export_cmd.add_argument("--revision", required=True, help="版次")
    export_cmd.add_argument("--variant", required=True, help="装配配置")
    export_cmd.add_argument("--pcb", help="多 PCB 工程须提供唯一的 PCB 标题或 UUID")
    export_cmd.add_argument("--eda", help="专业版可执行文件的完整路径")
    export_cmd.set_defaults(func=_export)
    run = subs.add_parser("run", help="读两表或简化需求，排程、回放并生成证据")
    run.add_argument("input", type=Path, help="batch.json 或 problem.json")
    run.add_argument("--out", type=Path, required=True, help="专用结果目录")
    run.add_argument("--oracle", action="store_true", help="小例独立穷举")
    run.add_argument("--oracle-budget", type=int, default=2_000_000, help="穷举上限")
    run.add_argument("--budget", type=int, default=200_000, help="每种策略的搜索预算")
    run.add_argument("--scans", type=Path, help="槽号和盘码记录 JSON")
    run.add_argument("--require-all", action="store_true", help="要求所有工单都有通过记录")
    run.add_argument("--require-bound", action="store_true", help="只允许同时绑定需求和动作单的复查日志")
    run.set_defaults(func=_run)
    record = subs.add_parser("record", help="追加一轮槽号和盘码并即时复核")
    record.add_argument("problem", type=Path)
    record.add_argument("plan", type=Path)
    record.add_argument("--log", type=Path, required=True, help="独立保存的新记录文件，后续追加")
    record.add_argument("--job", required=True, help="工单编号")
    record.add_argument("--id", required=True, help="不重复的复查编号")
    record.add_argument("--read", action="extend", nargs="*", default=[],
                        help="本轮完整记录，例如 1=TR-L 2=TR-C 3=TR-A。多组 --read 按输入顺序合并")
    record.set_defaults(func=_record)
    check = subs.add_parser("verify", help="核对结果文件摘要并重新执行独立检查")
    check.add_argument("folder", type=Path)
    check.set_defaults(func=_verify)
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError, RuntimeError, RecursionError) as exc:
        print(f"未完成  {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
