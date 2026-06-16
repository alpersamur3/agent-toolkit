import httpx, json
print("HEALTH:", httpx.get("http://127.0.0.1:8765/health").json())
tools = httpx.get("http://127.0.0.1:8765/tools").json()["tools"]
print("TOOL COUNT:", len(tools))
cats = sorted({t["name"].split(".")[0] for t in tools})
print("CATEGORIES:", cats)
# call a few tools
r = httpx.post("http://127.0.0.1:8765/tools/system.get_info", json={}).json()
print("OS:", r["result"]["platform"])
r = httpx.post("http://127.0.0.1:8765/tools/screen.get_screen_info", json={}).json()
print("MONITORS:", len(r["result"]["monitors"]))
r = httpx.post("http://127.0.0.1:8765/tools/screen.get_pixel_color", json={"x":100,"y":100}).json()
print("PIXEL@(100,100):", r["result"]["hex"])
r = httpx.post("http://127.0.0.1:8765/tools/window.get_active", json={}).json()
print("ACTIVE WINDOW:", r["result"].get("title"))
r = httpx.post("http://127.0.0.1:8765/tools/shell.run_powershell", json={"script":"Get-Date | Out-String"}).json()
print("PS DATE:", r["result"]["stdout"].strip())
# error path
r = httpx.post("http://127.0.0.1:8765/tools/shell.run_cmd", json={"command":"format c:"})
print("BLACKLIST STATUS:", r.status_code, "->", r.json().get("detail",""))
