"""Screen capture tools."""
from __future__ import annotations
import base64
import io
import time
from pathlib import Path
from typing import Any

from ..registry import tool


def _encode_png(img_bytes: bytes) -> str:
    return base64.b64encode(img_bytes).decode("ascii")


def _save_or_b64(img, path: str = "", as_base64: bool = True) -> dict[str, Any]:
    from PIL import Image  # type: ignore
    if isinstance(img, Image.Image):
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        data = buf.getvalue()
        size = img.size
    else:  # mss raw
        from PIL import Image as I
        pil = I.frombytes("RGB", img.size, img.bgra, "raw", "BGRX")
        buf = io.BytesIO()
        pil.save(buf, format="PNG")
        data = buf.getvalue()
        size = pil.size
    out: dict[str, Any] = {"width": size[0], "height": size[1], "format": "png"}
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        out["path"] = str(Path(path).resolve())
    if as_base64:
        out["base64"] = _encode_png(data)
    return out


@tool("screen.screenshot_full", "Capture all monitors. Returns PNG (base64 and/or path).")
def screenshot_full(path: str = "", as_base64: bool = True, monitor: int = 0) -> dict[str, Any]:
    import mss  # type: ignore
    with mss.mss() as sct:
        mons = sct.monitors
        idx = monitor if 0 <= monitor < len(mons) else 0
        shot = sct.grab(mons[idx])
        return _save_or_b64(shot, path=path, as_base64=as_base64)


@tool("screen.screenshot_region", "Capture region (x,y,width,height).")
def screenshot_region(x: int, y: int, width: int, height: int, path: str = "", as_base64: bool = True) -> dict[str, Any]:
    import mss  # type: ignore
    with mss.mss() as sct:
        shot = sct.grab({"left": x, "top": y, "width": width, "height": height})
        return _save_or_b64(shot, path=path, as_base64=as_base64)


@tool("screen.screenshot_window", "Capture a specific window by title substring.")
def screenshot_window(title_contains: str, path: str = "", as_base64: bool = True) -> dict[str, Any]:
    import pygetwindow as gw  # type: ignore
    import mss  # type: ignore
    wins = [w for w in gw.getAllWindows() if title_contains.lower() in (w.title or "").lower() and w.visible]
    if not wins:
        raise ValueError(f"No visible window matches '{title_contains}'")
    w = wins[0]
    if w.isMinimized:
        w.restore()
    try:
        w.activate()
    except Exception:
        pass
    time.sleep(0.15)
    with mss.mss() as sct:
        shot = sct.grab({"left": w.left, "top": w.top, "width": w.width, "height": w.height})
        out = _save_or_b64(shot, path=path, as_base64=as_base64)
        out["window_title"] = w.title
        return out


@tool("screen.get_screen_info", "Monitor count, resolutions, DPI.")
def get_screen_info() -> dict[str, Any]:
    import mss  # type: ignore
    info: dict[str, Any] = {}
    with mss.mss() as sct:
        info["monitors"] = sct.monitors
    try:
        from screeninfo import get_monitors  # type: ignore
        info["detailed"] = [
            {"name": m.name, "x": m.x, "y": m.y, "width": m.width, "height": m.height,
             "is_primary": getattr(m, "is_primary", False)}
            for m in get_monitors()
        ]
    except Exception:
        pass
    return info


@tool("screen.get_pixel_color", "RGB color at (x,y).")
def get_pixel_color(x: int, y: int) -> dict[str, Any]:
    import mss  # type: ignore
    with mss.mss() as sct:
        img = sct.grab({"left": x, "top": y, "width": 1, "height": 1})
        px = img.pixel(0, 0)
        # mss returns (R, G, B); be defensive in case of BGRA variants
        if len(px) == 4:
            b, g, r, _ = px
        else:
            r, g, b = px[0], px[1], px[2]
        return {"r": r, "g": g, "b": b, "hex": f"#{r:02x}{g:02x}{b:02x}"}
