"""Vision: template matching, OCR, image diff."""
from __future__ import annotations
import base64
from pathlib import Path
from typing import Any

from ..config import get
from ..registry import tool


def _load_image(src: str):
    import cv2  # type: ignore
    import numpy as np  # type: ignore
    if src.startswith("data:") or len(src) > 500 and not Path(src).exists():
        # treat as base64
        b = base64.b64decode(src.split(",", 1)[-1])
        arr = np.frombuffer(b, dtype=np.uint8)
        return cv2.imdecode(arr, cv2.IMREAD_COLOR)
    return cv2.imread(src, cv2.IMREAD_COLOR)


def _grab_screen():
    import mss  # type: ignore
    import numpy as np  # type: ignore
    import cv2  # type: ignore
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[0])
        arr = np.array(shot)
        return cv2.cvtColor(arr, cv2.COLOR_BGRA2BGR)


@tool("vision.find_element_by_image",
      "Find a template image on screen. Returns center (x,y), confidence, bbox.")
def find_element_by_image(template_path: str, threshold: float = 0.85,
                          region_x: int = -1, region_y: int = -1,
                          region_w: int = -1, region_h: int = -1) -> dict[str, Any]:
    import cv2  # type: ignore
    screen = _grab_screen()
    if region_x >= 0 and region_y >= 0 and region_w > 0 and region_h > 0:
        screen = screen[region_y:region_y + region_h, region_x:region_x + region_w]
        offset = (region_x, region_y)
    else:
        offset = (0, 0)
    tmpl = _load_image(template_path)
    if tmpl is None:
        raise ValueError(f"Template not loaded: {template_path}")
    res = cv2.matchTemplate(screen, tmpl, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    h, w = tmpl.shape[:2]
    x, y = max_loc[0] + offset[0], max_loc[1] + offset[1]
    return {
        "found": bool(max_val >= threshold),
        "confidence": float(max_val),
        "bbox": {"x": x, "y": y, "width": w, "height": h},
        "center": {"x": x + w // 2, "y": y + h // 2},
    }


@tool("vision.find_text_on_screen",
      "OCR the screen and locate text occurrences (returns bboxes + centers).")
def find_text_on_screen(query: str = "", lang: str = "", case_sensitive: bool = False) -> dict[str, Any]:
    try:
        import pytesseract  # type: ignore
    except ImportError:
        raise RuntimeError(
            "pytesseract is not installed or Tesseract OCR is not found. "
            "Install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki "
            "and set vision.tesseract_path in config, then: pip install pytesseract"
        )
    tess = get("vision.tesseract_path", "")
    if tess:
        pytesseract.pytesseract.tesseract_cmd = tess
    lang = lang or get("vision.default_lang", "eng")
    img = _grab_screen()
    data = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
    results = []
    n = len(data["text"])
    needle = query if case_sensitive else query.lower()
    for i in range(n):
        txt = (data["text"][i] or "").strip()
        if not txt:
            continue
        hay = txt if case_sensitive else txt.lower()
        if not query or needle in hay:
            x, y, w, h = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
            try:
                conf = float(data["conf"][i])
            except Exception:
                conf = -1.0
            results.append({
                "text": txt, "confidence": conf,
                "bbox": {"x": x, "y": y, "width": w, "height": h},
                "center": {"x": x + w // 2, "y": y + h // 2},
            })
    return {"matches": results, "count": len(results)}


@tool("vision.compare_screenshots", "SSIM-like diff between two images. 1.0 = identical.")
def compare_screenshots(path_a: str, path_b: str) -> dict[str, Any]:
    import cv2  # type: ignore
    import numpy as np  # type: ignore
    a = _load_image(path_a)
    b = _load_image(path_b)
    if a is None or b is None:
        raise ValueError("Could not load images")
    if a.shape != b.shape:
        b = cv2.resize(b, (a.shape[1], a.shape[0]))
    diff = cv2.absdiff(a, b)
    score = 1.0 - float(np.mean(diff)) / 255.0
    return {"similarity": score, "mean_diff": float(np.mean(diff))}
