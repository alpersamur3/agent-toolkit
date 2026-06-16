"""Smoke tests that don't require GUI/admin."""
import sys
from pathlib import Path

# add src
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agent_toolkit.config import load_config, get  # noqa: E402
from agent_toolkit import registry  # noqa: E402
from agent_toolkit import modules  # noqa: F401, E402
from agent_toolkit.security import permissions, ratelimit, killswitch, audit  # noqa: E402


def test_config_loads():
    cfg = load_config()
    assert isinstance(cfg, dict)
    assert get("permission_level") in ("readonly", "standard", "elevated", "full")


def test_registry_populated():
    tools = registry.list_tools()
    names = {t["name"] for t in tools}
    # list_tools() returns MCP-safe names (dots replaced with underscores).
    assert all("." not in n for n in names), "tool names must be MCP-safe (no dots)"
    # spot-check coverage across modules (underscore form)
    assert "screen_screenshot_full" in names
    assert "input_key_combo" in names
    assert "shell_run_cmd" in names
    assert "process_list" in names
    assert "window_list" in names
    assert "filesystem_read" in names
    assert "system_get_info" in names
    assert "browser_launch" in names
    assert "vision_find_text_on_screen" in names
    assert "macro_start_recording" in names
    assert len(tools) >= 50
    # internal registry keeps dotted names
    assert "screen.screenshot_full" in registry.REGISTRY


def test_permission_levels():
    # readonly setup
    cfg = load_config()
    cfg["permission_level"] = "readonly"
    permissions.check_tool_allowed("screen.screenshot_full")
    try:
        permissions.check_tool_allowed("shell.run_cmd")
        assert False, "should have raised"
    except permissions.PermissionError_:
        pass
    cfg["permission_level"] = "standard"


def test_command_blacklist():
    try:
        permissions.check_command_allowed("format c:")
        assert False, "should be blocked"
    except permissions.PermissionError_:
        pass
    permissions.check_command_allowed("dir")


def test_ratelimit():
    # default very high; just call
    for _ in range(5):
        ratelimit.check("input_events")


def test_killswitch_blocks():
    killswitch.engage()
    try:
        killswitch.check()
        assert False
    except RuntimeError:
        pass
    killswitch.reset()
    killswitch.check()


def test_audit_writes(tmp_path):
    cfg = load_config()
    cfg.setdefault("audit", {})["path"] = str(tmp_path / "audit.jsonl")
    audit.log("test.tool", {"a": 1}, result={"ok": True})
    p = tmp_path / "audit.jsonl"
    assert p.exists() and p.read_text().strip()


def test_audit_never_raises():
    # An unwritable audit path must NOT break tool calls.
    cfg = load_config()
    cfg.setdefault("audit", {})["path"] = "Z:/nonexistent-drive/audit.jsonl"
    audit.log("test.tool", {"a": 1}, result={"ok": True})  # should silently no-op
    cfg["audit"]["path"] = "./logs/audit.jsonl"


def test_presets_and_bypass():
    from agent_toolkit import presets
    from agent_toolkit.config import set_config
    for lvl in presets.LEVELS:
        assert presets.build(lvl)["permission_level"] == lvl
    # bypass: full access + guards off, but denied_tools still wins
    cfg = presets.build("bypass")
    cfg["denied_tools"] = ["system.shutdown"]
    set_config(cfg)
    permissions.check_tool_allowed("system.restart")          # allowed
    permissions.check_command_allowed("shutdown /s /t 0")     # blacklist skipped
    try:
        permissions.check_tool_allowed("system.shutdown")
        assert False, "denied_tools must still block"
    except permissions.PermissionError_:
        pass
    load_config()  # restore
