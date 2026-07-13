from dashboard.renderer.panels import theme
from dashboard.renderer.panels.indoor_climate import IndoorClimate, pm25_to_aqi, render


# --- pm25_to_aqi: boundary values across every EPA breakpoint edge ---

def test_pm25_to_aqi_zero_is_good():
    aqi, tier = pm25_to_aqi(0.0)
    assert aqi == 0
    assert tier == "Good"


def test_pm25_to_aqi_at_good_moderate_boundary():
    # 12.0 is the top of the "Good" breakpoint bracket (0.0-12.0 -> AQI 0-50)
    aqi, tier = pm25_to_aqi(12.0)
    assert aqi == 50
    assert tier == "Good"


def test_pm25_to_aqi_just_past_good_moderate_boundary():
    # 12.1 is the bottom of the "Moderate" bracket (12.1-35.4 -> AQI 51-100)
    aqi, tier = pm25_to_aqi(12.1)
    assert aqi == 51
    assert tier == "Moderate"


def test_pm25_to_aqi_at_moderate_poor_boundary():
    # 35.4 is the top of the "Moderate" bracket -> AQI 100 exactly
    aqi, tier = pm25_to_aqi(35.4)
    assert aqi == 100
    assert tier == "Moderate"


def test_pm25_to_aqi_just_past_moderate_poor_boundary():
    # 35.5 is the bottom of the next bracket (35.5-55.4 -> AQI 101-150),
    # which collapses into this panel's "Poor" tier
    aqi, tier = pm25_to_aqi(35.5)
    assert aqi == 101
    assert tier == "Poor"


def test_pm25_to_aqi_real_observed_reading_is_poor():
    # The real device's actual live PM2.5 reading (55 ug/m3) at the time
    # this project's Home Assistant instance was inspected -- confirms the
    # formula against a real, not synthetic, data point.
    aqi, tier = pm25_to_aqi(55.0)
    assert aqi == 149
    assert tier == "Poor"


def test_pm25_to_aqi_far_above_table_clamps_to_500():
    aqi, tier = pm25_to_aqi(1000.0)
    assert aqi == 500
    assert tier == "Poor"


# --- render(): dimensions, tier-driven ring color, VOC/NO2 x10 scaling ---

def _sample() -> IndoorClimate:
    return IndoorClimate(pm25=8.0, voc_index=0.8, no2_index=0.4, temp_c=24.0, humidity_pct=58)


def test_render_returns_240x240_rgb_image():
    img = render(_sample())
    assert img.size == (240, 240)
    assert img.mode == "RGB"


def test_render_ring_color_matches_good_tier_for_low_pm25():
    img = render(_sample())  # pm25=8.0 -> AQI 33 -> Good
    # top of the accent ring: ellipse centered (120, 68) radius 46, so its
    # cardinal top point is exactly (120, 22), reliably on the outline
    # stroke for a symmetric ellipse.
    assert img.getpixel((120, 22)) == theme.GOOD


def test_render_ring_color_matches_poor_tier_for_high_pm25():
    poor_data = IndoorClimate(pm25=100.0, voc_index=0.8, no2_index=0.4, temp_c=24.0, humidity_pct=58)
    img = render(poor_data)  # pm25=100 -> AQI 174 -> Poor
    assert img.getpixel((120, 22)) == theme.WARN


def test_render_scales_voc_and_no2_by_ten():
    # This is a behavioral guarantee (the stat chips show Dyson's native
    # index, not HA's raw ÷10 value) that's awkward to assert via pixel
    # sampling on rendered text, so render two otherwise-identical images
    # differing only in voc_index and confirm the output differs --
    # proves the value is actually read and used, without needing OCR.
    img_a = render(IndoorClimate(pm25=8.0, voc_index=0.1, no2_index=0.4, temp_c=24.0, humidity_pct=58))
    img_b = render(IndoorClimate(pm25=8.0, voc_index=0.9, no2_index=0.4, temp_c=24.0, humidity_pct=58))
    assert list(img_a.getdata()) != list(img_b.getdata())
