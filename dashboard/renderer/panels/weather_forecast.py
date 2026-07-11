from __future__ import annotations

from PIL import Image, ImageDraw

from ..data.openweather import CurrentWeather, Forecast
from . import theme
from .icons import draw_cloud, draw_sun

W = H = 240


def render(current: CurrentWeather, forecast: Forecast) -> Image.Image:
    if len(forecast.hours) != 4:
        raise ValueError(f"weather_forecast panel needs exactly 4 forecast hours, got {len(forecast.hours)}")

    img = Image.new("RGB", (W, H), theme.BG)
    d = ImageDraw.Draw(img)
    f_temp = theme.load_font(bold=True, size=46)
    f_city = theme.load_font(bold=False, size=14)
    f_cond = theme.load_font(bold=False, size=14)
    f_hour = theme.load_font(bold=False, size=11)
    f_htemp = theme.load_font(bold=True, size=14)
    f_sun = theme.load_font(bold=False, size=12)

    d.text((16, 18), current.city.upper(), font=f_city, fill=theme.DIM, anchor="lm")
    if current.condition == "sun":
        draw_sun(d, 195, 22, 12)
    else:
        draw_cloud(d, 195, 22, scale=0.9)
    d.text((16, 65), f"{current.temp_c:.0f}°", font=f_temp, fill=theme.FG, anchor="lm")
    d.text((16, 105), current.condition_text, font=f_cond, fill=theme.DIM, anchor="lm")

    d.line([16, 130, 224, 130], fill=theme.LINE, width=1)

    slot_w = 208 / 4
    for i, hour in enumerate(forecast.hours):
        cx = 16 + slot_w * i + slot_w / 2
        d.text((cx, 148), hour.label, font=f_hour, fill=theme.DIM, anchor="mm")
        if hour.condition == "sun":
            draw_sun(d, cx, 172, 9)
        else:
            draw_cloud(d, cx, 172, scale=0.6)
        d.text((cx, 200), f"{hour.temp_c:.0f}°", font=f_htemp, fill=theme.FG, anchor="mm")

    d.line([16, 216, 224, 216], fill=theme.LINE, width=1)
    d.text((70, 228), f"☀ {current.sunrise}", font=f_sun, fill=theme.DIM, anchor="mm")
    d.text((170, 228), f"☾ {current.sunset}", font=f_sun, fill=theme.DIM, anchor="mm")
    return img
