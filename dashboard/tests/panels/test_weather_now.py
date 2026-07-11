from dashboard.renderer.data.openweather import CurrentWeather
from dashboard.renderer.panels import theme
from dashboard.renderer.panels.weather_now import render

SAMPLE = CurrentWeather(
    city="Taipei", temp_c=24.0, feels_like_c=26.0, humidity_pct=68,
    rain_mm=1.2, wind_kph=8.0, condition="sun",
    condition_text="Clear", sunrise="06:12", sunset="18:47",
)


def test_render_returns_240x240_rgb_image():
    img = render(SAMPLE)
    assert img.size == (240, 240)
    assert img.mode == "RGB"


def test_render_background_is_theme_bg_at_corner():
    img = render(SAMPLE)
    assert img.getpixel((2, 2)) == theme.BG


def test_render_draws_sun_icon_for_sun_condition():
    img = render(SAMPLE)
    assert img.getpixel((65, 60)) == theme.WARM


def test_render_does_not_raise_for_cloud_condition():
    cloudy = CurrentWeather(**{**SAMPLE.__dict__, "condition": "cloud"})
    render(cloudy)  # must not raise
