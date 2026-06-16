"""Windows: list/focus/move/resize + UI Automation tree."""
from __future__ import annotations
import sys
from typing import Any

from ..registry import tool


def _w(title_or_hwnd):
    import pygetwindow as gw  # type: ignore
    if isinstance(title_or_hwnd, int):
        for w in gw.getAllWindows():
            try:
                if int(w._hWnd) == title_or_hwnd:
                    return w
            except Exception:
                continue
        raise KeyError(f"hwnd {title_or_hwnd} not found")
    matches = [w for w in gw.getAllWindows() if title_or_hwnd.lower() in (w.title or "").lower()]
    if not matches:
        raise KeyError(f"No window matching '{title_or_hwnd}'")
    return matches[0]


@tool("window.list", "List visible top-level windows.")
def list_windows(visible_only: bool = True) -> dict[str, Any]:
    import pygetwindow as gw  # type: ignore
    out = []
    for w in gw.getAllWindows():
        if visible_only and not w.visible:
            continue
        if not (w.title or "").strip():
            continue
        try:
            out.append({
                "hwnd": int(w._hWnd),
                "title": w.title,
                "x": w.left, "y": w.top, "width": w.width, "height": w.height,
                "minimized": w.isMinimized, "maximized": w.isMaximized,
                "active": w.isActive,
            })
        except Exception:
            continue
    return {"count": len(out), "windows": out}


@tool("window.get_active", "Active foreground window.")
def get_active() -> dict[str, Any]:
    import pygetwindow as gw  # type: ignore
    w = gw.getActiveWindow()
    if not w:
        return {"active": None}
    return {
        "hwnd": int(w._hWnd), "title": w.title,
        "x": w.left, "y": w.top, "width": w.width, "height": w.height,
    }


@tool("window.focus", "Bring window matching title (substring) to front.")
def focus(title: str) -> dict[str, Any]:
    w = _w(title)
    if w.isMinimized:
        w.restore()
    try:
        w.activate()
    except Exception:
        # fallback: use Win32 SetForegroundWindow
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.SetForegroundWindow(int(w._hWnd))
    return {"ok": True, "title": w.title}


@tool("window.move", "Move/resize window. Pass -1 to keep a value.")
def move(title: str, x: int = -1, y: int = -1, width: int = -1, height: int = -1) -> dict[str, Any]:
    w = _w(title)
    nx = w.left if x < 0 else x
    ny = w.top if y < 0 else y
    nw = w.width if width < 0 else width
    nh = w.height if height < 0 else height
    w.moveTo(nx, ny)
    w.resizeTo(nw, nh)
    return {"ok": True, "x": nx, "y": ny, "width": nw, "height": nh}


@tool("window.minimize", "Minimize window matching title substring.")
def minimize(title: str) -> dict[str, Any]:
    _w(title).minimize(); return {"ok": True}


@tool("window.maximize", "Maximize window matching title substring.")
def maximize(title: str) -> dict[str, Any]:
    _w(title).maximize(); return {"ok": True}


@tool("window.close", "Close window matching title substring.")
def close(title: str) -> dict[str, Any]:
    _w(title).close(); return {"ok": True}


@tool("window.get_ui_tree",
      "UI Automation tree of foreground window (or matching title). depth limits recursion.")
def get_ui_tree(title: str = "", depth: int = 4) -> dict[str, Any]:
    if sys.platform != "win32":
        raise RuntimeError("UI Automation requires Windows")
    import uiautomation as auto  # type: ignore
    root = auto.GetForegroundControl() if not title else auto.WindowControl(searchDepth=2, SubName=title)
    if not root.Exists(0.5):
        raise KeyError(f"window '{title}' not found")

    def walk(ctrl, d):
        try:
            rect = ctrl.BoundingRectangle
            node = {
                "control_type": ctrl.ControlTypeName,
                "name": ctrl.Name,
                "automation_id": ctrl.AutomationId,
                "class_name": ctrl.ClassName,
                "bbox": {"x": rect.left, "y": rect.top, "width": rect.width(), "height": rect.height()},
                "enabled": ctrl.IsEnabled,
            }
            if d > 0:
                children = []
                for c in ctrl.GetChildren():
                    children.append(walk(c, d - 1))
                node["children"] = children
            return node
        except Exception as e:
            return {"error": str(e)}

    return walk(root, depth)


@tool("window.click_ui_element",
      "Click a UI element by name/automation_id under the foreground (or named) window. Mouseless.")
def click_ui_element(name: str = "", automation_id: str = "", control_type: str = "",
                     window_title: str = "") -> dict[str, Any]:
    if sys.platform != "win32":
        raise RuntimeError("UI Automation requires Windows")
    import uiautomation as auto  # type: ignore
    root = auto.WindowControl(SubName=window_title) if window_title else auto.GetForegroundControl()
    if not root.Exists(1.0):
        raise KeyError("Root window not found")
    kwargs: dict[str, Any] = {}
    if name:
        kwargs["Name"] = name
    if automation_id:
        kwargs["AutomationId"] = automation_id
    if not kwargs:
        raise ValueError("Provide name or automation_id")
    # Search by control_type if provided
    finder = getattr(auto, control_type or "Control")
    target = finder(searchFromControl=root, **kwargs)
    if not target.Exists(1.0):
        raise KeyError(f"UI element not found: {kwargs}")
    target.Click(simulateMove=False)
    return {"ok": True, "matched": {"name": target.Name, "automation_id": target.AutomationId}}
