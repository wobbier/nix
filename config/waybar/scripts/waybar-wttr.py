#!/usr/bin/env python3
"""Emit Waybar weather JSON using only Python's standard library."""

import argparse
import hashlib
import json
import os
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen


WEATHER_CODES = {
    "113": "☀️", "116": "⛅", "119": "☁️", "122": "☁️",
    "143": "🌫️", "176": "🌧️", "179": "🌨️", "182": "🌨️",
    "185": "🌧️", "200": "⛈️", "227": "🌨️", "230": "❄️",
    "248": "🌫️", "260": "🌫️", "263": "🌧️", "266": "🌧️",
    "281": "🌧️", "284": "🌧️", "293": "🌧️", "296": "🌧️",
    "299": "🌧️", "302": "🌧️", "305": "🌧️", "308": "🌧️",
    "311": "🌧️", "314": "🌧️", "317": "🌨️", "320": "🌨️",
    "323": "🌨️", "326": "🌨️", "329": "❄️", "332": "❄️",
    "335": "❄️", "338": "❄️", "350": "🌨️", "353": "🌧️",
    "356": "🌧️", "359": "🌧️", "362": "🌨️", "365": "🌨️",
    "368": "🌨️", "371": "❄️", "374": "🌨️", "377": "🌨️",
    "386": "⛈️", "389": "⛈️", "392": "⛈️", "395": "⛈️",
}


def format_time(value):
    hour, minute = divmod(int(value), 100)
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError("Invalid forecast time")
    return f"{hour:02d}:{minute:02d}"


def format_temp(value, units):
    return f"{int(value)}°{units}"


def format_chances(hour):
    events = {"chanceofrain": "Rain", "chanceofsnow": "Snow",
              "chanceofthunder": "Thunder", "chanceoffog": "Fog"}
    return ", ".join(f"{label} {int(hour.get(key, 0))}%"
                     for key, label in events.items() if int(hour.get(key, 0)) > 0)


def description(condition):
    return escape(condition["weatherDesc"][0]["value"].strip())


def weather_icon(condition):
    code = str(condition["weatherCode"])
    image = condition.get("weatherIconUrl", [{}])[0].get("value", "")
    if code == "113" and "night" in image:
        return "🌙"
    return WEATHER_CODES.get(code, "🌡️")


def render_weather(weather, units="C", now=None):
    now = now or datetime.now()
    current = weather["current_condition"][0]
    icon = weather_icon(current)
    temperature = format_temp(current[f"temp_{units}"], units)
    feels_like = format_temp(current[f"FeelsLike{units}"], units)
    area = weather.get("nearest_area", [{}])[0].get("areaName", [{}])[0].get("value", "")
    heading = f"{escape(area)} · " if area else ""
    lines = [f"<b>{heading}{description(current)} · {temperature}</b>",
             f"Feels like {feels_like} · Humidity {escape(str(current['humidity']))}%",
             f"Wind {escape(str(current.get('winddir16Point', '')))} "
             f"{escape(str(current['windspeedKmph']))} km/h"]

    for day in weather["weather"][:3]:
        date = datetime.strptime(day["date"], "%Y-%m-%d").date()
        label = "Today" if date == now.date() else (
            "Tomorrow" if date == now.date() + timedelta(days=1) else date.strftime("%A"))
        lines.extend([f"\n<b>{label} · {date:%b %d}</b>",
                      f"↑ {format_temp(day[f'maxtemp{units}'], units)}  "
                      f"↓ {format_temp(day[f'mintemp{units}'], units)}"])
        if date == now.date():
            astronomy = day.get("astronomy", [{}])[0]
            if astronomy.get("sunrise") and astronomy.get("sunset"):
                lines.append(f"Sunrise {escape(astronomy['sunrise'])} · "
                             f"Sunset {escape(astronomy['sunset'])}")
            for hour in day.get("hourly", []):
                time = format_time(hour["time"])
                if int(hour["time"]) // 100 < now.hour:
                    continue
                chances = format_chances(hour)
                lines.append(f"{time} {weather_icon(hour)} "
                             f"{format_temp(hour[f'FeelsLike{units}'], units)} "
                             f"{description(hour)}" + (f" · {chances}" if chances else ""))

    return {"text": f"{icon} {temperature}", "alt": description(current),
            "tooltip": "\n".join(lines), "class": "weather"}


def cache_path(location):
    directory = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "waybar"
    key = hashlib.sha256(location.encode()).hexdigest()[:12]
    return directory / f"weather-{key}.json"


def get_weather(location="", units="C", now=None):
    now = now or datetime.now()
    path = cache_path(location)
    try:
        request = Request(f"https://wttr.in/{quote(location, safe='')}?format=j1",
                          headers={"User-Agent": "waybar-weather", "Accept": "application/json"})
        with urlopen(request, timeout=8) as response:
            weather = json.load(response)
        output = render_weather(weather, units, now)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        try:
            cached = json.loads(path.read_text())
            saved = datetime.fromisoformat(cached["fetched_at"])
            if not timedelta(0) <= now - saved <= timedelta(hours=6):
                raise ValueError("Cached weather expired")
            output = render_weather(cached["weather"], units, now)
            output["class"] = "stale"
            output["tooltip"] += f"\n\nOffline · last updated {saved:%b %d, %H:%M}"
            return output
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            return {"text": "🌡️ N/A", "alt": "Unavailable", "class": "error",
                    "tooltip": f"Weather unavailable: {escape(str(error))}\nClick to retry."}

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        temporary.write_text(json.dumps({"fetched_at": now.isoformat(), "weather": weather}))
        temporary.replace(path)
    except OSError:
        pass  # A read-only cache must not hide a successful weather update.
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--location", default=os.environ.get("WTTR_LOCATION", ""))
    parser.add_argument("--units", choices=("C", "F"), default="C")
    args = parser.parse_args()
    print(json.dumps(get_weather(args.location, args.units), ensure_ascii=False))


if __name__ == "__main__":
    main()
