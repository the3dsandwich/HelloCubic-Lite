import pytest
from dashboard.renderer.config import load_config, ConfigError

REQUIRED_ENV = {
    "OWM_API_KEY": "test-key",
    "OWM_CITY_ID": "7280290",
    "HA_BASE_URL": "http://host.docker.internal:8123",
    "HA_TOKEN": "test-token",
    "HELLOCUBIC_HOST": "10.1.0.108",
}


def test_load_config_with_all_required_vars():
    cfg = load_config(REQUIRED_ENV)
    assert cfg.owm_api_key == "test-key"
    assert cfg.owm_city_id == "7280290"
    assert cfg.ha_base_url == "http://host.docker.internal:8123"
    assert cfg.ha_token == "test-token"
    assert cfg.hellocubic_host == "10.1.0.108"


def test_load_config_defaults():
    cfg = load_config(REQUIRED_ENV)
    assert cfg.rotation_interval_seconds == 10
    # Deliberately decoupled from rotation_interval_seconds: rotation drives
    # the device's own native autoplay (how long each panel is shown),
    # while this drives how often WE re-fetch OWM/HA and push a fresh
    # batch. Conflating the two meant re-fetching + disrupting the device
    # every single native rotation (e.g. every 30s for 3 panels @ 10s each)
    # even though weather/sensor data doesn't change that fast — confirmed
    # as a real, visible problem via live device testing.
    assert cfg.data_refresh_interval_seconds == 300
    assert cfg.panels == ["weather_now", "weather_forecast", "forecast_vs_actual"]


def test_load_config_overrides():
    env = dict(
        REQUIRED_ENV,
        ROTATION_INTERVAL_SECONDS="15",
        DATA_REFRESH_INTERVAL_SECONDS="120",
        PANELS="weather_now,forecast_vs_actual",
    )
    cfg = load_config(env)
    assert cfg.rotation_interval_seconds == 15
    assert cfg.data_refresh_interval_seconds == 120
    assert cfg.panels == ["weather_now", "forecast_vs_actual"]


def test_load_config_non_numeric_data_refresh_interval_raises_config_error():
    env = dict(REQUIRED_ENV, DATA_REFRESH_INTERVAL_SECONDS="abc")
    with pytest.raises(ConfigError, match="DATA_REFRESH_INTERVAL_SECONDS"):
        load_config(env)


def test_load_config_missing_required_var_raises():
    env = dict(REQUIRED_ENV)
    del env["OWM_API_KEY"]
    with pytest.raises(ConfigError, match="OWM_API_KEY"):
        load_config(env)


def test_load_config_non_numeric_rotation_interval_raises_config_error():
    env = dict(REQUIRED_ENV, ROTATION_INTERVAL_SECONDS="abc")
    with pytest.raises(ConfigError, match="ROTATION_INTERVAL_SECONDS"):
        load_config(env)
