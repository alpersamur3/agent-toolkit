"""Shell: cmd, powershell, admin elevation, background processes."""
from __future__ import annotations
import subprocess
import sys
import uuid
from typing import Any

from ..config import get
from ..registry import tool
from ..security.permissions import check_command_allowed, PermissionError_

_BG_PROCS: dict[str, subprocess.Popen] = {}


def _run(cmd: list[str] | str, shell: bool, timeout: int | None, cwd: str = "") -> dict[str, Any]:
    proc = subprocess.run(
        cmd, shell=shell, capture_output=True, text=True, timeout=timeout,
        cwd=cwd or None, encoding="utf-8", errors="replace",
    )
    return {
        "exit_code": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


@tool("shell.run_cmd", "Run a CMD command. Captures stdout/stderr/exit_code.",
      rate_category="shell_commands")
def run_cmd(command: str, cwd: str = "", timeout: int = 0) -> dict[str, Any]:
    check_command_allowed(command)
    t = timeout or int(get("shell.timeout_seconds", 60))
    return _run(["cmd.exe", "/c", command], shell=False, timeout=t, cwd=cwd)


@tool("shell.run_powershell", "Run PowerShell script.", rate_category="shell_commands")
def run_powershell(script: str, cwd: str = "", timeout: int = 0) -> dict[str, Any]:
    check_command_allowed(script)
    t = timeout or int(get("shell.timeout_seconds", 60))
    return _run(
        ["powershell.exe", "-NoProfile", "-NonInteractive",
         "-ExecutionPolicy", "Bypass", "-Command", script],
        shell=False, timeout=t, cwd=cwd,
    )


@tool("shell.run_as_admin",
      "Launch command elevated via UAC (cannot capture output). Returns immediately.",
      rate_category="shell_commands")
def run_as_admin(command: str, args: str = "") -> dict[str, Any]:
    check_command_allowed(command + " " + args)
    if not get("shell.allow_admin", False):
        raise PermissionError_("shell.allow_admin is false in config")
    if sys.platform != "win32":
        raise RuntimeError("Admin elevation only supported on Windows")
    import ctypes
    SW_SHOWNORMAL = 1
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", command, args or None, None, SW_SHOWNORMAL)
    if rc <= 32:
        raise RuntimeError(f"ShellExecute failed (code {rc})")
    return {"ok": True, "elevated": True}


@tool("shell.run_background",
      "Start process in background. Returns handle id; read via shell.read_output / shell.kill_background.",
      rate_category="shell_commands")
def run_background(command: str, cwd: str = "", use_powershell: bool = False) -> dict[str, Any]:
    check_command_allowed(command)
    if use_powershell:
        argv = ["powershell.exe", "-NoProfile", "-Command", command]
    else:
        argv = ["cmd.exe", "/c", command]
    p = subprocess.Popen(
        argv, cwd=cwd or None, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
    )
    handle = uuid.uuid4().hex[:12]
    _BG_PROCS[handle] = p
    return {"handle": handle, "pid": p.pid}


@tool("shell.read_output", "Read accumulated stdout from background handle. Non-blocking-ish.")
def read_output(handle: str, max_chars: int = 8000) -> dict[str, Any]:
    p = _BG_PROCS.get(handle)
    if not p:
        raise KeyError(f"Unknown handle: {handle}")
    out = ""
    if p.stdout:
        try:
            # drain available
            import os
            if hasattr(os, "set_blocking"):
                pass  # not available on Windows reliably
            while True:
                line = p.stdout.readline()
                if not line:
                    break
                out += line
                if len(out) >= max_chars:
                    break
        except Exception:
            pass
    return {
        "handle": handle, "running": p.poll() is None,
        "exit_code": p.returncode, "output": out[:max_chars],
    }


@tool("shell.kill_background", "Terminate background handle.")
def kill_background(handle: str) -> dict[str, Any]:
    p = _BG_PROCS.pop(handle, None)
    if not p:
        raise KeyError(f"Unknown handle: {handle}")
    p.kill()
    return {"ok": True, "handle": handle}
