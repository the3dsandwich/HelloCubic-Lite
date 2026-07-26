from __future__ import annotations

import math

from .theme import BG, COOL, DIM, WARM, load_font


def draw_sun(d, cx, cy, r, color=WARM, rays=8):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    for i in range(rays):
        a = i * 2 * math.pi / rays
        x1, y1 = cx + math.cos(a) * (r + 4), cy + math.sin(a) * (r + 4)
        x2, y2 = cx + math.cos(a) * (r + 9), cy + math.sin(a) * (r + 9)
        d.line([x1, y1, x2, y2], fill=color, width=2)


def draw_cloud(d, cx, cy, scale=1.0, color=(200, 205, 215)):
    r = 14 * scale
    d.ellipse([cx - r * 1.6, cy - r * 0.4, cx - r * 0.2, cy + r * 0.9], fill=color)
    d.ellipse([cx - r * 0.5, cy - r * 1.1, cx + r * 1.1, cy + r * 0.6], fill=color)
    d.ellipse([cx + r * 0.3, cy - r * 0.3, cx + r * 1.8, cy + r * 0.9], fill=color)
    d.rectangle([cx - r * 1.5, cy, cx + r * 1.7, cy + r * 0.9], fill=color)


def draw_house(d, cx, cy, s, color=COOL):
    d.polygon([(cx - s, cy), (cx, cy - s * 0.9), (cx + s, cy)], fill=color)
    d.rectangle([cx - s * 0.7, cy, cx + s * 0.7, cy + s * 0.9], fill=color)
    from .theme import BG
    d.rectangle([cx - s * 0.18, cy + s * 0.3, cx + s * 0.18, cy + s * 0.9], fill=BG)


def draw_check_badge(d, cx, cy, r, color):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    d.line([cx - r * 0.45, cy + r * 0.05, cx - r * 0.1, cy + r * 0.4], fill=BG, width=3)
    d.line([cx - r * 0.1, cy + r * 0.4, cx + r * 0.5, cy - r * 0.35], fill=BG, width=3)


def draw_exclaim_badge(d, cx, cy, r, color):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    d.line([cx, cy - r * 0.5, cx, cy + r * 0.1], fill=BG, width=3)
    d.ellipse([cx - 2, cy + r * 0.35, cx + 2, cy + r * 0.45], fill=BG)


def draw_x_badge(d, cx, cy, r, color):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    d.line([cx - r * 0.4, cy - r * 0.4, cx + r * 0.4, cy + r * 0.4], fill=BG, width=3)
    d.line([cx - r * 0.4, cy + r * 0.4, cx + r * 0.4, cy - r * 0.4], fill=BG, width=3)


def draw_bulb(d, cx, cy, r, on, letter):
    if on:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WARM)
        color = BG
    else:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=DIM, width=2)
        color = DIM
    f = load_font(bold=True, size=int(r * 1.1))
    d.text((cx, cy), letter, font=f, fill=color, anchor="mm")


def draw_ac_icon(d, cx, cy, r, color):
    w, h = r * 1.8, r * 1.1
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], radius=3, outline=color, width=2)
    for i in range(3):
        x = cx - w / 2 + w * (i + 1) / 4
        d.line([x, cy - h / 2 + 3, x, cy + h / 2 - 3], fill=color, width=2)


def draw_fan_icon(d, cx, cy, r, color):
    for i in range(3):
        a = i * 2 * math.pi / 3 - math.pi / 2
        bx, by = cx + math.cos(a) * r * 0.55, cy + math.sin(a) * r * 0.55
        d.ellipse([bx - r * 0.45, by - r * 0.45, bx + r * 0.45, by + r * 0.45], outline=color, width=2)
    d.ellipse([cx - r * 0.18, cy - r * 0.18, cx + r * 0.18, cy + r * 0.18], fill=color)
