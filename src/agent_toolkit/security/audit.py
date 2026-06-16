"""JSONL audit log."""
from __future__ import annotations
import json
import time
from pathlib import Path
from threading import Lock
from typing import Any

from ..config import get, base_dir

_lock = Lock()


def _path() -> Path | None:
    if not get("audit.enabled", True):
        return None
    p = Path(get("audit.path", "./logs/audit.jsonl"))
    if not p.is_absolute():
        # Anchor to the project root, NOT the (possibly non-writable) CWD.
        p = base_dir() / p
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
    except Exception:
        return None
    return p


def log(tool: str, params: dict[str, Any], result: Any = None, error: str | None = None) -> None:
    # Audit logging must NEVER break a tool call. Swallow all failures.
    try:
        p = _path()
        if not p:
            return
        record = {
            "ts": time.time(),
            "tool": tool,
            "params": _safe(params),
            "error": error,
        }
        if get("audit.log_results", True) and result is not None:
            record["result"] = _safe(result, max_len=2000)
        line = json.dumps(record, ensure_ascii=False, default=str)
        with _lock:
            with open(p, "a", encoding="utf-8") as f:
                f.write(line + "\n")
    except Exception:
        return


def _safe(obj: Any, max_len: int = 1000) -> Any:
    try:
        s = json.dumps(obj, default=str)
        if len(s) > max_len:
            return s[:max_len] + "...<truncated>"
        return obj
    except Exception:
        return repr(obj)[:max_len]
