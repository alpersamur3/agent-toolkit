"""Macro recorder: capture user input events, replay as a single tool call."""
from __future__ import annotations
import json
import threading
import time
from pathlib import Path
from typing import Any

from ..registry import tool


_state: dict[str, Any] = {"recording": False, "events": [], "thread": None,
                          "kb_listener": None, "mouse_listener": None, "start": 0.0}


@tool("macro.start_recording", "Start recording keyboard+mouse events.")
def start_recording() -> dict[str, Any]:
    if _state["recording"]:
        raise RuntimeError("already recording")
    from pynput import keyboard, mouse  # type: ignore
    _state["events"] = []
    _state["start"] = time.monotonic()
    _state["recording"] = True

    def t():
        return time.monotonic() - _state["start"]

    def on_kp(k): _state["events"].append({"t": t(), "type": "key_press", "key": str(k)})
    def on_kr(k): _state["events"].append({"t": t(), "type": "key_release", "key": str(k)})
    def on_mv(x, y): _state["events"].append({"t": t(), "type": "mouse_move", "x": x, "y": y})
    def on_mc(x, y, b, p):
        _state["events"].append({"t": t(), "type": "mouse_click", "x": x, "y": y,
                                 "button": str(b), "pressed": p})
    def on_ms(x, y, dx, dy):
        _state["events"].append({"t": t(), "type": "mouse_scroll", "x": x, "y": y, "dx": dx, "dy": dy})

    kl = keyboard.Listener(on_press=on_kp, on_release=on_kr)
    ml = mouse.Listener(on_move=on_mv, on_click=on_mc, on_scroll=on_ms)
    kl.start(); ml.start()
    _state["kb_listener"] = kl; _state["mouse_listener"] = ml
    return {"ok": True}


@tool("macro.stop_recording", "Stop and return events. save_path optional.")
def stop_recording(save_path: str = "") -> dict[str, Any]:
    if not _state["recording"]:
        raise RuntimeError("not recording")
    _state["kb_listener"].stop(); _state["mouse_listener"].stop()
    _state["recording"] = False
    events = list(_state["events"])
    if save_path:
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        Path(save_path).write_text(json.dumps(events, indent=2), encoding="utf-8")
    return {"count": len(events), "events": events, "saved": save_path or None}


@tool("macro.replay", "Replay an event list (or file path). speed=1.0 normal.")
def replay(events: list = None, file_path: str = "", speed: float = 1.0) -> dict[str, Any]:  # type: ignore[assignment]
    from pynput import keyboard as kb, mouse as ms  # type: ignore
    from pynput.keyboard import Controller as KC, Key  # type: ignore
    from pynput.mouse import Controller as MC, Button  # type: ignore
    if file_path:
        events = json.loads(Path(file_path).read_text(encoding="utf-8"))
    if not events:
        raise ValueError("no events to replay")
    kbc = KC(); mc = MC()
    last = 0.0
    for e in events:
        dt = max(0.0, (e["t"] - last) / max(0.01, speed))
        time.sleep(min(dt, 5.0))
        last = e["t"]
        try:
            if e["type"] in ("key_press", "key_release"):
                k = e["key"]
                if k.startswith("Key."):
                    k = getattr(Key, k.split(".", 1)[1], None)
                else:
                    k = k.strip("'")
                if k is None:
                    continue
                (kbc.press if e["type"] == "key_press" else kbc.release)(k)
            elif e["type"] == "mouse_move":
                mc.position = (e["x"], e["y"])
            elif e["type"] == "mouse_click":
                mc.position = (e["x"], e["y"])
                btn = {"Button.left": Button.left, "Button.right": Button.right,
                       "Button.middle": Button.middle}.get(e["button"], Button.left)
                (mc.press if e["pressed"] else mc.release)(btn)
            elif e["type"] == "mouse_scroll":
                mc.scroll(e["dx"], e["dy"])
        except Exception:
            continue
    return {"ok": True, "replayed": len(events)}
