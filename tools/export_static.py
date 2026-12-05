# -*- coding: utf-8 -*-
"""Собрать статическую демо-версию для GitHub Pages в папку docs/.

GitHub Pages не умеет запускать Python, поэтому все ответы API
заранее сохраняются в docs/api/*.json, а index.html переключается
в режим AG_STATIC (отметки жителей хранятся в localStorage).
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import app.main as m
from app.satellite import PNG as SAT_PNG, build_cache as build_satellite
from app.snowpiles import build_snow_piles
from app.weather import SCENARIOS

DOCS = BASE / "docs"
API = DOCS / "api"
ROLES = ("pedestrian", "driver")

# Демо должна стартовать без тестовых отметок и фотографий.
m.REPORTS = DOCS / "_no_reports.json"


def dump(path: Path, obj) -> None:
    path.write_text(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"  {path.relative_to(DOCS)}: {path.stat().st_size / 1e6:.2f} MB")


def main() -> None:
    if API.exists():
        shutil.rmtree(API)
    API.mkdir(parents=True)

    print("Экспорт API:")
    dump(API / "streets.json", m.streets())
    for sc in SCENARIOS:
        for role in ROLES:
            dump(API / f"risk_{sc}_{role}.json", m.risk(sc, role))
        dump(API / f"roofs_{sc}.json", m.roofs(sc))
        for role in ROLES:
            dump(API / f"pedways_{sc}_{role}.json", m.pedways(sc, role))
        dump(API / f"snowpiles_{sc}.json", {
            "scenario": sc, "count": len(build_snow_piles(sc)),
            "snowpiles": build_snow_piles(sc),
        })

    sat = dict(build_satellite())
    if sat.get("available") and SAT_PNG.exists():
        shutil.copy2(SAT_PNG, API / "satellite_snow.png")
        sat["image_url"] = "api/satellite_snow.png"
    dump(API / "satellite.json", sat)

    html = (BASE / "static" / "index.html").read_text(encoding="utf-8")
    marker = '<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>'
    if marker not in html:
        raise SystemExit("Не найден тег Leaflet в static/index.html")
    html = html.replace(marker, marker + "\n<script>window.AG_STATIC=true;</script>", 1)
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")

    total = sum(p.stat().st_size for p in DOCS.rglob("*") if p.is_file())
    print(f"\nГотово: {DOCS} · {total / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
