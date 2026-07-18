from __future__ import annotations

import hellocubic


def device_filename(panel_name: str) -> str:
    """Deterministic on-device filename for a given panel.

    Fixed per panel name (not per-cycle-unique) so push_panels never needs
    to enumerate /image, delete anything, or track what it uploaded last
    time — it always knows exactly which filenames are "its own" from
    config.panels alone, and every cycle simply overwrites the same file in
    place (confirmed via live device testing: re-uploading an existing
    filename overwrites it cleanly, no duplicate, no delete required). Any
    file a human manually drops into /image is simply never referenced by
    these calls, regardless of what else exists on the device.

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
            f"push_panels' overwrite-in-place assumption (the truncated "
            f"name wouldn't match what this function expects to overwrite "
            f"next cycle). Shorten the panel name or this prefix scheme."
        )
    return filename


def push_panels(host: str, panel_images: dict[str, str]) -> None:
    """Upload the given panel images (overwriting each panel's fixed
    filename in place), then force exactly ONE silent Picture-mode refresh
    for the whole batch.

    panel_images maps panel name -> local file path to upload for that panel.

    No delete step: panel filenames are fixed per panel name, so each
    upload simply overwrites the previous cycle's file in place (confirmed
    via live device testing -- no duplicate entry results).

    The device does not pick up ANY change to /image's contents while
    already in an active Picture-mode view — confirmed for content changes
    under an existing filename, brand new files added to an already-rotating
    set, and this overwrite-in-place case too (live device testing
    throughout). So SOME refresh trigger is required every cycle. But which
    one matters a lot: isolated live A/B/C testing against the real device
    (three otherwise-identical pushes, only the trailing api_set calls
    varied) found that `enter=1` (exit) specifically is what causes a
    visible flash through an intermediate selection screen -- `enter=-1`
    alone, or `theme=2` followed by `enter=-1`, both reload the current view
    completely silently, with no visible transition at all. So this
    function calls `theme=2` (defensively guarantees Picture mode even if
    something external switched the device to a different app between
    refreshes -- confirmed not to reintroduce any flash on its own) then
    `enter=-1` (confirmed to silently reload in place) -- and deliberately
    never calls `enter=1`.

    Caveat (confirmed 2026-07-13): this reload picks up content changes to
    an already-known filename, but does NOT reliably rescan /image for a
    changed file count if the device has been continuously sitting in an
    active Picture-mode session -- adding a new panel to config.panels on an
    already-running device may require a one-time manual exit/re-enter of
    the Photos app on the device itself (see CLAUDE.md's "Picture-mode
    refresh & playlist quirks" section). This is a one-time transitional
    event when the panel count changes, not a steady-state concern -- normal
    per-cycle refreshes with a stable panel count are unaffected.
    """
    for panel_name, image_path in panel_images.items():
        filename = device_filename(panel_name)
        with open(image_path, "rb") as f:
            data = f.read()
        hellocubic.http_post_multipart(
            host, "/doUpload?dir=/image", "update", filename, data, "image/jpeg",
        )

    hellocubic.api_set(host, {"theme": "2"})
    hellocubic.api_set(host, {"enter": "-1"})
