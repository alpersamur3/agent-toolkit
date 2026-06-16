"""Filesystem with sandboxing and recycle-bin delete."""
from __future__ import annotations
import hashlib
import shutil
import zipfile
from pathlib import Path
from typing import Any

from ..config import get
from ..registry import tool
from ..security.permissions import check_path_allowed


@tool("filesystem.read", "Read text/binary file. binary=True returns base64.")
def read_file(path: str, binary: bool = False, max_bytes: int = 2_000_000) -> dict[str, Any]:
    p = check_path_allowed(path)
    data = p.read_bytes()
    if len(data) > max_bytes:
        data = data[:max_bytes]
    if binary:
        import base64
        return {"path": str(p), "binary": True, "base64": base64.b64encode(data).decode("ascii"), "size": len(data)}
    return {"path": str(p), "text": data.decode("utf-8", errors="replace"), "size": len(data)}


@tool("filesystem.write", "Write text. Use binary_b64 for bytes.")
def write_file(path: str, text: str = "", binary_b64: str = "", create_dirs: bool = True) -> dict[str, Any]:
    p = check_path_allowed(path, write=True)
    if create_dirs:
        p.parent.mkdir(parents=True, exist_ok=True)
    if binary_b64:
        import base64
        p.write_bytes(base64.b64decode(binary_b64))
    else:
        p.write_text(text, encoding="utf-8")
    return {"ok": True, "path": str(p), "size": p.stat().st_size}


@tool("filesystem.append", "Append text to file.")
def append_file(path: str, text: str) -> dict[str, Any]:
    p = check_path_allowed(path, write=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(text)
    return {"ok": True, "path": str(p)}


@tool("filesystem.list", "List directory entries.")
def list_dir(path: str, recursive: bool = False, pattern: str = "*") -> dict[str, Any]:
    p = check_path_allowed(path)
    it = p.rglob(pattern) if recursive else p.glob(pattern)
    out = []
    for c in it:
        try:
            st = c.stat()
            out.append({
                "name": c.name, "path": str(c), "is_dir": c.is_dir(),
                "size": st.st_size, "mtime": st.st_mtime,
            })
        except Exception:
            continue
    return {"count": len(out), "entries": out}


@tool("filesystem.search", "Search files by name pattern; optional content_contains.")
def search_files(root: str, pattern: str = "*", content_contains: str = "",
                 max_results: int = 200) -> dict[str, Any]:
    p = check_path_allowed(root)
    out = []
    for c in p.rglob(pattern):
        if not c.is_file():
            continue
        if content_contains:
            try:
                with open(c, "r", encoding="utf-8", errors="ignore") as f:
                    if content_contains not in f.read():
                        continue
            except Exception:
                continue
        out.append(str(c))
        if len(out) >= max_results:
            break
    return {"count": len(out), "files": out}


@tool("filesystem.move", "Move or rename a file or directory from src to dst.")
def move(src: str, dst: str) -> dict[str, Any]:
    s = check_path_allowed(src, write=True)
    d = check_path_allowed(dst, write=True)
    shutil.move(str(s), str(d))
    return {"ok": True, "src": str(s), "dst": str(d)}


@tool("filesystem.copy", "Copy file or directory from src to dst.")
def copy(src: str, dst: str) -> dict[str, Any]:
    s = check_path_allowed(src)
    d = check_path_allowed(dst, write=True)
    if s.is_dir():
        shutil.copytree(s, d)
    else:
        shutil.copy2(s, d)
    return {"ok": True, "src": str(s), "dst": str(d)}


@tool("filesystem.delete", "Delete file/dir. Sends to Recycle Bin if config use_recycle_bin=true.")
def delete(path: str, recursive: bool = False) -> dict[str, Any]:
    p = check_path_allowed(path, write=True)
    if get("filesystem.use_recycle_bin", True):
        try:
            from send2trash import send2trash  # type: ignore
            send2trash(str(p))
            return {"ok": True, "deleted": str(p), "method": "recycle_bin"}
        except ImportError:
            pass
    if p.is_dir():
        if not recursive:
            raise ValueError("recursive=True required for directories")
        shutil.rmtree(p)
    else:
        p.unlink()
    return {"ok": True, "deleted": str(p), "method": "permanent"}


@tool("filesystem.get_info", "File metadata + sha256.")
def get_info(path: str, hash_file: bool = False) -> dict[str, Any]:
    p = check_path_allowed(path)
    st = p.stat()
    info = {
        "path": str(p), "size": st.st_size, "mtime": st.st_mtime,
        "is_dir": p.is_dir(), "exists": p.exists(),
    }
    if hash_file and p.is_file():
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        info["sha256"] = h.hexdigest()
    return info


@tool("filesystem.zip", "Zip file or dir into out_path.")
def zip_(src: str, out_path: str) -> dict[str, Any]:
    s = check_path_allowed(src)
    o = check_path_allowed(out_path, write=True)
    with zipfile.ZipFile(o, "w", compression=zipfile.ZIP_DEFLATED) as z:
        if s.is_file():
            z.write(s, s.name)
        else:
            for c in s.rglob("*"):
                z.write(c, c.relative_to(s.parent))
    return {"ok": True, "out": str(o), "size": o.stat().st_size}


@tool("filesystem.unzip", "Extract zip into dst dir.")
def unzip(zip_path: str, dst: str) -> dict[str, Any]:
    z = check_path_allowed(zip_path)
    d = check_path_allowed(dst, write=True)
    with zipfile.ZipFile(z, "r") as zf:
        zf.extractall(d)
    return {"ok": True, "dst": str(d)}
