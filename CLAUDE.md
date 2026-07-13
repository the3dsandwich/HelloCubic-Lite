# HelloCubic V2 — Reverse Engineering & Custom Display Project

## Current Development Focus

**Building a live image renderer** that pushes custom 240×240 JPEGs to the display on a loop.

The approach:
1. Render a 240×240 image in Python using **Pillow** (`pip install pillow` — works normally on macOS/Linux)
2. Save to a fixed filename (e.g. `dashboard.jpg`) to avoid filling the device's ~9 MB flash
3. Push via `hellocubic show dashboard.jpg` (or call the same 3 HTTP endpoints directly)
4. Sleep N seconds, repeat

The `show` command does: POST upload → GET `/set?img=...` → GET `/set?theme=2` (picture mode).

**Key decision already made**: reuse the same filename each cycle rather than timestamped files — the device has only ~9.3 MB flash and would fill up quickly otherwise. Confirm whether the device serves cached images (may need a cache-busting header or just test it).

**Pillow on macOS**: `pip install pillow` works without any complications. No venv strictly required but recommended for a clean project.

**Mac Mini context**: development is moving from a Steam Deck (SteamOS, read-only filesystem) to a Mac Mini on the same local network. The Mac Mini will need `hellocubic config set-host <device-ip>` run once. AP isolation on the router was already disabled — the Mac Mini should reach the device without further router changes, assuming it's on the same WiFi/subnet.

**What to build first**: a minimal renderer script (separate from `hellocubic.py`) that:
- Accepts a data dict or pulls live data itself
- Renders to 240×240 JPEG with Pillow
- Calls the push logic
- Loops with configurable interval

Keep the renderer separate from the CLI — the CLI stays as the low-level control tool; the renderer is a higher-level script that uses it (or calls the HTTP API directly for tighter control).



## Device
- **Model**: GeekMagic HelloCubic-V2
- **Firmware**: V3.2.17EN
- **IP**: 10.1.0.108 (static-ish DHCP on router `10.1.0.1`, TP-Link Archer MR600)
- **Network**: H&W Home (2.4 GHz WiFi — 5 GHz not supported by device)
- **AP Isolation**: Must be OFF on the router for the Steam Deck to reach the device
  - Router admin: http://10.1.0.1 → Advanced → Wireless → Advanced Settings → uncheck AP Isolation

## Display Specs
- **Resolution**: 240×240 px
- **Image formats**: JPG (for /image slideshow), GIF (for /gif weather overlay, must be 80×80)

## Current Device State (as of 2026-07-05)
- Brightness: 127/255
- Night mode: enabled, 22:00–07:00, night brightness: 205
- City: Taipei (OpenWeatherMap ID 7280290)
- NTP: time.google.com
- Monitor app target IP: 192.168.1.112 (AIDA64 host, 1s refresh)
- Crypto tracked: BTC, ETH, BNB, USDT, SOL, XRP, USDC, ADA, AVAX, DOGE (30s interval)
- Stored images: IMG_8044.JPG, IMG_8045.JPG
- Stored GIFs: cube.gif, fire.gif, heart.gif, spaceman.gif
- Storage: ~9.3 MB free of 10.3 MB total

## Complete API Reference

All requests are HTTP/1.1 on port 80. No authentication.

### Read State (GET → JSON)
| Endpoint | Returns |
|---|---|
| `/v.json` | `{"m":"GeekMagic HelloCubic-V2","v":"V3.2.17EN"}` |
| `/.sys/app.json` | `{"theme":"N"}` — current active app |
| `/.sys/brt.json` | `{"brt":"N"}` — current brightness (0–255) |
| `/.sys/timebrt.json` | `{"en":1,"t1":22,"t2":7,"b2":205}` — night mode |
| `/.sys/monitor.json` | `{"theme":0,"m_i":1,"ip":"..."}` |
| `/.sys/config.json` | `{"a":"SSID","p":"password"}` ⚠️ exposes WiFi password |
| `/.sys/city.json` | `{"w_i":20,"ct1":"Taipei","cd1":"7280290",...}` |
| `/.sys/unit.json` | `{"w_u":"m/s","t_u":"°C","p_u":"hPa"}` |
| `/.sys/album.json` | `{"i_i":"30","autoplay":"1"}` |
| `/.sys/coin.json` | crypto tickers + interval |
| `/.sys/coin2.json` | full coin names list |
| `/.sys/ntp.json` | `{"ntp":"time.google.com"}` |
| `/wifi.json` | nearby WiFi AP scan |
| `/space.json` | `{"total":10354688,"free":9547276}` |
| `/filelist?dir=/image` | HTML table of uploaded JPGs |
| `/filelist?dir=/gif` | HTML table of uploaded GIFs |

### Control (GET /set?param=value → "OK" or "FAIL")
| Param(s) | Effect |
|---|---|
| `brt=0–255` | Set brightness |
| `theme=0–7` | Set auto-start app: 0=Weather, 1=Clock, 2=Picture, 3=GAME2048, 4=Stocks, 5=Bitcoin, 6=Ideas, 7=Monitor |
| `page=1` or `page=-1` | Navigate right/left between apps |
| `enter=-1` | Enter current app **or**, if already inside an app (e.g. Picture mode), hot-reload it in place with no visible transition — confirmed via live A/B/C device testing. See "Picture-mode refresh & playlist quirks" below. |
| `enter=1` | Exit current app to the app-selection screen — confirmed to cause a visible flash through the selection screen; avoid using this for routine refreshes. |
| `reboot=1` | Reboot device |
| `reset=1` | Factory reset (keeps uploaded files) |
| `t1=H&t2=H&b2=N&en=0\|1` | Night mode: start hour, end hour, night brightness, enabled |
| `ntp=server` | Set NTP server domain |
| `hour=0\|1` | Clock format: 0=24h, 1=12h |
| `day=1–5` | Date format: 1=DD/MM/YYYY 2=YYYY/MM/DD 3=MM/DD/YYYY 4=MM/DD 5=DD/MM |
| `hc=hex&mc=hex&sc=hex` | Clock hour/minute/second colors |
| `cd1=city&cd2=city&interval=min` | Weather city + update interval |
| `w_u=val&t_u=val&p_u=val` | Weather units |
| `key=apikey` | OpenWeatherMap API key |
| `i_i=N&autoplay=0\|1` | Image slideshow interval (seconds) + autoplay |
| `img=path` | Set specific image to display |
| `gif=path` | Set weather screen GIF |
| `clear=image` or `clear=gif` | Delete all files in that folder |
| `c0..c9=SYMBOL&s_i=N&s_l=0\|1&s_ani=0\|1` | Stock codes + interval + loop + animation |
| `st_kline=1m\|5m\|...` | Stock K-line interval |
| `cin0..cin9=SYMBOL&c_i=N&c_l=0\|1&ani=0\|1` | Crypto pairs (Binance) + settings |
| `kline=1m\|5m\|...` | Crypto K-line interval |
| `c_theme=0\|1` | Crypto display: 0=price+chart, 1=price only |
| `c_chart=0\|1` | Crypto chart: 0=candlestick, 1=line |
| `ip=IP&m_i=N` | Monitor target IP + refresh interval (seconds) |
| `delay=N` | WiFi connect delay on boot (seconds) |
| `wifisave?s=SSID&p=PWD` | Save WiFi credentials |

### File Operations
| Endpoint | Method | Effect |
|---|---|---|
| `/doUpload?dir=/image` | POST multipart | Upload 240×240 JPG or GIF to /image |
| `/doUpload?dir=/gif` | POST multipart | Upload 80×80 GIF to /gif |
| `/delete?file=/image/foo.jpg` | GET | Delete a file |
| `/image/filename.jpg` | GET | Fetch an uploaded image |
| `/gif/filename.gif` | GET | Fetch an uploaded GIF |

### Pages (Web UI)
- `/settings.html` — System (brightness, night mode, startup app, reboot)
- `/network.html` — WiFi config
- `/weather.html` — Weather settings + GIF upload
- `/time.html` — Clock colors, 12/24h, date format, NTP
- `/image.html` — Image upload/management, slideshow settings
- `/stock.html` — Stock codes (Yahoo Finance symbols)
- `/bitcoin.html` — Crypto pairs (Binance)
- `/monitor.html` — AIDA64 monitor IP config
- `/update` — Firmware update

## Project Ideas

### 1. Steam Deck Stats Display (most fun)
- Render 240×240 JPEG with Python + Pillow showing: game name, CPU temp, GPU temp, battery %, RAM usage, fan RPM
- POST to `/doUpload?dir=/image` every 30s
- Set device to Picture mode (`/set?theme=2`)
- Read stats from `/sys/class/hwmon/`, `/proc/meminfo`, SteamOS APIs

### 2. Custom Dashboard Pusher
- Generic script: takes any image/generates from template, pushes to device
- Could show: time+weather overlay, notifications, calendar events

### 3. AIDA64 Server Spoof
- Run a tiny HTTP server on Steam Deck at the port AIDA64 uses
- Feed it Steam Deck system metrics
- Point monitor app to `10.1.0.100` → device polls and displays natively

### 4. CLI Remote Control
- `hellocubic.py --brightness 200`
- `hellocubic.py --theme clock`
- `hellocubic.py --push image.jpg`

## Picture-mode refresh & playlist quirks (confirmed via live device testing)

- Sending `theme=2` then `enter=-1` after uploading new files silently refreshes
  the currently-displayed Picture-mode image with zero visible flash — this is
  the mechanism `dashboard/renderer/push.py`'s `push_panels()` uses every
  cycle, and it reliably picks up **content changes to an existing filename**
  (i.e. overwriting `dp_<panel>.jpg` with new bytes).
- It does **not** reliably pick up a **change in the number of files** in
  `/image` while the device has been continuously sitting in an active
  Picture-mode session. Confirmed 2026-07-13: adding a 4th panel file
  (`dp_indoor_climate.jpg`) to a device that had been rotating 3 panels
  non-stop for 30+ hours did not add it to the on-device autoplay rotation,
  even after `clear=image` + re-upload of all 4 files + the normal
  `theme=2`/`enter=-1` refresh. The device appears to cache its autoplay
  playlist in memory from whenever Picture mode was originally entered,
  independent of what's currently on flash.
- Tested and did **not** fix it: toggling `theme=0` (Weather) then back to
  `theme=2` via the API.
- Confirmed fix: manually exiting the Photos app and re-entering it via the
  device's own physical/on-device navigation. **Not yet tested**: whether the
  API equivalent (`hellocubic nav exit` i.e. `enter=1`, then `hellocubic nav
  enter` i.e. `enter=-1`) achieves the same rescan — `enter=1` is known to
  cause a visible flash (see API table above), so this isn't a good candidate
  for routine automated recovery even if it does work.
- Practical implication: this only matters when the *number* of panels
  changes on an already-long-running device (e.g. deploying a new panel to
  the live rotation) — a one-time transitional event, not steady-state
  operation. Steady-state data refreshes (same panel count, new pixel
  content) are unaffected and keep working via the existing `push_panels()`
  mechanism. If this happens again, a full `reboot=1` was the next
  untested-but-likely candidate before manual intervention was tried and
  worked first.

## Notes
- `/.sys/config.json` leaks the WiFi password in plaintext — don't expose this device on untrusted networks
- Theme index is 0-based in the API but 1-based in the web UI labels
- The Monitor app reads from AIDA64's remote sensor HTTP server (default port unknown — needs investigation)
- GIFs for the `/gif` folder must be exactly 80×80px (weather screen overlay)
- Images for `/image` must be 240×240px JPG
