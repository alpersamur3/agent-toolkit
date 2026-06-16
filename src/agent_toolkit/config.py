"""Configuration loader."""
from __future__ import annotations
import os
from pathlib import Path
from typing import Any
import yaml

_CONFIG: dict[str, Any] | None = None
_CONFIG_PATH: Path | None = None


def _default_config_path() -> Path:
    env = os.environ.get("AGENT_TOOLKIT_CONFIG")
    if env:
        return Path(env)
    # search upwards
    here = Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        cand = parent / "config" / "default.yaml"
        if cand.exists():
            return cand
    return Path.cwd() / "config" / "default.yaml"


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    global _CONFIG, _CONFIG_PATH
    p = Path(path) if path else _default_config_path()
    _CONFIG_PATH = p
    if p.exists():
        with open(p, "r", encoding="utf-8") as f:
            _CONFIG = yaml.safe_load(f) or {}
    else:
        _CONFIG = {}
    return _CONFIG


def set_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Install an in-memory config (used by --level presets)."""
    global _CONFIG
    _CONFIG = cfg
    return _CONFIG


def get_config() -> dict[str, Any]:
    if _CONFIG is None:
        load_config()
    assert _CONFIG is not None
    return _CONFIG


def get(key: str, default: Any = None) -> Any:
    """Dotted key lookup: get('shell.timeout_seconds')."""
    cur: Any = get_config()
    for part in key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def base_dir() -> Path:
    """Stable anchor for relative paths (audit log, browser profile, ...).

    The server's CWD is not reliable — when launched by an MCP client (e.g.
    Claude Desktop) it is often a non-writable system directory. Anchor relative
    paths to the project root (parent of the config dir) instead of CWD.
    """
    if _CONFIG_PATH is not None:
        # config/<file>.yaml -> project root is the parent of the config dir
        return _CONFIG_PATH.resolve().parent.parent
    return Path.cwd()
