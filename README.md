# hellocubic

Control a GeekMagic HelloCubic-V2 crystal display from the command line — no firmware flashing required.

The device exposes a plain HTTP API on port 80. This repo reverse-engineers that API and wraps it in a CLI. The goal is to push fully custom 240×240 images to the display on a loop, turning it into a live dashboard for anything you can render.

![Display is 240×240px](https://img.shields.io/badge/display-240×240px-blue)
![Python stdlib only](https://img.shields.io/badge/python-stdlib%20only-green)

## What it can do right now

- Read all device state (brightness, active app, storage, NTP, crypto pairs, monitor config, …)
- Control brightness, themes, clock colors, night mode, NTP, weather city, stocks, crypto pairs
- Navigate the on-device UI programmatically
- **Push any 240×240 JPG or GIF to the display and show it immediately** — this is the main building block for custom dashboards

## Requirements

- Python 3.8+ (no pip installs — stdlib only)
- GeekMagic HelloCubic-V2 on the same local network
- AP isolation disabled on your router (devices need to talk to each other directly)

## Setup

```bash
git clone https://github.com/the3dsandwich/HelloCubic-Lite.git
cd HelloCubic-Lite

chmod +x hellocubic.py
./hellocubic.py config set-host <device-ip>

# Optional: put it on your PATH
ln -s $PWD/hellocubic.py ~/.local/bin/hellocubic
```

Find the device IP in its settings screen (WiFi Mode: STA → IP shown on display).

## Quick start

```bash
hellocubic status                   # show everything the device knows about itself
hellocubic set brightness 180       # 0=off, 255=max
hellocubic set theme clock          # switch to the clock app
hellocubic show my_photo.jpg        # upload a 240x240 JPG and display it immediately
hellocubic files list               # see what's uploaded
```

## Output formats

All commands support three output modes — useful for scripting:

```bash
hellocubic status                   # human-readable table (default)
hellocubic status -j                # compact JSON
hellocubic status -J                # pretty-printed JSON
```

## All commands

```
status                      Show all device state
get <key>                   Read one value: brightness, ntp, wifi, crypto, weather, …
set brightness N            0–255
set theme NAME              weather|clock|picture|game|stocks|crypto|ideas|monitor
set clock                   --format 12|24, --date, --hour-color, --min-color, --sec-color
set night                   --enable/--disable, --start H, --end H, --brightness N
set weather                 --city NAME_OR_ID, --interval MINUTES, --api-key KEY
set ntp SERVER
set monitor                 --ip IP, --interval SECONDS  (AIDA64 host)
set stock SYMBOL …          Up to 10 Yahoo Finance symbols (AAPL, BTC-USD, GC=F, EURUSD=X, …)
set crypto PAIR …           Up to 10 Binance pairs (BTCUSDT, ETHUSDT, …)
nav left|right|enter        Navigate the on-device UI
push FILE                   Upload a 240x240 JPG/GIF to the device
push-gif FILE               Upload an 80x80 GIF (weather screen overlay)
show FILE                   Upload + display immediately (the core dashboard command)
files list [/image|/gif]
files delete PATH
files clear image|gif
reboot / reset
config set-host IP
config show
config unset-host
```

Every command has `--help` with valid values and usage examples.

## Host resolution

The device IP is looked up in this order — first match wins, error if none:

1. `--host IP` flag (per-command override)
2. `HELLOCUBIC_HOST` environment variable
3. `hellocubic config set-host <IP>` (saved to `~/.config/hellocubic/host`)

## Router setup note

If your router has **AP client isolation** (also called wireless isolation or client separation) enabled, the host machine and the device will be on the same subnet but unable to reach each other. Disable it in your router's wireless advanced settings. On TP-Link routers: Advanced → Wireless → Advanced Settings → uncheck AP Isolation.

## What's next

The main planned feature is a **live image renderer**: a Python + Pillow script that renders a 240×240 JPEG on a timer (system stats, weather, custom layouts, anything drawable) and pushes it to the display using `hellocubic show`. The `show` command is designed as the interface for this — upload + display in one call, reusing the same filename each cycle to avoid filling the device's ~9 MB flash storage.

## Full API reference

See [`CLAUDE.md`](CLAUDE.md) for the complete reverse-engineered API, all `.sys/` endpoints, device state as of initial reverse engineering, and implementation notes.

## CI

GitHub Actions validates every pull request: syntax, import, `--help` smoke tests for all subcommands, and error-path assertions. Does not run on pushes to main.
