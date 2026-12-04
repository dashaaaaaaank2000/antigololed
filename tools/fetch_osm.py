"""Сбор улиц и зданий Ханты-Мансийска из OpenStreetMap через основной API.

Overpass в этой сети недоступен, поэтому качаем маленькие тайлы /api/0.6/map.
Запуск: python tools\fetch_osm.py
Результат: data/osm_streets.json, data/osm_buildings.json
"""
from __future__ import annotations

import json
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
UA = {"User-Agent": "Antigololed/1.0 (student project)"}

# Прямоугольник города Ханты-Мансийска (включая Самарово и окраины)
LAT0, LAT1 = 60.955, 61.060
LON0, LON1 = 68.930, 69.120
STEP = 0.020

HIGHWAYS = {"primary", "secondary", "tertiary", "residential",
            "living_street", "pedestrian", "unclassified"}


def tiles():
    lat = LAT0
    while lat < LAT1:
        lon = LON0
        while lon < LON1:
            yield lat, lon, min(lat + STEP, LAT1), min(lon + STEP, LON1)
            lon += STEP
        lat += STEP


def main() -> None:
    nodes: dict[str, tuple[float, float]] = {}
    ways: dict[str, dict] = {}

    for i, (a, b, c, d) in enumerate(tiles(), 1):
        bbox = f"{b},{a},{d},{c}"
        try:
            r = requests.get("https://api.openstreetmap.org/api/0.6/map",
                             params={"bbox": bbox}, headers=UA, timeout=120)
            if r.status_code != 200:
                print(f"tile {i}: HTTP {r.status_code}")
                continue
            root = ET.fromstring(r.content)
            for n in root.findall("node"):
                nodes[n.get("id")] = (float(n.get("lat")), float(n.get("lon")))
            for w in root.findall("way"):
                wid = w.get("id")
                if wid in ways:
                    continue
                tags = {t.get("k"): t.get("v") for t in w.findall("tag")}
                if "highway" not in tags and "building" not in tags:
                    continue
                nds = [nd.get("ref") for nd in w.findall("nd")]
                ways[wid] = {"tags": tags, "nds": nds}
            print(f"tile {i}: ok, ways={len(ways)}, nodes={len(nodes)}")
        except Exception as e:
            print(f"tile {i}: error {e}")
        time.sleep(0.7)

    streets = []
    buildings = []
    by_name: dict[str, dict] = {}
    for w in ways.values():
        tags = w["tags"]
        pts = [nodes[ref] for ref in w["nds"] if ref in nodes]
        if len(pts) < 2:
            continue
        if tags.get("highway") in HIGHWAYS and tags.get("name"):
            geom = [[round(la, 5), round(lo, 5)] for la, lo in pts[::max(1, len(pts) // 8)]]
            if len(geom) < 2:
                geom = [[round(pts[0][0], 5), round(pts[0][1], 5)],
                        [round(pts[-1][0], 5), round(pts[-1][1], 5)]]
            name = tags["name"]
            entry = by_name.get(name)
            if entry is None:
                entry = {"name": name, "kind": tags["highway"], "geom": geom, "segments": []}
                by_name[name] = entry
            entry["segments"].append(geom)
            # geom — самый длинный сегмент (для списка и центра)
            if len(geom) > len(entry["geom"]):
                entry["geom"] = geom
                entry["kind"] = tags["highway"]
        elif "building" in tags and len(pts) >= 4:
            geom = [[round(la, 5), round(lo, 5)] for la, lo in pts[::max(1, len(pts) // 10)]]
            if len(geom) >= 3:
                buildings.append({
                    "kind": tags.get("building", "yes"),
                    "levels": tags.get("building:levels", ""),
                    "geom": geom,
                })

    # Все улицы по имени, со всеми сегментами
    streets = sorted(by_name.values(), key=lambda x: x["name"])

    # Здания: равномерно по площади, чтобы покрыть весь город
    buildings.sort(key=lambda b: (b["geom"][0][0], b["geom"][0][1]))
    if len(buildings) > 900:
        step = len(buildings) / 900
        buildings = [buildings[int(i * step)] for i in range(900)]

    (DATA / "osm_streets.json").write_text(json.dumps(streets, ensure_ascii=False), encoding="utf-8")
    (DATA / "osm_buildings.json").write_text(json.dumps(buildings, ensure_ascii=False), encoding="utf-8")
    print("ИТОГО улиц:", len(streets), "зданий:", len(buildings))


if __name__ == "__main__":
    main()
