# hellocubic

CLI for the [GeekMagic HelloCubic-V2](https://github.com/GeekMagicClock/HelloCubic-V2) crystal display.

Reverse-engineered HTTP API, no firmware flashing required.

## Requirements

- Python 3.8+ (stdlib only, no pip installs)
- Device on the same local network
- AP isolation disabled on your router

## Setup

```bash
# Clone
git clone https://github.com/the3dsandwich/HelloCubic-Lite.git
cd HelloCubic-Lite

# Make executable
chmod +x hellocubic.py

# Save your device IP
./hellocubic.py config set-host 10.1.0.108

# Optional: install globally
ln -s $PWD/hellocubic.py ~/.local/bin/hellocubic
```

## Usage

```bash
hellocubic status                        # show all device state
hellocubic set brightness 180            # 0–255
hellocubic set theme clock               # weather|clock|picture|game|stocks|crypto|ideas|monitor
hellocubic show dashboard.jpg            # upload 240x240 JPG and display it immediately
hellocubic nav right                     # navigate the on-device UI
hellocubic files list                    # list uploaded images
```

Every command has `--help` with valid values and examples.

## Output formats

```bash
hellocubic status                        # table (default)
hellocubic status -j                     # compact JSON
hellocubic status -J                     # pretty-printed JSON
hellocubic status -o json|pretty|table   # explicit
```

## All commands

| Command | Description |
|---|---|
| `status` | Show all device state |
| `get <key>` | Read a specific state value (brightness, ntp, wifi, crypto, …) |
| `set brightness N` | Set brightness (0–255) |
| `set theme NAME` | Set auto-start app |
| `set clock` | Configure clock format, colors, date format |
| `set night` | Configure night/dim mode |
| `set weather` | Set city, update interval, API key |
| `set ntp SERVER` | Set NTP time server |
| `set monitor` | Set AIDA64 monitor target IP and poll interval |
| `set stock SYMBOLS…` | Set Yahoo Finance symbols (up to 10) |
| `set crypto PAIRS…` | Set Binance trading pairs (up to 10) |
| `nav left\|right\|enter` | Navigate the on-device UI |
| `push FILE` | Upload 240×240 JPG/GIF to device |
| `push-gif FILE` | Upload 80×80 GIF (weather screen overlay) |
| `show FILE` | Upload + immediately display a 240×240 JPG |
| `files list [/image\|/gif]` | List uploaded files |
| `files delete PATH` | Delete a file |
| `files clear image\|gif` | Delete all files in a folder |
| `reboot` | Reboot device |
| `reset` | Factory reset (keeps uploaded files) |
| `config set-host IP` | Save device IP |
| `config show` | Show active host and where it came from |
| `config unset-host` | Remove saved host |

## Host resolution

The device IP is resolved in this order — first found wins:

1. `--host` flag per command
2. `HELLOCUBIC_HOST` environment variable
3. Saved config via `hellocubic config set-host`

## Device notes

- Display: 240×240 px
- Images: JPG or GIF, must be 240×240 for `/image`; GIF must be 80×80 for `/gif` (weather overlay)
- Full API reference: [`CLAUDE.md`](CLAUDE.md)

## CI

GitHub Actions runs on every pull request: syntax check, import check, `--help` smoke tests for all subcommands, and error-path assertions.
