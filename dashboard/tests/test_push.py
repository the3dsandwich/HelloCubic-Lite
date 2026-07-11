from unittest.mock import patch, call

from dashboard.renderer.push import push_image


@patch("dashboard.renderer.push.hellocubic.api_set")
@patch("dashboard.renderer.push.hellocubic.http_get")
@patch("dashboard.renderer.push.hellocubic.http_post_multipart")
def test_push_image_deletes_previous_then_uploads_then_refreshes(mock_upload, mock_get, mock_set, tmp_path):
    mock_upload.return_value = (200, "OK")
    mock_get.return_value = (200, "OK")
    mock_set.return_value = "OK"

    img_path = tmp_path / "frame.jpg"
    img_path.write_bytes(b"fake-jpeg-bytes")

    # Filename has a space, deliberately, so this test actually exercises
    # URL-quoting rather than passing trivially on an already-safe string.
    result = push_image(host="10.1.0.108", image_path=str(img_path), previous_filename="old cube.jpg")

    mock_get.assert_called_once_with("10.1.0.108", "/delete?file=/image/old%20cube.jpg")
    mock_upload.assert_called_once()
    upload_args = mock_upload.call_args[0]
    assert upload_args[0] == "10.1.0.108"
    assert upload_args[1] == "/doUpload?dir=/image"
    # forces Picture mode first (device may have been on a different app),
    # then the refresh sequence: explicit exit, then explicit re-enter —
    # using the discrete `enter=1` (exit) / `enter=-1` (enter) actions added
    # to hellocubic.py's `nav` command in Task 0, not an ambiguous toggle.
    assert mock_set.call_args_list == [
        call("10.1.0.108", {"theme": "2"}),
        call("10.1.0.108", {"enter": "1"}),
        call("10.1.0.108", {"enter": "-1"}),
    ]
    assert result == "frame.jpg"


@patch("dashboard.renderer.push.hellocubic.api_set")
@patch("dashboard.renderer.push.hellocubic.http_get")
@patch("dashboard.renderer.push.hellocubic.http_post_multipart")
def test_push_image_skips_delete_when_no_previous_filename(mock_upload, mock_get, mock_set, tmp_path):
    mock_upload.return_value = (200, "OK")
    mock_set.return_value = "OK"

    img_path = tmp_path / "frame.jpg"
    img_path.write_bytes(b"fake-jpeg-bytes")

    push_image(host="10.1.0.108", image_path=str(img_path), previous_filename=None)

    mock_get.assert_not_called()


@patch("dashboard.renderer.push.hellocubic.api_set")
@patch("dashboard.renderer.push.hellocubic.http_get")
@patch("dashboard.renderer.push.hellocubic.http_post_multipart")
def test_push_image_forces_picture_mode_even_without_previous_filename(mock_upload, mock_get, mock_set, tmp_path):
    mock_upload.return_value = (200, "OK")
    mock_set.return_value = "OK"

    img_path = tmp_path / "frame.jpg"
    img_path.write_bytes(b"fake-jpeg-bytes")

    push_image(host="10.1.0.108", image_path=str(img_path), previous_filename=None)

    # theme=2 must fire regardless of whether a delete happened — the device
    # could be on Weather/Clock/etc. even on the very first push.
    assert call("10.1.0.108", {"theme": "2"}) in mock_set.call_args_list
