"""Open-Meteo weather client for game-time NFL stadium forecasts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
import requests

from .stadiums import StadiumInfo

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

WMO_CODES = {
    0: "Clear",
    1: "Mostly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Freezing Fog",
    51: "Light Drizzle",
    53: "Drizzle",
    55: "Heavy Drizzle",
    56: "Freezing Drizzle",
    57: "Heavy Freezing Drizzle",
    61: "Light Rain",
    63: "Rain",
    65: "Heavy Rain",
    66: "Freezing Rain",
    67: "Heavy Freezing Rain",
    71: "Light Snow",
    73: "Snow",
    75: "Heavy Snow",
    77: "Snow Grains",
    80: "Light Showers",
    81: "Showers",
    82: "Heavy Showers",
    85: "Light Snow Showers",
    86: "Snow Showers",
    95: "Thunderstorm",
    96: "Thunderstorm w/ Hail",
    99: "Severe Thunderstorm",
}


def parse_utc_timestamp(iso_str: str) -> datetime:
    """Parse ESPN ISO timestamp (e.g., '2026-12-11T01:15Z') to UTC datetime."""
    cleaned = iso_str.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def fetch_game_weather(
    stadium: Optional[StadiumInfo],
    kickoff_iso: str,
) -> dict[str, Any]:
    """Fetch expected weather at kickoff hour for the given stadium."""
    if stadium is None:
        return {
            "roof": "Unknown",
            "summary": "Weather unavailable (unknown stadium)",
            "temp_f": None,
            "feels_like_f": None,
            "wind_mph": None,
            "wind_gusts_mph": None,
            "precip_prob_pct": None,
            "condition": None,
        }

    if stadium.roof == "Dome":
        return {
            "roof": "Dome",
            "summary": "Dome (Controlled Indoor)",
            "temp_f": 70.0,
            "feels_like_f": 70.0,
            "wind_mph": 0.0,
            "wind_gusts_mph": 0.0,
            "precip_prob_pct": 0,
            "condition": "Indoor",
        }

    kickoff_utc = parse_utc_timestamp(kickoff_iso)
    now_utc = datetime.now(timezone.utc)
    days_ahead = (kickoff_utc - now_utc).total_seconds() / 86400.0
    if days_ahead > 15.5:
        return {
            "roof": stadium.roof,
            "summary": f"{stadium.roof} (Forecast available within 16 days)",
            "temp_f": None,
            "feels_like_f": None,
            "wind_mph": None,
            "wind_gusts_mph": None,
            "precip_prob_pct": None,
            "condition": None,
        }
    if days_ahead < -5:
        return {
            "roof": stadium.roof,
            "summary": f"{stadium.roof} (Completed game)",
            "temp_f": None,
            "feels_like_f": None,
            "wind_mph": None,
            "wind_gusts_mph": None,
            "precip_prob_pct": None,
            "condition": None,
        }

    target_date = kickoff_utc.strftime("%Y-%m-%d")
    params = {
        "latitude": stadium.lat,
        "longitude": stadium.lon,
        "hourly": "temperature_2m,apparent_temperature,precipitation_probability,weather_code,wind_speed_10m,wind_gusts_10m",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "timezone": "UTC",
        "start_date": target_date,
        "end_date": target_date,
    }

    try:
        resp = requests.get(OPEN_METEO_URL, params=params, timeout=15)
        resp.raise_for_status()
        hourly = resp.json().get("hourly", {})
        times = hourly.get("time", [])
        if not times:
            raise ValueError("Empty hourly weather response")

        # Match nearest hour to kickoff
        best_idx = 0
        best_diff = float("inf")
        for idx, t_str in enumerate(times):
            t_dt = datetime.fromisoformat(t_str).replace(tzinfo=timezone.utc)
            diff = abs((t_dt - kickoff_utc).total_seconds())
            if diff < best_diff:
                best_diff = diff
                best_idx = idx

        temp_f = _round_opt(hourly.get("temperature_2m", []), best_idx)
        feels_f = _round_opt(hourly.get("apparent_temperature", []), best_idx)
        precip = _int_opt(hourly.get("precipitation_probability", []), best_idx)
        wind = _round_opt(hourly.get("wind_speed_10m", []), best_idx)
        gusts = _round_opt(hourly.get("wind_gusts_10m", []), best_idx)
        wcode = _int_opt(hourly.get("weather_code", []), best_idx)
        condition = WMO_CODES.get(wcode, "Clear") if wcode is not None else "Unknown"

        parts = []
        if temp_f is not None:
            parts.append(f"{round(temp_f)}°F")
        if condition:
            parts.append(condition)
        if wind is not None:
            parts.append(f"Wind {round(wind)} mph")
        if precip is not None and precip > 0:
            parts.append(f"Precip {precip}%")
        if stadium.roof == "Retractable":
            parts.append("(Retractable Roof)")

        return {
            "roof": stadium.roof,
            "summary": ", ".join(parts) if parts else stadium.roof,
            "temp_f": temp_f,
            "feels_like_f": feels_f,
            "wind_mph": wind,
            "wind_gusts_mph": gusts,
            "precip_prob_pct": precip,
            "condition": condition,
        }
    except Exception as exc:
        return {
            "roof": stadium.roof,
            "summary": f"{stadium.roof} (Weather lookup failed: {exc})",
            "temp_f": None,
            "feels_like_f": None,
            "wind_mph": None,
            "wind_gusts_mph": None,
            "precip_prob_pct": None,
            "condition": None,
        }


def _round_opt(arr: list[Any], idx: int) -> Optional[float]:
    if idx < len(arr) and arr[idx] is not None:
        return round(float(arr[idx]), 1)
    return None


def _int_opt(arr: list[Any], idx: int) -> Optional[int]:
    if idx < len(arr) and arr[idx] is not None:
        return int(round(float(arr[idx])))
    return None
