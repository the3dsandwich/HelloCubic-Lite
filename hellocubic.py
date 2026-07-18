#!/usr/bin/env python3
"""
hellocubic — CLI for GeekMagic HelloCubic-V2 display
Device: 240x240px crystal display, HTTP API on port 80, no auth.
Repo/docs: /home/deck/Documents/projects/hellocubic/CLAUDE.md
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------------------
# Config / host resolution
# ---------------------------------------------------------------------------

CONFIG_DIR = Path.home() / ".config" / "hellocubic"
CONFIG_HOST_FILE = CONFIG_DIR / "host"


def resolve_host(cli_host: str | None) -> str:
    """Return the device host, or exit with instructions if none configured."""
    if cli_host:
        return cli_host.rstrip("/")

    env = os.environ.get("HELLOCUBIC_HOST")
    if env:
        return env.rstrip("/")

    if CONFIG_HOST_FILE.exists():
        saved = CONFIG_HOST_FILE.read_text().strip()
        if saved:
            return saved.rstrip("/")

    print(
        "ERROR: No device host configured.\n"
        "\n"
        "Set it via one of (checked in this order):\n"
        "  1. --host flag:           hellocubic --host 10.1.0.108 <command>\n"
        "  2. Environment variable:  export HELLOCUBIC_HOST=10.1.0.108\n"
        "  3. Saved config:          hellocubic config set-host 10.1.0.108\n",
        file=sys.stderr,
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------


def _read_body(r) -> bytes:
    """Read exactly Content-Length bytes when present.

    The device's embedded webserver sometimes writes trailing garbage bytes
    onto the socket after its declared Content-Length (observed: stray bytes
    resembling a phantom duplicate HTTP header) before closing the
    connection. r.read() with no size happily swallows that garbage too, so
    cap the read at the advertised length instead — matching what curl does
    by default.
    """
    length = r.headers.get("Content-Length")
    return r.read(int(length)) if length is not None else r.read()


def http_get(host: str, path: str) -> tuple[int, str]:
    url = f"http://{host}{path}"
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            return r.status, _read_body(r).decode()
    except urllib.error.HTTPError as e:
        return e.code, _read_body(e).decode()
    except Exception as e:
        print(f"ERROR: Request to {url} failed: {e}", file=sys.stderr)
        sys.exit(1)


def http_post_multipart(host: str, path: str, field: str, filename: str, data: bytes, content_type: str) -> tuple[int, str]:
    boundary = "----HellocubicBoundary7MA4YWxkTrZu0gW"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode() + data + f"\r\n--{boundary}--\r\n".encode()

    url = f"http://{host}{path}"
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, _read_body(r).decode()
    except urllib.error.HTTPError as e:
        return e.code, _read_body(e).decode()
    except Exception as e:
        print(f"ERROR: Upload to {url} failed: {e}", file=sys.stderr)
        sys.exit(1)


def api_set(host: str, params: dict) -> str:
    qs = urllib.parse.urlencode(params)
    _, body = http_get(host, f"/set?{qs}")
    return body.strip()


def api_get_json(host: str, path: str) -> dict | list | None:
    _, body = http_get(host, path)
    body = body.strip()
    if body in ("404: Not Found", "FAIL", ""):
        return None
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return {"raw": body}


# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------

THEMES = {
    "0": "Weather", "1": "Clock", "2": "Picture",
    "3": "Game2048", "4": "Stocks", "5": "Crypto",
    "6": "Ideas", "7": "Monitor",
}


def output(data, fmt: str):
    """Print data in the requested format (table, json, pretty)."""
    if fmt == "json":
        print(json.dumps(data, separators=(",", ":")))
    elif fmt == "pretty":
        print(json.dumps(data, indent=2))
    elif fmt == "table":
        if isinstance(data, dict):
            width = max((len(k) for k in data), default=0)
            for k, v in data.items():
                print(f"  {k:<{width}}  {v}")
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    output(item, "table")
                    print()
                else:
                    print(f"  {item}")
        else:
            print(data)
    else:
        print(data)


def ok_or_fail(result: str, fmt: str):
    success = result == "OK"
    if fmt in ("json", "pretty"):
        output({"success": success, "response": result}, fmt)
    else:
        if success:
            print("OK")
        else:
            print(f"FAILED (device returned: {result!r})", file=sys.stderr)
            sys.exit(1)


# ---------------------------------------------------------------------------
# Subcommand: status
# ---------------------------------------------------------------------------


def cmd_status(args):
    host = resolve_host(args.host)
    data = {}

    v = api_get_json(host, "/v.json")
    if v:
        data["model"] = v.get("m", "?")
        data["firmware"] = v.get("v", "?")

    app = api_get_json(host, "/.sys/app.json")
    if app:
        t = str(app.get("theme", "?"))
        data["active_theme"] = f"{t} ({THEMES.get(t, 'unknown')})"

    brt = api_get_json(host, "/.sys/brt.json")
    if brt:
        data["brightness"] = brt.get("brt", "?")

    nb = api_get_json(host, "/.sys/timebrt.json")
    if nb:
        data["night_mode"] = "enabled" if nb.get("en") else "disabled"
        data["night_hours"] = f"{nb.get('t1','')}:00 – {nb.get('t2','')}:00"
        data["night_brightness"] = nb.get("b2", "?")

    space = api_get_json(host, "/space.json")
    if space:
        total_mb = space.get("total", 0) / (1024 * 1024)
        free_kb = space.get("free", 0) / 1024
        data["storage"] = f"{free_kb:.0f} KB free of {total_mb:.1f} MB"

    ntp = api_get_json(host, "/.sys/ntp.json")
    if ntp:
        data["ntp_server"] = ntp.get("ntp", "?")

    city = api_get_json(host, "/.sys/city.json")
    if city:
        data["weather_city"] = city.get("ct1", city.get("cd1", "?"))

    mon = api_get_json(host, "/.sys/monitor.json")
    if mon:
        data["monitor_ip"] = mon.get("ip", "?")
        data["monitor_interval"] = f"{mon.get('m_i','?')}s"

    output(data, args.output)


# ---------------------------------------------------------------------------
# Subcommand: set brightness
# ---------------------------------------------------------------------------


def cmd_set_brightness(args):
    host = resolve_host(args.host)
    v = args.value
    if not (0 <= v <= 255):
        print("ERROR: brightness must be 0–255 (0=off, 255=maximum)", file=sys.stderr)
        sys.exit(1)
    ok_or_fail(api_set(host, {"brt": v}), args.output)


# ---------------------------------------------------------------------------
# Subcommand: set theme
# ---------------------------------------------------------------------------

THEME_NAME_TO_ID = {
    "weather": "0", "clock": "1", "picture": "2", "game": "3",
    "game2048": "3", "stocks": "4", "stock": "4",
    "crypto": "5", "bitcoin": "5", "ideas": "6", "monitor": "7",
}


def cmd_set_theme(args):
    host = resolve_host(args.host)
    name = args.name.lower()
    if name not in THEME_NAME_TO_ID:
        valid = ", ".join(sorted(set(THEME_NAME_TO_ID.keys())))
        print(f"ERROR: unknown theme {args.name!r}.\nValid themes: {valid}", file=sys.stderr)
        sys.exit(1)
    ok_or_fail(api_set(host, {"theme": THEME_NAME_TO_ID[name]}), args.output)


# ---------------------------------------------------------------------------
# Subcommand: set ntp
# ---------------------------------------------------------------------------


def cmd_set_ntp(args):
    host = resolve_host(args.host)
    ok_or_fail(api_set(host, {"ntp": args.server}), args.output)


# ---------------------------------------------------------------------------
# Subcommand: set clock
# ---------------------------------------------------------------------------

DATE_FORMATS = {"DD/MM/YYYY": "1", "YYYY/MM/DD": "2", "MM/DD/YYYY": "3", "MM/DD": "4", "DD/MM": "5"}


def cmd_set_clock(args):
    host = resolve_host(args.host)
    params = {}
    if args.format is not None:
        if args.format not in (12, 24):
            print("ERROR: --format must be 12 or 24", file=sys.stderr)
            sys.exit(1)
        params["hour"] = "1" if args.format == 12 else "0"
    if args.date is not None:
        if args.date not in DATE_FORMATS:
            valid = ", ".join(DATE_FORMATS.keys())
            print(f"ERROR: --date must be one of: {valid}", file=sys.stderr)
            sys.exit(1)
        params["day"] = DATE_FORMATS[args.date]
    if args.hour_color:
        params["hc"] = args.hour_color
    if args.min_color:
        params["mc"] = args.min_color
    if args.sec_color:
        params["sc"] = args.sec_color
    if not params:
        print("ERROR: specify at least one option. See: hellocubic set clock --help", file=sys.stderr)
        sys.exit(1)
    ok_or_fail(api_set(host, params), args.output)


# ---------------------------------------------------------------------------
# Subcommand: set night
# ---------------------------------------------------------------------------


def cmd_set_night(args):
    host = resolve_host(args.host)
    params = {}
    if args.enable is not None:
        params["en"] = "1" if args.enable else "0"
    if args.start is not None:
        if not (0 <= args.start <= 23):
            print("ERROR: --start must be 0–23 (hour of day)", file=sys.stderr)
            sys.exit(1)
        params["t1"] = args.start
    if args.end is not None:
        if not (0 <= args.end <= 23):
            print("ERROR: --end must be 0–23 (hour of day)", file=sys.stderr)
            sys.exit(1)
        params["t2"] = args.end
    if args.brightness is not None:
        if not (0 <= args.brightness <= 255):
            print("ERROR: --brightness must be 0–255", file=sys.stderr)
            sys.exit(1)
        params["b2"] = args.brightness
    if not params:
        print("ERROR: specify at least one option. See: hellocubic set night --help", file=sys.stderr)
        sys.exit(1)
    ok_or_fail(api_set(host, params), args.output)


# ---------------------------------------------------------------------------
# Subcommand: set weather
# ---------------------------------------------------------------------------


def cmd_set_weather(args):
    host = resolve_host(args.host)
    params = {}
    if args.city:
        params["cd1"] = args.city
        params["cd2"] = args.city
    if args.interval is not None:
        if args.interval < 1:
            print("ERROR: --interval must be ≥ 1 minute", file=sys.stderr)
            sys.exit(1)
        params["interval"] = args.interval
    if args.api_key:
        params["key"] = args.api_key
    if not params:
        print("ERROR: specify at least one option. See: hellocubic set weather --help", file=sys.stderr)
        sys.exit(1)
    ok_or_fail(api_set(host, params), args.output)


# ---------------------------------------------------------------------------
# Subcommand: set monitor
# ---------------------------------------------------------------------------


def cmd_set_monitor(args):
    host = resolve_host(args.host)
    params = {}
    if args.ip:
        params["ip"] = args.ip
    if args.interval is not None:
        if args.interval < 1:
            print("ERROR: --interval must be ≥ 1 second", file=sys.stderr)
            sys.exit(1)
        params["m_i"] = args.interval
    if not params:
        print("ERROR: specify at least one option. See: hellocubic set monitor --help", file=sys.stderr)
        sys.exit(1)
    ok_or_fail(api_set(host, params), args.output)


# ---------------------------------------------------------------------------
# Subcommand: set stock
# ---------------------------------------------------------------------------


def cmd_set_stock(args):
    host = resolve_host(args.host)
    if len(args.symbols) > 10:
        print("ERROR: maximum 10 stock symbols supported", file=sys.stderr)
        sys.exit(1)
    symbols = args.symbols + [""] * (10 - len(args.symbols))
    params = {f"c{i}": s for i, s in enumerate(symbols)}
    if args.interval is not None:
        params["s_i"] = args.interval
    if args.loop is not None:
        params["s_l"] = "1" if args.loop else "0"
    if args.animate is not None:
        params["s_ani"] = "1" if args.animate else "0"
    if args.kline:
        valid = ["1m","2m","5m","15m","30m","1h","1d","5d","1wk","1mo"]
        if args.kline not in valid:
            print(f"ERROR: --kline must be one of: {', '.join(valid)}", file=sys.stderr)
            sys.exit(1)
        params["st_kline"] = args.kline
    ok_or_fail(api_set(host, params), args.output)


# ---------------------------------------------------------------------------
# Subcommand: set crypto
# ---------------------------------------------------------------------------


def cmd_set_crypto(args):
    host = resolve_host(args.host)
    if len(args.pairs) > 10:
        print("ERROR: maximum 10 Binance pairs supported (e.g. BTCUSDT, ETHUSDT)", file=sys.stderr)
        sys.exit(1)
    pairs = args.pairs + [""] * (10 - len(args.pairs))
    params = {f"cin{i}": p for i, p in enumerate(pairs)}
    if args.interval is not None:
        params["c_i"] = args.interval
    if args.loop is not None:
        params["c_l"] = "1" if args.loop else "0"
    if args.animate is not None:
        params["ani"] = "1" if args.animate else "0"
    if args.display:
        valid = {"chart": "0", "number": "1"}
        if args.display not in valid:
            print(f"ERROR: --display must be one of: {', '.join(valid.keys())}", file=sys.stderr)
            sys.exit(1)
        params["c_theme"] = valid[args.display]
    if args.chart_style:
        valid = {"candlestick": "0", "line": "1"}
        if args.chart_style not in valid:
            print(f"ERROR: --chart-style must be one of: {', '.join(valid.keys())}", file=sys.stderr)
            sys.exit(1)
        params["c_chart"] = valid[args.chart_style]
    if args.kline:
        valid = ["1m","5m","15m","30m","1h","2h","4h","6h","8h","12h","1d","3d","1w","1M"]
        if args.kline not in valid:
            print(f"ERROR: --kline must be one of: {', '.join(valid)}", file=sys.stderr)
            sys.exit(1)
        params["kline"] = args.kline
    ok_or_fail(api_set(host, params), args.output)


# ---------------------------------------------------------------------------
# Subcommand: nav
# ---------------------------------------------------------------------------

NAV_ACTIONS = {
    "left":  {"page": "-1"},
    "right": {"page": "1"},
    "enter": {"enter": "-1"},
    "exit":  {"enter": "1"},
}


def cmd_nav(args):
    host = resolve_host(args.host)
    action = args.action.lower()
    if action not in NAV_ACTIONS:
        valid = ", ".join(NAV_ACTIONS.keys())
        print(f"ERROR: unknown nav action {args.action!r}. Valid: {valid}", file=sys.stderr)
        sys.exit(1)
    ok_or_fail(api_set(host, NAV_ACTIONS[action]), args.output)


# ---------------------------------------------------------------------------
# Subcommand: push / push-gif / show
# ---------------------------------------------------------------------------


def _upload(host: str, filepath: str, dest_dir: str, expected_desc: str) -> tuple[str, str]:
    path = Path(filepath)
    if not path.exists():
        print(f"ERROR: file not found: {filepath}", file=sys.stderr)
        sys.exit(1)
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        ctype = "image/jpeg"
    elif ext == ".gif":
        ctype = "image/gif"
    elif ext == ".png":
        ctype = "image/png"
    else:
        print(f"ERROR: unsupported file type {ext!r}. {expected_desc}", file=sys.stderr)
        sys.exit(1)
    data = path.read_bytes()
    status, body = http_post_multipart(host, f"/doUpload?dir={dest_dir}", "update", path.name, data, ctype)
    return str(status), body.strip()


def cmd_push(args):
    host = resolve_host(args.host)
    status, body = _upload(host, args.file, "/image", "Expected 240x240 JPG or GIF.")
    ok_or_fail(body if body else ("OK" if status == "200" else "FAIL"), args.output)


def cmd_push_gif(args):
    host = resolve_host(args.host)
    if not args.file.lower().endswith(".gif"):
        print("ERROR: push-gif requires a .gif file (must be 80x80px for weather screen)", file=sys.stderr)
        sys.exit(1)
    status, body = _upload(host, args.file, "/gif", "Expected 80x80 GIF.")
    ok_or_fail(body if body else ("OK" if status == "200" else "FAIL"), args.output)


def cmd_show(args):
    """Upload image then immediately set it as the active displayed image."""
    host = resolve_host(args.host)
    print(f"Uploading {args.file}...")
    status, body = _upload(host, args.file, "/image", "Expected 240x240 JPG or GIF.")
    upload_ok = body == "OK" or (not body and status == "200")
    if not upload_ok:
        print(f"FAILED to upload (device returned: {body!r})", file=sys.stderr)
        sys.exit(1)

    filename = Path(args.file).name
    print(f"Setting active image to /image/{filename}...")
    img_path = urllib.parse.quote(f"/image/{filename}")
    result = api_set(host, {"img": img_path})

    print("Switching to Picture mode...")
    api_set(host, {"theme": THEME_NAME_TO_ID["picture"]})

    ok_or_fail(result, args.output)


# ---------------------------------------------------------------------------
# Subcommand: files
# ---------------------------------------------------------------------------


def cmd_files_list(args):
    host = resolve_host(args.host)
    folder = args.folder or "/image"
    if not folder.startswith("/"):
        folder = f"/{folder}"
    _, body = http_get(host, f"/filelist?dir={folder}")

    if args.output in ("json", "pretty"):
        import re
        hrefs = re.findall(r"href='([^']+)'", body)
        sizes = re.findall(r"<td>(\d+)</td>", body)
        files = [{"path": h, "size_kb": int(s)} for h, s in zip(hrefs, sizes)]
        output(files, args.output)
    else:
        import re
        rows = re.findall(r"href='([^']+)'.*?<td>(\d+)</td>", body)
        if not rows:
            print(f"  (no files in {folder})")
        else:
            print(f"  {'File':<40}  Size (KB)")
            print(f"  {'-'*40}  ---------")
            for path, size in rows:
                print(f"  {path:<40}  {size}")


def cmd_files_delete(args):
    host = resolve_host(args.host)
    path = args.path
    if not path.startswith("/"):
        path = f"/{path}"
    _, body = http_get(host, f"/delete?file={urllib.parse.quote(path)}")
    ok_or_fail(body.strip(), args.output)


def cmd_files_clear(args):
    host = resolve_host(args.host)
    folder = args.folder.lower()
    if folder not in ("image", "gif"):
        print("ERROR: folder must be 'image' or 'gif'", file=sys.stderr)
        sys.exit(1)
    ok_or_fail(api_set(host, {"clear": folder}), args.output)


# ---------------------------------------------------------------------------
# Subcommand: reboot / reset
# ---------------------------------------------------------------------------


def cmd_reboot(args):
    host = resolve_host(args.host)
    if not args.yes:
        confirm = input("Reboot device? [y/N] ").strip().lower()
        if confirm != "y":
            print("Aborted.")
            return
    ok_or_fail(api_set(host, {"reboot": "1"}), args.output)


def cmd_reset(args):
    host = resolve_host(args.host)
    if not args.yes:
        confirm = input("Factory reset? Settings will be cleared (uploaded files kept). [y/N] ").strip().lower()
        if confirm != "y":
            print("Aborted.")
            return
    ok_or_fail(api_set(host, {"reset": "1"}), args.output)


# ---------------------------------------------------------------------------
# Subcommand: config
# ---------------------------------------------------------------------------


def cmd_config_set_host(args):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_HOST_FILE.write_text(args.ip.strip())
    print(f"Saved host: {args.ip.strip()} → {CONFIG_HOST_FILE}")


def cmd_config_show(args):
    source = None
    host = None

    if os.environ.get("HELLOCUBIC_HOST"):
        host = os.environ["HELLOCUBIC_HOST"]
        source = "HELLOCUBIC_HOST environment variable"
    elif CONFIG_HOST_FILE.exists():
        saved = CONFIG_HOST_FILE.read_text().strip()
        if saved:
            host = saved
            source = f"config file ({CONFIG_HOST_FILE})"

    data = {
        "host": host or "(not set)",
        "source": source or "(none)",
        "config_file": str(CONFIG_HOST_FILE),
        "env_var": os.environ.get("HELLOCUBIC_HOST", "(not set)"),
    }
    output(data, args.output)


def cmd_config_unset_host(args):
    if CONFIG_HOST_FILE.exists():
        CONFIG_HOST_FILE.unlink()
        print(f"Removed saved host from {CONFIG_HOST_FILE}")
    else:
        print("No saved host to remove.")


# ---------------------------------------------------------------------------
# Subcommand: get (raw state queries)
# ---------------------------------------------------------------------------

GET_ENDPOINTS = {
    "app":       "/.sys/app.json",
    "brt":       "/.sys/brt.json",
    "brightness":"/.sys/brt.json",
    "night":     "/.sys/timebrt.json",
    "monitor":   "/.sys/monitor.json",
    "config":    "/.sys/config.json",
    "city":      "/.sys/city.json",
    "weather":   "/.sys/city.json",
    "unit":      "/.sys/unit.json",
    "album":     "/.sys/album.json",
    "picture":   "/.sys/album.json",
    "coin":      "/.sys/coin2.json",
    "crypto":    "/.sys/coin2.json",
    "ntp":       "/.sys/ntp.json",
    "space":     "/space.json",
    "storage":   "/space.json",
    "wifi":      "/wifi.json",
    "version":   "/v.json",
}


def cmd_get(args):
    host = resolve_host(args.host)
    key = args.key.lower()
    if key not in GET_ENDPOINTS:
        valid = ", ".join(sorted(set(GET_ENDPOINTS.keys())))
        print(f"ERROR: unknown key {args.key!r}.\nValid keys: {valid}", file=sys.stderr)
        sys.exit(1)
    data = api_get_json(host, GET_ENDPOINTS[key])
    if data is None:
        print(f"(no data returned for {args.key!r})")
    else:
        output(data, args.output)


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def add_output_args(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "-o", "--output",
        choices=["table", "json", "pretty"],
        default="table",
        metavar="FORMAT",
        help="Output format: table (default), json (compact), pretty (indented JSON)",
    )
    group.add_argument("--json", "-j", dest="output", action="store_const", const="json", help="Shorthand for -o json")
    group.add_argument("--pretty", "-J", dest="output", action="store_const", const="pretty", help="Shorthand for -o pretty")


def build_parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="hellocubic",
        description="Control a GeekMagic HelloCubic-V2 display over HTTP.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Host resolution order (first found wins):
  1. --host flag
  2. HELLOCUBIC_HOST environment variable
  3. Saved config (hellocubic config set-host <IP>)

Quick start:
  hellocubic config set-host 10.1.0.108
  hellocubic status
  hellocubic set theme clock
  hellocubic set brightness 180
  hellocubic show my_image.jpg
""",
    )
    root.add_argument("--host", metavar="IP", help="Device IP (overrides env/config)")
    add_output_args(root)

    sub = root.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    # --- status ---
    p = sub.add_parser("status", help="Show all device state")
    p.set_defaults(func=cmd_status)

    # --- get ---
    p = sub.add_parser(
        "get",
        help="Read a specific state value",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"Available keys: {', '.join(sorted(set(GET_ENDPOINTS.keys())))}",
    )
    p.add_argument("key", help="State key to fetch (e.g. brightness, theme, ntp, wifi, crypto)")
    p.set_defaults(func=cmd_get)

    # --- set ---
    set_sub = sub.add_parser("set", help="Change device settings").add_subparsers(dest="set_command", metavar="SETTING")
    set_sub.required = True

    p = set_sub.add_parser(
        "brightness",
        help="Set display brightness (0–255)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example: hellocubic set brightness 180",
    )
    p.add_argument("value", type=int, metavar="N", help="Brightness level (0=off, 255=maximum)")
    p.set_defaults(func=cmd_set_brightness)

    p = set_sub.add_parser(
        "theme",
        help="Set the auto-start app",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Valid themes:\n"
            "  weather   — weather display\n"
            "  clock     — analog/digital clock\n"
            "  picture   — JPG slideshow (use with: hellocubic show <image.jpg>)\n"
            "  game      — 2048 game\n"
            "  stocks    — Yahoo Finance stocks/forex/commodities\n"
            "  crypto    — Binance crypto pairs\n"
            "  ideas     — ideas display\n"
            "  monitor   — AIDA64 system monitor\n"
            "\nExample: hellocubic set theme clock"
        ),
    )
    p.add_argument("name", metavar="THEME", help="Theme name (see list below)")
    p.set_defaults(func=cmd_set_theme)

    p = set_sub.add_parser(
        "ntp",
        help="Set NTP time server",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Example: hellocubic set ntp pool.ntp.org",
    )
    p.add_argument("server", metavar="DOMAIN", help="NTP server domain (e.g. pool.ntp.org, time.google.com)")
    p.set_defaults(func=cmd_set_ntp)

    p = set_sub.add_parser(
        "clock",
        help="Configure clock display",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  hellocubic set clock --format 24\n"
            "  hellocubic set clock --date YYYY/MM/DD\n"
            "  hellocubic set clock --hour-color '#FF0000' --min-color '#00FF00'\n"
            "  hellocubic set clock --format 12 --date MM/DD/YYYY --sec-color '#FFFFFF'"
        ),
    )
    p.add_argument("--format", type=int, choices=[12, 24], metavar="12|24", help="Hour format: 12 or 24")
    p.add_argument("--date", choices=list(DATE_FORMATS.keys()), metavar="FORMAT",
                   help=f"Date format: {', '.join(DATE_FORMATS.keys())}")
    p.add_argument("--hour-color", metavar="#RRGGBB", help="Hour digits color (hex, e.g. #FFFFFF)")
    p.add_argument("--min-color", metavar="#RRGGBB", help="Minutes digits color (hex)")
    p.add_argument("--sec-color", metavar="#RRGGBB", help="Seconds digits color (hex)")
    p.set_defaults(func=cmd_set_clock)

    p = set_sub.add_parser(
        "night",
        help="Configure night/dim mode",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Night mode dims the display between two hours of the day.\n\n"
            "Examples:\n"
            "  hellocubic set night --enable\n"
            "  hellocubic set night --start 22 --end 7 --brightness 30\n"
            "  hellocubic set night --disable"
        ),
    )
    en_group = p.add_mutually_exclusive_group()
    en_group.add_argument("--enable", dest="enable", action="store_true", default=None, help="Enable night mode")
    en_group.add_argument("--disable", dest="enable", action="store_false", help="Disable night mode")
    p.add_argument("--start", type=int, metavar="HOUR", help="Start hour (0–23)")
    p.add_argument("--end", type=int, metavar="HOUR", help="End hour (0–23)")
    p.add_argument("--brightness", type=int, metavar="N", help="Brightness during night hours (0–255)")
    p.set_defaults(func=cmd_set_night, enable=None)

    p = set_sub.add_parser(
        "weather",
        help="Configure weather display",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "City can be a name (e.g. Taipei) or OpenWeatherMap numeric ID.\n"
            "Find your city ID at: https://openweathermap.org/find\n\n"
            "Examples:\n"
            "  hellocubic set weather --city Taipei\n"
            "  hellocubic set weather --city 7280290 --interval 30\n"
            "  hellocubic set weather --api-key YOUR_OWM_KEY"
        ),
    )
    p.add_argument("--city", metavar="NAME_OR_ID", help="City name or OpenWeatherMap city ID")
    p.add_argument("--interval", type=int, metavar="MINUTES", help="Update interval in minutes (min 1)")
    p.add_argument("--api-key", metavar="KEY", help="Your OpenWeatherMap API key (optional, for higher rate limits)")
    p.set_defaults(func=cmd_set_weather)

    p = set_sub.add_parser(
        "monitor",
        help="Configure AIDA64 monitor target",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "The Monitor app polls a PC running AIDA64 (or a compatible server) for system stats.\n"
            "Both the device and the target PC must be on the same local network.\n\n"
            "Examples:\n"
            "  hellocubic set monitor --ip 192.168.1.100\n"
            "  hellocubic set monitor --ip 10.1.0.100 --interval 2\n"
            "Then activate: hellocubic set theme monitor"
        ),
    )
    p.add_argument("--ip", metavar="IP", help="IP address of the AIDA64 host PC")
    p.add_argument("--interval", type=int, metavar="SECONDS", help="Poll interval in seconds (min 1)")
    p.set_defaults(func=cmd_set_monitor)

    p = set_sub.add_parser(
        "stock",
        help="Configure stock/forex/commodity display",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Symbols come from finance.yahoo.com — any symbol valid there works.\n\n"
            "Symbol examples:\n"
            "  AAPL          Apple stock\n"
            "  BTC-USD       Bitcoin price in USD\n"
            "  EURUSD=X      EUR/USD forex rate\n"
            "  GC=F          Gold futures price\n"
            "  Up to 10 symbols supported.\n\n"
            "K-line intervals: 1m 2m 5m 15m 30m 1h 1d 5d 1wk 1mo\n\n"
            "Examples:\n"
            "  hellocubic set stock AAPL TSLA BTC-USD GC=F\n"
            "  hellocubic set stock AAPL --interval 60 --loop --kline 1h"
        ),
    )
    p.add_argument("symbols", nargs="+", metavar="SYMBOL", help="Yahoo Finance symbols (up to 10)")
    p.add_argument("--interval", type=int, metavar="SECONDS", help="Update interval in seconds")
    p.add_argument("--loop", dest="loop", action="store_true", default=None, help="Loop through symbols")
    p.add_argument("--no-loop", dest="loop", action="store_false", help="Don't loop")
    p.add_argument("--animate", dest="animate", action="store_true", default=None, help="Enable chart animation")
    p.add_argument("--no-animate", dest="animate", action="store_false", help="Disable chart animation")
    p.add_argument("--kline", metavar="INTERVAL", help="K-line interval (e.g. 1m, 1h, 1d)")
    p.set_defaults(func=cmd_set_stock, loop=None, animate=None)

    p = set_sub.add_parser(
        "crypto",
        help="Configure crypto display (Binance pairs)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Data comes from Binance. Use Binance trading pair symbols.\n\n"
            "Symbol examples:\n"
            "  BTCUSDT   Bitcoin/USDT\n"
            "  ETHUSDT   Ethereum/USDT\n"
            "  SOLUSDT   Solana/USDT\n"
            "  Up to 10 pairs supported.\n\n"
            "K-line intervals: 1m 5m 15m 30m 1h 2h 4h 6h 8h 12h 1d 3d 1w 1M\n"
            "Display modes: chart (price + candlestick), number (price only)\n"
            "Chart styles: candlestick, line\n\n"
            "Examples:\n"
            "  hellocubic set crypto BTCUSDT ETHUSDT SOLUSDT\n"
            "  hellocubic set crypto BTCUSDT --display number --interval 30\n"
            "  hellocubic set crypto BTCUSDT --chart-style line --kline 1h"
        ),
    )
    p.add_argument("pairs", nargs="+", metavar="PAIR", help="Binance trading pairs (up to 10)")
    p.add_argument("--interval", type=int, metavar="SECONDS", help="Update interval in seconds")
    p.add_argument("--loop", dest="loop", action="store_true", default=None, help="Loop through pairs")
    p.add_argument("--no-loop", dest="loop", action="store_false", help="Don't loop")
    p.add_argument("--animate", dest="animate", action="store_true", default=None, help="Enable chart animation")
    p.add_argument("--no-animate", dest="animate", action="store_false", help="Disable chart animation")
    p.add_argument("--display", choices=["chart", "number"], metavar="chart|number", help="Display mode")
    p.add_argument("--chart-style", choices=["candlestick", "line"], metavar="candlestick|line", help="Chart style")
    p.add_argument("--kline", metavar="INTERVAL", help="K-line interval (e.g. 1m, 1h, 1d)")
    p.set_defaults(func=cmd_set_crypto, loop=None, animate=None)

    # --- nav ---
    p = sub.add_parser(
        "nav",
        help="Navigate the on-device UI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Actions:\n"
            "  left    Navigate to the previous app\n"
            "  right   Navigate to the next app\n"
            "  enter   Enter the current app -- OR, if already inside an app\n"
            "          (e.g. Picture mode), hot-reload it in place with no\n"
            "          visible flash. Does NOT rescan /image for a changed\n"
            "          file count if the device has been continuously\n"
            "          displaying Picture mode -- confirmed via live testing.\n"
            "  exit    Exit the current app to the app-selection screen --\n"
            "          confirmed to cause a visible flash through that screen.\n"
            "          Avoid for routine refreshes; see `push` for the\n"
            "          flash-free refresh pattern this CLI itself uses.\n\n"
            "Examples:\n"
            "  hellocubic nav right\n"
            "  hellocubic nav left\n"
            "  hellocubic nav enter\n"
            "  hellocubic nav exit"
        ),
    )
    p.add_argument("action", choices=["left", "right", "enter", "exit"], metavar="ACTION")
    p.set_defaults(func=cmd_nav)

    # --- push ---
    p = sub.add_parser(
        "push",
        help="Upload an image to /image (240x240 JPG or GIF)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Uploads a file to the device's /image folder (used by the Picture slideshow).\n"
            "File requirements: JPG or GIF, 240x240 pixels.\n"
            "Use 'show' instead to upload AND immediately display the image.\n\n"
            "Examples:\n"
            "  hellocubic push my_photo.jpg\n"
            "  hellocubic push dashboard.jpg"
        ),
    )
    p.add_argument("file", metavar="FILE", help="Path to 240x240 JPG or GIF file")
    p.set_defaults(func=cmd_push)

    # --- push-gif ---
    p = sub.add_parser(
        "push-gif",
        help="Upload a GIF to /gif (80x80, weather screen overlay)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Uploads a GIF to the weather screen animation slot.\n"
            "File requirements: GIF format, exactly 80x80 pixels.\n"
            "Example GIFs: https://github.com/GeekMagicClock/gif\n\n"
            "After uploading, set it active via:\n"
            "  hellocubic set weather (the GIF auto-displays in the weather app)\n\n"
            "Example:\n"
            "  hellocubic push-gif cube.gif"
        ),
    )
    p.add_argument("file", metavar="FILE", help="Path to 80x80 GIF file")
    p.set_defaults(func=cmd_push_gif)

    # --- show ---
    p = sub.add_parser(
        "show",
        help="Upload image + switch device to Picture mode (one command)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Combines push + set image + set theme picture into a single command.\n"
            "This is the primary command for pushing custom images to the display.\n\n"
            "File requirements: 240x240 JPG (will be displayed immediately).\n\n"
            "Examples:\n"
            "  hellocubic show dashboard.jpg\n"
            "  hellocubic show /tmp/stats.jpg"
        ),
    )
    p.add_argument("file", metavar="FILE", help="Path to 240x240 JPG file")
    p.set_defaults(func=cmd_show)

    # --- files ---
    files_sub = sub.add_parser("files", help="Manage uploaded files on device").add_subparsers(dest="files_command", metavar="ACTION")
    files_sub.required = True

    p = files_sub.add_parser(
        "list",
        help="List uploaded files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n  hellocubic files list\n  hellocubic files list /gif",
    )
    p.add_argument("folder", nargs="?", default="/image", metavar="FOLDER",
                   help="Folder to list: /image (default) or /gif")
    p.set_defaults(func=cmd_files_list)

    p = files_sub.add_parser(
        "delete",
        help="Delete a file from the device",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n  hellocubic files delete /image/photo.jpg\n  hellocubic files delete /gif/cube.gif",
    )
    p.add_argument("path", metavar="PATH", help="Full file path on device (e.g. /image/photo.jpg)")
    p.set_defaults(func=cmd_files_delete)

    p = files_sub.add_parser(
        "clear",
        help="Delete all files in a folder",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n  hellocubic files clear image\n  hellocubic files clear gif",
    )
    p.add_argument("folder", choices=["image", "gif"], help="Folder to clear: image or gif")
    p.set_defaults(func=cmd_files_clear)

    # --- reboot / reset ---
    p = sub.add_parser("reboot", help="Reboot the device")
    p.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt")
    p.set_defaults(func=cmd_reboot)

    p = sub.add_parser(
        "reset",
        help="Factory reset (clears settings, keeps uploaded files)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Note: uploaded images and GIFs are NOT deleted. Only settings are cleared.",
    )
    p.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt")
    p.set_defaults(func=cmd_reset)

    # --- config ---
    config_sub = sub.add_parser("config", help="Manage hellocubic CLI configuration").add_subparsers(dest="config_command", metavar="ACTION")
    config_sub.required = True

    p = config_sub.add_parser(
        "set-host",
        help="Save device IP for future commands",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            f"Saves the IP to {CONFIG_HOST_FILE}\n\n"
            "Example: hellocubic config set-host 10.1.0.108"
        ),
    )
    p.add_argument("ip", metavar="IP", help="Device IP address (e.g. 10.1.0.108)")
    p.set_defaults(func=cmd_config_set_host)

    p = config_sub.add_parser("show", help="Show current host config and resolution source")
    p.set_defaults(func=cmd_config_show)

    p = config_sub.add_parser("unset-host", help="Remove saved device IP from config file")
    p.set_defaults(func=cmd_config_unset_host)

    return root


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main():
    parser = build_parser()
    args = parser.parse_args()

    # Route output/json/pretty flags set on the root parser down to subparsers
    # (subparser defaults override root, so we normalise here)
    if not hasattr(args, "output") or args.output is None:
        args.output = "table"

    args.func(args)


if __name__ == "__main__":
    main()
