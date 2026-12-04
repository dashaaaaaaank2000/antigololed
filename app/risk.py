"""Модель оценки риска гололёдицы и схода снега с крыш.

Основа: упрощённый тепловой баланс поверхности + логистические модели.
Улицы и здания загружаются из OpenStreetMap (data/osm_*.json).
"""
from __future__ import annotations

import json
import math
import zlib
from dataclasses import dataclass, asdict
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

# Приоритетные улицы из сообщений о противогололёдной обработке.
PRIORITY = {
    "Улица Ленина": ("lenina", 1.00, "Тротуары, переходы, остановки"),
    "Улица Гагарина": ("gagarina", 1.10, "Перекрёстки, спуски"),
    "Улица Чехова": ("chehova", 1.00, "Тротуары, дорожные переходы"),
    "Улица Мира": ("mira", 0.95, "Пешеходные зоны"),
    "Улица Конева": ("koneva", 1.05, "Перекрёстки, тротуары"),
    "Береговая зона": ("beregovaya", 1.15, "Спуски и лестницы"),
    "Улица Свободы": ("svobody", 1.00, "Переходы и остановки"),
}

CHECK_BY_KIND = {
    "pedestrian": "Пешеходные зоны, переходы",
    "primary": "Проезжая часть, переходы, остановки",
    "secondary": "Проезжая часть, переходы",
    "tertiary": "Проезжая часть, тротуары",
    "residential": "Тротуары, дворовые проезды",
    "living_street": "Дворовая зона, тротуары",
    "unclassified": "Проезжая часть, тротуары",
}


def _load(name: str) -> list[dict]:
    p = DATA / name
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []


def _midpoint(geom: list) -> tuple[float, float]:
    if not geom:
        return 61.0042, 69.0019
    if len(geom) == 1:
        return geom[0][0], geom[0][1]
    i = len(geom) // 2
    return geom[i][0], geom[i][1]


def _street_id(name: str) -> str:
    slug = "".join(ch.lower() if ch.isalnum() else "_" for ch in name)
    return f"{slug[:28]}_{zlib.crc32(name.encode('utf-8')) % 1000:03d}"


PRIORITY_BY_LOWER = {k.lower(): v for k, v in PRIORITY.items()}


def _build_streets() -> list[dict]:
    raw = _load("osm_streets.json")
    streets = []
    for s in raw:
        name = s.get("name", "").strip()
        if not name:
            continue
        lat, lon = _midpoint(s.get("geom", []))
        prio = PRIORITY_BY_LOWER.get(name.lower())
        if prio:
            sid, coef, check = prio
            priority = True
        else:
            sid = _street_id(name)
            seed = zlib.crc32(name.encode("utf-8"))
            coef = 0.90 + (seed % 25) / 100.0
            if s.get("kind") == "primary":
                coef += 0.05
            elif s.get("kind") == "pedestrian":
                coef -= 0.05
            check = CHECK_BY_KIND.get(s.get("kind", ""), "Тротуары и проезжая часть")
            priority = False
        streets.append({
            "id": sid, "name": name, "kind": s.get("kind", ""),
            "geom": s.get("geom", []), "segments": s.get("segments") or [s.get("geom", [])],
            "lat": lat, "lon": lon,
            "coef": round(coef, 2), "check": check, "priority": priority,
        })

    if not streets:  # офлайн-фолбэк
        fallback = [
            ("lenina", "Улица Ленина", 61.0045, 69.0140, 1.00, "Тротуары, переходы, остановки"),
            ("gagarina", "Улица Гагарина", 61.0005, 69.0260, 1.10, "Перекрёстки, спуски"),
            ("chehova", "Улица Чехова", 61.0020, 69.0180, 1.00, "Тротуары, дорожные переходы"),
            ("mira", "Улица Мира", 61.0060, 69.0200, 0.95, "Пешеходные зоны"),
            ("koneva", "Улица Конева", 60.9950, 69.0300, 1.05, "Перекрёстки, тротуары"),
            ("beregovaya", "Береговая зона", 61.0090, 69.0050, 1.15, "Спуски и лестницы"),
            ("svobody", "Улица Свободы", 61.0010, 69.0220, 1.00, "Переходы и остановки"),
        ]
        for sid, name, lat, lon, coef, check in fallback:
            streets.append({"id": sid, "name": name, "kind": "residential", "geom": [],
                            "lat": lat, "lon": lon, "coef": coef, "check": check, "priority": True})
    return streets


STREETS = _build_streets()
BUILDINGS = _load("osm_buildings.json")
PEDWAYS = _load("osm_pedways.json")

FLAT_KINDS = {"garages", "garage", "shed", "roof", "commercial", "industrial", "warehouse", "kiosk"}
PED_COEF = {"steps": 1.30, "bridge": 1.22, "pedestrian": 0.92, "cycleway": 0.88, "path": 1.02, "footway": 1.00}


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def solar_factor(hour: int) -> float:
    if 6 <= hour <= 18:
        return math.sin(math.pi * (hour - 6) / 12)
    return 0.0


def surface_temp(T: float, cloud: float, wind: float, hour: int) -> float:
    solar = solar_factor(hour)
    rad_cool = 2.5 * (1 - cloud / 100.0) * (1 - solar)
    sun_warm = 3.0 * solar * (1 - cloud / 100.0)
    wind_mix = 0.15 * max(0.0, wind - 2.0) / 10.0
    return T - rad_cool + sun_warm + wind_mix


def _freeze_factor(Ts: float) -> float:
    return sigmoid((0.8 - Ts) / 1.2)


def ice_probability(T: float, Td: float, precip: float, cloud: float,
                    wind: float, hour: int, street_coef: float = 1.0) -> tuple[float, float]:
    Ts = surface_temp(T, cloud, wind, hour)
    freeze = _freeze_factor(Ts)
    dew_gap = T - Td
    moisture = clamp(1.0 - dew_gap / 4.0, 0.0, 1.0)
    wet = clamp(moisture * 0.7 + min(precip, 2.0) / 2.0 * 0.8, 0.0, 1.0)

    z = -2.4 + 3.1 * freeze + 2.0 * wet
    if Ts <= 0.5 and T > 0.5:
        z += 1.2
    if T < -12 and precip < 0.2:
        z -= 2.2

    p = clamp(sigmoid(z) * street_coef, 0.0, 0.99)
    return round(p, 3), round(Ts, 1)


def level_of(p: float) -> str:
    if p >= 0.65:
        return "high"
    if p >= 0.35:
        return "medium"
    return "low"


def advice(level: str, role: str) -> str:
    if role == "driver":
        if level == "high":
            return "Высокий риск наледи: снизьте скорость, увеличьте дистанцию, избегайте резких торможений."
        if level == "medium":
            return "Возможна наледь на спусках и мостах: держите дистанцию и плавно тормозите."
        return "Риск низкий, но утром возможны локальные участки льда."
    if level == "high":
        return "Высокий риск наледи: наденьте нескользящую обувь, держитесь за поручни, избегайте спусков и лестниц."
    if level == "medium":
        return "Возможна наледь: выбирайте обработанные тротуары, смотрите под ноги на переходах."
    return "Риск низкий: обычная осторожность на переходах и остановках."


def roof_shed_probability(Ts: float, snow_cm: float, solar: float,
                          height_m: float, flat: bool) -> float:
    """Вероятность схода снега/льда с крыши."""
    if snow_cm < 2:
        return 0.02
    melt = sigmoid((Ts + 1.0) / 1.5)          # прогрев и таяние
    load = clamp(snow_cm / 40.0, 0.0, 1.4)
    z = -3.2 + 2.4 * melt + 1.8 * load + 1.0 * solar + (0.2 if height_m > 20 else 0.0)
    p = sigmoid(z) * clamp(snow_cm / 6.0, 0.0, 1.0)
    if flat:
        p *= 0.35                              # с плоской кровли сходит реже
    return round(clamp(p, 0.0, 0.99), 3)


@dataclass
class Weather:
    temperature: float
    dew_point: float
    precipitation: float
    cloud_cover: float
    wind_speed: float
    hour: int
    code: int = 0
    time: str = ""
    snow_cm: float = 0.0
    mode: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


def build_zones(weather: Weather, role: str, reports: list[dict] | None = None) -> list[dict]:
    reports = reports or []
    confirmed = {r["street_id"] for r in reports if r.get("type") == "ice"}
    cleaned = {r["street_id"] for r in reports if r.get("type") == "cleaned"}

    zones = []
    for s in STREETS:
        coef = s["coef"]
        if s["id"] in cleaned:
            coef *= 0.6
        p, ts = ice_probability(
            weather.temperature, weather.dew_point, weather.precipitation,
            weather.cloud_cover, weather.wind_speed, weather.hour, coef,
        )
        # При оттепели талая вода замерзает в тени: на спусках у реки,
        # на мостах и в плохо проветриваемых дворах риск остаётся высоким.
        if weather.mode == "thaw":
            if s.get("priority") and (coef >= 1.05 or "спуск" in s["check"].lower()):
                p = min(0.99, p * 1.62)
            elif coef >= 1.12:
                p = min(0.99, p * 1.55)
            elif "дворовые" in s["check"].lower():
                p = min(0.99, p * 1.15)
        if s["id"] in cleaned:
            p = min(p, 0.34)
        if s["id"] in confirmed:
            p = max(p, 0.85)
        lvl = level_of(p)
        zones.append({
            "id": s["id"], "name": s["name"], "kind": s.get("kind", ""),
            "check": s["check"], "geom": s.get("geom", []),
            "segments": s.get("segments") or [s.get("geom", [])],
            "lat": s["lat"], "lon": s["lon"], "priority": s.get("priority", False),
            "probability": p, "surface_temp": ts, "level": lvl,
            "status": "confirmed" if s["id"] in confirmed else ("cleaned" if s["id"] in cleaned else "forecast"),
            "advice": advice(lvl, role),
        })
    return sorted(zones, key=lambda z: (not z["priority"], -z["probability"]))


def build_roofs(weather: Weather) -> list[dict]:
    """Снег на крышах и риск схода для зданий из OSM."""
    solar = solar_factor(weather.hour)
    ts = surface_temp(weather.temperature, weather.cloud_cover, weather.wind_speed, weather.hour)
    roofs = []
    for b in BUILDINGS:
        geom = b.get("geom") or []
        if len(geom) < 3:
            continue
        seed = zlib.crc32(str(b.get("id") or geom[0]).encode("utf-8"))
        levels = b.get("levels")
        height = float(levels) * 3.0 if levels else 8.0 + seed % 24
        roof = str(b.get("roof") or "").lower()
        flat = roof == "flat" if roof else (b.get("kind") in FLAT_KINDS or seed % 7 == 0)
        local_snow = round(max(0.0, weather.snow_cm * (0.85 + (seed % 30) / 100.0)), 1)
        shed = roof_shed_probability(ts, local_snow, solar, height, flat)
        roofs.append({
            "id": b.get("id"),
            "geom": geom,
            "area": b.get("area"),
            "levels": levels,
            "name": b.get("name", ""),
            "addr": b.get("addr", ""),
            "height": round(height, 1),
            "flat": flat,
            "snow_cm": local_snow,
            "shed": shed,
            "level": level_of(shed),
        })
    return roofs


def build_pedways(weather: Weather, role: str) -> list[dict]:
    """Риск наледи на пешеходных путях, лестницах и мостах."""
    items = []
    for p in PEDWAYS:
        geom = p.get("geom") or []
        if len(geom) < 2:
            continue
        kind = p.get("kind", "")
        if p.get("steps"):
            coef = PED_COEF["steps"]
        elif p.get("bridge"):
            coef = PED_COEF["bridge"]
        else:
            coef = PED_COEF.get(kind, 1.0)
        prob, ts = ice_probability(
            weather.temperature, weather.dew_point, weather.precipitation,
            weather.cloud_cover, weather.wind_speed, weather.hour, coef,
        )
        # В оттепель на ступенях и мостиках вода замерзает быстрее открытых тротуаров,
        # а часть тротуаров в тени домов остаётся обледенелой.
        if weather.mode == "thaw":
            if p.get("steps") or p.get("bridge"):
                prob = min(0.99, prob * 1.45)
            elif zlib.crc32(str(p.get("id")).encode("utf-8")) % 7 == 0:
                prob = min(0.99, prob * 1.48)
        lvl = level_of(prob)
        items.append({
            "id": p.get("id"),
            "kind": kind,
            "name": p.get("name", ""),
            "bridge": bool(p.get("bridge")),
            "steps": bool(p.get("steps")),
            "geom": geom,
            "probability": prob,
            "surface_temp": ts,
            "level": lvl,
            "advice": advice(lvl, role),
        })
    return sorted(items, key=lambda x: (not (x["steps"] or x["bridge"]), -x["probability"]))


def snow_summary(roofs: list[dict]) -> dict:
    if not roofs:
        return {"avg_cm": 0, "max_shed": 0, "high_count": 0}
    return {
        "avg_cm": round(sum(r["snow_cm"] for r in roofs) / len(roofs), 1),
        "max_shed": max(r["shed"] for r in roofs),
        "high_count": sum(1 for r in roofs if r["level"] == "high"),
    }
