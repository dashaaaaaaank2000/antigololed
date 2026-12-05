# -*- coding: utf-8 -*-
"""Спутниковый слой: снежный покров по Sentinel-2 (NDSI).

Источник — открытый STAC Microsoft Planetary Computer, без ключей.
Берём безоблачную зимнюю сцену над Ханты-Мансийском, считаем NDSI
(Normalized Difference Snow Index) и сохраняем готовый PNG-оверлей,
чтобы карта не зависела от внешнего сервиса в момент показа.

NDSI = (B03 - B11) / (B03 + B11); снег — NDSI > 0.4.
Это площадная оценка (пиксель 10 м), а не отдельная крыша.
"""
from __future__ import annotations

import json
from datetime import date
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)
META = DATA / "satellite.json"
PNG = DATA / "satellite_snow.png"

# Городская рамка для расчёта доли снега: запад, юг, восток, север.
CITY_BBOX = (69.000, 60.980, 69.090, 61.040)
# Рамка оверлея шире города, чтобы у снимка не было видимого обреза в кадре.
OVERLAY_BBOX = (68.930, 60.920, 69.220, 61.080)
BOUNDS = [[OVERLAY_BBOX[1], OVERLAY_BBOX[0]], [OVERLAY_BBOX[3], OVERLAY_BBOX[2]]]
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
DATA_API = "https://planetarycomputer.microsoft.com/api/data/v1/item"
COLLECTION = "sentinel-2-l2a"
SNOW_NDSI = 0.40
SIZE = 1024
STAT_SIZE = 320


def _winter_ranges() -> list[tuple[str, str]]:
    today = date.today()
    start_year = today.year if today.month >= 10 else today.year - 1
    return [
        (f"{start_year}-11-01", f"{start_year + 1}-03-31"),
        (f"{start_year - 1}-11-01", f"{start_year}-03-31"),
    ]


def _search(start: str, end: str) -> list[dict]:
    payload = {
        "collections": [COLLECTION],
        "bbox": list(CITY_BBOX),
        "datetime": f"{start}/{end}",
        "limit": 8,
        "sortby": [{"field": "properties.eo:cloud_cover", "direction": "asc"}],
        "query": {"eo:cloud_cover": {"lt": 18}},
    }
    r = requests.post(STAC, json=payload, timeout=45)
    r.raise_for_status()
    return r.json().get("features", [])


def _ndsi_params(item: str, size: int, colormap: str) -> list[tuple[str, str]]:
    return [
        ("collection", COLLECTION),
        ("item", item),
        ("assets", "B03"),
        ("assets", "B11"),
        ("expression", "(B03-B11)/(B03+B11)"),
        ("asset_as_band", "true"),
        ("rescale", "-1,1"),
        ("colormap_name", colormap),
        ("max_size", str(size)),
        ("height", str(size)),
        ("width", str(size)),
    ]


def _snow_fraction(item: str, size: int = STAT_SIZE) -> float:
    """Доля пикселей города со снегом (NDSI > 0.4) по серой шкале."""
    url = f"{DATA_API}/bbox/{CITY_BBOX[0]},{CITY_BBOX[1]},{CITY_BBOX[2]},{CITY_BBOX[3]}/{size}x{size}.png"
    r = requests.get(url, params=_ndsi_params(item, size, "gray"), timeout=60)
    r.raise_for_status()
    im = Image.open(BytesIO(r.content)).convert("RGBA")
    pixels = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
    valid = [p for p in pixels if p[3] > 0]
    if not valid:
        return 0.0
    # rescale -1..1 -> 0..255; NDSI 0.4 соответствует 179.
    snow = sum(1 for p in valid if p[0] >= 179)
    return round(snow / len(valid), 3)


def _build_overlay(item: str, size: int = SIZE) -> None:
    """Сделать прозрачный оверлей: цвет только там, где NDSI > 0.4."""
    url = f"{DATA_API}/bbox/{OVERLAY_BBOX[0]},{OVERLAY_BBOX[1]},{OVERLAY_BBOX[2]},{OVERLAY_BBOX[3]}/{size}x{size}.png"
    r = requests.get(url, params=_ndsi_params(item, size, "gray"), timeout=90)
    r.raise_for_status()
    src = Image.open(BytesIO(r.content)).convert("RGBA")
    out = Image.new("RGBA", src.size, (0, 0, 0, 0))
    sp, op = src.load(), out.load()
    for y in range(src.height):
        for x in range(src.width):
            value, alpha = sp[x, y][0], sp[x, y][3]
            if not alpha or value < 179:
                continue
            k = min(1.0, (value - 179) / 76.0)
            op[x, y] = (int(184 + 52 * k), int(226 + 20 * k), 255, int(55 + 140 * k))
    out.save(PNG, optimize=True)


def _pick_scene() -> dict | None:
    candidates: list[dict] = []
    seen: set[str] = set()
    for start, end in _winter_ranges():
        try:
            features = _search(start, end)
        except Exception:
            continue
        for f in features:
            fid = f.get("id")
            if not fid or fid in seen:
                continue
            seen.add(fid)
            candidates.append(f)
    if not candidates:
        return None
    # Сначала самые безоблачные; проверяем, есть ли на снимке снег.
    candidates.sort(key=lambda f: (f.get("properties", {}).get("eo:cloud_cover") or 99))
    best = None
    for f in candidates[:8]:
        try:
            frac = _snow_fraction(f["id"])
        except Exception:
            continue
        row = {"feature": f, "snow_fraction": frac}
        if best is None or frac > best["snow_fraction"]:
            best = row
    return best


def build_cache(force: bool = False) -> dict:
    """Собрать (или вернуть готовый) спутниковый слой. Без сети — available=False."""
    if META.exists() and PNG.exists() and not force:
        try:
            return json.loads(META.read_text(encoding="utf-8"))
        except Exception:
            pass
    try:
        picked = _pick_scene()
        if not picked:
            return {"available": False, "note": "Нет подходящих снимков Sentinel-2."}
        feature = picked["feature"]
        item = feature["id"]
        props = feature.get("properties", {})
        iso = (props.get("datetime") or "")[:10]
        _build_overlay(item)
        meta = {
            "available": True,
            "source": "Sentinel-2 L2A · Microsoft Planetary Computer",
            "item": item,
            "iso_date": iso,
            "date": ".".join(reversed(iso.split("-"))) if iso else "",
            "cloud_cover": round(float(props.get("eo:cloud_cover") or 0), 1),
            "snow_fraction": picked["snow_fraction"],
            "bbox": list(OVERLAY_BBOX),
            "city_bbox": list(CITY_BBOX),
            "bounds": BOUNDS,
            "note": "NDSI > 0.4; окрестности города, пиксель 10 м. Это не отдельная крыша.",
        }
        META.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return meta
    except Exception as exc:
        return {"available": False, "note": f"Спутниковый слой недоступен: {exc}"}


def main() -> None:
    meta = build_cache(force=True)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    if meta.get("available"):
        print(f"PNG: {PNG} ({PNG.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
