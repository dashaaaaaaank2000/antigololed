"""АнтиГололёд — MVP API + веб-карта.

Запуск:  python -m uvicorn app.main:app --reload --port 8000
Открыть: http://127.0.0.1:8000
"""
from __future__ import annotations

import base64
import json
import re
import time
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .photo_check import analyze_photo
from .risk import (STREETS, build_pedways, build_roofs, build_zones, level_of,
                   snow_summary)
from .satellite import PNG as SATELLITE_PNG, build_cache as satellite_cache
from .snowpiles import build_snow_piles
from .weather import CITY, TZ, forecast_summary, get_weather, warning_text

BASE = Path(__file__).resolve().parent.parent
STATIC = BASE / "static"
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)
REPORTS = DATA / "reports.json"

app = FastAPI(title="АнтиГололёд — Ханты-Мансийск", version="1.0.0")
app.add_middleware(GZipMiddleware, minimum_size=1200)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class ReportIn(BaseModel):
    street_id: str
    type: str = Field(pattern="^(ice|cleaned|snow)$")
    comment: str = Field(default="", max_length=300)
    photo: str | None = None  # data:image/...;base64,....
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    analysis: dict | None = None  # результат проверки фото на клиенте


def _load_reports() -> list[dict]:
    if not REPORTS.exists():
        return []
    try:
        return json.loads(REPORTS.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_reports(items: list[dict]) -> None:
    REPORTS.write_text(json.dumps(items[-500:], ensure_ascii=False, indent=2), encoding="utf-8")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/streets")
def streets():
    return {"city": CITY, "streets": STREETS}


@app.get("/api/risk")
def risk(scenario: str = "real", role: str = "pedestrian"):
    if role not in ("pedestrian", "driver"):
        role = "pedestrian"
    weather = get_weather(scenario)
    reports = _load_reports()
    zones = build_zones(weather, role, reports)
    max_p = max((z["probability"] for z in zones), default=0.0)
    return {
        "city": CITY,
        "generated_at": datetime.now(TZ).strftime("%d.%m.%Y %H:%M"),
        "scenario": scenario,
        "role": role,
        "warning": warning_text(weather, max_p),
        "max_probability": max_p,
        "weather": forecast_summary(weather),
        "zones": zones,
        "reports_count": len(reports),
    }


@app.get("/api/reports")
def reports():
    return {"reports": _load_reports()}


@app.get("/api/roofs")
def roofs(scenario: str = "real"):
    weather = get_weather(scenario)
    items = build_roofs(weather)
    return {
        "scenario": scenario,
        "snow_cm": weather.snow_cm,
        "count": len(items),
        "summary": snow_summary(items),
        "roofs": items,
    }


@app.get("/api/pedways")
def pedways(scenario: str = "real", role: str = "pedestrian"):
    if role not in ("pedestrian", "driver"):
        role = "pedestrian"
    weather = get_weather(scenario)
    items = build_pedways(weather, role)
    return {
        "scenario": scenario,
        "count": len(items),
        "steps": sum(1 for x in items if x["steps"]),
        "bridges": sum(1 for x in items if x["bridge"]),
        "max_probability": max((x["probability"] for x in items), default=0.0),
        "pedways": items,
    }


@app.get("/api/snowpiles")
def snowpiles(scenario: str = "real"):
    items = build_snow_piles(scenario)
    return {"scenario": scenario, "count": len(items), "snowpiles": items}


@app.get("/api/satellite")
def satellite():
    meta = dict(satellite_cache())
    if meta.get("available"):
        meta["image_url"] = "/api/satellite/image"
    return meta


@app.get("/api/satellite/image")
def satellite_image():
    if not SATELLITE_PNG.exists():
        raise HTTPException(status_code=404, detail="satellite image is not built")
    return FileResponse(SATELLITE_PNG, media_type="image/png")


@app.post("/api/reports")
def add_report(item: ReportIn):
    if item.street_id not in {s["id"] for s in STREETS}:
        raise HTTPException(status_code=400, detail="unknown street_id")

    photo_path = None
    analysis = item.analysis
    if item.photo:
        m = re.match(r"^data:image/(png|jpe?g|webp);base64,(.+)$", item.photo, re.S)
        if not m:
            raise HTTPException(status_code=400, detail="bad photo format")
        raw = base64.b64decode(m.group(2), validate=False)
        if len(raw) > 4 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="photo too large (max 4 MB)")
        ext = "jpg" if m.group(1) in ("jpeg", "jpg") else m.group(1)
        name = f"{int(time.time())}_{uuid.uuid4().hex[:8]}.{ext}"
        (DATA / "photos").mkdir(exist_ok=True)
        (DATA / "photos" / name).write_bytes(raw)
        photo_path = f"/photos/{name}"
        # Проверяем фото на сервере, не доверяя только клиентской оценке.
        analysis = analyze_photo(raw)

    rec = {
        "id": uuid.uuid4().hex[:10],
        "street_id": item.street_id,
        "type": item.type,
        "comment": item.comment.strip(),
        "photo": photo_path,
        "analysis": analysis,
        "lat": item.lat,
        "lon": item.lon,
        "created_at": datetime.now(TZ).strftime("%d.%m.%Y %H:%M"),
    }
    items = _load_reports()
    items.append(rec)
    _save_reports(items)
    return JSONResponse({"ok": True, "report": rec}, status_code=201)


@app.get("/api/level")
def level(p: float):
    return {"level": level_of(p)}


app.mount("/photos", StaticFiles(directory=DATA / "photos", check_dir=False), name="photos")
