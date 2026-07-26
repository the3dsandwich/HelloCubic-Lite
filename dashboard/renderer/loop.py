from __future__ import annotations

import sys
import time

import hellocubic

from .config import Config
from .data.homeassistant import fetch_sensor, fetch_state
from .data.openweather import Forecast, HourEntry, fetch_current, fetch_forecast
from .panels.forecast_vs_actual import Comparison
from .panels.forecast_vs_actual import render as render_forecast_vs_actual
from .panels.home_state import HomeState
from .panels.home_state import render as render_home_state
from .panels.indoor_climate import IndoorClimate
from .panels.indoor_climate import render as render_indoor_climate
from .panels.weather_forecast import render as render_weather_forecast
from .panels.weather_now import render as render_weather_now
from .push import device_filename, push_panels

INSIDE_TEMP_ENTITY = "sensor.switchbot_hub_2_temperature"
INSIDE_HUMIDITY_ENTITY = "sensor.switchbot_hub_2_humidity"
AQI_PM25_ENTITY = "sensor.living_room_pm_2_5"
AQI_VOC_ENTITY = "sensor.living_room_volatile_organic_compounds_index"
AQI_NO2_ENTITY = "sensor.living_room_nitrogen_dioxide_index"
LIGHT_WEIWEI_ENTITY = "light.weiwei_bedside_light"
LIGHT_HAILEY_ENTITY = "light.hailey_bedside_light"
LIGHT_BEDROOM_ENTITY = "light.bedroom_light"
AC_POWER_ENTITY = "switch.air_conditioner_power"
PURIFIER_POWER_ENTITY = "switch.dyson_hp07_power"
ROOMBA_ENTITY = "vacuum.roomba"
ROOMBA_BATTERY_ENTITY = "sensor.roomba_battery"

# Panels that need each underlying data source — drives _fetch_shared_data's
# "only fetch what's actually configured" logic.
_NEEDS_CURRENT = {"weather_now", "weather_forecast", "forecast_vs_actual"}
_NEEDS_FORECAST = {"weather_forecast"}
_NEEDS_SENSORS = {"forecast_vs_actual", "indoor_climate"}
_NEEDS_AQI = {"indoor_climate"}
_NEEDS_HOME_STATE = {"home_state"}


def _fetch_shared_data(config: Config) -> dict:
    """Fetch each underlying data source at most once per cycle, regardless
    of how many configured panels need it (e.g. all 3 panels need `current`,
    but it's one OWM call, not three) — and skip fetching anything no
    configured panel actually needs.
    """
    panels = set(config.panels)
    data: dict = {}
    if panels & _NEEDS_CURRENT:
        data["current"] = fetch_current(config.owm_api_key, config.owm_city_id)
    if panels & _NEEDS_FORECAST:
        data["forecast"] = fetch_forecast(config.owm_api_key, config.owm_city_id)
    if panels & _NEEDS_SENSORS:
        data["inside_temp"] = fetch_sensor(config.ha_base_url, config.ha_token, INSIDE_TEMP_ENTITY)
        data["inside_humidity"] = fetch_sensor(config.ha_base_url, config.ha_token, INSIDE_HUMIDITY_ENTITY)
    if panels & _NEEDS_AQI:
        data["pm25"] = fetch_sensor(config.ha_base_url, config.ha_token, AQI_PM25_ENTITY)
        data["voc_index"] = fetch_sensor(config.ha_base_url, config.ha_token, AQI_VOC_ENTITY)
        data["no2_index"] = fetch_sensor(config.ha_base_url, config.ha_token, AQI_NO2_ENTITY)
    if panels & _NEEDS_HOME_STATE:
        data["light_weiwei"] = fetch_state(config.ha_base_url, config.ha_token, LIGHT_WEIWEI_ENTITY) == "on"
        data["light_hailey"] = fetch_state(config.ha_base_url, config.ha_token, LIGHT_HAILEY_ENTITY) == "on"
        data["light_bedroom"] = fetch_state(config.ha_base_url, config.ha_token, LIGHT_BEDROOM_ENTITY) == "on"
        data["ac_on"] = fetch_state(config.ha_base_url, config.ha_token, AC_POWER_ENTITY) == "on"
        data["purifier_on"] = fetch_state(config.ha_base_url, config.ha_token, PURIFIER_POWER_ENTITY) == "on"
        data["roomba_status"] = fetch_state(config.ha_base_url, config.ha_token, ROOMBA_ENTITY)
        data["roomba_battery"] = fetch_sensor(config.ha_base_url, config.ha_token, ROOMBA_BATTERY_ENTITY)
    return data


def _render_panel(name: str, data: dict):
    if name == "weather_now":
        return render_weather_now(data["current"])
    if name == "weather_forecast":
        current = data["current"]
        # fetch_forecast only ever returns real future hours (OWM's
        # /forecast endpoint is future-only) — it can never produce a "Now"
        # entry. Synthesize "Now" from the already-fetched current weather
        # and combine it with the first 3 real forecast hours (not all 4),
        # to match the pixel-validated mockup design (current + 3 future)
        # and keep the panel's fixed 4-hour layout.
        now_entry = HourEntry(label="Now", temp_c=current.temp_c, condition=current.condition)
        combined_forecast = Forecast(hours=[now_entry, *data["forecast"].hours[:3]])
        return render_weather_forecast(current, combined_forecast)
    if name == "forecast_vs_actual":
        current = data["current"]
        return render_forecast_vs_actual(Comparison(
            outside_temp_c=current.temp_c,
            outside_humidity_pct=current.humidity_pct,
            inside_temp_c=data["inside_temp"],
            inside_humidity_pct=int(data["inside_humidity"]),
        ))
    if name == "indoor_climate":
        return render_indoor_climate(IndoorClimate(
            pm25=data["pm25"],
            voc_index=data["voc_index"],
            no2_index=data["no2_index"],
            temp_c=data["inside_temp"],
            humidity_pct=int(data["inside_humidity"]),
        ))
    if name == "home_state":
        return render_home_state(HomeState(
            light_weiwei=data["light_weiwei"],
            light_hailey=data["light_hailey"],
            light_bedroom=data["light_bedroom"],
            ac_on=data["ac_on"],
            purifier_on=data["purifier_on"],
            roomba_battery_pct=data["roomba_battery"],
            roomba_status=data["roomba_status"],
        ))
    raise ValueError(f"Unknown panel: {name!r}")


def run_loop(config: Config, *, sleep_fn=time.sleep, push_fn=push_panels, iterations: int | None = None):
    # Force a clean device /image directory once at startup, regardless of
    # whatever files were already on the device from prior runs/sessions —
    # the real device is known to accumulate stale files otherwise. Wrapped
    # in its own try/except: the device may briefly be unreachable right as
    # the container starts (still booting, DHCP not yet assigned), and
    # hellocubic.api_set -> http_get calls sys.exit(1) on any network error
    # (raising SystemExit) — without this guard, that single early failure
    # would kill the whole process before the per-cycle try/except below
    # ever gets a chance to protect anything.
    try:
        hellocubic.api_set(config.hellocubic_host, {"clear": "image"})
    except KeyboardInterrupt:
        raise
    except BaseException as e:
        print(f"ERROR: startup clear=image failed, proceeding anyway: {e}", file=sys.stderr)

    # Configure native Picture-mode autoplay ONCE — steady-state rotation
    # between panels is handled entirely by the device's own i_i timer from
    # here on, with zero further API calls from us between data refreshes.
    # i_i and autoplay are coupled server-side (confirmed via live device
    # testing: setting one without the other can silently reset the other
    # to 0) — always set together.
    try:
        hellocubic.api_set(
            config.hellocubic_host,
            {"i_i": str(config.rotation_interval_seconds), "autoplay": "1"},
        )
    except KeyboardInterrupt:
        raise
    except BaseException as e:
        print(f"ERROR: startup i_i/autoplay config failed, proceeding anyway: {e}", file=sys.stderr)

    # Our own loop wakes up once per config.data_refresh_interval_seconds —
    # deliberately NOT tied to rotation_interval_seconds * len(panels). The
    # device's own autoplay (configured above) handles panel-to-panel
    # rotation continuously on its own timer with zero calls from us;
    # separately, we only need to touch the device again when the
    # underlying DATA is stale enough to be worth a fresh render. Tying
    # these together (an earlier version of this loop did) meant
    # re-fetching OWM/HA and disrupting the device every single native
    # rotation (e.g. every 30s for 3 panels @ 10s each) even though
    # weather/sensor data doesn't change that fast — confirmed as a real,
    # visibly disruptive problem via live device testing, plus needless
    # OWM API calls every 30s for data that hadn't changed.

    count = 0
    while iterations is None or count < iterations:
        try:
            data = _fetch_shared_data(config)
            panel_images = {}
            for panel_name in config.panels:
                image = _render_panel(panel_name, data)
                path = f"/tmp/{device_filename(panel_name)}"
                image.convert("RGB").save(path, format="JPEG", quality=90)
                panel_images[panel_name] = path
            push_fn(config.hellocubic_host, panel_images)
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
            #
            # Note: a single data-fetch failure now skips the WHOLE batch
            # for this cycle (all panels), not just the one panel that
            # needed that data source — a deliberate tradeoff for fetching
            # shared data once instead of redundantly per panel. In
            # practice this isn't a regression: previously, a fetch_current
            # failure already failed nearly every panel anyway, since all 3
            # depend on it independently.
            print(f"ERROR: batch refresh failed, skipping this cycle: {e}", file=sys.stderr)
        count += 1
        sleep_fn(config.data_refresh_interval_seconds)
