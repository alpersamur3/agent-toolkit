import httpx, time
B = "http://127.0.0.1:8765"
def call(name, **kw):
    r = httpx.post(f"{B}/tools/{name}", json=kw, timeout=60)
    if r.status_code != 200:
        print(f"  ! {name}: {r.status_code} {r.text[:200]}")
        return None
    return r.json()["result"]

print("LAUNCH:", call("browser.launch", url="https://example.com", headless=1))
print("URL:", call("browser.eval_js", expression="location.href"))
print("TITLE:", call("browser.eval_js", expression="document.title"))
qs = call("browser.query_selector", selector="h1")
print("H1:", qs["elements"][0]["text"] if qs["count"] else "none")
print("NETWORK COUNT:", call("browser.get_network", limit=5)["count"])
ss = call("browser.screenshot", path="example_page.png", as_base64=False)
print("SHOT:", ss.get("path"), ss.get("size"))
print("CLOSE:", call("browser.close"))
