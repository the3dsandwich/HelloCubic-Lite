from PIL import Image, ImageDraw

from dashboard.renderer.panels import icons, theme


def _blank():
    img = Image.new("RGB", (240, 240), theme.BG)
    return img, ImageDraw.Draw(img)


def test_draw_sun_paints_pixels_at_center():
    img, d = _blank()
    icons.draw_sun(d, 60, 60, 20)
    assert img.getpixel((60, 60)) == theme.WARM


def test_draw_house_paints_pixels_at_center():
    img, d = _blank()
    icons.draw_house(d, 60, 60, 15)
    # (60, 65) would land inside the door cutout (which is painted BG) —
    # sample a point in the base rectangle but outside the door instead:
    # base spans x:[49.5, 70.5] y:[60, 73.5], door spans x:[57.3, 62.7]
    assert img.getpixel((52, 65)) == theme.COOL


def test_draw_cloud_paints_pixels_near_center():
    img, d = _blank()
    icons.draw_cloud(d, 60, 60, scale=1.0)
    assert img.getpixel((60, 60)) != theme.BG


def test_load_font_returns_usable_font():
    f = theme.load_font(bold=True, size=24)
    # a working font can compute text length without raising
    img, d = _blank()
    assert d.textlength("24°", font=f) > 0


def test_load_font_is_cached_across_calls():
    # load_font is decorated with functools.lru_cache — two calls with the
    # same (bold, size) must return the identical object, not just an
    # equal-looking one, or the caching isn't actually happening.
    f1 = theme.load_font(bold=True, size=24)
    f2 = theme.load_font(bold=True, size=24)
    assert f1 is f2


def test_draw_check_badge_fills_with_status_color():
    img, d = _blank()
    icons.draw_check_badge(d, 60, 60, 15, theme.GOOD)
    # (50, 60) is inside the badge circle (radius 15) but clear of the
    # checkmark glyph's two line segments -- verified by hand against the
    # glyph's actual coordinates (see icons.py Step 3) so this samples the
    # solid fill, not a glyph stroke.
    assert img.getpixel((50, 60)) == theme.GOOD


def test_draw_exclaim_badge_fills_with_status_color():
    img, d = _blank()
    icons.draw_exclaim_badge(d, 60, 60, 15, theme.WARM)
    # The exclamation mark's vertical stroke sits exactly at x=cx, so
    # (60, 60) itself would be BG, not the fill color -- sample 10px to
    # the side instead, still well inside the radius-15 circle.
    assert img.getpixel((50, 60)) == theme.WARM


def test_draw_x_badge_fills_with_status_color():
    img, d = _blank()
    icons.draw_x_badge(d, 60, 60, 15, theme.WARN)
    # The X's two diagonals cross exactly at the center, so (60, 60) would
    # be BG -- sample off-center, clear of both diagonal lines.
    assert img.getpixel((50, 60)) == theme.WARN


def test_draw_bulb_on_fills_with_warm_color():
    img, d = _blank()
    icons.draw_bulb(d, 60, 60, 13, True, "W")
    # (52, 52) is inside the circle (r=13) but away from the centered
    # letter glyph -- verified by direct pixel inspection.
    assert img.getpixel((52, 52)) == theme.WARM


def test_draw_bulb_off_outlines_with_dim_color():
    img, d = _blank()
    icons.draw_bulb(d, 60, 60, 13, False, "H")
    # top of the circle (cy - r) sits on the outline stroke.
    assert img.getpixel((60, 47)) == theme.DIM


def test_draw_ac_icon_outlines_with_given_color():
    img, d = _blank()
    icons.draw_ac_icon(d, 140, 60, 15, theme.WARM)
    # left edge of the icon's outer rounded rectangle -- verified by
    # direct pixel scan, not computed by hand (rounded-rectangle corners
    # mean the geometric left edge isn't always where you'd expect).
    assert img.getpixel((128, 52)) == theme.WARM


def test_draw_fan_icon_center_dot_fills_with_given_color():
    img, d = _blank()
    icons.draw_fan_icon(d, 180, 60, 15, theme.WARM)
    assert img.getpixel((180, 60)) == theme.WARM
