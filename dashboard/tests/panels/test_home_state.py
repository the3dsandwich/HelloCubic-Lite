from dashboard.renderer.panels import theme
from dashboard.renderer.panels.home_state import HomeState, render


def _sample(**overrides) -> HomeState:
    defaults = dict(
        light_weiwei=True, light_hailey=False, light_bedroom=True,
        ac_on=True, purifier_on=True,
        roomba_battery_pct=70.0, roomba_status="docked",
    )
    defaults.update(overrides)
    return HomeState(**defaults)


def test_render_returns_240x240_rgb_image():
    img = render(_sample())
    assert img.size == (240, 240)
    assert img.mode == "RGB"


def test_render_weiwei_light_on_shows_warm_bulb():
    img = render(_sample(light_weiwei=True))
    # weiwei is the leftmost bulb (row 1, rightmost-aligned group of 3);
    # (143, 48) sits inside its circle away from the letter glyph --
    # verified by direct pixel inspection against the real render output.
    assert img.getpixel((143, 48)) == theme.WARM


def test_render_hailey_light_off_shows_dim_bulb_outline():
    img = render(_sample(light_hailey=False))
    # hailey is the middle bulb; (178, 43) sits on its outline stroke --
    # verified by direct pixel scan against the real render output.
    assert img.getpixel((178, 43)) == theme.DIM


def test_render_ac_on_colors_icon_warm():
    img = render(_sample(ac_on=True))
    # left edge of the AC icon's outline -- verified by direct pixel scan.
    assert img.getpixel((198, 100)) == theme.WARM


def test_render_ac_off_colors_icon_dim():
    img = render(_sample(ac_on=False))
    assert img.getpixel((198, 100)) == theme.DIM


def test_render_purifier_on_colors_icon_warm():
    img = render(_sample(purifier_on=True))
    # center dot of the fan icon -- always filled, reliable sample point.
    assert img.getpixel((209, 161)) == theme.WARM


def test_render_purifier_off_colors_icon_dim():
    img = render(_sample(purifier_on=False))
    assert img.getpixel((209, 161)) == theme.DIM


def test_render_roomba_error_status_colors_warn():
    img = render(_sample(roomba_status="error"))
    # bbox-scanned coordinate landing on the "Error" glyph's ink, the word
    # is right-aligned to x=224 -- verified by direct pixel scan.
    assert img.getpixel((193, 208)) == theme.WARN


def test_render_roomba_normal_status_does_not_color_warn():
    img = render(_sample(roomba_status="docked"))
    assert img.getpixel((198, 209)) != theme.WARN


def test_render_roomba_battery_pct_affects_output():
    # Battery percentage is rendered as text, which is awkward to assert
    # via exact pixel sampling (different digit counts shift layout) --
    # render two otherwise-identical images differing only in battery %
    # and confirm the output differs, same technique used for
    # indoor_climate's VOC/NO2 scaling test.
    img_a = render(_sample(roomba_battery_pct=15.0))
    img_b = render(_sample(roomba_battery_pct=95.0))
    assert list(img_a.getdata()) != list(img_b.getdata())
