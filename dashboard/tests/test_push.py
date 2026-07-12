from unittest.mock import patch, call

from dashboard.renderer.push import push_panels, device_filename


def test_device_filename_is_deterministic_per_panel():
    assert device_filename("weather_now") == "dashboard_panel_weather_now.jpg"
    assert device_filename("forecast_vs_actual") == "dashboard_panel_forecast_vs_actual.jpg"


@patch("dashboard.renderer.push.hellocubic.api_set")
@patch("dashboard.renderer.push.hellocubic.http_get")
@patch("dashboard.renderer.push.hellocubic.http_post_multipart")
def test_push_panels_deletes_then_uploads_each_panel_then_refreshes_once(
    mock_upload, mock_get, mock_set, tmp_path
):
    mock_upload.return_value = (200, "OK")
    mock_get.return_value = (200, "OK")
    mock_set.return_value = "OK"

    a = tmp_path / "a.jpg"
    a.write_bytes(b"fake-jpeg-a")
    b = tmp_path / "b.jpg"
    b.write_bytes(b"fake-jpeg-b")

    push_panels(host="10.1.0.108", panel_images={"weather_now": str(a), "weather_forecast": str(b)})

    # deletes both panels' deterministic filenames, one call each
    assert mock_get.call_args_list == [
        call("10.1.0.108", "/delete?file=/image/dashboard_panel_weather_now.jpg"),
        call("10.1.0.108", "/delete?file=/image/dashboard_panel_weather_forecast.jpg"),
    ]

    # uploads both panels under their deterministic filenames
    assert mock_upload.call_count == 2
    upload_filenames = [c.args[3] for c in mock_upload.call_args_list]
    assert upload_filenames == ["dashboard_panel_weather_now.jpg", "dashboard_panel_weather_forecast.jpg"]
    upload_contents = [c.args[4] for c in mock_upload.call_args_list]
    assert upload_contents == [b"fake-jpeg-a", b"fake-jpeg-b"]

    # theme=2 + exit + re-enter happens exactly ONCE for the whole batch,
    # not once per panel — this is the entire point of the redesign: the
    # device only needs to be disrupted once per data-refresh cycle, not
    # once per panel within that cycle.
    assert mock_set.call_args_list == [
        call("10.1.0.108", {"theme": "2"}),
        call("10.1.0.108", {"enter": "1"}),
        call("10.1.0.108", {"enter": "-1"}),
    ]


@patch("dashboard.renderer.push.hellocubic.api_set")
@patch("dashboard.renderer.push.hellocubic.http_get")
@patch("dashboard.renderer.push.hellocubic.http_post_multipart")
def test_push_panels_never_touches_files_outside_its_own_deterministic_names(
    mock_upload, mock_get, mock_set, tmp_path
):
    # This is the "don't need to detect foreign files" guarantee: push_panels
    # never lists /image and never deletes-by-pattern — it only ever issues
    # delete calls for the exact deterministic names of the panels it was
    # asked to push, so a file it didn't create can never appear in its
    # delete calls no matter what else exists on the device.
    mock_upload.return_value = (200, "OK")
    mock_get.return_value = (200, "OK")
    mock_set.return_value = "OK"

    a = tmp_path / "a.jpg"
    a.write_bytes(b"fake-jpeg-a")

    push_panels(host="10.1.0.108", panel_images={"weather_now": str(a)})

    deleted_paths = [c.args[1] for c in mock_get.call_args_list]
    assert deleted_paths == ["/delete?file=/image/dashboard_panel_weather_now.jpg"]
