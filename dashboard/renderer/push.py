from __future__ import annotations

import os
import urllib.parse

import hellocubic


def push_image(host: str, image_path: str, previous_filename: str | None) -> str:
    if previous_filename:
        hellocubic.http_get(host, f"/delete?file=/image/{urllib.parse.quote(previous_filename)}")

    filename = os.path.basename(image_path)
    with open(image_path, "rb") as f:
        data = f.read()
    hellocubic.http_post_multipart(
        host, "/doUpload?dir=/image", "update", filename, data, "image/jpeg",
    )

    # Force Picture mode unconditionally, every call — the device may be on
    # a different app entirely (Weather, Clock, ...) when this runs, and the
    # exit/enter sequence below would otherwise exit/re-enter whatever app
    # happens to be active rather than guaranteeing Picture mode.
    # Idempotent/safe to call even when already in Picture mode.
    hellocubic.api_set(host, {"theme": "2"})

    # Refresh sequence: the device does not live-refresh an already-open
    # Picture view when the underlying file changes (confirmed by direct
    # observation against the real device — see design spec, "Known device
    # constraints" #2). Explicit exit (enter=1) then explicit re-enter
    # (enter=-1) mimics a manual exit + re-entry — these are the same
    # values as hellocubic.py's `nav exit`/`nav enter` CLI actions (added in
    # Task 0), called here directly via api_set rather than through
    # cmd_nav/NAV_ACTIONS, not an ambiguous "call enter=-1 twice and hope it
    # toggles" approach. CONFIRMED working end-to-end (visually, on the
    # physical device) during Task 8's implementation — this is not a
    # fallback candidate, it's the verified primary sequence.
    hellocubic.api_set(host, {"enter": "1"})
    hellocubic.api_set(host, {"enter": "-1"})

    return filename
