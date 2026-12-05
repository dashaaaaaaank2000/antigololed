# -*- coding: utf-8 -*-
"""Демонстрационные точки «нужна уборка снега» для сценария «мороз».

Это не данные OSM, а подготовленный набор для показа: где после оттепели
и мороза обычно стоят завалы, наледь у лестниц и нерасчищенные переходы.
Пользовательские отметки приходят отдельно через /api/reports (type=snow).
"""
from __future__ import annotations

from .risk import PEDWAYS, STREETS

COMMENTS = [
    ("Завал у пешеходного перехода", "high"),
    ("Не расчищен тротуар", "high"),
    ("Снег с крыши перекрыл проход", "high"),
    ("Наледь у остановки", "medium"),
    ("Куча снега у парковки", "medium"),
    ("Не пройти к переходу", "high"),
    ("Завал на лестнице", "high"),
    ("Тротуар сужен после уборки", "medium"),
    ("Наледь на спуске", "high"),
    ("Снег у мусорных контейнеров", "medium"),
]


def _midpoint(geom: list, fallback: tuple[float, float]) -> tuple[float, float]:
    if geom:
        point = geom[len(geom) // 2]
        if isinstance(point, (list, tuple)) and len(point) >= 2:
            return float(point[0]), float(point[1])
    return fallback


def build_snow_piles(scenario: str) -> list[dict]:
    if scenario != "frost":
        return []
    pool = [s for s in STREETS if s.get("priority")]
    pool += [s for s in STREETS if not s.get("priority")][::14]
    picks: list[dict] = []
    for i, street in enumerate(pool[:18]):
        lat, lon = _midpoint(street.get("geom") or [], (street["lat"], street["lon"]))
        comment, level = COMMENTS[i % len(COMMENTS)]
        picks.append({
            "id": f"pile-{street['id']}-{i}",
            "street_id": street["id"],
            "name": street["name"],
            "comment": comment,
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "level": level,
        })

    # Добавим лестницы и мостики — там завалы и наледь опаснее всего.
    dangerous = [p for p in PEDWAYS if p.get("steps") or p.get("bridge")]
    for i, ped in enumerate(dangerous[:4]):
        lat, lon = _midpoint(ped.get("geom") or [], (61.0042, 69.0140))
        picks.append({
            "id": f"pile-ped-{ped.get('id')}-{i}",
            "street_id": picks[i % len(picks)]["street_id"] if picks else "",
            "name": "Лестница" if ped.get("steps") else "Мост",
            "comment": "Наледь и снег на ступенях" if ped.get("steps") else "Не расчищен мостик",
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "level": "high",
        })
    return picks
