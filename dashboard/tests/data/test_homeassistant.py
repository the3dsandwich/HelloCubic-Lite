import json
import urllib.error
from unittest.mock import patch, MagicMock

import pytest

from dashboard.renderer.data.homeassistant import fetch_sensor, fetch_state, HomeAssistantError


def _mock_response(payload, status=200):
    body = json.dumps(payload).encode()
    m = MagicMock()
    m.read.return_value = body
    m.headers = {"Content-Length": str(len(body))}
    m.status = status
    m.__enter__.return_value = m
    m.__exit__.return_value = False
    return m


@patch("dashboard.renderer.data.homeassistant.urllib.request.urlopen")
def test_fetch_sensor_parses_state_as_float(mock_urlopen):
    mock_urlopen.return_value = _mock_response({"entity_id": "sensor.switchbot_hub_2_temperature", "state": "27.3"})

    result = fetch_sensor(
        base_url="http://host.docker.internal:8123",
        token="test-token",
        entity_id="sensor.switchbot_hub_2_temperature",
    )

    assert result == 27.3


@patch("dashboard.renderer.data.homeassistant.urllib.request.urlopen")
def test_fetch_sensor_sends_bearer_auth_header(mock_urlopen):
    mock_urlopen.return_value = _mock_response({"state": "54"})

    fetch_sensor(base_url="http://host.docker.internal:8123", token="secret-tok", entity_id="sensor.x")

    request_obj = mock_urlopen.call_args[0][0]
    assert request_obj.get_header("Authorization") == "Bearer secret-tok"


@patch("dashboard.renderer.data.homeassistant.urllib.request.urlopen")
def test_fetch_sensor_raises_on_unavailable_state(mock_urlopen):
    mock_urlopen.return_value = _mock_response({"state": "unavailable"})

    with pytest.raises(HomeAssistantError, match="unavailable"):
        fetch_sensor(base_url="http://host.docker.internal:8123", token="tok", entity_id="sensor.x")


@patch("dashboard.renderer.data.homeassistant.urllib.request.urlopen")
def test_fetch_sensor_raises_on_unknown_state(mock_urlopen):
    mock_urlopen.return_value = _mock_response({"state": "unknown"})

    with pytest.raises(HomeAssistantError, match="unknown"):
        fetch_sensor(base_url="http://host.docker.internal:8123", token="tok", entity_id="sensor.x")


@patch("dashboard.renderer.data.homeassistant.urllib.request.urlopen")
def test_fetch_sensor_wraps_timeout_in_homeassistanterror(mock_urlopen):
    mock_urlopen.side_effect = urllib.error.URLError("timed out")

    with pytest.raises(HomeAssistantError, match="timed out"):
        fetch_sensor(base_url="http://host.docker.internal:8123", token="tok", entity_id="sensor.x")


@patch("dashboard.renderer.data.homeassistant.urllib.request.urlopen")
def test_fetch_state_returns_state_string_unconverted(mock_urlopen):
    mock_urlopen.return_value = _mock_response({"state": "on"})

    result = fetch_state(base_url="http://host.docker.internal:8123", token="tok", entity_id="light.x")

    assert result == "on"


@patch("dashboard.renderer.data.homeassistant.urllib.request.urlopen")
def test_fetch_state_sends_bearer_auth_header(mock_urlopen):
    mock_urlopen.return_value = _mock_response({"state": "docked"})

    fetch_state(base_url="http://host.docker.internal:8123", token="secret-tok", entity_id="vacuum.roomba")

    request_obj = mock_urlopen.call_args[0][0]
    assert request_obj.get_header("Authorization") == "Bearer secret-tok"


@patch("dashboard.renderer.data.homeassistant.urllib.request.urlopen")
def test_fetch_state_raises_on_unavailable_state(mock_urlopen):
    mock_urlopen.return_value = _mock_response({"state": "unavailable"})

    with pytest.raises(HomeAssistantError, match="unavailable"):
        fetch_state(base_url="http://host.docker.internal:8123", token="tok", entity_id="light.x")
