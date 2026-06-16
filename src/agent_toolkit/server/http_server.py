"""HTTP/REST server. Exposes tools via JSON over HTTP for any agent framework."""
from __future__ import annotations
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
import uvicorn

import argparse

from ..config import load_config, get, set_config
from ..presets import build as build_preset, LEVELS
from ..registry import REGISTRY, call_mcp, list_tools, _MCP_TO_INTERNAL
from ..security import killswitch
from .. import modules  # noqa: F401


def create_app() -> FastAPI:
    app = FastAPI(title="agent-toolkit", version="0.1.0")

    @app.middleware("http")
    async def auth_mw(request: Request, call_next):
        token = get("server.api_token", "") or ""
        if token:
            hdr = request.headers.get("authorization", "")
            if hdr != f"Bearer {token}":
                return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)

    @app.get("/health")
    def health():
        return {"ok": True, "killswitch_engaged": killswitch.is_engaged()}

    @app.get("/tools")
    def tools_list():
        return {"tools": list_tools()}

    @app.post("/tools/{name}")
    async def tools_call(name: str, request: Request):
        # Accept both MCP-safe names (underscores, as listed by /tools) and
        # legacy dotted names.
        if name not in _MCP_TO_INTERNAL and name not in REGISTRY:
            raise HTTPException(404, f"unknown tool {name}")
        body: dict[str, Any] = {}
        try:
            body = await request.json()
        except Exception:
            body = {}
        try:
            result = call_mcp(name, **body)
            return {"ok": True, "result": result}
        except Exception as e:
            raise HTTPException(400, f"{type(e).__name__}: {e}")

    @app.post("/killswitch/engage")
    def ks_engage():
        killswitch.engage(); return {"engaged": True}

    @app.post("/killswitch/reset")
    def ks_reset():
        killswitch.reset(); return {"engaged": False}

    @app.post("/config/reload")
    def config_reload():
        """Reload config/default.yaml without restarting server."""
        load_config()
        return {
            "ok": True,
            "permission_level": get("permission_level"),
            "shell_allow_admin": get("shell.allow_admin"),
            "blacklist_count": len(get("shell.blacklist_patterns") or []),
        }

    @app.get("/config")
    def config_view():
        """View current effective config (excluding secrets)."""
        from ..config import get_config
        import copy
        cfg = copy.deepcopy(get_config())
        if cfg.get("server", {}).get("api_token"):
            cfg["server"]["api_token"] = "***"
        return cfg

    return app


def main() -> None:
    ap = argparse.ArgumentParser(prog="agent-toolkit-http", description="agent-toolkit HTTP server")
    ap.add_argument("--level", choices=LEVELS, help="use a built-in permission preset")
    ap.add_argument("--config", help="path to a config YAML (overrides AGENT_TOOLKIT_CONFIG)")
    ap.add_argument("--host", help="bind host (default from config)")
    ap.add_argument("--port", type=int, help="bind port (default from config)")
    args, _ = ap.parse_known_args()
    if args.level:
        set_config(build_preset(args.level))
    else:
        load_config(args.config)
    killswitch.start()
    app = create_app()
    host = args.host or get("server.http_host", "127.0.0.1")
    port = int(args.port or get("server.http_port", 8765))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
