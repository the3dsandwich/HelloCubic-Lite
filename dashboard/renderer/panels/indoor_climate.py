from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageDraw

from . import theme
from .icons import draw_check_badge, draw_exclaim_badge, draw_x_badge

W = H = 240

# Standard (pre-2024-revision) EPA PM2.5 24-hour breakpoint table:
# (bp_low, bp_high, aqi_low, aqi_high) in micrograms per cubic meter -> AQI.
_PM25_BREAKPOINTS = [
    (0.0, 12.0, 0, 50),
    (12.1, 35.4, 51, 100),
    (35.5, 55.4, 101, 150),
    (55.5, 150.4, 151, 200),
    (150.5, 250.4, 201, 300),
    (250.5, 500.4, 301, 500),
]


def pm25_to_aqi(pm25: float) -> tuple[int, str]:
    """Convert PM2.5 (ug/m3) to a US EPA Air Quality Index score via the
    standard breakpoint table, then collapse EPA's 6 official categories
    down to this panel's 3 status tiers (Good/Moderate/Poor).
    """
    aqi = None
    for bp_low, bp_high, aqi_low, aqi_high in _PM25_BREAKPOINTS:
        if bp_low <= pm25 <= bp_high:
            aqi = round((aqi_high - aqi_low) / (bp_high - bp_low) * (pm25 - bp_low) + aqi_low)
            break
    if aqi is None:
        aqi = 500 if pm25 > _PM25_BREAKPOINTS[-1][1] else 0

    if aqi <= 50:
        tier = "Good"
    elif aqi <= 100:
        tier = "Moderate"
    else:
        tier = "Poor"
    return aqi, tier


@dataclass
class IndoorClimate:
    pm25: float
    voc_index: float
    no2_index: float
    temp_c: float
    humidity_pct: int


_TIER_COLOR = {"Good": theme.GOOD, "Moderate": theme.WARM, "Poor": theme.WARN}
_TIER_BADGE = {"Good": draw_check_badge, "Moderate": draw_exclaim_badge, "Poor": draw_x_badge}


def render(data: IndoorClimate) -> Image.Image:
    img = Image.new("RGB", (W, H), theme.BG)
    d = ImageDraw.Draw(img)
    f_label = theme.load_font(bold=False, size=12)
    f_aqi = theme.load_font(bold=True, size=48)
    f_status = theme.load_font(bold=True, size=15)
    f_stat_label = theme.load_font(bold=False, size=11)
    f_stat_val = theme.load_font(bold=True, size=26)
    f_foot = theme.load_font(bold=False, size=12)

    aqi_score, tier = pm25_to_aqi(data.pm25)
    color = _TIER_COLOR[tier]
    draw_badge = _TIER_BADGE[tier]

    d.text((120, 14), "INDOOR AIR", font=f_label, fill=theme.DIM, anchor="mm")

    ring_r = 46
    d.ellipse([120 - ring_r, 68 - ring_r, 120 + ring_r, 68 + ring_r], outline=color, width=3)
    d.text((120, 68), str(aqi_score), font=f_aqi, fill=theme.FG, anchor="mm")
    draw_badge(d, 120 + 34, 68 + 32, 13, color)
    d.text((120, 122), tier, font=f_status, fill=color, anchor="mm")

    d.line([16, 148, 224, 148], fill=theme.LINE, width=1)

    stats = [
        ("PM2.5", f"{data.pm25:.0f}"),
        ("VOC", f"{data.voc_index * 10:.0f}"),
        ("NO2", f"{data.no2_index * 10:.0f}"),
    ]
    slot_w = 208 / 3
    for i, (label, val) in enumerate(stats):
        cx = 16 + slot_w * i + slot_w / 2
        d.text((cx, 166), label, font=f_stat_label, fill=theme.DIM, anchor="mm")
        d.text((cx, 190), val, font=f_stat_val, fill=theme.FG, anchor="mm")

    d.line([16, 210, 224, 210], fill=theme.LINE, width=1)
    d.text((120, 225), f"{data.temp_c:.0f}° · {data.humidity_pct}% humid", font=f_foot, fill=theme.DIM, anchor="mm")
    return img
