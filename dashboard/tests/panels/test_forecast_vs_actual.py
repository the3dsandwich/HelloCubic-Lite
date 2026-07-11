from dashboard.renderer.panels import theme
from dashboard.renderer.panels.forecast_vs_actual import Comparison, render

SAMPLE = Comparison(outside_temp_c=24.0, outside_humidity_pct=68, inside_temp_c=27.0, inside_humidity_pct=54)


def test_render_returns_240x240_rgb_image():
    img = render(SAMPLE)
    assert img.size == (240, 240)
    assert img.mode == "RGB"


def test_render_header_icons_present():
    img = render(SAMPLE)
    assert img.getpixel((42, 26)) == theme.WARM   # sun
    assert img.getpixel((198, 20)) == theme.COOL  # house roof apex area


def test_render_badge_color_differs_between_warmer_and_cooler_inside():
    cooler = Comparison(outside_temp_c=30.0, outside_humidity_pct=40, inside_temp_c=22.0, inside_humidity_pct=60)

    img_warmer_inside = render(SAMPLE)  # inside (27) > outside (24)
    img_cooler_inside = render(cooler)  # inside (22) < outside (30)

    # (120, 108) is on the badge's exact horizontal center (cx=120), which is
    # never touched by the rounded-corner clipping (that only affects the
    # ~13px near the left/right edges) — so this pixel is deterministically
    # part of the badge shape in both renders. We don't assert an exact color
    # (that would require reasoning precisely about corner curvature and text
    # glyph placement); we only assert the two renders differ here, since the
    # badge text ("+3°" vs "-22%") and its color (WARN vs COOL) both change.
    assert img_warmer_inside.getpixel((120, 108)) != img_cooler_inside.getpixel((120, 108))


def test_render_does_not_raise_when_inside_cooler_than_outside():
    cooler = Comparison(outside_temp_c=30.0, outside_humidity_pct=40, inside_temp_c=22.0, inside_humidity_pct=60)
    render(cooler)  # must not raise regardless of delta sign


def test_render_inside_temp_text_color_follows_delta_sign():
    cooler = Comparison(outside_temp_c=30.0, outside_humidity_pct=40, inside_temp_c=22.0, inside_humidity_pct=60)

    img_warmer_inside = render(SAMPLE)  # inside (27) > outside (24) -> WARN (warm) text
    img_cooler_inside = render(cooler)  # inside (22) < outside (30) -> COOL text

    # (188, 100) is a pixel inside the inside-temp value text's "2" glyph
    # stroke — confirmed by direct rendering to be solid ink (not
    # background) in both "27°" (SAMPLE) and "22°" (cooler), unlike the
    # exact anchor point (185, 100) which falls in a background gap for
    # "22°"'s glyph spacing. We're not asserting an exact color (that would
    # require reasoning precisely about glyph placement), only that the two
    # renders differ here, since the inside-temp text color now follows
    # temp_color (WARN vs COOL) instead of being hardcoded to WARN
    # regardless of sign.
    assert img_warmer_inside.getpixel((188, 100)) != img_cooler_inside.getpixel((188, 100))
