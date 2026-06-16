"""Example: discover tools then call a few via the HTTP server."""
import httpx
import time

BASE = "http://127.0.0.1:8765"

def main():
    r = httpx.get(f"{BASE}/tools").json()
    print(f"Loaded {len(r['tools'])} tools")

    # Take a screenshot to file
    out = httpx.post(f"{BASE}/tools/screen.screenshot_full",
                     json={"path": "shot.png", "as_base64": False}).json()
    print("screenshot:", out)

    # Show desktop, wait, alt-tab back
    httpx.post(f"{BASE}/tools/input.shortcut", json={"name": "show_desktop"})
    time.sleep(1)
    httpx.post(f"{BASE}/tools/input.shortcut", json={"name": "alt_tab"})

    # System info
    info = httpx.post(f"{BASE}/tools/system.get_info", json={}).json()
    print("CPU%:", info["result"]["cpu_percent"])

if __name__ == "__main__":
    main()
