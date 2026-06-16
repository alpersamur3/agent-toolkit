"""Built-in permission presets.

Lets one binary serve every permission level via `--level <name>` instead of
shipping a separate release per level. Presets are in-memory dicts (no data
files), so they work identically from source and from a PyInstaller bundle.
"""
from __future__ import annotations
from typing import Any

_BLACKLIST = [
    "format\\s+[a-z]:",
    "del\\s+/[fsq]",
    "rmdir\\s+/s",
    "rm\\s+-rf\\s+/",
    "shutdown\\s+/[rs]",
    "reg\\s+delete",
    "diskpart",
    "cipher\\s+/w",
]


def _base() -> dict[str, Any]:
    return {
        "audit": {"enabled": True, "path": "./logs/audit.jsonl", "log_results": True},
        "killswitch": {"enabled": True, "hotkey": "ctrl+alt+shift+k"},
        "rate_limit": {"input_events": 50, "shell_commands": 10},
        "denied_tools": [],
        "shell": {"blacklist_patterns": list(_BLACKLIST), "allow_admin": False, "timeout_seconds": 60},
        "filesystem": {
            "allowed_paths": [],
            "denied_paths": ["C:/Windows/System32", "C:/Windows/SysWOW64"],
            "use_recycle_bin": True,
        },
        "browser": {"chrome_path": "", "remote_debug_port": 9222,
                    "user_data_dir": "./.chrome-profile", "headless": False},
        "vision": {"tesseract_path": "", "default_lang": "eng"},
        "server": {"http_host": "127.0.0.1", "http_port": 8765, "api_token": ""},
    }


LEVELS = ("readonly", "standard", "elevated", "full", "bypass")


def build(level: str) -> dict[str, Any]:
    """Return a complete config dict for the given permission level."""
    level = (level or "standard").lower()
    if level not in LEVELS:
        raise ValueError(f"Unknown level '{level}'. Choose from: {', '.join(LEVELS)}")
    cfg = _base()
    cfg["permission_level"] = level
    if level in ("elevated", "full", "bypass"):
        cfg["shell"]["allow_admin"] = True
        cfg["shell"]["timeout_seconds"] = 120
    if level == "bypass":
        # everything off except denied_tools + kill-switch
        cfg["shell"]["blacklist_patterns"] = []
        cfg["filesystem"]["denied_paths"] = []
    return cfg
