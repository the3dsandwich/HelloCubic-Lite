from unittest.mock import patch, MagicMock

from dashboard.renderer.config import Config
from dashboard.renderer.loop import run_loop, _render_panel

CONFIG = Config(
    owm_api_key="key", owm_city_id="7280290", ha_base_url="http://host.docker.internal:8123",
    ha_token="tok", hellocubic_host="10.1.0.108", rotation_interval_seconds=10,
    panels=["weather_now", "weather_forecast", "forecast_vs_actual"],
)


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_sensor")
@patch("dashboard.renderer.loop.fetch_forecast")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_cycles_through_configured_panels_in_order(mock_current, mock_forecast, mock_sensor, mock_api_set):
    from dashboard.renderer.data.openweather import CurrentWeather, Forecast, HourEntry

    mock_current.return_value = CurrentWeather(
        city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
        rain_mm=1.2, wind_kph=8.0, condition="sun",
        condition_text="Clear", sunrise="06:12", sunset="18:47",
    )
    mock_forecast.return_value = Forecast(hours=[
        HourEntry(label="3PM", temp_c=25.0, condition="sun"),
        HourEntry(label="6PM", temp_c=23.0, condition="cloud"),
        HourEntry(label="9PM", temp_c=21.0, condition="cloud"),
        HourEntry(label="12AM", temp_c=20.0, condition="cloud"),
    ])
    mock_sensor.side_effect = [27.0, 54.0]  # temp, then humidity

    sleep_calls = []
    push_calls = []

    def fake_sleep(seconds):
        sleep_calls.append(seconds)

    def fake_push(host, image_path, previous_filename):
        push_calls.append((host, previous_filename))
        return "frame.jpg"

    run_loop(CONFIG, sleep_fn=fake_sleep, push_fn=fake_push, iterations=3)

    assert len(push_calls) == 3
    assert sleep_calls == [10, 10, 10]
    # first push has no previous file; subsequent ones pass the prior return value
    assert push_calls[0][1] is None
    assert push_calls[1][1] == "frame.jpg"
    # device state is cleared exactly once, before any panel push happens
    mock_api_set.assert_called_once_with("10.1.0.108", {"clear": "image"})


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_sensor")
@patch("dashboard.renderer.loop.fetch_forecast")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_skips_unconfigured_panels(mock_current, mock_forecast, mock_sensor, mock_api_set):
    from dashboard.renderer.data.openweather import CurrentWeather

    mock_current.return_value = CurrentWeather(
        city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
        rain_mm=1.2, wind_kph=8.0, condition="sun",
        condition_text="Clear", sunrise="06:12", sunset="18:47",
    )
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    push_calls = []
    run_loop(only_weather_now, sleep_fn=lambda s: None,
              push_fn=lambda h, p, prev: push_calls.append(1) or "f.jpg", iterations=2)

    assert len(push_calls) == 2
    mock_forecast.assert_not_called()
    mock_sensor.assert_not_called()


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_clears_device_image_dir_once_before_first_push(mock_current, mock_api_set):
    from dashboard.renderer.data.openweather import CurrentWeather

    mock_current.return_value = CurrentWeather(
        city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
        rain_mm=1.2, wind_kph=8.0, condition="sun",
        condition_text="Clear", sunrise="06:12", sunset="18:47",
    )
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    call_order = []

    def fake_push(host, image_path, previous_filename):
        call_order.append("push")
        return "f.jpg"

    run_loop(only_weather_now, sleep_fn=lambda s: None, push_fn=fake_push, iterations=3)

    # clear=image fires exactly once, not once per iteration, and before
    # any push happened
    mock_api_set.assert_called_once_with("10.1.0.108", {"clear": "image"})
    assert call_order == ["push", "push", "push"]


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_continues_after_push_fn_raises(mock_current, mock_api_set, capsys):
    from dashboard.renderer.data.openweather import CurrentWeather

    mock_current.return_value = CurrentWeather(
        city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
        rain_mm=1.2, wind_kph=8.0, condition="sun",
        condition_text="Clear", sunrise="06:12", sunset="18:47",
    )
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    call_count = 0

    def failing_push(host, image_path, previous_filename):
        nonlocal call_count
        call_count += 1
        # Mirrors the real failure mode: hellocubic.py's http_get/
        # http_post_multipart call sys.exit(1) on network errors, which
        # raises SystemExit — NOT caught by a plain `except Exception`.
        # run_loop must catch BaseException specifically to survive this.
        raise SystemExit(1)

    run_loop(only_weather_now, sleep_fn=lambda s: None, push_fn=failing_push, iterations=2)

    # both iterations ran to completion despite every push failing — the
    # loop logged and continued instead of letting the exception propagate
    # and kill the process
    assert call_count == 2
    captured = capsys.readouterr()
    assert "ERROR" in captured.err
    assert "weather_now" in captured.err


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_reraises_keyboard_interrupt_instead_of_swallowing_it(mock_current, mock_api_set):
    from dashboard.renderer.data.openweather import CurrentWeather
    import pytest

    mock_current.return_value = CurrentWeather(
        city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
        rain_mm=1.2, wind_kph=8.0, condition="sun",
        condition_text="Clear", sunrise="06:12", sunset="18:47",
    )
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    def interrupting_push(host, image_path, previous_filename):
        raise KeyboardInterrupt()

    # Ctrl-C during a push must actually stop the process — it must NOT be
    # caught, logged, and treated like every other exception (which would
    # make the loop uninterruptible for however long a slow network call
    # happens to block).
    with pytest.raises(KeyboardInterrupt):
        run_loop(only_weather_now, sleep_fn=lambda s: None, push_fn=interrupting_push, iterations=2)


@patch("dashboard.renderer.loop.hellocubic.api_set")
@patch("dashboard.renderer.loop.fetch_current")
def test_run_loop_survives_startup_clear_failure(mock_current, mock_api_set, capsys):
    from dashboard.renderer.data.openweather import CurrentWeather

    mock_current.return_value = CurrentWeather(
        city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
        rain_mm=1.2, wind_kph=8.0, condition="sun",
        condition_text="Clear", sunrise="06:12", sunset="18:47",
    )
    only_weather_now = Config(**{**CONFIG.__dict__, "panels": ["weather_now"]})

    # Mirrors a device that's briefly unreachable at container startup:
    # hellocubic.api_set -> http_get calls sys.exit(1) on a network error,
    # raising SystemExit.
    mock_api_set.side_effect = SystemExit(1)

    push_calls = []
    run_loop(only_weather_now, sleep_fn=lambda s: None,
              push_fn=lambda h, p, prev: push_calls.append(1) or "f.jpg", iterations=2)

    # the startup clear=image failure was logged, not fatal — panels still
    # got pushed afterward
    assert len(push_calls) == 2
    captured = capsys.readouterr()
    assert "ERROR" in captured.err
    assert "startup clear=image" in captured.err


@patch("dashboard.renderer.loop.render_weather_forecast")
@patch("dashboard.renderer.loop.fetch_forecast")
@patch("dashboard.renderer.loop.fetch_current")
def test_render_panel_weather_forecast_synthesizes_now_from_current(mock_current, mock_forecast, mock_render):
    from dashboard.renderer.data.openweather import CurrentWeather, Forecast, HourEntry

    current = CurrentWeather(
        city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
        rain_mm=1.2, wind_kph=8.0, condition="sun",
        condition_text="Clear", sunrise="06:12", sunset="18:47",
    )
    mock_current.return_value = current
    # fetch_forecast is future-only in production and can never return a
    # "Now" label — these labels are all real future hours, deliberately.
    mock_forecast.return_value = Forecast(hours=[
        HourEntry(label="3PM", temp_c=25.0, condition="sun"),
        HourEntry(label="6PM", temp_c=23.0, condition="cloud"),
        HourEntry(label="9PM", temp_c=21.0, condition="cloud"),
        HourEntry(label="12AM", temp_c=20.0, condition="cloud"),
    ])
    mock_render.return_value = "fake-image"

    _render_panel("weather_forecast", CONFIG)

    passed_current, passed_forecast = mock_render.call_args[0]
    assert passed_current is current
    assert len(passed_forecast.hours) == 4
    assert passed_forecast.hours[0].label == "Now"
    assert passed_forecast.hours[0].temp_c == current.temp_c
    assert passed_forecast.hours[0].condition == current.condition
    # remaining 3 hours are the first 3 real entries from fetch_forecast,
    # not all 4 — the 4th real entry is dropped to make room for the
    # synthesized "Now" while keeping the panel's fixed 4-hour layout
    assert [h.label for h in passed_forecast.hours[1:]] == ["3PM", "6PM", "9PM"]
