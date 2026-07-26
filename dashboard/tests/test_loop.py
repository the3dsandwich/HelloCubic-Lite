from unittest.mock import patch, call

from dashboard.renderer.config import Config
from dashboard.renderer.loop import run_loop, _render_panel, _fetch_shared_data

CONFIG = Config(
    owm_api_key="key", owm_city_id="7280290", ha_base_url="http://host.docker.internal:8123",
    ha_token="tok", hellocubic_host="10.1.0.108", rotation_interval_seconds=10,
    data_refresh_interval_seconds=120,
    panels=["weather_now", "weather_forecast", "forecast_vs_actual"],
)


def _current_weather():
    from dashboard.renderer.data.openweather import CurrentWeather
    return CurrentWeather(
        city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
        rain_mm=1.2, wind_kph=8.0, condition="sun",
        condition_text="Clear", sunrise="06:12", sunset="18:47",
    )


def _forecast():
    from dashboard.renderer.data.openweather import Forecast, HourEntry
    return Forecast(hours=[
        HourEntry(label="3PM", temp_c=25.0, condition="sun"),
        HourEntry(label="6PM", temp_c=23.0, condition="cloud"),
        HourEntry(label="9PM", temp_c=21.0, condition="cloud"),
        HourEntry(label="12AM", temp_c=20.0, condition="cloud"),
    ])


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_sensor")
@patch("dashboard.renderer.loop.fetch_forecast")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_configures_device_once_at_startup_clear_then_i_i_autoplay(
    mock_current, mock_forecast, mock_sensor, mock_api_set
):
    mock_current.return_value = _current_weather()
    mock_forecast.return_value = _forecast()
    mock_sensor.side_effect = [27.0, 54.0]

    run_loop(CONFIG, sleep_fn=lambda s: None, push_fn=lambda h, images: None, iterations=1)

    # clear=image first, then i_i+autoplay set together (coupled server-side
    # per live device testing — setting one without the other can reset it),
    # each exactly once regardless of how many cycles run afterward
    assert mock_api_set.call_args_list == [
        call("10.1.0.108", {"clear": "image"}),
        call("10.1.0.108", {"i_i": "10", "autoplay": "1"}),
    ]


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_sensor")
@patch("dashboard.renderer.loop.fetch_forecast")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_pushes_all_configured_panels_as_one_batch_per_cycle(
    mock_current, mock_forecast, mock_sensor, mock_api_set
):
    mock_current.return_value = _current_weather()
    mock_forecast.return_value = _forecast()
    mock_sensor.side_effect = [27.0, 54.0, 27.0, 54.0]  # 2 cycles worth

    push_calls = []

    def fake_push(host, panel_images):
        push_calls.append((host, sorted(panel_images.keys())))

    run_loop(CONFIG, sleep_fn=lambda s: None, push_fn=fake_push, iterations=2)

    # push_fn called ONCE PER CYCLE (not once per panel) — 2 iterations, 2 calls
    assert len(push_calls) == 2
    for host, panel_names in push_calls:
        assert host == "10.1.0.108"
        # every configured panel present in every batch
        assert panel_names == ["forecast_vs_actual", "weather_forecast", "weather_now"]


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_sensor")
@patch("dashboard.renderer.loop.fetch_forecast")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_sleeps_data_refresh_interval_between_batches_not_rotation_interval(
    mock_current, mock_forecast, mock_sensor, mock_api_set
):
    mock_current.return_value = _current_weather()
    mock_forecast.return_value = _forecast()
    mock_sensor.side_effect = [27.0, 54.0, 27.0, 54.0]

    sleep_calls = []

    run_loop(CONFIG, sleep_fn=lambda s: sleep_calls.append(s), push_fn=lambda h, images: None, iterations=2)

    # our own loop wakes up once per data_refresh_interval_seconds (120 in
    # CONFIG), deliberately NOT tied to rotation_interval_seconds * len(panels)
    # (which would be 30) -- conflating the two meant re-fetching OWM/HA and
    # disrupting the device every single native rotation even though weather/
    # sensor data doesn't change that fast, confirmed as a real, visibly
    # disruptive problem via live device testing. Native autoplay (configured
    # once at startup) handles all sub-interval rotation on the device's own
    # timer with zero calls from us in between.
    assert sleep_calls == [120, 120]


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_skips_unconfigured_panels(mock_current, mock_api_set):
    mock_current.return_value = _current_weather()
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    push_calls = []
    run_loop(only_weather_now, sleep_fn=lambda s: None,
              push_fn=lambda h, images: push_calls.append(images), iterations=2)

    assert len(push_calls) == 2
    assert list(push_calls[0].keys()) == ["weather_now"]


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_continues_after_push_fn_raises(mock_current, mock_api_set, capsys):
    mock_current.return_value = _current_weather()
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    call_count = 0

    def failing_push(host, panel_images):
        nonlocal call_count
        call_count += 1
        # Mirrors the real failure mode: hellocubic.py's http_get/
        # http_post_multipart call sys.exit(1) on network errors, which
        # raises SystemExit — NOT caught by a plain `except Exception`.
        raise SystemExit(1)

    run_loop(only_weather_now, sleep_fn=lambda s: None, push_fn=failing_push, iterations=2)

    assert call_count == 2
    captured = capsys.readouterr()
    assert "ERROR" in captured.err


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_reraises_keyboard_interrupt_instead_of_swallowing_it(mock_current, mock_api_set):
    import pytest

    mock_current.return_value = _current_weather()
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    def interrupting_push(host, panel_images):
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        run_loop(only_weather_now, sleep_fn=lambda s: None, push_fn=interrupting_push, iterations=2)


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_survives_startup_clear_failure(mock_current, mock_api_set, capsys):
    mock_current.return_value = _current_weather()
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    mock_api_set.side_effect = SystemExit(1)

    push_calls = []
    run_loop(only_weather_now, sleep_fn=lambda s: None,
              push_fn=lambda h, images: push_calls.append(1), iterations=2)

    assert len(push_calls) == 2
    captured = capsys.readouterr()
    assert "ERROR" in captured.err
    assert "startup clear=image" in captured.err


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_survives_startup_i_i_autoplay_failure(mock_current, mock_api_set, capsys):
    mock_current.return_value = _current_weather()
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    # First call (clear=image) succeeds, second call (i_i/autoplay) fails —
    # both startup calls are independently failure-tolerant, matching the
    # existing pattern for clear=image.
    mock_api_set.side_effect = [None, SystemExit(1)]

    push_calls = []
    run_loop(only_weather_now, sleep_fn=lambda s: None,
              push_fn=lambda h, images: push_calls.append(1), iterations=2)

    assert len(push_calls) == 2
    captured = capsys.readouterr()
    assert "ERROR" in captured.err
    assert "i_i/autoplay" in captured.err


@patch("dashboard.renderer.loop.fetch_sensor")
@patch("dashboard.renderer.loop.fetch_forecast")
@patch("dashboard.renderer.loop.fetch_current")
def test_fetch_shared_data_only_fetches_what_configured_panels_need(mock_current, mock_forecast, mock_sensor):
    mock_current.return_value = _current_weather()

    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})
    _fetch_shared_data(only_weather_now)

    mock_current.assert_called_once()
    mock_forecast.assert_not_called()
    mock_sensor.assert_not_called()


@patch("dashboard.renderer.loop.fetch_sensor")
@patch("dashboard.renderer.loop.fetch_forecast")
@patch("dashboard.renderer.loop.fetch_current")
def test_fetch_shared_data_fetches_current_only_once_even_for_multiple_panels_needing_it(
    mock_current, mock_forecast, mock_sensor
):
    mock_current.return_value = _current_weather()
    mock_forecast.return_value = _forecast()
    mock_sensor.side_effect = [27.0, 54.0]

    # all 3 configured panels need `current` (weather_now directly,
    # weather_forecast for its header, forecast_vs_actual for outside
    # temp/humidity) — must be fetched exactly once, not 3 times
    _fetch_shared_data(CONFIG)

    mock_current.assert_called_once()


@patch("dashboard.renderer.loop.render_weather_forecast")
def test_render_panel_weather_forecast_synthesizes_now_from_current(mock_render):
    from dashboard.renderer.data.openweather import HourEntry

    current = _current_weather()
    forecast = _forecast()
    mock_render.return_value = "fake-image"

    data = {"current": current, "forecast": forecast}
    _render_panel("weather_forecast", data)

    passed_current, passed_forecast = mock_render.call_args[0]
    assert passed_current is current
    assert len(passed_forecast.hours) == 4
    assert passed_forecast.hours[0].label == "Now"
    assert passed_forecast.hours[0].temp_c == current.temp_c
    assert passed_forecast.hours[0].condition == current.condition
    assert [h.label for h in passed_forecast.hours[1:]] == ["3PM", "6PM", "9PM"]


@patch("dashboard.renderer.loop.fetch_sensor")
def test_fetch_shared_data_fetches_aqi_sources_only_for_indoor_climate(mock_sensor):
    from dashboard.renderer.config import Config
    from dashboard.renderer.loop import _fetch_shared_data

    only_indoor_climate = Config(**{**CONFIG.__dict__, "panels": ["indoor_climate"]})
    # Order matches _fetch_shared_data's actual call sequence: the
    # `_NEEDS_SENSORS` block (temp, humidity) runs before the `_NEEDS_AQI`
    # block (pm25, voc, no2) -- verified by tracing the real implementation,
    # not assumed, since getting this backwards silently assigns each
    # mocked value to the wrong dict key without raising any error.
    mock_sensor.side_effect = [24.0, 58.0, 8.0, 0.8, 0.4]  # temp, humidity, pm25, voc, no2

    data = _fetch_shared_data(only_indoor_climate)

    assert data["pm25"] == 8.0
    assert data["voc_index"] == 0.8
    assert data["no2_index"] == 0.4
    assert data["inside_temp"] == 24.0
    assert data["inside_humidity"] == 58.0
    assert mock_sensor.call_count == 5


@patch("dashboard.renderer.loop.fetch_sensor")
def test_fetch_shared_data_skips_aqi_sources_when_indoor_climate_not_configured(mock_sensor):
    from dashboard.renderer.config import Config
    from dashboard.renderer.loop import _fetch_shared_data

    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})
    with patch("dashboard.renderer.loop.fetch_current", return_value=_current_weather()):
        _fetch_shared_data(only_weather_now)

    mock_sensor.assert_not_called()


def test_render_panel_indoor_climate_builds_dataclass_from_fetched_data():
    from dashboard.renderer.loop import _render_panel

    data = {"pm25": 8.0, "voc_index": 0.8, "no2_index": 0.4, "inside_temp": 24.0, "inside_humidity": 58.0}
    img = _render_panel("indoor_climate", data)

    assert img.size == (240, 240)


@patch("dashboard.renderer.loop.fetch_sensor")
@patch("dashboard.renderer.loop.fetch_state")
def test_fetch_shared_data_fetches_home_state_sources_only_for_home_state(mock_state, mock_sensor):
    from dashboard.renderer.config import Config
    from dashboard.renderer.loop import _fetch_shared_data

    only_home_state = Config(**{**CONFIG.__dict__, "panels": ["home_state"]})
    # Order matches _fetch_shared_data's actual call sequence: light_weiwei,
    # light_hailey, light_bedroom, ac_on, purifier_on, roomba_status (all via
    # fetch_state) -- verified by tracing the real implementation, not
    # assumed, since getting this backwards silently assigns each mocked
    # value to the wrong dict key without raising any error.
    mock_state.side_effect = ["on", "off", "on", "on", "off", "docked"]
    mock_sensor.return_value = 70.0

    data = _fetch_shared_data(only_home_state)

    assert data["light_weiwei"] is True
    assert data["light_hailey"] is False
    assert data["light_bedroom"] is True
    assert data["ac_on"] is True
    assert data["purifier_on"] is False
    assert data["roomba_status"] == "docked"
    assert data["roomba_battery"] == 70.0
    assert mock_state.call_count == 6
    mock_sensor.assert_called_once()


@patch("dashboard.renderer.loop.fetch_state")
def test_fetch_shared_data_skips_home_state_sources_when_home_state_not_configured(mock_state):
    from dashboard.renderer.config import Config
    from dashboard.renderer.loop import _fetch_shared_data

    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})
    with patch("dashboard.renderer.loop.fetch_current", return_value=_current_weather()):
        _fetch_shared_data(only_weather_now)

    mock_state.assert_not_called()


def test_render_panel_home_state_builds_dataclass_from_fetched_data():
    from dashboard.renderer.loop import _render_panel

    data = {
        "light_weiwei": True, "light_hailey": False, "light_bedroom": True,
        "ac_on": True, "purifier_on": False,
        "roomba_status": "docked", "roomba_battery": 70.0,
    }
    img = _render_panel("home_state", data)

    assert img.size == (240, 240)
