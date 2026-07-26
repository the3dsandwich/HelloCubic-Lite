from __future__ import annotations

import json
import urllib.error
import urllib.request


class HomeAssistantError(Exception):
    pass


def _fetch_state_str(base_url: str, token: str, entity_id: str) -> str:
    url = f"{base_url.rstrip('/')}/api/states/{entity_id}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            length = r.headers.get("Content-Length")
            body = r.read(int(length)) if length is not None else r.read()
    except urllib.error.URLError as e:
        raise HomeAssistantError(f"Request for {entity_id} failed: {e.reason}") from e
    data = json.loads(body.decode())
    state = data["state"]
    if state in ("unavailable", "unknown"):
        raise HomeAssistantError(f"{entity_id} is {state}")
    return state


def fetch_sensor(base_url: str, token: str, entity_id: str) -> float:
    return float(_fetch_state_str(base_url, token, entity_id))


def fetch_state(base_url: str, token: str, entity_id: str) -> str:
    return _fetch_state_str(base_url, token, entity_id)
