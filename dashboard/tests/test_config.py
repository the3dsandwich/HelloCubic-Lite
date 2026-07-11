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
    assert cfg.panels == ["weather_now", "weather_forecast", "forecast_vs_actual"]


def test_load_config_overrides():
    env = dict(REQUIRED_ENV, ROTATION_INTERVAL_SECONDS="15", PANELS="weather_now,forecast_vs_actual")
    cfg = load_config(env)
    assert cfg.rotation_interval_seconds == 15
    assert cfg.panels == ["weather_now", "forecast_vs_actual"]


def test_load_config_missing_required_var_raises():
    env = dict(REQUIRED_ENV)
    del env["OWM_API_KEY"]
    with pytest.raises(ConfigError, match="OWM_API_KEY"):
        load_config(env)


def test_load_config_non_numeric_rotation_interval_raises_config_error():
    env = dict(REQUIRED_ENV, ROTATION_INTERVAL_SECONDS="abc")
    with pytest.raises(ConfigError, match="ROTATION_INTERVAL_SECONDS"):
        load_config(env)
