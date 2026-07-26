from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageDraw

from . import theme
from .icons import draw_ac_icon, draw_bulb, draw_fan_icon

W = H = 240
LEFT = 16
RIGHT = 224
TOP = 30
BOTTOM = 240
ROW_H = (BOTTOM - TOP) / 4
_ROW_TOP = [TOP + i * ROW_H for i in range(4)]
_ROW_CENTER = [t + ROW_H / 2 for t in _ROW_TOP]


@dataclass
class HomeState:
    light_weiwei: bool
    light_hailey: bool
    light_bedroom: bool
    ac_on: bool
    purifier_on: bool
    roomba_battery_pct: float
    roomba_status: str


def render(data: HomeState) -> Image.Image:
    img = Image.new("RGB", (W, H), theme.BG)
    d = ImageDraw.Draw(img)
    f_label = theme.load_font(bold=False, size=12)
    f_row_label = theme.load_font(bold=False, size=15)
    f_row_val = theme.load_font(bold=True, size=19)
    f_batt = theme.load_font(bold=True, size=26)
    f_status = theme.load_font(bold=False, size=15)

    d.text((120, 16), "HOME STATE", font=f_label, fill=theme.DIM, anchor="mm")
    d.line([LEFT, TOP, RIGHT, TOP], fill=theme.LINE, width=1)
    for t in _ROW_TOP[1:]:
        d.line([LEFT, t, RIGHT, t], fill=theme.LINE, width=1)

    # Row 1: Lights -- 3 bulbs, right-aligned as a group to RIGHT edge,
    # fixed order Weiwei/Hailey/Bedroom (documented order per the design
    # spec, not dynamically labeled per light name).
    cy = _ROW_CENTER[0]
    d.text((24, cy), "Lights", font=f_row_label, fill=theme.DIM, anchor="lm")
    r_bulb = 13
    spacing = 30
    lights = [
        (data.light_weiwei, "W"),
        (data.light_hailey, "H"),
        (data.light_bedroom, "B"),
    ]
    rightmost_cx = RIGHT - r_bulb
    for i, (on, letter) in enumerate(lights):
        cx = rightmost_cx - (2 - i) * spacing
        draw_bulb(d, cx, cy, r_bulb, on, letter)

    # Row 2: AC -- icon right-aligned to RIGHT edge, text just left of icon
    cy = _ROW_CENTER[1]
    d.text((24, cy), "AC", font=f_row_label, fill=theme.DIM, anchor="lm")
    ac_color = theme.WARM if data.ac_on else theme.DIM
    r_icon = 15
    icon_cx = RIGHT - r_icon
    d.text((icon_cx - r_icon - 12, cy), "On" if data.ac_on else "Off", font=f_row_val, fill=ac_color, anchor="rm")
    draw_ac_icon(d, icon_cx, cy, r_icon, ac_color)

    # Row 3: Purifier -- same structure as AC
    cy = _ROW_CENTER[2]
    d.text((24, cy), "Purifier", font=f_row_label, fill=theme.DIM, anchor="lm")
    p_color = theme.WARM if data.purifier_on else theme.DIM
    icon_cx = RIGHT - r_icon
    d.text((icon_cx - r_icon - 12, cy), "On" if data.purifier_on else "Off", font=f_row_val, fill=p_color, anchor="rm")
    draw_fan_icon(d, icon_cx, cy, r_icon, p_color)

    # Row 4: Roomba -- battery number + status word side by side,
    # right-aligned as a group to RIGHT edge.
    cy = _ROW_CENTER[3]
    d.text((24, cy), "Roomba", font=f_row_label, fill=theme.DIM, anchor="lm")
    status_color = theme.WARN if data.roomba_status == "error" else theme.FG
    status_text = data.roomba_status.capitalize()
    d.text((RIGHT, cy), status_text, font=f_status, fill=status_color, anchor="rm")
    status_w = d.textlength(status_text, font=f_status)
    batt_text = f"{data.roomba_battery_pct:.0f}%"
    d.text((RIGHT - status_w - 10, cy), batt_text, font=f_batt, fill=theme.FG, anchor="rm")

    return img
