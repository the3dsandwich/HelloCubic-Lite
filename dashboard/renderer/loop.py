from __future__ import annotations

import itertools
import sys
import time

import hellocubic

from .config import Config
from .data.homeassistant import fetch_sensor
from .data.openweather import CurrentWeather, Forecast, HourEntry, fetch_current, fetch_forecast
from .panels.forecast_vs_actual import Comparison
from .panels.forecast_vs_actual import render as render_forecast_vs_actual
from .panels.weather_forecast import render as render_weather_forecast
from .panels.weather_now import render as render_weather_now
from .push import push_image

INSIDE_TEMP_ENTITY = "sensor.switchbot_hub_2_temperature"
INSIDE_HUMIDITY_ENTITY = "sensor.switchbot_hub_2_humidity"

# Fixed path, overwritten every cycle — NOT a fresh tempfile per iteration.
# Two reasons: (1) a NamedTemporaryFile(delete=False) per cycle leaks a file
# forever, since nothing ever cleans them up; (2) push_image derives the
# on-device filename from os.path.basename(image_path), so a fixed local
# path also gives a stable, predictable on-device filename across cycles.
FRAME_PATH = "/tmp/dashboard_frame.jpg"


def _render_panel(name: str, config: Config):
    if name == "weather_now":
        return render_weather_now(fetch_current(config.owm_api_key, config.owm_city_id))
    if name == "weather_forecast":
        current = fetch_current(config.owm_api_key, config.owm_city_id)
        forecast = fetch_forecast(config.owm_api_key, config.owm_city_id)
        # fetch_forecast only ever returns real future hours (OWM's
        # /forecast endpoint is future-only) — it can never produce a "Now"
        # entry. Synthesize "Now" from the already-fetched current weather
        # and combine it with the first 3 real forecast hours (not all 4),
        # to match the pixel-validated mockup design (current + 3 future)
        # and keep the panel's fixed 4-hour layout.
        now_entry = HourEntry(label="Now", temp_c=current.temp_c, condition=current.condition)
        combined_forecast = Forecast(hours=[now_entry, *forecast.hours[:3]])
        return render_weather_forecast(current, combined_forecast)
    if name == "forecast_vs_actual":
        current = fetch_current(config.owm_api_key, config.owm_city_id)
        inside_temp = fetch_sensor(config.ha_base_url, config.ha_token, INSIDE_TEMP_ENTITY)
        inside_humidity = fetch_sensor(config.ha_base_url, config.ha_token, INSIDE_HUMIDITY_ENTITY)
        return render_forecast_vs_actual(Comparison(
            outside_temp_c=current.temp_c,
            outside_humidity_pct=current.humidity_pct,
            inside_temp_c=inside_temp,
            inside_humidity_pct=int(inside_humidity),
        ))
    raise ValueError(f"Unknown panel: {name!r}")


def run_loop(config: Config, *, sleep_fn=time.sleep, push_fn=push_image, iterations: int | None = None):
    # Force a clean device /image directory once at startup, regardless of
    # whatever files were already on the device from prior runs/sessions —
    # the real device is known to accumulate stale files otherwise. Wrapped
    # in its own try/except: the device may briefly be unreachable right as
    # the container starts (still booting, DHCP not yet assigned), and
    # hellocubic.api_set -> http_get calls sys.exit(1) on any network error
    # (raising SystemExit) — without this guard, that single early failure
    # would kill the whole process before the per-iteration try/except below
    # ever gets a chance to protect anything.
    try:
        hellocubic.api_set(config.hellocubic_host, {"clear": "image"})
    except KeyboardInterrupt:
        raise
    except BaseException as e:
        print(f"ERROR: startup clear=image failed, proceeding anyway: {e}", file=sys.stderr)

    previous_filename = None
    panel_cycle = itertools.cycle(config.panels)
    count = 0
    for panel_name in panel_cycle:
        if iterations is not None and count >= iterations:
            return
        try:
            image = _render_panel(panel_name, config)
            image.convert("RGB").save(FRAME_PATH, format="JPEG", quality=90)
            previous_filename = push_fn(config.hellocubic_host, FRAME_PATH, previous_filename)
        except KeyboardInterrupt:
            # Must stay interruptible: fetch/push calls can legitimately
            # block for several seconds (hellocubic.py's own timeouts are up
            # to 30s for a multipart upload), and an operator hitting Ctrl-C
            # during that window must actually stop the process, not have it
            # logged-and-continued like every other exception below.
            raise
        except BaseException as e:
            # BaseException, not Exception, deliberately: hellocubic.py's
            # http_get/http_post_multipart call sys.exit(1) on network
            # errors, which raises SystemExit — a plain `except Exception`
            # would NOT catch that, and would let the whole process die on
            # a single transient network blip. Log and move on instead.
            # (KeyboardInterrupt is excluded above so Ctrl-C still works.)
            print(f"ERROR: panel {panel_name!r} failed, skipping this cycle: {e}", file=sys.stderr)
        count += 1
        sleep_fn(config.rotation_interval_seconds)
