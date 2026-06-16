# Safety Guide

This toolkit gives an AI agent broad control of your machine. Read this before exposing it.

## Permission levels

`config/default.yaml` → `permission_level`:

| Level | Allowed |
|---|---|
| `readonly` | Inspect only: screenshots, OCR, list windows/processes/files, system info, browser get/screenshot |
| `standard` | + Keyboard, mouse, browser interaction, safe shell, launch apps, FS write inside sandbox |
| `elevated` | + UAC elevation, kill processes, registry write, FS delete, env_set, sleep |
| `full` | + Shutdown / restart |
| `bypass` | Everything, **and disables** the shell blacklist, FS sandbox and rate limit. Only `denied_tools` + the kill-switch still apply. Use only on a machine you fully control. |

## Layers of defense

1. **Permission gating** — every tool has a required level (see `security/permissions.py:TOOL_LEVEL`).
2. **Hard block list** — `denied_tools` in config rejects named tools at any permission level (e.g. `system.shutdown`, `filesystem.delete`).
3. **Shell blacklist** — regex patterns block destructive commands (`format c:`, `del /f /s /q`, `reg delete`, `shutdown /s`...).
4. **Filesystem sandbox** — set `filesystem.allowed_paths`; `denied_paths` always wins.
5. **Recycle bin** — `filesystem.delete` uses the Recycle Bin (`send2trash` is a bundled dependency).
6. **Audit log** — JSONL of every tool call (`logs/audit.jsonl`).
7. **Rate limit** — token-bucket on `input_events` and `shell_commands`.
8. **Global kill-switch** — `Ctrl+Alt+Shift+K` halts all tool calls. Reset via tray app or `POST /killswitch/reset`.
9. **Auth token** — set `server.api_token` for HTTP server to require `Authorization: Bearer <token>`.

## Local config (don't edit the committed file)

The committed `config/default.yaml` ships as `standard`. To run at a different
level on your machine, copy it to `config/local.yaml` (gitignored) and point the
`AGENT_TOOLKIT_CONFIG` env var at it:

```jsonc
// claude_desktop_config.json
"agent-toolkit": {
  "command": "C:/path/.venv/Scripts/agent-toolkit.exe",
  "env": { "AGENT_TOOLKIT_CONFIG": "C:/path/config/local.yaml" }
}
```

## Recommended starter config

For first-time use:
```yaml
permission_level: standard
denied_tools:
  - system.shutdown
  - system.restart
filesystem:
  allowed_paths: ["C:/Users/<you>/Projects"]
shell:
  allow_admin: false
killswitch:
  enabled: true
server:
  api_token: "<generate-a-long-random-string>"
```

## What this toolkit will NOT do

- Bypass UAC silently — `run_as_admin` still triggers a prompt.
- Disable AV/EDR.
- Persist itself (no scheduled tasks / autorun).
- Network exfiltrate by itself — but agent CAN do that via shell. Audit your logs.

## Recovery

- Press the kill-switch hotkey.
- Delete `logs/audit.jsonl` to review damage.
- `filesystem.delete` items are in the Recycle Bin (if enabled).
