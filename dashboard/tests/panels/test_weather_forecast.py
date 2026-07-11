from dashboard.renderer.data.openweather import CurrentWeather, Forecast, HourEntry
from dashboard.renderer.panels import theme
from dashboard.renderer.panels.weather_forecast import render

CURRENT = CurrentWeather(
    city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
    rain_mm=1.2, wind_kph=8.0, condition="sun",
    condition_text="Partly Cloudy", sunrise="06:12", sunset="18:47",
)
FORECAST = Forecast(hours=[
    HourEntry(label="Now", temp_c=24.0, condition="sun"),
    HourEntry(label="2PM", temp_c=25.0, condition="sun"),
    HourEntry(label="4PM", temp_c=23.0, condition="cloud"),
    HourEntry(label="6PM", temp_c=21.0, condition="cloud"),
])


def test_render_returns_240x240_rgb_image():
    img = render(CURRENT, FORECAST)
    assert img.size == (240, 240)
    assert img.mode == "RGB"


def test_render_draws_divider_lines():
    img = render(CURRENT, FORECAST)
    assert img.getpixel((100, 130)) == theme.LINE
    assert img.getpixel((100, 216)) == theme.LINE


def test_render_raises_on_wrong_hour_count():
    import pytest
    bad = Forecast(hours=FORECAST.hours[:2])
    with pytest.raises(ValueError, match="exactly 4"):
        render(CURRENT, bad)
