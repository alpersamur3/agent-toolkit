"""Chrome control via Playwright (high-level) over CDP. Persistent context.

Playwright sync API can't run inside an asyncio loop (FastAPI), so all calls
are dispatched to a dedicated worker thread that has no event loop.
"""
from __future__ import annotations
import base64
import os
import queue
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Callable

from ..config import get
from ..registry import tool


_state: dict[str, Any] = {
    "playwright": None,
    "browser": None,
    "context": None,
    "page": None,
    "cdp_proc": None,
    "network_log": [],
    "console_log": [],
}


# ---- Worker thread (runs all playwright calls) ----
_worker_q: "queue.Queue[tuple[Callable[[], Any], queue.Queue]]" = queue.Queue()
_worker_thread: threading.Thread | None = None


def _worker_loop():
    while True:
        fn, out_q = _worker_q.get()
        try:
            out_q.put(("ok", fn()))
        except BaseException as e:  # noqa: BLE001
            out_q.put(("err", e))


def _ensure_worker():
    global _worker_thread
    if _worker_thread and _worker_thread.is_alive():
        return
    _worker_thread = threading.Thread(target=_worker_loop, daemon=True, name="pw-worker")
    _worker_thread.start()


def _run(fn: Callable[[], Any]) -> Any:
    _ensure_worker()
    out_q: queue.Queue = queue.Queue()
    _worker_q.put((fn, out_q))
    status, val = out_q.get()
    if status == "err":
        raise val
    return val


def _detect_exe(browser_type: str = "chrome") -> str:
    """Return path to browser executable for CDP-based browsers (chrome, edge)."""
    # User override always wins
    override = get("browser.chrome_path", "") or ""
    if override and Path(override).exists():
        return override

    if browser_type == "edge":
        candidates = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            shutil.which("msedge") or "",
        ]
        label = "Microsoft Edge"
        config_hint = "browser.chrome_path"
    else:  # chrome (default)
        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
            shutil.which("chrome") or "",
            shutil.which("google-chrome") or "",
        ]
        label = "Google Chrome"
        config_hint = "browser.chrome_path"

    for c in candidates:
        if c and Path(c).exists():
            return c
    raise RuntimeError(
        f"{label} not found. Install it or set {config_hint} in config/default.yaml."
    )


def _ensure_pw():
    if _state["playwright"]:
        return
    from playwright.sync_api import sync_playwright  # type: ignore
    pw = sync_playwright().start()
    _state["playwright"] = pw


def _attach_listeners(page):
    page.on("console", lambda msg: _state["console_log"].append({
        "type": msg.type, "text": msg.text, "ts": time.time(),
    }))

    def _on_request(req):
        entry: dict[str, Any] = {
            "phase": "request",
            "method": req.method,
            "url": req.url,
            "ts": time.time(),
            "resource_type": req.resource_type,
        }
        # Capture headers and body for all requests (critical for API debugging)
        try:
            entry["headers"] = dict(req.headers)
        except Exception:
            pass
        if req.method in ("POST", "PUT", "PATCH"):
            try:
                body = req.post_data
                if body:
                    entry["post_data"] = body
                    # Try to parse as JSON for readability
                    try:
                        import json as _json
                        entry["post_data_json"] = _json.loads(body)
                    except Exception:
                        pass
            except Exception:
                pass
        _state["network_log"].append(entry)

    def _on_response(res):
        entry: dict[str, Any] = {
            "phase": "response",
            "status": res.status,
            "url": res.url,
            "ts": time.time(),
        }
        try:
            entry["headers"] = dict(res.headers)
        except Exception:
            pass
        # Capture response body for API responses (non-binary, small enough)
        try:
            ct = (res.headers.get("content-type") or "").lower()
            if any(t in ct for t in ("json", "text", "xml", "form")):
                body = res.body()
                if len(body) < 32_768:  # skip > 32 KB
                    entry["body"] = body.decode("utf-8", errors="replace")
                    try:
                        import json as _json
                        entry["body_json"] = _json.loads(body)
                    except Exception:
                        pass
        except Exception:
            pass
        _state["network_log"].append(entry)

    page.on("request", _on_request)
    page.on("response", _on_response)


@tool(
    "browser.launch",
    "ALWAYS call this first before any other browser tool. "
    "Launches a real browser controlled by Playwright — NOT VS Code's built-in preview. "
    "browser_type: 'chrome' (default) | 'edge' | 'firefox' | 'webkit'. "
    "headless=True for invisible mode. "
    "After launch, call browser.navigate, browser.get_network, browser.screenshot etc. "
    "Network capture (browser.get_network) ONLY works on pages opened via this tool.",
)
def browser_launch(
    headless: bool = False,
    url: str = "about:blank",
    browser_type: str = "chrome",
) -> dict[str, Any]:
    def _do():
        _ensure_pw()
        pw = _state["playwright"]
        bt = browser_type.lower()

        if bt in ("firefox", "webkit"):
            # Native Playwright launch — no CDP needed
            engine = pw.firefox if bt == "firefox" else pw.webkit
            browser = engine.launch(headless=headless)
            _state["browser"] = browser
            _state["cdp_proc"] = None
            ctx = browser.new_context()
            _state["context"] = ctx
            page = ctx.new_page()
            _state["page"] = page
            _attach_listeners(page)
            if url and url != "about:blank":
                page.goto(url)
            return {"ok": True, "browser_type": bt, "port": None, "url": page.url}

        # CDP-based (chrome / edge)
        port = int(get("browser.remote_debug_port", 9222))
        from ..config import base_dir
        _udd = Path(get("browser.user_data_dir", "./.chrome-profile"))
        if not _udd.is_absolute():
            _udd = base_dir() / _udd          # anchor to project root, not CWD
        user_data = str(_udd.resolve())
        Path(user_data).mkdir(parents=True, exist_ok=True)
        exe = _detect_exe(bt)
        args = [
            exe,
            f"--remote-debugging-port={port}",
            f"--user-data-dir={user_data}",
            "--no-first-run", "--no-default-browser-check",
        ]
        if headless:
            args.append("--headless=new")
        if _state["cdp_proc"] is None or _state["cdp_proc"].poll() is not None:
            _state["cdp_proc"] = subprocess.Popen(args)
            time.sleep(1.5)
        browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
        _state["browser"] = browser
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        _state["context"] = ctx
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _state["page"] = page
        _attach_listeners(page)
        if url and url != "about:blank":
            page.goto(url)
        return {"ok": True, "browser_type": bt, "port": port, "url": page.url}
    return _run(_do)


@tool(
    "browser.attach",
    "Attach Playwright to a Chrome/Edge already running with --remote-debugging-port. "
    "Use this instead of browser.launch when the browser is already open externally. "
    "port defaults to config value (9222). After attaching all browser tools work normally.",
)
def browser_attach(port: int = 0) -> dict[str, Any]:
    def _do():
        _ensure_pw()
        pw = _state["playwright"]
        p = port or int(get("browser.remote_debug_port", 9222))
        browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{p}")
        _state["browser"] = browser
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        _state["context"] = ctx
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _state["page"] = page
        _attach_listeners(page)
        return {"ok": True, "port": p, "url": page.url}
    return _run(_do)


def _page():
    p = _state["page"]
    if not p:
        raise RuntimeError(
            "Browser not launched. Call browser.launch first (browser_type: chrome/edge/firefox/webkit). "
            "VS Code's built-in Simple Browser preview is NOT connected to Playwright — "
            "you must call browser.launch to get a Playwright-controlled browser."
        )
    return p


@tool("browser.navigate", "Navigate active page to URL.")
def navigate(url: str, wait_until: str = "load") -> dict[str, Any]:
    def _do():
        p = _page()
        resp = p.goto(url, wait_until=wait_until)
        return {"ok": True, "url": p.url, "status": resp.status if resp else None}
    return _run(_do)


@tool("browser.eval_js", "Evaluate JS expression in page. Returns JSON-serializable result.")
def eval_js(expression: str) -> dict[str, Any]:
    def _do():
        p = _page()
        return {"result": p.evaluate(expression)}
    return _run(_do)


@tool("browser.query_selector", "Get info about elements matching CSS selector (limit).")
def query_selector(selector: str, limit: int = 10) -> dict[str, Any]:
    def _do():
        p = _page()
        handles = p.query_selector_all(selector)[:limit]
        out = []
        for h in handles:
            box = h.bounding_box()
            out.append({
                "tag": h.evaluate("e=>e.tagName"),
                "text": (h.text_content() or "")[:200],
                "visible": h.is_visible(),
                "bbox": box,
                "attrs": h.evaluate("e=>Object.fromEntries([...e.attributes].map(a=>[a.name,a.value]))"),
            })
        return {"count": len(out), "elements": out}
    return _run(_do)


@tool("browser.click_selector", "Click first element matching CSS selector.")
def click_selector(selector: str, timeout_ms: int = 5000) -> dict[str, Any]:
    def _do():
        p = _page()
        p.click(selector, timeout=timeout_ms)
        return {"ok": True}
    return _run(_do)


@tool("browser.type_in_selector", "Type text into a CSS selector input.")
def type_in_selector(selector: str, text: str, clear_first: bool = True, delay_ms: int = 0) -> dict[str, Any]:
    def _do():
        p = _page()
        if clear_first:
            p.fill(selector, "")
        p.type(selector, text, delay=delay_ms)
        return {"ok": True}
    return _run(_do)


@tool("browser.get_html", "Return full DOM HTML (truncate via max_chars).")
def get_html(max_chars: int = 200000) -> dict[str, Any]:
    def _do():
        p = _page()
        html = p.content()
        return {"html": html[:max_chars], "length": len(html)}
    return _run(_do)


@tool("browser.screenshot", "Page screenshot. full_page=True for entire scrollable area.")
def browser_screenshot(path: str = "", full_page: bool = False, as_base64: bool = True) -> dict[str, Any]:
    def _do():
        p = _page()
        img = p.screenshot(full_page=full_page)
        out: dict[str, Any] = {"format": "png", "size": len(img)}
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_bytes(img)
            out["path"] = str(Path(path).resolve())
        if as_base64:
            out["base64"] = base64.b64encode(img).decode("ascii")
        return out
    return _run(_do)


@tool("browser.get_console_logs", "Return collected console messages. clear=True to reset.")
def get_console_logs(clear: bool = False, limit: int = 200) -> dict[str, Any]:
    logs = list(_state["console_log"])[-limit:]
    if clear:
        _state["console_log"].clear()
    return {"count": len(logs), "logs": logs}


@tool(
    "browser.get_network",
    "Return captured HTTP requests/responses including POST bodies, headers, and JSON response bodies. "
    "IMPORTANT: Only captures traffic from pages opened via browser.launch or browser.attach — "
    "NOT from VS Code's built-in browser or any other browser window. "
    "Workflow: (1) browser.launch, (2) get_network(clear=True) to reset, "
    "(3) perform action (navigate / click / submit form), (4) get_network() to see requests. "
    "Each request entry includes: method, url, headers, post_data, post_data_json (if JSON body). "
    "Each response entry includes: status, url, headers, body/body_json (for API responses <32KB). "
    "Use url_contains='api' to filter API calls only. "
    "Use filter_methods='POST,PUT' to see only write requests.",
)
def get_network(clear: bool = False, limit: int = 200, url_contains: str = "", filter_methods: str = "") -> dict[str, Any]:
    if not _state["browser"]:
        return {
            "count": 0,
            "entries": [],
            "error": "Browser not launched. Call browser.launch first, then navigate to the page. "
                      "VS Code's built-in Simple Browser is NOT connected to this tool.",
        }
    logs = list(_state["network_log"])
    if url_contains:
        logs = [r for r in logs if url_contains in r.get("url", "")]
    if filter_methods:
        methods = {m.strip().upper() for m in filter_methods.split(",")}
        logs = [r for r in logs if r.get("method", "").upper() in methods]
    result = logs[-limit:]
    if clear:
        _state["network_log"].clear()
    return {"count": len(result), "entries": result}


@tool("browser.get_performance", "performance.getEntries() summary.")
def get_performance() -> dict[str, Any]:
    def _do():
        p = _page()
        return {"entries": p.evaluate("() => performance.getEntries().slice(0,200).map(e=>({name:e.name,type:e.entryType,start:e.startTime,duration:e.duration}))")}
    return _run(_do)


@tool("browser.get_computed_styles", "Computed styles of first element matching selector.")
def get_computed_styles(selector: str) -> dict[str, Any]:
    def _do():
        p = _page()
        res = p.evaluate(
            """sel=>{const el=document.querySelector(sel);if(!el)return null;
            const cs=getComputedStyle(el);const o={};for(const k of cs)o[k]=cs.getPropertyValue(k);return o;}""",
            selector,
        )
        return {"styles": res}
    return _run(_do)


@tool("browser.emulate_device",
      "Emulate viewport. preset: mobile|tablet|desktop|iphone-12|iphone-14|pixel-7|ipad OR pass width+height.")
def emulate_device(preset: str = "", width: int = 0, height: int = 0,
                   user_agent: str = "") -> dict[str, Any]:
    presets = {
        "mobile":    (375, 812,  "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X)"),
        "tablet":    (768, 1024, "Mozilla/5.0 (iPad; CPU OS 16_0 like Mac OS X)"),
        "desktop":   (1920, 1080, ""),
        "iphone-12": (390, 844,  "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X)"),
        "iphone-14": (393, 852,  "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X)"),
        "pixel-7":   (412, 915,  "Mozilla/5.0 (Linux; Android 13; Pixel 7)"),
        "ipad":      (820, 1180, "Mozilla/5.0 (iPad; CPU OS 16_0 like Mac OS X)"),
    }
    if preset:
        if preset not in presets:
            known = ", ".join(presets)
            raise ValueError(f"Unknown preset '{preset}'. Known: {known}. Or pass width+height directly.")
        width, height, ua = presets[preset]
        user_agent = user_agent or ua
    elif not (width and height):
        raise ValueError("Provide a preset name or both width and height.")
    def _do():
        p = _page()
        p.set_viewport_size({"width": width, "height": height})
        if user_agent:
            p.evaluate(f"Object.defineProperty(navigator, 'userAgent', {{get: () => '{user_agent}'}})")
        return {"ok": True, "preset": preset, "viewport": {"width": width, "height": height}}
    return _run(_do)


@tool("browser.devtools_open", "Open DevTools UI in the browser (F12 keyboard).")
def devtools_open() -> dict[str, Any]:
    import keyboard  # type: ignore
    keyboard.press_and_release("f12")
    return {"ok": True}


@tool("browser.list_tabs", "List all open tabs/pages.")
def list_tabs() -> dict[str, Any]:
    def _do():
        ctx = _state["context"]
        if not ctx:
            raise RuntimeError("Browser not attached")
        return {"tabs": [{"index": i, "url": pg.url, "title": pg.title()} for i, pg in enumerate(ctx.pages)]}
    return _run(_do)


@tool("browser.switch_tab", "Switch active page by index.")
def switch_tab(index: int) -> dict[str, Any]:
    def _do():
        ctx = _state["context"]
        if not ctx:
            raise RuntimeError("Browser not attached")
        pages = ctx.pages
        if index < 0 or index >= len(pages):
            raise IndexError("tab index out of range")
        _state["page"] = pages[index]
        pages[index].bring_to_front()
        return {"ok": True, "url": pages[index].url}
    return _run(_do)


@tool("browser.new_tab", "Open a new tab and switch to it.")
def new_tab(url: str = "about:blank") -> dict[str, Any]:
    def _do():
        ctx = _state["context"]
        if not ctx:
            raise RuntimeError("Browser not attached")
        pg = ctx.new_page()
        _attach_listeners(pg)
        _state["page"] = pg
        if url and url != "about:blank":
            pg.goto(url)
        return {"ok": True, "url": pg.url}
    return _run(_do)


@tool(
    "browser.close",
    "Close the Playwright-controlled browser and stop any launched process. "
    "Always call this after finishing browser tasks to free resources.",
)
def browser_close() -> dict[str, Any]:
    def _do():
        if _state["browser"]:
            try:
                _state["browser"].close()
            except Exception:
                pass
        if _state["cdp_proc"] and _state["cdp_proc"].poll() is None:
            try:
                _state["cdp_proc"].terminate()
            except Exception:
                pass
        _state["browser"] = _state["context"] = _state["page"] = _state["cdp_proc"] = None
        _state["network_log"].clear()
        _state["console_log"].clear()
        return {"ok": True}
    return _run(_do)
