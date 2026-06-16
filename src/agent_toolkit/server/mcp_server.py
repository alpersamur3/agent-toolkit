"""MCP stdio server. Exposes all registered tools to MCP-compatible agents."""
from __future__ import annotations
import asyncio
import json
import sys
from typing import Any

import argparse

from ..config import load_config, set_config
from ..presets import build as build_preset, LEVELS
from ..registry import REGISTRY, call as call_tool, call_mcp, list_tools
from ..security import killswitch
from .. import modules  # registers tools  # noqa: F401


async def _run_stdio() -> None:
    """Minimal MCP-over-stdio implementation (JSON-RPC 2.0).
    Avoids depending on a specific mcp lib API; speaks the wire format directly.
    """
    loop = asyncio.get_running_loop()

    async def read_message() -> dict | None:
        # Read either Content-Length framed or line-delimited JSON
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            return None
        line = line.strip()
        if not line:
            return await read_message()
        if line.startswith("Content-Length:"):
            length = int(line.split(":", 1)[1].strip())
            # consume blank line
            await loop.run_in_executor(None, sys.stdin.readline)
            data = await loop.run_in_executor(None, sys.stdin.read, length)
            return json.loads(data)
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            return None

    def write(obj: dict) -> None:
        s = json.dumps(obj, default=str, ensure_ascii=False)
        sys.stdout.write(s + "\n")
        sys.stdout.flush()

    while True:
        msg = await read_message()
        if msg is None:
            break
        method = msg.get("method")
        msg_id = msg.get("id")
        params = msg.get("params") or {}
        try:
            if method == "initialize":
                result = {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "agent-toolkit", "version": "0.1.0"},
                    "capabilities": {"tools": {"listChanged": False}},
                }
            elif method == "tools/list":
                result = {"tools": list_tools()}
            elif method == "tools/call":
                name = params.get("name")
                args = params.get("arguments") or {}
                out = call_mcp(name, **args)
                # MCP expects content array
                result = {
                    "content": [{"type": "text", "text": json.dumps(out, default=str, ensure_ascii=False)}],
                    "isError": False,
                }
            elif method == "ping":
                result = {}
            elif method and method.startswith("notifications/"):
                # one-way; no reply
                continue
            else:
                if msg_id is not None:
                    write({"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"unknown method {method}"}})
                continue
            if msg_id is not None:
                write({"jsonrpc": "2.0", "id": msg_id, "result": result})
        except Exception as e:
            if msg_id is not None:
                write({"jsonrpc": "2.0", "id": msg_id,
                       "error": {"code": -32000, "message": str(e), "data": type(e).__name__}})


def main() -> None:
    # Force UTF-8 on stdin/stdout so \ufffd and other non-ASCII chars survive
    # the charmap codec on Windows.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="agent-toolkit", description="agent-toolkit MCP stdio server")
    ap.add_argument("--level", choices=LEVELS, help="use a built-in permission preset")
    ap.add_argument("--config", help="path to a config YAML (overrides AGENT_TOOLKIT_CONFIG)")
    args, _ = ap.parse_known_args()
    if args.level:
        set_config(build_preset(args.level))
    else:
        load_config(args.config)
    killswitch.start()
    asyncio.run(_run_stdio())


if __name__ == "__main__":
    main()
