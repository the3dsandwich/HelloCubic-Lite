from __future__ import annotations

import urllib.parse

import hellocubic


def device_filename(panel_name: str) -> str:
    """Deterministic on-device filename for a given panel.

    Fixed per panel name (not per-cycle-unique) so push_panels never needs
    to enumerate /image or track what it uploaded last time — it always
    knows exactly which filenames are "its own" from config.panels alone,
    and never issues a delete call for anything else. Any file a human
    manually drops into /image is simply never referenced by these calls,
    regardless of what else exists on the device.

    Kept short deliberately: the device silently truncates any uploaded
    filename longer than 30 characters down to a fixed 20 characters,
    dropping characters from the START of the string (not the end) --
    confirmed via direct testing (a 30-char name uploads intact, 31+
    truncates). An earlier "dashboard_panel_<name>.jpg" scheme silently
    broke on every panel name in this project (32-39 chars) -- what got
    uploaded didn't match what device_filename() computed, so this
    function's own "no delete-by-pattern needed" guarantee silently failed:
    delete calls for the *intended* filename found nothing, since the file
    that actually existed was under whatever mangled name the device chose.
    "dp_<name>.jpg" stays under the limit for every panel this project
    currently defines, with room to spare.
    """
    filename = f"dp_{panel_name}.jpg"
    if len(filename) > 30:
        raise ValueError(
            f"panel name {panel_name!r} produces a device filename "
            f"{len(filename)} chars long ({filename!r}) -- the device "
            f"silently truncates anything over 30 chars, which would break "
            f"push_panels' delete-by-exact-name guarantee. Shorten the "
            f"panel name or this prefix scheme."
        )
    return filename


def push_panels(host: str, panel_images: dict[str, str]) -> None:
    """Delete this dashboard's current on-device files, upload the fresh
    batch, then force exactly ONE Picture-mode refresh for the whole batch.

    panel_images maps panel name -> local file path to upload for that panel.

    The device does not pick up ANY change to /image's contents while
    already in an active Picture-mode view — confirmed for both content
    changes under an existing filename (Task 8) and brand new files added
    to an already-rotating set (live device testing after Task 8/9 shipped).
    So a single exit+enter per batch is both necessary and sufficient: no
    per-panel refresh call is needed, and none would help even if made,
    since the device only re-reads /image on that transition, not on any
    individual file write.
    """
    for panel_name in panel_images:
        filename = device_filename(panel_name)
        hellocubic.http_get(host, f"/delete?file=/image/{urllib.parse.quote(filename)}")

    for panel_name, image_path in panel_images.items():
        filename = device_filename(panel_name)
        with open(image_path, "rb") as f:
            data = f.read()
        hellocubic.http_post_multipart(
            host, "/doUpload?dir=/image", "update", filename, data, "image/jpeg",
        )

    # Force Picture mode unconditionally — the device may be on a different
    # app entirely when this runs, and the exit/enter sequence below would
    # otherwise exit/re-enter whatever app happens to be active rather than
    # guaranteeing Picture mode. Idempotent/safe to call even when already
    # in Picture mode.
    hellocubic.api_set(host, {"theme": "2"})

    # Explicit exit (enter=1) then explicit re-enter (enter=-1) — confirmed
    # working end-to-end (visually, on the physical device) as the trigger
    # that makes the device notice /image's contents changed. Fired exactly
    # once per batch here, not once per panel — that's the entire point of
    # this module: minimize how often the device gets disrupted, while
    # native i_i/autoplay (configured once at startup by the caller) handles
    # steady-state rotation between panels with zero further API calls.
    hellocubic.api_set(host, {"enter": "1"})
    hellocubic.api_set(host, {"enter": "-1"})
