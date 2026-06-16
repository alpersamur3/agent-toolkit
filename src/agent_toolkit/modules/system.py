"""System info, clipboard, registry, env, power, network, volume."""
from __future__ import annotations
import os
import platform
import socket
import subprocess
import sys
from typing import Any

from ..registry import tool


@tool("system.get_info", "OS, CPU, RAM, disk, GPU, hostname.")
def get_info() -> dict[str, Any]:
    import psutil  # type: ignore
    info: dict[str, Any] = {
        "platform": platform.platform(),
        "python": sys.version,
        "hostname": socket.gethostname(),
        "cpu_count_logical": psutil.cpu_count(),
        "cpu_count_physical": psutil.cpu_count(logical=False),
        "cpu_percent": psutil.cpu_percent(interval=0.2),
        "memory": {k: v for k, v in psutil.virtual_memory()._asdict().items()},
        "disks": [],
    }
    for part in psutil.disk_partitions(all=False):
        try:
            u = psutil.disk_usage(part.mountpoint)
            info["disks"].append({
                "mount": part.mountpoint, "device": part.device,
                "fstype": part.fstype, "total": u.total, "used": u.used, "free": u.free,
            })
        except Exception:
            continue
    return info


@tool("system.network_info", "IP addresses, interfaces, default gateway.")
def network_info() -> dict[str, Any]:
    import psutil  # type: ignore
    addrs = {}
    for iface, lst in psutil.net_if_addrs().items():
        addrs[iface] = [{"family": str(a.family), "address": a.address, "netmask": a.netmask} for a in lst]
    stats = {iface: {"isup": s.isup, "speed": s.speed} for iface, s in psutil.net_if_stats().items()}
    try:
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
    except Exception:
        local_ip = ""
    return {"interfaces": addrs, "stats": stats, "local_ip": local_ip}


@tool("system.get_clipboard", "Read text clipboard.")
def get_clipboard() -> dict[str, Any]:
    import pyperclip  # type: ignore
    return {"text": pyperclip.paste()}


@tool("system.set_clipboard", "Set text clipboard.")
def set_clipboard(text: str) -> dict[str, Any]:
    import pyperclip  # type: ignore
    pyperclip.copy(text)
    return {"ok": True, "length": len(text)}


@tool("system.volume_set", "Set master volume 0..100.")
def volume_set(level: int) -> dict[str, Any]:
    if sys.platform != "win32":
        raise RuntimeError("Windows only")
    level = max(0, min(100, int(level)))
    # Use PowerShell to set via WScript / nircmd-free approach with COM
    ps = (
        "$Vol = New-Object -ComObject WScript.Shell;"
        f"1..50 | %{{ $Vol.SendKeys([char]174) }};"  # decrease 50 times to mute
        f"1..{level // 2} | %{{ $Vol.SendKeys([char]175) }}"
    )
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True)
    return {"ok": True, "approx_level": level}


@tool("system.volume_mute", "Toggle mute (Win+Shift+? not standard; uses VK_VOLUME_MUTE).")
def volume_mute() -> dict[str, Any]:
    if sys.platform != "win32":
        raise RuntimeError("Windows only")
    import ctypes
    ctypes.windll.user32.keybd_event(0xAD, 0, 0, 0)
    ctypes.windll.user32.keybd_event(0xAD, 0, 2, 0)
    return {"ok": True}


@tool("system.brightness_set", "Set monitor brightness 0..100 (WMI).")
def brightness_set(level: int) -> dict[str, Any]:
    if sys.platform != "win32":
        raise RuntimeError("Windows only")
    level = max(0, min(100, int(level)))
    ps = f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{level})"
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    return {"ok": r.returncode == 0, "level": level, "stderr": r.stderr}


@tool("system.lock_screen", "Lock the Windows workstation screen.")
def lock_screen() -> dict[str, Any]:
    if sys.platform != "win32":
        raise RuntimeError("Windows only")
    import ctypes
    ctypes.windll.user32.LockWorkStation()
    return {"ok": True}


@tool("system.sleep", "Put system to sleep.")
def sleep_pc() -> dict[str, Any]:
    subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
    return {"ok": True}


@tool("system.shutdown", "Shut down PC. delay_seconds before shutdown.")
def shutdown(delay_seconds: int = 30) -> dict[str, Any]:
    subprocess.Popen(["shutdown", "/s", "/t", str(int(delay_seconds))])
    return {"ok": True, "delay": delay_seconds}


@tool("system.restart", "Restart PC. delay_seconds before restart.")
def restart(delay_seconds: int = 30) -> dict[str, Any]:
    subprocess.Popen(["shutdown", "/r", "/t", str(int(delay_seconds))])
    return {"ok": True, "delay": delay_seconds}


@tool("system.cancel_shutdown", "Abort pending shutdown/restart.")
def cancel_shutdown() -> dict[str, Any]:
    subprocess.run(["shutdown", "/a"], capture_output=True)
    return {"ok": True}


@tool("system.env_get", "Get environment variable (or all).")
def env_get(name: str = "") -> dict[str, Any]:
    if name:
        return {name: os.environ.get(name)}
    return dict(os.environ)


@tool("system.env_set",
      "Set env var. persistent=True writes via setx (User scope; new shells only).")
def env_set(name: str, value: str, persistent: bool = False) -> dict[str, Any]:
    os.environ[name] = value
    if persistent and sys.platform == "win32":
        subprocess.run(["setx", name, value], capture_output=True)
    return {"ok": True, "name": name, "persistent": persistent}


@tool("system.registry_read", "Read a registry value. hive: HKCU|HKLM|HKCR|HKU|HKCC")
def registry_read(hive: str, key: str, value_name: str = "") -> dict[str, Any]:
    if sys.platform != "win32":
        raise RuntimeError("Windows only")
    import winreg  # type: ignore
    hives = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE,
             "HKCR": winreg.HKEY_CLASSES_ROOT, "HKU": winreg.HKEY_USERS,
             "HKCC": winreg.HKEY_CURRENT_CONFIG}
    h = hives.get(hive.upper())
    if h is None:
        raise ValueError(f"unknown hive {hive}")
    with winreg.OpenKey(h, key) as k:
        if value_name == "":
            # enumerate all
            out = {}
            i = 0
            while True:
                try:
                    name, val, typ = winreg.EnumValue(k, i)
                    out[name or "(default)"] = {"value": val, "type": typ}
                    i += 1
                except OSError:
                    break
            return {"key": key, "values": out}
        val, typ = winreg.QueryValueEx(k, value_name)
        return {"key": key, "name": value_name, "value": val, "type": typ}


@tool("system.registry_write", "Write a registry value. value_type: REG_SZ|REG_DWORD|REG_BINARY|REG_EXPAND_SZ|REG_MULTI_SZ")
def registry_write(hive: str, key: str, value_name: str, value: str, value_type: str = "REG_SZ") -> dict[str, Any]:
    if sys.platform != "win32":
        raise RuntimeError("Windows only")
    import winreg  # type: ignore
    hives = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE,
             "HKCR": winreg.HKEY_CLASSES_ROOT, "HKU": winreg.HKEY_USERS}
    types = {"REG_SZ": winreg.REG_SZ, "REG_DWORD": winreg.REG_DWORD,
             "REG_BINARY": winreg.REG_BINARY, "REG_EXPAND_SZ": winreg.REG_EXPAND_SZ,
             "REG_MULTI_SZ": winreg.REG_MULTI_SZ}
    h = hives[hive.upper()]
    t = types[value_type]
    val: Any = value
    if t == winreg.REG_DWORD:
        val = int(value)
    elif t == winreg.REG_BINARY:
        import base64
        val = base64.b64decode(value)
    elif t == winreg.REG_MULTI_SZ:
        val = value.split("|")
    with winreg.CreateKey(h, key) as k:
        winreg.SetValueEx(k, value_name, 0, t, val)
    return {"ok": True}


@tool("system.get_installed_apps",
      "Installed apps via registry uninstall keys. Filter with name_contains; "
      "limit caps results (0 = all). The full list can be large, so prefer a filter.")
def get_installed_apps(name_contains: str = "", limit: int = 0) -> dict[str, Any]:
    if sys.platform != "win32":
        raise RuntimeError("Windows only")
    import winreg  # type: ignore
    paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    apps = []
    for hive, base in paths:
        try:
            with winreg.OpenKey(hive, base) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    try:
                        sub = winreg.EnumKey(k, i)
                        with winreg.OpenKey(k, sub) as sk:
                            try:
                                name = winreg.QueryValueEx(sk, "DisplayName")[0]
                            except FileNotFoundError:
                                continue
                            ver = _safe_reg(sk, "DisplayVersion")
                            pub = _safe_reg(sk, "Publisher")
                            apps.append({"name": name, "version": ver, "publisher": pub})
                    except Exception:
                        continue
        except Exception:
            continue
    # de-dup
    seen, out = set(), []
    for a in apps:
        k = (a["name"], a["version"])
        if k not in seen:
            seen.add(k); out.append(a)
    out.sort(key=lambda x: (x["name"] or "").lower())
    if name_contains:
        nc = name_contains.lower()
        out = [a for a in out if nc in (a["name"] or "").lower()]
    total = len(out)
    if limit and limit > 0:
        out = out[:limit]
    return {"count": len(out), "total": total, "apps": out}


def _safe_reg(k, name):
    try:
        import winreg  # type: ignore
        return winreg.QueryValueEx(k, name)[0]
    except Exception:
        return None
