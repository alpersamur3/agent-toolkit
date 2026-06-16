# PyInstaller spec — builds a single-file agent-toolkit.exe (MCP stdio server)
# so end users can run it without installing Python.
#
#   pip install pyinstaller && pyinstaller agent-toolkit.spec --noconfirm
#
# Tools import their heavy deps lazily (inside functions), so PyInstaller's
# static analysis misses them — we collect them explicitly below.
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], []
for pkg in (
    "mss", "PIL", "cv2", "numpy", "pynput", "keyboard", "mouse", "psutil",
    "pygetwindow", "win32api", "win32com", "uiautomation", "comtypes",
    "pytesseract", "pyperclip", "send2trash", "yaml", "screeninfo",
):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

# win32 submodules used indirectly
hiddenimports += ["win32timezone", "pywintypes", "pythoncom"]

a = Analysis(
    ["src/agent_toolkit/server/mcp_server.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["playwright", "fastapi", "uvicorn"],  # browser/HTTP optional; keep exe smaller
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="agent-toolkit",
    console=True,
    onefile=True,
    upx=False,
)
