"""Weather from the US National Weather Service: free, no account, United States only. It gets a location rounded to about a kilometre."""
import datetime as dt
import json
import threading
import time
import urllib.error
import urllib.request

from . import config

API = "https://api.weather.gov"
_lock = threading.Lock()
_c = {"loc": "", "data": None, "at": 0.0, "tried": 0.0, "error": ""}


def _get(url):
    if not url.startswith(API + "/"):
        raise ValueError("unexpected address")
    req = urllib.request.Request(url, headers={"User-Agent": "kitchen-table-home/0.1", "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read())


def _build(loc):
    lat, lon = (f"{float(x):.2f}".rstrip("0").rstrip(".") for x in loc.split(","))
    p = _get(f"{API}/points/{lat},{lon}")["properties"]
    now = dt.datetime.now(dt.timezone.utc)
    ahead = lambda xs: [x for x in xs if dt.datetime.fromisoformat(x["endTime"]) > now]  # noqa: E731
    hour = ahead(_get(p["forecastHourly"])["properties"]["periods"])[0]
    try:
        warn = [a["properties"]["event"] for a in _get(f"{API}/alerts/active?point={lat},{lon}")["features"]]
    except Exception:  # noqa: BLE001  a forecast without warnings is still useful
        warn = []
    return {"temp": hour["temperature"], "now": hour["shortForecast"], "warnings": sorted(set(warn))[:4],
            "days": [{"name": x["name"], "temp": x["temperature"], "high": x["isDaytime"], "short": x["shortForecast"],
                      "rain": (x.get("probabilityOfPrecipitation") or {}).get("value") or 0} for x in ahead(_get(p["forecast"])["properties"]["periods"])[:14]]}


def current():
    """{on, place, temp, now, warnings, days} or {on, error}. Never raises."""
    s = config.get()
    loc = s["weather_at"]
    if not loc:
        return {"on": False}
    with _lock:
        if _c["loc"] != loc:
            _c.update(loc=loc, data=None, at=0.0, tried=0.0, error="")
        if time.time() - _c["at"] > 1800 and time.time() - _c["tried"] > 120:
            _c["tried"] = time.time()
            try:
                _c.update(data=_build(loc), at=time.time(), error="")
            except urllib.error.HTTPError as e:
                _c["error"] = "There is no forecast for that place. The service covers the United States only." if e.code == 404 else "The weather service is having trouble."
            except Exception:  # noqa: BLE001
                _c["error"] = "The weather service could not be reached."
        if _c["data"] and time.time() - _c["at"] < 6 * 3600:
            return {"on": True, "place": s["weather_place"], **_c["data"]}
        return {"on": True, "error": _c["error"] or "No forecast yet."}


def words():
    w = current()
    if not w["on"]:
        return "No location is set for the weather."
    if "error" in w:
        return w["error"]
    return "\n".join([f"{w['place'] or 'Here'} now: {w['temp']}°F, {w['now']}."] + [f"Warning: {x}." for x in w["warnings"]] +
                     [f"{d['name']}: {d['short']}, {'high' if d['high'] else 'low'} {d['temp']}°F" + (f", {d['rain']}% chance of rain or snow" if d["rain"] >= 20 else "") for d in w["days"]])
