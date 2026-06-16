"""Permission gating: levels + per-tool whitelist + path/command checks."""
from __future__ import annotations
import re
from pathlib import Path
from typing import Iterable

from ..config import get


class PermissionError_(Exception):
    pass


# Tool category -> minimum required level
# bypass = full + skips shell blacklist, FS sandbox and rate limit (no guardrails
# except denied_tools and the kill-switch, which always apply).
LEVEL_ORDER = {"readonly": 0, "standard": 1, "elevated": 2, "full": 3, "bypass": 4}


def is_bypass() -> bool:
    return get("permission_level", "standard") == "bypass"

TOOL_LEVEL = {
    # readonly
    "screen.": "readonly",
    "vision.": "readonly",
    "window.list": "readonly",
    "window.get_active": "readonly",
    "window.get_ui_tree": "readonly",
    "process.list": "readonly",
    "process.get_info": "readonly",
    "filesystem.read": "readonly",
    "filesystem.list": "readonly",
    "filesystem.search": "readonly",
    "filesystem.get_info": "readonly",
    "system.get": "readonly",
    "system.network_info": "readonly",
    "system.get_clipboard": "readonly",
    "system.get_installed_apps": "readonly",
    "browser.get": "readonly",
    "browser.screenshot": "readonly",
    # standard
    "input.": "standard",
    "shell.run_cmd": "standard",
    "shell.run_powershell": "standard",
    "shell.run_background": "standard",
    "process.launch": "standard",
    "window.": "standard",
    "filesystem.write": "standard",
    "filesystem.append": "standard",
    "filesystem.move": "standard",
    "filesystem.copy": "standard",
    "filesystem.zip": "standard",
    "filesystem.unzip": "standard",
    "browser.": "standard",
    "system.set_clipboard": "standard",
    "system.volume": "standard",
    "system.brightness": "standard",
    "system.env_get": "readonly",
    "system.env_set": "elevated",
    # elevated
    "shell.run_as_admin": "elevated",
    "process.kill": "elevated",
    "process.set_priority": "elevated",
    "filesystem.delete": "elevated",
    "system.registry_read": "elevated",
    "system.registry_write": "elevated",
    "system.lock_screen": "standard",
    "system.sleep": "elevated",
    # full
    "system.shutdown": "full",
    "system.restart": "full",
}


def _level_for_tool(tool: str) -> str:
    # longest prefix match
    matches = [k for k in TOOL_LEVEL if tool == k or tool.startswith(k)]
    if not matches:
        return "standard"
    matches.sort(key=len, reverse=True)
    return TOOL_LEVEL[matches[0]]


def check_tool_allowed(tool: str) -> None:
    denied = get("denied_tools", []) or []
    if tool in denied:
        raise PermissionError_(f"Tool '{tool}' is hard-blocked by config (denied_tools)")
    cur = get("permission_level", "standard")
    needed = _level_for_tool(tool)
    if LEVEL_ORDER.get(cur, 1) < LEVEL_ORDER.get(needed, 1):
        raise PermissionError_(
            f"Tool '{tool}' requires level '{needed}' but current is '{cur}'"
        )


def check_command_allowed(cmd: str) -> None:
    if is_bypass():
        return
    patterns: Iterable[str] = get("shell.blacklist_patterns", []) or []
    for pat in patterns:
        if re.search(pat, cmd, re.IGNORECASE):
            raise PermissionError_(f"Command blocked by blacklist pattern: {pat!r}")


def check_path_allowed(path: str | Path, write: bool = False) -> Path:
    p = Path(path).resolve()
    if is_bypass():
        return p
    denied = [Path(x).resolve() for x in (get("filesystem.denied_paths", []) or [])]
    for d in denied:
        try:
            p.relative_to(d)
            raise PermissionError_(f"Path is in denied area: {d}")
        except ValueError:
            pass
    allowed = [Path(x).resolve() for x in (get("filesystem.allowed_paths", []) or [])]
    if allowed:
        ok = False
        for a in allowed:
            try:
                p.relative_to(a)
                ok = True
                break
            except ValueError:
                continue
        if not ok:
            raise PermissionError_(f"Path is outside allowed paths: {p}")
    return p
