"""EdgeDesk: a local stdio server. The MCP client never chooses a session or executable."""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import shutil
import sys

from lesson_bridge import BRIDGE, DEFAULT_PAIR, Desk, EXAMPLES, GOALS

LESSON = {"type": "integer", "enum": list(GOALS), "description": "EDU 作业层数，2、4 或 6。"}
STAGE = {"type": "string", "enum": sorted(set().union(*EXAMPLES.values())),
         "description": "从 edgedesk_lessons 选该题的存档阶段。"}
FEEDBACK = {"type": "string", "enum": ["hint", "explain"], "default": "explain",
            "description": "hint 只给线索，explain 返回证据和下一步。"}
SPECS = {
    "edgedesk_lessons": ("选择练习", "列出课程和可回放的实测记录。不读取专业版。", {}),
    "edgedesk_replay": ("复算存档", "复算一份公开记录。只用于教学示例，未读取学生工程。",
                        {"lesson": LESSON, "stage": STAGE}),
    "edgedesk_check": ("检查我的练习", "学生同意后读取配对的当前 PCB，建立本轮基准。"
                       "重开后请直接用 recheck，以免重置基准。",
                       {"lesson": LESSON, "feedback": FEEDBACK}),
    "edgedesk_compare": ("比较改动", "学生修改后重新读同一份作业，与上一次 check 或 compare 对比并更新基准。",
                         {"lesson": LESSON}),
    "edgedesk_recheck": ("保存重开复查", "学生保存、关闭、重新打开同一作业并重新配对后，"
                         "对照上一次符合条件的读数。仅 REVIEW_OK 表示本次练习通过复查。",
                         {"lesson": LESSON}),
}

INSTRUCTIONS = (
    "你是嘉立创 EDA 专业版的 EdgeDesk 助教。先明确二、四、六层哪项练习。"
    "用户只想看例子时用 lessons 和 replay，并说明是存档。未经用户同意不要读板。"
    "检查、比较、重开复查分别使用 check、compare、recheck。"
    "不要替学生改板，不要请求会话标识、代码或文件路径。"
    "尊重只要提示的要求。读数不足或拒绝时停止。任何结果都不能证明实物可用或允许投产。"
)


def config(eda=None, binding=DEFAULT_PAIR):
    args = ["-B", "-X", "utf8", str(Path(__file__).resolve())]
    if eda:
        args.extend(["--eda", str(Path(eda).resolve())])
    if binding != DEFAULT_PAIR:
        args.extend(["--binding", str(binding.resolve())])
    return {"mcpServers": {"edgedesk": {"command": sys.executable, "args": args}}}


async def serve(desk):
    from mcp import types
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server

    server = Server("edgedesk", version=BRIDGE, instructions=INSTRUCTIONS)

    @server.list_tools()
    async def list_tools():
        return [types.Tool(
            name=name, title=title, description=description,
            annotations=types.ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                              openWorldHint=False),
            inputSchema={"type": "object", "properties": props, "additionalProperties": False,
                         "required": [key for key in props if key != "feedback"]})
                for name, (title, description, props) in SPECS.items()]

    # Desk checks exact Python types, allowed stages per lesson and all keys.
    # Reject with a fixed message, without echoing arbitrary input into a model.
    @server.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        data = await asyncio.to_thread(desk.execute, name, arguments)
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=json.dumps(data, ensure_ascii=False))],
            structuredContent=data, isError=bool(data.get("failed")))

    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def main():
    parser = argparse.ArgumentParser(description="EdgeDesk 教学 MCP，默认使用标准输入输出")
    parser.add_argument("--eda", type=Path, help="本机 lceda-pro 可执行文件")
    parser.add_argument("--binding", type=Path, default=DEFAULT_PAIR, help="本机配对记录")
    parser.add_argument("--print-config", action="store_true", help="只打印本机客户端配置")
    args = parser.parse_args()
    if args.print_config:
        print(json.dumps(config(args.eda or shutil.which("lceda-pro"), args.binding),
                         indent=2, ensure_ascii=False))
        return
    asyncio.run(serve(Desk(args.binding, args.eda)))


if __name__ == "__main__":
    main()
