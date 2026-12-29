"""python -m reelplan.desk serve | check | verify | showcase"""

import argparse
import sys
from pathlib import Path

from ..files import atomic_write, load_json, write_json
from .app import render_kit, serve, site
from .requirements import BOUNDARY
from .review import handoff, review, verify_record, EXAMPLES
from .snapshot import LIMIT
from .localdraft import configured, run as local_draft


def _file(path):
    if not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError("需要不超过 12 MiB 的工程或工单文件")
    return load_json(path)


def _output(path):
    if path.exists() or path.is_symlink():
        raise ValueError("输出位置已存在，请另选名称")
    return path


def _inputs(p):
    pick = p.add_mutually_exclusive_group(required=True)
    pick.add_argument("--input", type=Path, help="CLI 取数生成的 JSON 快照")
    pick.add_argument("--sample", choices=tuple(EXAMPLES))
    p.add_argument("--previous", type=Path, help="同一板号的上版快照")
    p.add_argument("--order", type=Path, help="原运行目录，或含 problem、plan 和可选 scans 的工单包 JSON")
    p.add_argument("--scans", type=Path, help="配合原运行目录使用，指定 record 保存的扫码日志")
    p.add_argument("--need", help="客户原话，精确锁料可用 R1=C25804")
    p.add_argument("--slots", type=int)
    p.add_argument("--quantity", type=int)
    p.add_argument("--side", choices=("Top", "Bottom"))
    p.add_argument("--boundary", choices=tuple(BOUNDARY))
    p.add_argument("--evidence", help="外置交付说明，仅作人工备注")
    p.add_argument("--separate", action="append", metavar="位号=工序依据")
    old = p.add_mutually_exclusive_group()
    old.add_argument("--previous-separate", action="append", metavar="位号=基准版工序依据",
                     help="单独指定上版工序。默认两版按各自存在的位号共用 --separate")
    old.add_argument("--previous-none", action="store_true", help="基准版不单列任何工序")


def _request(args):
    request = {"sample": args.sample} if args.sample else {"current": _file(args.input)}
    if args.previous:
        request["previous"] = _file(args.previous)
    if args.order and args.order.is_dir():
        # Accept only these two known files under the explicitly chosen run directory.
        bundle = {key: _file(args.order / (key + ".json")) for key in ("problem", "plan")}
        if args.scans:
            bundle["scans"] = _file(args.scans)
        request["order"] = bundle
    elif args.scans:
        raise ValueError("--scans 只能与指定原运行目录的 --order 一起使用")
    elif args.order:
        request["order"] = _file(args.order)
    opts = {n: getattr(args, n) for n in ("need", "slots", "quantity", "side", "boundary", "evidence")
            if getattr(args, n) is not None}
    for field in ("separate", "previous_separate"):
        values = getattr(args, field)
        if not values:
            continue
        notes = {}
        for value in values:
            ref, _, why = value.partition("=")
            if ref in notes or not why:
                raise ValueError(f"--{field.replace('_', '-')} 应为不重复的 位号=工序依据")
            notes[ref] = why
        opts[field] = notes
    if args.previous_none:
        opts["previous_separate"] = {}
    request["options"] = opts
    return request


def main(argv=None):
    ap = argparse.ArgumentParser(description="换线尺 · 工程核对台。另用 python -m reelplan.desk.capture 读取工程副本。")
    subs = ap.add_subparsers(dest="action")
    web = subs.add_parser("serve", help="在本机打开核对台")
    web.add_argument("--port", type=int, default=0)
    web.add_argument("--no-browser", action="store_true")
    web.add_argument("--picker", action="store_true", help="允许用户在本机系统对话框选择 .eprj3 工程")
    for flag in ("--llama-completion", "--gguf"):
        web.add_argument(flag, type=Path)
    draft = subs.add_parser("draft", help="可选，本机 GGUF 起草追问，无须云端密钥")
    _inputs(draft)
    draft.add_argument("--llama-completion", type=Path, required=True)
    draft.add_argument("--gguf", type=Path, required=True)
    draft.add_argument("--out", type=Path, required=True)
    check = subs.add_parser("check", help="以相同规则生成交接单和可重算记录")
    _inputs(check)
    check.add_argument("--out", type=Path, required=True)
    verify = subs.add_parser("verify", help="从原输入重算并核对已存的 JSON 记录")
    _inputs(verify)
    verify.add_argument("--report", type=Path, required=True)
    showcase = subs.add_parser("showcase", help="把所有自带案例重算成可浏览的离线记录")
    showcase.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    try:
        if args.action in (None, "serve"):
            port = getattr(args, "port", 0)
            if not 0 <= port <= 65535:
                raise ValueError("端口范围为 0 到 65535")
            serve(port, not getattr(args, "no_browser", False),
                  configured(getattr(args, "llama_completion", None), getattr(args, "gguf", None)),
                  getattr(args, "picker", False))
        elif args.action == "draft":
            dest = _output(args.out)
            result = review(_request(args))
            questions = local_draft(result, configured(args.llama_completion, args.gguf))
            write_json(dest, questions)
            print(f"已生成 {len(questions['draft'])} 组追问草案，发送前须人工复核。")
        elif args.action == "showcase":
            dest = _output(args.out)
            atomic_write(dest, render_kit())
            print(dest)
        elif args.action == "verify":
            print("记录重算一致", verify_record(_request(args), load_json(args.report)))
        else:
            dest = _output(args.out)
            result = review(_request(args))
            page = site([result])
            dest.mkdir(parents=True)
            write_json(dest / "review.json", result)
            atomic_write(dest / "handoff.txt", handoff(result))
            atomic_write(dest / "index.html", page)
            t = result["totals"]
            print(f"{result['title']} · 需处理 {t['block']} · 待确认 {t['ask']} · 局部依据 {t['seen']}")
            print(f"核对记录 {result['review_id']}\n{dest / 'index.html'}")
            if result["status"] == "block":
                return 3
        return 0
    except (ValueError, OSError, RecursionError, OverflowError) as exc:
        print(f"未完成 · {str(exc)[:260]}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
