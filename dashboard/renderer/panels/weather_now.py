from __future__ import annotations

from PIL import Image, ImageDraw

from ..data.openweather import CurrentWeather
from . import theme
from .icons import draw_cloud, draw_sun

W = H = 240


def render(data: CurrentWeather) -> Image.Image:
    img = Image.new("RGB", (W, H), theme.BG)
    d = ImageDraw.Draw(img)
    f_temp = theme.load_font(bold=True, size=58)
    f_city = theme.load_font(bold=False, size=15)
    f_label = theme.load_font(bold=False, size=12)
    f_val = theme.load_font(bold=True, size=16)

    if data.condition == "sun":
        draw_sun(d, 65, 60, 26)
    else:
        draw_cloud(d, 65, 60, scale=1.6)

    d.text((65, 118), data.city, font=f_city, fill=theme.DIM, anchor="mm")
    d.text((65, 165), f"{data.temp_c:.0f}°", font=f_temp, fill=theme.FG, anchor="mm")

    d.line([130, 20, 130, 220], fill=theme.LINE, width=1)

    rows = [
        ("Feels", f"{data.feels_like_c:.0f}°"),
        ("Humid", f"{data.humidity_pct}%"),
        ("Rain", f"{data.rain_mm:.1f}mm"),
        ("Wind", f"{data.wind_kph:.0f}km/h"),
    ]
    y = 40
    for label, val in rows:
        d.text((150, y), label.upper(), font=f_label, fill=theme.DIM, anchor="lm")
        d.text((150, y + 22), val, font=f_val, fill=theme.FG, anchor="lm")
        y += 48
    return img
