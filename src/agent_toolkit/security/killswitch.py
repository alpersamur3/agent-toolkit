"""Global kill switch. Hotkey halts all agent actions immediately."""
from __future__ import annotations
import threading
from typing import Optional

from ..config import get

_engaged = threading.Event()
_listener_thread: Optional[threading.Thread] = None


def is_engaged() -> bool:
    return _engaged.is_set()


def engage() -> None:
    _engaged.set()


def reset() -> None:
    _engaged.clear()


def check() -> None:
    if _engaged.is_set():
        raise RuntimeError("KILL SWITCH ENGAGED - all agent actions halted. Call killswitch.reset() to resume.")


def start() -> None:
    """Start global hotkey listener."""
    global _listener_thread
    if not get("killswitch.enabled", True):
        return
    if _listener_thread and _listener_thread.is_alive():
        return
    hotkey = get("killswitch.hotkey", "ctrl+alt+shift+k")

    def _run():
        try:
            import keyboard  # type: ignore
            keyboard.add_hotkey(hotkey, engage)
            keyboard.wait()  # blocks
        except Exception:
            return

    _listener_thread = threading.Thread(target=_run, daemon=True, name="killswitch")
    _listener_thread.start()
