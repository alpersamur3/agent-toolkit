"""Process & application management."""
from __future__ import annotations
import os
import subprocess
import sys
from typing import Any

from ..registry import tool


@tool("process.list", "List processes (pid, name, exe, memory_mb, cpu_pct).")
def list_processes(name_contains: str = "", limit: int = 200) -> dict[str, Any]:
    import psutil  # type: ignore
    out = []
    for p in psutil.process_iter(["pid", "name", "exe", "memory_info", "cpu_percent", "username"]):
        try:
            info = p.info
            if name_contains and name_contains.lower() not in (info.get("name") or "").lower():
                continue
            mem = info.get("memory_info")
            out.append({
                "pid": info["pid"],
                "name": info.get("name"),
                "exe": info.get("exe"),
                "username": info.get("username"),
                "memory_mb": round(mem.rss / 1024 / 1024, 1) if mem else None,
                "cpu_percent": info.get("cpu_percent"),
            })
        except Exception:
            continue
        if len(out) >= limit:
            break
    return {"count": len(out), "processes": out}


@tool("process.get_info", "Detailed info for a PID.")
def get_process_info(pid: int) -> dict[str, Any]:
    import psutil  # type: ignore
    p = psutil.Process(pid)
    with p.oneshot():
        return {
            "pid": p.pid, "name": p.name(), "exe": p.exe(),
            "cmdline": p.cmdline(), "status": p.status(),
            "username": p.username(), "create_time": p.create_time(),
            "memory_mb": round(p.memory_info().rss / 1024 / 1024, 1),
            "cpu_percent": p.cpu_percent(interval=0.1),
            "num_threads": p.num_threads(),
            "cwd": _safe(lambda: p.cwd()),
        }


def _safe(fn):
    try:
        return fn()
    except Exception:
        return None


@tool("process.launch",
      "Launch app. path can be exe path, command, or shell:appsFolder name. detach=True for fire-and-forget.")
def launch(path: str, args: str = "", cwd: str = "", detach: bool = True) -> dict[str, Any]:
    if sys.platform == "win32":
        if detach:
            DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
            cmd = f'"{path}" {args}' if args else f'"{path}"'
            try:
                p = subprocess.Popen(cmd, cwd=cwd or None, creationflags=DETACHED, shell=False)
                return {"ok": True, "pid": p.pid}
            except Exception:
                # fallback via os.startfile (handles shell: URIs, .lnk, registered handlers)
                os.startfile(path)
                return {"ok": True, "method": "startfile"}
        p = subprocess.Popen([path] + ([args] if args else []), cwd=cwd or None)
        return {"ok": True, "pid": p.pid}
    p = subprocess.Popen([path] + ([args] if args else []), cwd=cwd or None)
    return {"ok": True, "pid": p.pid}


@tool("process.kill", "Kill a process by PID. force=True uses SIGKILL.")
def kill(pid: int, force: bool = False) -> dict[str, Any]:
    import psutil  # type: ignore
    p = psutil.Process(pid)
    if force:
        p.kill()
    else:
        p.terminate()
    return {"ok": True, "pid": pid}


@tool("process.kill_by_name", "Kill all processes matching name.")
def kill_by_name(name: str, force: bool = False) -> dict[str, Any]:
    import psutil  # type: ignore
    killed = []
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if (p.info["name"] or "").lower() == name.lower():
                if force:
                    p.kill()
                else:
                    p.terminate()
                killed.append(p.info["pid"])
        except Exception:
            continue
    return {"killed": killed, "count": len(killed)}


@tool("process.set_priority",
      "Set process priority. level: idle|below_normal|normal|above_normal|high|realtime")
def set_priority(pid: int, level: str) -> dict[str, Any]:
    import psutil  # type: ignore
    mapping = {
        "idle": psutil.IDLE_PRIORITY_CLASS if sys.platform == "win32" else 19,
        "below_normal": psutil.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 10,
        "normal": psutil.NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 0,
        "above_normal": psutil.ABOVE_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else -5,
        "high": psutil.HIGH_PRIORITY_CLASS if sys.platform == "win32" else -10,
        "realtime": psutil.REALTIME_PRIORITY_CLASS if sys.platform == "win32" else -20,
    }
    if level not in mapping:
        raise ValueError(f"level must be one of {list(mapping)}")
    psutil.Process(pid).nice(mapping[level])
    return {"ok": True, "pid": pid, "level": level}


@tool("process.open_task_manager", "Open Windows Task Manager (ctrl+shift+esc).")
def open_task_manager() -> dict[str, Any]:
    import keyboard  # type: ignore
    keyboard.press_and_release("ctrl+shift+esc")
    return {"ok": True}
