from __future__ import annotations

from dataclasses import dataclass

REQUIRED_KEYS = ("OWM_API_KEY", "OWM_CITY_ID", "HA_BASE_URL", "HA_TOKEN", "HELLOCUBIC_HOST")
DEFAULT_PANELS = ["weather_now", "weather_forecast", "forecast_vs_actual"]


class ConfigError(Exception):
    pass


@dataclass
class Config:
    owm_api_key: str
    owm_city_id: str
    ha_base_url: str
    ha_token: str
    hellocubic_host: str
    rotation_interval_seconds: int
    data_refresh_interval_seconds: int
    panels: list[str]


def load_config(env: dict[str, str]) -> Config:
    missing = [k for k in REQUIRED_KEYS if not env.get(k)]
    if missing:
        raise ConfigError(f"Missing required environment variable(s): {', '.join(missing)}")

    panels_raw = env.get("PANELS")
    panels = [p.strip() for p in panels_raw.split(",")] if panels_raw else list(DEFAULT_PANELS)

    rotation_interval_raw = env.get("ROTATION_INTERVAL_SECONDS", "10")
    try:
        rotation_interval_seconds = int(rotation_interval_raw)
    except ValueError:
        raise ConfigError(
            f"ROTATION_INTERVAL_SECONDS must be an integer, got {rotation_interval_raw!r}"
        ) from None

    # Deliberately separate from rotation_interval_seconds -- see the field
    # docstring context in tests/test_config.py for why. Default 300s (5min)
    # is plenty responsive for weather/indoor-sensor data without hammering
    # OWM's API or disrupting the device far more often than the underlying
    # data actually changes.
    data_refresh_interval_raw = env.get("DATA_REFRESH_INTERVAL_SECONDS", "300")
    try:
        data_refresh_interval_seconds = int(data_refresh_interval_raw)
    except ValueError:
        raise ConfigError(
            f"DATA_REFRESH_INTERVAL_SECONDS must be an integer, got {data_refresh_interval_raw!r}"
        ) from None

    return Config(
        owm_api_key=env["OWM_API_KEY"],
        owm_city_id=env["OWM_CITY_ID"],
        ha_base_url=env["HA_BASE_URL"],
        ha_token=env["HA_TOKEN"],
        hellocubic_host=env["HELLOCUBIC_HOST"],
        rotation_interval_seconds=rotation_interval_seconds,
        data_refresh_interval_seconds=data_refresh_interval_seconds,
        panels=panels,
    )
