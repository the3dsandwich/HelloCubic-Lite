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
