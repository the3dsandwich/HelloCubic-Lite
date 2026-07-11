import json
import urllib.error
from unittest.mock import patch, MagicMock

import pytest

from dashboard.renderer.data.openweather import (
    fetch_current,
    fetch_forecast,
    OpenWeatherMapError,
)

CURRENT_RESPONSE = {
    "name": "Taipei",
    "main": {"temp": 24.3, "feels_like": 26.1, "humidity": 68},
    "wind": {"speed": 2.2},  # m/s
    "weather": [{"id": 802, "description": "scattered clouds"}],
    "rain": {},
    # Real, stable unix timestamps so the Asia/Taipei conversion is
    # deterministic. These are UTC instants; expected Taipei-local (UTC+8)
    # clock times below were computed directly from these timestamps, not
    # just format-checked, so the test actually fails if the timezone
    # conversion is wrong or removed.
    "sys": {"sunrise": 1720559520, "sunset": 1720604820},
}

FORECAST_RESPONSE = {
    "list": [
        # dt_txt is UTC. Expected Taipei-local (UTC+8) hour labels below were
        # computed from these exact strings, not just format-checked.
        {"dt_txt": "2026-07-10 12:00:00", "main": {"temp": 24.0}, "weather": [{"id": 800}]},  # -> 8PM
        {"dt_txt": "2026-07-10 15:00:00", "main": {"temp": 25.0}, "weather": [{"id": 800}]},  # -> 11PM
        {"dt_txt": "2026-07-10 18:00:00", "main": {"temp": 23.0}, "weather": [{"id": 803}]},  # -> 2AM (next day)
        {"dt_txt": "2026-07-10 21:00:00", "main": {"temp": 21.0}, "weather": [{"id": 500}]},  # -> 5AM (next day)
        {"dt_txt": "2026-07-11 00:00:00", "main": {"temp": 20.0}, "weather": [{"id": 800}]},  # -> 8AM (next day)
    ]
}


def _mock_response(payload):
    m = MagicMock()
    m.read.return_value = json.dumps(payload).encode()
    m.headers = {"Content-Length": str(len(json.dumps(payload)))}
    m.__enter__.return_value = m
    m.__exit__.return_value = False
    return m


@patch("dashboard.renderer.data.openweather.urllib.request.urlopen")
def test_fetch_current_parses_response(mock_urlopen):
    mock_urlopen.return_value = _mock_response(CURRENT_RESPONSE)

    result = fetch_current(api_key="key123", city_id="7280290")

    assert result.city == "Taipei"
    assert result.temp_c == 24.3
    assert result.feels_like_c == 26.1
    assert result.humidity_pct == 68
    assert result.condition == "cloud"  # 802 is not the clear-sky 800 code
    assert result.condition_text == "Scattered Clouds"
    assert round(result.wind_kph, 1) == 7.9  # 2.2 m/s -> km/h
    # Asia/Taipei local time, computed directly from the UTC unix timestamps
    # above — not just a format check.
    assert result.sunrise == "05:12"
    assert result.sunset == "17:47"


@patch("dashboard.renderer.data.openweather.urllib.request.urlopen")
def test_fetch_current_defaults_rain_mm_when_absent(mock_urlopen):
    mock_urlopen.return_value = _mock_response(CURRENT_RESPONSE)
    result = fetch_current(api_key="key123", city_id="7280290")
    assert result.rain_mm == 0.0


@patch("dashboard.renderer.data.openweather.urllib.request.urlopen")
def test_fetch_forecast_takes_first_four_entries(mock_urlopen):
    mock_urlopen.return_value = _mock_response(FORECAST_RESPONSE)

    result = fetch_forecast(api_key="key123", city_id="7280290")

    assert len(result.hours) == 4
    assert result.hours[0].temp_c == 24.0
    assert result.hours[0].condition == "sun"   # 800 = clear
    assert result.hours[2].condition == "cloud"  # 803 = clouds
    assert result.hours[3].condition == "cloud"  # 500 = rain -> falls back to "cloud"
    # Labels are formatted from dt_txt, converted from UTC to Asia/Taipei
    # local time — computed directly from the fixture's dt_txt values above,
    # not just format-checked (a naive/UTC implementation would produce
    # different labels for these same inputs).
    assert result.hours[0].label == "8PM"
    assert result.hours[1].label == "11PM"
    assert result.hours[2].label == "2AM"
    assert result.hours[3].label == "5AM"


@patch("dashboard.renderer.data.openweather.urllib.request.urlopen")
def test_fetch_current_raises_openweathermaperror_on_invalid_api_key(mock_urlopen):
    mock_urlopen.side_effect = urllib.error.HTTPError(
        url="http://x", code=401, msg="Unauthorized", hdrs=None, fp=None
    )

    with pytest.raises(OpenWeatherMapError, match="invalid API key"):
        fetch_current(api_key="bad-key", city_id="7280290")


@patch("dashboard.renderer.data.openweather.urllib.request.urlopen")
def test_fetch_current_raises_openweathermaperror_on_timeout(mock_urlopen):
    mock_urlopen.side_effect = urllib.error.URLError("timed out")

    with pytest.raises(OpenWeatherMapError, match="timed out"):
        fetch_current(api_key="key123", city_id="7280290")
