"""Offline round trip through the official MCP client and a new stdio process."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
import json
from pathlib import Path
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
EXPECTED = {
    2: {"before": "ROUTE", "after": "SAMPLE_MATCH", "reopened": "SAMPLE_MATCH",
        "thin": "STOP", "profile": "STOP", "removed2": "STOP"},
    4: {"before": "POUR", "after": "SAMPLE_MATCH", "reopened": "SAMPLE_MATCH",
        "clean": "SAMPLE_MATCH", "crop": "STOP", "expanded": "STOP", "narrow": "STOP",
        "partial": "STOP", "refresh": "SAMPLE_MATCH", "stale": "STOP"},
    6: {"before": "ROUTE", "wrong-layer": "MOVE_LAYER", "after": "SAMPLE_MATCH",
        "reopened": "SAMPLE_MATCH", "fold": "STOP", "refresh6": "SAMPLE_MATCH",
        "removed": "STOP", "spur": "STOP"},
}


def require(valid, message):
    if not valid:
        raise RuntimeError(message)


@asynccontextmanager
async def connect(server, binding, cli=None):
    args = ["-B", "-X", "utf8", str(server), "--binding", str(binding)]
    if cli:
        args.extend(["--eda", str(cli)])
    params = StdioServerParameters(command=sys.executable, args=args)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=300)) as s:
            info = await s.initialize()
            require(info.serverInfo.name == "edgedesk" and info.serverInfo.version == "0.1.0",
                    "服务器标识或版本不符")
            tools = (await s.list_tools()).tools
            require(len(tools) == 5 and {t.name for t in tools} == {
                "edgedesk_" + k for k in ("lessons", "replay", "check", "compare", "recheck")
            }, "工具清单不符")
            for t in tools:
                require(t.annotations.readOnlyHint and not t.annotations.destructiveHint
                        and t.inputSchema["additionalProperties"] is False, t.name)
            yield s, info.protocolVersion


async def call(session, op, want, error=False, **args):
    result = await session.call_tool("edgedesk_" + op, arguments=args)
    data = result.structuredContent
    require(data and len(result.content) == 1 and json.loads(result.content[0].text) == data,
            "缺少一致的文字和结构化证据")
    require(data.get("status") == want and result.isError == error,
            f"{op} 预期 {want} 实得 {data.get('status')}")
    require(data.get("trainingOnly") is True and all(data.get(k) is False for k in
            ("releaseAuthorized", "hardwareTested", "designWritten")), "使用边界不符")
    require(not any(k in data for k in ("document", "session", "snapshot", "path")), op)
    return data


async def run():
    with tempfile.TemporaryDirectory() as tmp:
        binding = Path(tmp) / "never-paired.json"
        async with connect(HERE / "server.py", binding) as (s, protocol):
            catalog = (await call(s, "lessons", "LESSONS"))["lessons"]
            require({c["lesson"]: set(c["stages"]) for c in catalog} ==
                    {n: set(stages) for n, stages in EXPECTED.items()}, "目录与样例不一致")
            for n, stages in EXPECTED.items():
                for stage, code in stages.items():
                    row = await call(s, "replay", code, lesson=n, stage=stage)
                    require(row["source"] == "recorded" and row["freshReads"] == 0, stage)
                    if stage == "wrong-layer":
                        e = row["evidence"]
                        require(e["drcGroups"] == e["ratlines"] == 0 and
                                set(e["routeLayers"]) == {1, 3}, "错层判定遗漏")
                print(f"EDU-0{n} · {len(stages)} 份存档复算通过")
            await call(s, "check", "UNPAIRED", True, lesson=6)
            await call(s, "compare", "UNPAIRED", True, lesson=2)
            await call(s, "recheck", "UNPAIRED", True, lesson=4)
            await call(s, "replay", "INVALID_INPUT", True, lesson=2, stage="wrong-layer")
            await call(s, "check", "INVALID_INPUT", True, lesson=True)
            bad = await call(s, "check", "INVALID_INPUT", True, lesson=6, sessionId="NO_ECHO")
            require("NO_ECHO" not in str(bad), "意外回显")
            require(not binding.exists(), "不应自动配对")
            print(f"MCP {protocol} · 5 个只读工具，24 份存档及 6 项拒绝检查通过")


if __name__ == "__main__":
    asyncio.run(run())
