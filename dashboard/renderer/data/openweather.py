from __future__ import annotations

import datetime
import json
import urllib.error
import urllib.parse
import urllib.request
import zoneinfo
from dataclasses import dataclass

BASE_URL = "https://api.openweathermap.org/data/2.5"
TAIPEI_TZ = zoneinfo.ZoneInfo("Asia/Taipei")


class OpenWeatherMapError(Exception):
    pass


@dataclass
class HourEntry:
    label: str
    temp_c: float
    condition: str


@dataclass
class CurrentWeather:
    city: str
    temp_c: float
    feels_like_c: float
    humidity_pct: int
    rain_mm: float
    wind_kph: float
    condition: str
    condition_text: str
    sunrise: str
    sunset: str


@dataclass
class Forecast:
    hours: list[HourEntry]


def _condition_from_id(weather_id: int) -> str:
    return "sun" if weather_id == 800 else "cloud"


def _get_json(path: str, params: dict) -> dict:
    url = f"{BASE_URL}{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            length = r.headers.get("Content-Length")
            body = r.read(int(length)) if length is not None else r.read()
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise OpenWeatherMapError(
                "OpenWeatherMap request failed: invalid API key (HTTP 401)"
            ) from e
        raise OpenWeatherMapError(f"OpenWeatherMap request failed: HTTP {e.code} {e.reason}") from e
    except urllib.error.URLError as e:
        raise OpenWeatherMapError(f"OpenWeatherMap request failed: {e.reason}") from e
    return json.loads(body.decode())


def fetch_current(api_key: str, city_id: str) -> CurrentWeather:
    data = _get_json("/weather", {"id": city_id, "appid": api_key, "units": "metric"})
    weather = data["weather"][0]
    sunrise = datetime.datetime.fromtimestamp(data["sys"]["sunrise"], tz=TAIPEI_TZ).strftime("%H:%M")
    sunset = datetime.datetime.fromtimestamp(data["sys"]["sunset"], tz=TAIPEI_TZ).strftime("%H:%M")
    return CurrentWeather(
        city=data["name"],
        temp_c=data["main"]["temp"],
        feels_like_c=data["main"]["feels_like"],
        humidity_pct=data["main"]["humidity"],
        rain_mm=float(data.get("rain", {}).get("1h", 0)),
        wind_kph=data["wind"]["speed"] * 3.6,
        condition=_condition_from_id(weather["id"]),
        condition_text=weather["description"].title(),
        sunrise=sunrise,
        sunset=sunset,
    )


def fetch_forecast(api_key: str, city_id: str) -> Forecast:
    data = _get_json("/forecast", {"id": city_id, "appid": api_key, "units": "metric"})
    hours = []
    for entry in data["list"][:4]:
        # dt_txt is UTC (OWM convention) — parse as naive, stamp UTC, then
        # convert to Asia/Taipei before formatting the hour label. A naive
        # strptime with no tz conversion silently used the host/container's
        # local timezone instead (typically UTC in a container), which is
        # off by 8 hours from actual Taipei time.
        dt_utc = datetime.datetime.strptime(entry["dt_txt"], "%Y-%m-%d %H:%M:%S").replace(
            tzinfo=datetime.timezone.utc
        )
        dt_local = dt_utc.astimezone(TAIPEI_TZ)
        label = dt_local.strftime("%I%p").lstrip("0")
        hours.append(HourEntry(
            label=label,
            temp_c=entry["main"]["temp"],
            condition=_condition_from_id(entry["weather"][0]["id"]),
        ))
    return Forecast(hours=hours)
