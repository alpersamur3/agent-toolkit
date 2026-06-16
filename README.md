<div align="center">

# 🤖 agent-toolkit

**Full-control AI-agent toolkit for Windows — 91 tools over MCP & HTTP**

Give an AI agent real, structured control of a Windows machine: screen, vision/OCR,
keyboard & mouse, shell, processes, windows, Chrome (CDP), filesystem, registry and macros.

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](pyproject.toml)
[![Platform](https://img.shields.io/badge/platform-Windows-0078D6.svg)](#)
[![Interface](https://img.shields.io/badge/interface-MCP%20stdio%20%2B%20HTTP-2ea44f.svg)](#)
[![Tools](https://img.shields.io/badge/tools-91-orange.svg)](docs/tools.md)

**English** · [Türkçe](#-türkçe)

</div>

> [!WARNING]
> This software gives an AI agent broad control over your computer. It is powerful **by design**.
> The default permission level is `standard`. Read [docs/safety.md](docs/safety.md) before raising it,
> and never expose it on a machine you don't fully control.

---

## ✨ Overview

`agent-toolkit` exposes a comprehensive, structured tool surface so an LLM agent can operate a
Windows desktop the way a power user would — preferring deterministic, programmatic actions
(CLI, JS, UI Automation) over blind pixel-clicking. It speaks two protocols:

- **MCP (stdio)** — plug straight into Claude Desktop, Cursor, Cline, Continue, or any MCP client.
- **HTTP/REST** — `GET /tools` for schemas, `POST /tools/<name>` to call — for any other framework.

## 🧰 Features

| Module | Tools |
|---|---|
| 🖥️ **screen** | `screenshot_full` · `screenshot_region` · `screenshot_window` · `get_screen_info` · `get_pixel_color` |
| 👁️ **vision** | `find_element_by_image` (template match) · `find_text_on_screen` (OCR) · `compare_screenshots` |
| ⌨️ **input** | `key_press` · `key_combo` · `key_hold/release` · `type_text` · `shortcut` (named presets) · `mouse_move/click/drag/scroll` · `get_cursor_position` |
| 🐚 **shell** | `run_cmd` · `run_powershell` · `run_as_admin` (UAC) · `run_background` · `read_output` · `kill_background` |
| ⚙️ **process** | `list` · `get_info` · `launch` · `kill` · `kill_by_name` · `set_priority` · `open_task_manager` |
| 🪟 **window** | `list` · `get_active` · `focus` · `move` · `minimize/maximize/close` · `get_ui_tree` · `click_ui_element` (mouseless UI Automation) |
| 🌐 **browser** | Chrome/Edge via CDP + Firefox/WebKit: `launch` · `navigate` · `eval_js` · `query/click/type_selector` · `get_html` · `screenshot` · `get_console_logs` · `get_network` (with bodies) · `get_performance` · `emulate_device` · tabs · `attach` |
| 📁 **filesystem** | `read/write/append` · `list/search` · `move/copy/delete` (Recycle Bin) · `zip/unzip` · `get_info` (sha256) — sandboxable |
| 🛠️ **system** | `get_info` · `network_info` · clipboard · volume · brightness · power · `env_get/set` · `registry_read/write` · `get_installed_apps` |
| 🎬 **macro** | `start_recording` · `stop_recording` · `replay` |

Full JSON schema: run `GET /tools` over HTTP, or `tools/list` over MCP. See [docs/tools.md](docs/tools.md).

## 📦 Installation

### Option A — from a Release (no source build)

Every tagged release ([release workflow](.github/workflows/release.yml)) attaches:
- **`agent_toolkit-*.whl`** — `pipx install agent_toolkit-*.whl` (needs Python; includes the browser module).
- **`agent-toolkit-windows.zip`** — a standalone `agent-toolkit.exe` that needs **no Python at all**.

One binary serves every permission level via `--level`, so you don't need a separate download per level.

### Option B — from source

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
playwright install chromium   # optional, only for the Firefox/WebKit browser engines
```

Optional OCR: install [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) and set
`vision.tesseract_path` in your config.

## 🚀 Quick start

**As an MCP server** (e.g. Claude Desktop — `%APPDATA%\Claude\claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "agent-toolkit": {
      "command": "agent-toolkit",
      "args": ["--level", "standard"]
    }
  }
}
```

No Python? Point `command` at the downloaded `agent-toolkit.exe`. See
[mcp-config-examples/](mcp-config-examples/) for ready-made snippets.

**As an HTTP server:**

```powershell
agent-toolkit-http --level standard   # -> http://127.0.0.1:8765
# GET  /tools         list tools + JSON schemas
# POST /tools/<name>  body = JSON args
```

## 🔐 Permission levels

Set with `--level <name>`, or in your config file:

| Level | Grants |
|---|---|
| `readonly` | Inspect only — screenshots, OCR, list/read |
| `standard` | **(default)** + keyboard, mouse, browser, safe shell, sandboxed filesystem writes |
| `elevated` | + UAC elevation, kill processes, registry write, delete, `env_set` |
| `full` | + shutdown / restart |
| `bypass` | Everything, **and disables** the shell blacklist, FS sandbox & rate limit. Trusted machines only. |

The committed `config/default.yaml` is **`standard`**. For your own machine, copy it to
`config/local.yaml` (gitignored) and point `AGENT_TOOLKIT_CONFIG` at it — never raise the level in
the committed file.

## 🛡️ Security

Layered defenses, all configurable:

1. **Permission gating** — every tool has a minimum required level.
2. **`denied_tools`** — a hard block-list honored at *every* level (even `bypass`).
3. **Shell blacklist** — regex patterns block destructive commands (`format c:`, `reg delete`, …).
4. **Filesystem sandbox** — `allowed_paths` / `denied_paths` (deny always wins).
5. **Recycle Bin** — `filesystem.delete` is recoverable by default.
6. **Audit log** — JSONL record of every call.
7. **Rate limiting** — token-bucket on input & shell.
8. **Global kill-switch** — `Ctrl+Alt+Shift+K` halts all tool calls instantly.
9. **HTTP auth token** — optional `Authorization: Bearer` requirement.

Read the full guide: [docs/safety.md](docs/safety.md).

## 🎯 Design philosophy

Agents should prefer the **highest-precision tier** that solves the task:

1. **Programmatic** — CLI / PowerShell / JS / API
2. **Keyboard shortcuts** — deterministic & fast
3. **DOM / UI Automation tree** — structured
4. **Mouse + vision** — last resort

## 🗂️ Project layout

```
src/agent_toolkit/
  config.py · presets.py · registry.py     # @tool decorator + central registry
  security/   # permissions, audit, ratelimit, killswitch
  modules/    # screen, vision, input, shell, process, window, browser, filesystem, system, macro
  server/     # mcp_server.py (stdio) + http_server.py
config/ · docs/ · tests/ · examples/
```

## 🧪 Development

```powershell
pip install pytest
pytest -q
```

## 📄 License

[GPL-3.0-or-later](LICENSE). Provided **as-is, without warranty**. You are responsible for how you
deploy it — review [docs/safety.md](docs/safety.md) first.

---
---

<div align="center">

# 🇹🇷 Türkçe

**Windows için tam kontrol AI-ajan araç seti — MCP & HTTP üzerinden 91 araç**

[English](#-agent-toolkit) · **Türkçe**

</div>

> [!WARNING]
> Bu yazılım bir AI ajanına bilgisayarınız üzerinde geniş kontrol verir. **Tasarım gereği** güçlüdür.
> Varsayılan yetki seviyesi `standard`'dır. Yükseltmeden önce [docs/safety.md](docs/safety.md)
> dosyasını okuyun ve **tam kontrolünüzde olmayan** bir makinede asla açığa çıkarmayın.

## ✨ Genel bakış

`agent-toolkit`, bir LLM ajanının bir Windows masaüstünü tıpkı ileri düzey bir kullanıcı gibi
yönetmesini sağlayan kapsamlı ve **yapısal** bir araç yüzeyi sunar — kör piksel tıklaması yerine
deterministik, programatik eylemleri (CLI, JS, UI Automation) tercih eder. İki protokol konuşur:

- **MCP (stdio)** — Claude Desktop, Cursor, Cline, Continue veya herhangi bir MCP istemcisine doğrudan bağlanır.
- **HTTP/REST** — şemalar için `GET /tools`, çağrı için `POST /tools/<ad>` — diğer tüm framework'ler için.

## 🧰 Özellikler

| Modül | Araçlar |
|---|---|
| 🖥️ **screen** | tam/bölge/pencere ekran görüntüsü · ekran bilgisi · piksel rengi |
| 👁️ **vision** | şablon görsel eşleştirme · ekranda OCR ile metin bulma · görüntü karşılaştırma |
| ⌨️ **input** | tuş/kombinasyon/basılı tutma · metin yazma · adlandırılmış kısayollar · fare hareket/tık/sürükle/kaydırma |
| 🐚 **shell** | CMD · PowerShell · yönetici (UAC) · arka plan süreçleri |
| ⚙️ **process** | listele · bilgi · başlat · sonlandır (PID/ad) · öncelik · görev yöneticisi |
| 🪟 **window** | listele · odakla · taşı/boyutlandır · simge/tam ekran/kapat · UI Automation ağacı · faresiz tıklama |
| 🌐 **browser** | CDP üzerinden Chrome/Edge + Firefox/WebKit: gezinme · JS · seçici · ağ trafiği (gövdeyle) · konsol · cihaz emülasyonu · sekmeler |
| 📁 **filesystem** | oku/yaz/ekle · listele/ara · taşı/kopyala/sil (Geri Dönüşüm Kutusu) · zip/unzip · sha256 — sandbox'lanabilir |
| 🛠️ **system** | sistem/ağ bilgisi · pano · ses · parlaklık · güç · ortam değişkenleri · kayıt defteri · kurulu uygulamalar |
| 🎬 **macro** | kaydet · durdur · yeniden oynat |

Tam JSON şeması: HTTP'de `GET /tools` veya MCP'de `tools/list`. Bkz. [docs/tools.md](docs/tools.md).

## 📦 Kurulum

### Seçenek A — Release'ten (derleme yok)

Her sürüm şunları ekler:
- **`agent_toolkit-*.whl`** — `pipx install ...whl` (Python gerekir; browser modülü dahil).
- **`agent-toolkit-windows.zip`** — **hiç Python gerektirmeyen** standalone `agent-toolkit.exe`.

Tek binary, `--level` ile tüm yetki seviyelerini karşılar; seviye başına ayrı indirme gerekmez.

### Seçenek B — Kaynaktan

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
playwright install chromium   # opsiyonel, yalnızca Firefox/WebKit motorları için
```

Opsiyonel OCR: [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) kurun ve config'te
`vision.tesseract_path` ayarlayın.

## 🚀 Hızlı başlangıç

**MCP sunucusu olarak** (örn. Claude Desktop — `%APPDATA%\Claude\claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "agent-toolkit": {
      "command": "agent-toolkit",
      "args": ["--level", "standard"]
    }
  }
}
```

Python yok mu? `command`'ı indirilen `agent-toolkit.exe`'ye yönlendirin. Hazır örnekler için
[mcp-config-examples/](mcp-config-examples/).

**HTTP sunucusu olarak:**

```powershell
agent-toolkit-http --level standard   # -> http://127.0.0.1:8765
```

## 🔐 Yetki seviyeleri

`--level <ad>` ile veya config dosyasında ayarlanır:

| Seviye | Verdikleri |
|---|---|
| `readonly` | Yalnızca inceleme — ekran görüntüsü, OCR, listele/oku |
| `standard` | **(varsayılan)** + klavye, fare, browser, güvenli shell, sandbox'lı dosya yazma |
| `elevated` | + UAC yükseltme, süreç sonlandırma, kayıt defteri yazma, silme, `env_set` |
| `full` | + kapatma / yeniden başlatma |
| `bypass` | Her şey **ve** shell blacklist + FS sandbox + rate limit kapalı. Yalnızca güvendiğiniz makinede. |

Depodaki `config/default.yaml` **`standard`**'dır. Kendi makineniz için onu `config/local.yaml`
(gitignore'lu) olarak kopyalayın ve `AGENT_TOOLKIT_CONFIG`'i ona yönlendirin — depodaki dosyada
seviyeyi asla yükseltmeyin.

## 🛡️ Güvenlik

Katmanlı ve yapılandırılabilir savunmalar:

1. **Yetki kapısı** — her aracın minimum seviyesi var.
2. **`denied_tools`** — *her* seviyede (hatta `bypass`'ta) zorlanan sabit kara liste.
3. **Shell kara listesi** — yıkıcı komutları engelleyen regex'ler.
4. **Dosya sistemi sandbox'ı** — `allowed_paths` / `denied_paths`.
5. **Geri Dönüşüm Kutusu** — `filesystem.delete` varsayılan olarak geri alınabilir.
6. **Denetim günlüğü (audit)** — her çağrının JSONL kaydı.
7. **Hız sınırı** — girdi ve shell için token-bucket.
8. **Küresel acil durdurma** — `Ctrl+Alt+Shift+K` tüm çağrıları anında durdurur.
9. **HTTP auth token** — opsiyonel `Authorization: Bearer` zorunluluğu.

Tam rehber: [docs/safety.md](docs/safety.md).

## 🎯 Tasarım felsefesi

Ajanlar görevi çözen **en yüksek hassasiyetli katmanı** tercih etmeli:

1. **Programatik** — CLI / PowerShell / JS / API
2. **Klavye kısayolları** — deterministik & hızlı
3. **DOM / UI Automation ağacı** — yapısal
4. **Fare + görü** — son çare

## 📄 Lisans

[GPL-3.0-or-later](LICENSE). **Hiçbir garanti olmadan, olduğu gibi** sunulur. Nasıl
dağıttığınızdan siz sorumlusunuz — önce [docs/safety.md](docs/safety.md) okuyun.
