from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageDraw

from . import theme
from .icons import draw_house, draw_sun

W = H = 240


@dataclass
class Comparison:
    outside_temp_c: float
    outside_humidity_pct: int
    inside_temp_c: float
    inside_humidity_pct: int


def _badge(d, cx, cy, text, color, f):
    tw = d.textlength(text, font=f)
    pad = 9
    d.rounded_rectangle(
        [cx - tw / 2 - pad, cy - 15, cx + tw / 2 + pad, cy + 15],
        radius=13, fill=(color[0] // 5, color[1] // 5, color[2] // 5),
        outline=color, width=2,
    )
    d.text((cx, cy), text, font=f, fill=color, anchor="mm")


def render(data: Comparison) -> Image.Image:
    img = Image.new("RGB", (W, H), theme.BG)
    d = ImageDraw.Draw(img)
    f_val_big = theme.load_font(bold=True, size=44)
    f_val_mid = theme.load_font(bold=True, size=32)
    f_badge = theme.load_font(bold=True, size=15)
    f_badge_sm = theme.load_font(bold=True, size=13)
    f_vs = theme.load_font(bold=True, size=14)

    draw_sun(d, 42, 26, 15)
    d.text((120, 26), "VS", font=f_vs, fill=theme.FG, anchor="mm")
    draw_house(d, 198, 26, 14)

    d.line([16, 50, 224, 50], fill=theme.LINE, width=1)

    temp_delta = data.inside_temp_c - data.outside_temp_c
    temp_color = theme.WARN if temp_delta >= 0 else theme.COOL
    # Round before deciding the sign, not after: a small negative delta like
    # -0.4 rounds to 0, and computing the sign from the pre-rounded value
    # would render that as "-0°". Rounding first means the sign follows what
    # is actually displayed.
    temp_delta_rounded = round(temp_delta)
    temp_sign = "+" if temp_delta_rounded > 0 else ""

    y = 100
    d.text((60, y), f"{data.outside_temp_c:.0f}°", font=f_val_big, fill=theme.FG, anchor="mm")
    _badge(d, 120, y, f"{temp_sign}{temp_delta_rounded}°", temp_color, f_badge)
    d.text((185, y), f"{data.inside_temp_c:.0f}°", font=f_val_big, fill=temp_color, anchor="mm")

    d.line([16, 150, 224, 150], fill=theme.LINE, width=1)

    humid_delta = data.inside_humidity_pct - data.outside_humidity_pct
    humid_color = theme.WARN if humid_delta >= 0 else theme.COOL
    humid_sign = "+" if humid_delta >= 0 else ""

    y = 195
    d.text((60, y), f"{data.outside_humidity_pct}%", font=f_val_mid, fill=theme.FG, anchor="mm")
    _badge(d, 120, y, f"{humid_sign}{humid_delta:.0f}%", humid_color, f_badge_sm)
    d.text((185, y), f"{data.inside_humidity_pct}%", font=f_val_mid, fill=humid_color, anchor="mm")

    return img
