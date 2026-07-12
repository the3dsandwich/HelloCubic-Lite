from unittest.mock import patch, call

from dashboard.renderer.push import push_panels, device_filename


def test_device_filename_is_deterministic_per_panel():
    assert device_filename("weather_now") == "dp_weather_now.jpg"
    assert device_filename("forecast_vs_actual") == "dp_forecast_vs_actual.jpg"


def test_device_filename_stays_under_the_devices_30_char_truncation_limit():
    # The device silently truncates any uploaded filename over 30 chars to
    # a fixed 20 chars, dropping characters from the start -- confirmed via
    # direct testing against the real device (30 chars uploads intact, 31+
    # truncates). Every panel name this project currently defines must stay
    # under that limit with the "dp_" prefix.
    for panel_name in ("weather_now", "weather_forecast", "forecast_vs_actual"):
        assert len(device_filename(panel_name)) <= 30


def test_device_filename_raises_for_a_panel_name_that_would_exceed_the_limit():
    import pytest

    with pytest.raises(ValueError, match="30 chars"):
        device_filename("a_very_long_hypothetical_future_panel_name")


@patch("dashboard.renderer.push.hellocubic.api_set")
@patch("dashboard.renderer.push.hellocubic.http_get")
@patch("dashboard.renderer.push.hellocubic.http_post_multipart")
def test_push_panels_uploads_each_panel_then_refreshes_once(
    mock_upload, mock_get, mock_set, tmp_path
):
    mock_upload.return_value = (200, "OK")
    mock_set.return_value = "OK"

    a = tmp_path / "a.jpg"
    a.write_bytes(b"fake-jpeg-a")
    b = tmp_path / "b.jpg"
    b.write_bytes(b"fake-jpeg-b")

    push_panels(host="10.1.0.108", panel_images={"weather_now": str(a), "weather_forecast": str(b)})

    # No delete call at all -- panel filenames are fixed/deterministic, so
    # each upload simply overwrites the previous cycle's file in place
    # (confirmed via live device testing: re-uploading the same filename
    # does not create a duplicate). Startup clear=image (in loop.py) is
    # what handles cleaning up any stale state; steady-state cycles never
    # need to delete anything.
    mock_get.assert_not_called()

    # uploads both panels under their deterministic filenames
    assert mock_upload.call_count == 2
    upload_filenames = [c.args[3] for c in mock_upload.call_args_list]
    assert upload_filenames == ["dp_weather_now.jpg", "dp_weather_forecast.jpg"]
    upload_contents = [c.args[4] for c in mock_upload.call_args_list]
    assert upload_contents == [b"fake-jpeg-a", b"fake-jpeg-b"]

    # theme=2 + enter=-1 happens exactly ONCE for the whole batch, not once
    # per panel. No enter=1 (exit) call at all: isolated live A/B/C testing
    # against the real device confirmed enter=1 is specifically what causes
    # the visible flash/selection-screen disruption -- enter=-1 alone (with
    # or without a preceding theme=2) silently reloads the current view
    # in place with no visible transition at all. theme=2 is kept (not
    # dropped for speed) since it's confirmed NOT to reintroduce the flash
    # on its own, and it defensively guarantees Picture mode even if
    # something external switched the device to a different app between
    # refreshes.
    assert mock_set.call_args_list == [
        call("10.1.0.108", {"theme": "2"}),
        call("10.1.0.108", {"enter": "-1"}),
    ]
