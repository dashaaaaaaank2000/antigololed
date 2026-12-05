"""Получение погоды Open-Meteo + демо-сценарии для защиты проекта."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import requests

from .risk import Weather, surface_temp

CITY = {"name": "Ханты-Мансийск", "lat": 61.0042, "lon": 69.0019}
TZ = timezone(timedelta(hours=5))  # Ханты-Мансийск, UTC+5, без перехода на летнее время
OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
_cache: dict = {"ts": 0.0, "data": None}
CACHE_TTL = 600  # 10 минут


def _now_hour() -> int:
    return datetime.now(TZ).hour


def fetch_real() -> Weather:
    now = time.time()
    if _cache["data"] is not None and now - _cache["ts"] < CACHE_TTL:
        return _cache["data"]

    params = {
        "latitude": CITY["lat"],
        "longitude": CITY["lon"],
        "current": "temperature_2m,relative_humidity_2m,dew_point_2m,precipitation,"
                   "cloud_cover,wind_speed_10m,weather_code",
        "hourly": "temperature_2m,precipitation",
        "past_days": 7,
        "forecast_days": 1,
        "timezone": "Asia/Yekaterinburg",
    }
    try:
        r = requests.get(OPEN_METEO, params=params, timeout=15)
        r.raise_for_status()
        payload = r.json()
        cur = payload["current"]
        # Накопление снега за неделю: осадки при отрицательной температуре.
        snow_mm = 0.0
        hourly = payload.get("hourly") or {}
        for t, p in zip(hourly.get("temperature_2m", []), hourly.get("precipitation", [])):
            if t is not None and p is not None and t <= 0.0:
                snow_mm += float(p)
        snow_cm = min(80.0, round(snow_mm * 0.8, 1))
        w = Weather(
            temperature=float(cur["temperature_2m"]),
            dew_point=float(cur["dew_point_2m"]),
            precipitation=float(cur["precipitation"]),
            cloud_cover=float(cur["cloud_cover"]),
            wind_speed=float(cur["wind_speed_10m"]),
            hour=_now_hour(),
            code=int(cur.get("weather_code", 0)),
            time=str(cur.get("time", "")),
            snow_cm=snow_cm,
        )
        _cache.update(ts=now, data=w)
        return w
    except Exception:
        # Офлайн-фолбэк: типичная для ХМ зимняя погода.
        return Weather(-18.0, -20.0, 0.0, 70.0, 4.0, _now_hour(), 3, "offline-fallback", 18.0)


SCENARIOS = {
    "real": None,
    "freezing_rain": Weather(0.4, -0.2, 1.8, 100.0, 5.0, 8, 67, "demo: ледяной дождь", 12.0),
    "thaw": Weather(2.8, 2.2, 0.8, 85.0, 3.0, 13, 61, "demo: оттепель, таяние и сход снега", 32.0, "thaw"),
    "thaw_freeze": Weather(2.0, 1.0, 0.0, 25.0, 3.0, 22, 3, "demo: оттепель и ночное подмерзание", 25.0),
    "frost": Weather(-24.0, -25.0, 0.6, 100.0, 2.0, 8, 71, "demo: мороз после оттепели, талая вода замёрзла", 30.0),
}


def get_weather(scenario: str = "real") -> Weather:
    if scenario == "real":
        return fetch_real()
    w = SCENARIOS.get(scenario)
    return w if w is not None else fetch_real()


def warning_text(weather: Weather, max_prob: float) -> str:
    if max_prob >= 0.65:
        return "Высокий риск гололёдицы. Гидрометцентр предупреждает об опасных участках до 7 декабря."
    if max_prob >= 0.35:
        return "Предполагаемый риск гололёдицы. Осторожно на спусках, лестницах и переходах."
    return "Риск гололёдицы низкий. Обычная осторожность на переходах и остановках."


def forecast_summary(weather: Weather) -> dict:
    ts = surface_temp(weather.temperature, weather.cloud_cover, weather.wind_speed, weather.hour)
    return {
        "temperature": weather.temperature,
        "dew_point": weather.dew_point,
        "precipitation": weather.precipitation,
        "cloud_cover": weather.cloud_cover,
        "wind_speed": weather.wind_speed,
        "surface_temp": ts,
        "snow_cm": weather.snow_cm,
        "time": weather.time,
    }
