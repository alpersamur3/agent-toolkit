"""Keyboard + mouse. Critical: shortcuts > raw mouse."""
from __future__ import annotations
import time
from typing import Any

from ..registry import tool


# ---------- Keyboard ----------

@tool("input.key_press", "Press a single key (e.g. 'enter','f5','esc','a').", rate_category="input_events")
def key_press(key: str) -> dict[str, Any]:
    import keyboard  # type: ignore
    keyboard.press_and_release(key)
    return {"ok": True, "key": key}


@tool("input.key_combo",
      "Press key combo. Use '+' (e.g. 'ctrl+shift+esc','win+d','alt+tab','win+r').",
      rate_category="input_events")
def key_combo(combo: str) -> dict[str, Any]:
    import keyboard  # type: ignore
    keyboard.press_and_release(combo)
    return {"ok": True, "combo": combo}


@tool("input.key_hold", "Hold key down (release with key_release).", rate_category="input_events")
def key_hold(key: str) -> dict[str, Any]:
    import keyboard  # type: ignore
    keyboard.press(key)
    return {"ok": True, "held": key}


@tool("input.key_release", "Release a held key.", rate_category="input_events")
def key_release(key: str) -> dict[str, Any]:
    import keyboard  # type: ignore
    keyboard.release(key)
    return {"ok": True, "released": key}


@tool("input.type_text", "Type Unicode text. delay=seconds between chars.", rate_category="input_events")
def type_text(text: str, delay: float = 0.0) -> dict[str, Any]:
    import keyboard  # type: ignore
    keyboard.write(text, delay=delay)
    return {"ok": True, "length": len(text)}


# ---------- Preset shortcuts (convenience) ----------

_PRESETS = {
    "show_desktop": "win+d",
    "alt_tab": "alt+tab",
    "task_manager": "ctrl+shift+esc",
    "lock_screen": "win+l",
    "run_dialog": "win+r",
    "explorer": "win+e",
    "settings": "win+i",
    "snip": "win+shift+s",
    "clipboard_history": "win+v",
    "close_window": "alt+f4",
    "screenshot_clip": "prtsc",
    "switch_desktop_left": "ctrl+win+left",
    "switch_desktop_right": "ctrl+win+right",
    "new_desktop": "ctrl+win+d",
    "minimize_all": "win+m",
    "power_user_menu": "win+x",
}


@tool("input.shortcut", f"Named preset shortcut. Available: {', '.join(_PRESETS)}",
      rate_category="input_events")
def shortcut(name: str) -> dict[str, Any]:
    import keyboard  # type: ignore
    if name not in _PRESETS:
        raise ValueError(f"Unknown preset '{name}'. Try: {list(_PRESETS)}")
    combo = _PRESETS[name]
    keyboard.press_and_release(combo)
    return {"ok": True, "shortcut": name, "combo": combo}


# ---------- Mouse ----------

@tool("input.mouse_move", "Move cursor to (x,y). smooth=True interpolates.", rate_category="input_events")
def mouse_move(x: int, y: int, smooth: bool = False, duration: float = 0.2) -> dict[str, Any]:
    from pynput.mouse import Controller  # type: ignore
    m = Controller()
    if smooth:
        sx, sy = m.position
        steps = max(10, int(duration * 60))
        for i in range(1, steps + 1):
            t = i / steps
            m.position = (int(sx + (x - sx) * t), int(sy + (y - sy) * t))
            time.sleep(duration / steps)
    else:
        m.position = (x, y)
    return {"ok": True, "position": list(m.position)}


@tool("input.mouse_click", "Click at (x,y) or current pos. button: left|right|middle.",
      rate_category="input_events")
def mouse_click(x: int = -1, y: int = -1, button: str = "left", clicks: int = 1) -> dict[str, Any]:
    from pynput.mouse import Controller, Button  # type: ignore
    m = Controller()
    if x >= 0 and y >= 0:
        m.position = (x, y)
        time.sleep(0.02)
    btn = {"left": Button.left, "right": Button.right, "middle": Button.middle}.get(button)
    if btn is None:
        raise ValueError("button must be left|right|middle")
    m.click(btn, clicks)
    return {"ok": True, "position": list(m.position), "button": button, "clicks": clicks}


@tool("input.mouse_drag", "Drag from (x1,y1) to (x2,y2).", rate_category="input_events")
def mouse_drag(x1: int, y1: int, x2: int, y2: int, button: str = "left", duration: float = 0.3) -> dict[str, Any]:
    from pynput.mouse import Controller, Button  # type: ignore
    m = Controller()
    btn = {"left": Button.left, "right": Button.right, "middle": Button.middle}[button]
    m.position = (x1, y1)
    time.sleep(0.05)
    m.press(btn)
    steps = max(10, int(duration * 60))
    for i in range(1, steps + 1):
        t = i / steps
        m.position = (int(x1 + (x2 - x1) * t), int(y1 + (y2 - y1) * t))
        time.sleep(duration / steps)
    m.release(btn)
    return {"ok": True, "from": [x1, y1], "to": [x2, y2]}


@tool("input.mouse_scroll", "Scroll. dy>0 up, dy<0 down.", rate_category="input_events")
def mouse_scroll(dx: int = 0, dy: int = 0) -> dict[str, Any]:
    from pynput.mouse import Controller  # type: ignore
    m = Controller()
    m.scroll(dx, dy)
    return {"ok": True, "dx": dx, "dy": dy}


@tool("input.get_cursor_position", "Current cursor (x,y).")
def get_cursor_position() -> dict[str, Any]:
    from pynput.mouse import Controller  # type: ignore
    x, y = Controller().position
    return {"x": int(x), "y": int(y)}
