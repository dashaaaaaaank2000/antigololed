# -*- coding: utf-8 -*-
"""Convert the full OSM extract from the user's khm-map project into
antigololed data files: all buildings (with levels/roof tags) and
pedestrian/step/bridge ways. Streets stay as-is (187 named streets).
"""
import json, math, sys
from pathlib import Path

SRC = Path(r"C:\Users\ank_192_123\AppData\Local\Temp\opencode\osm_merged.json")
OUT = Path(r"C:\Users\ank_192_123\OneDrive\Рабочий стол\antigololed\data")

d = json.loads(SRC.read_text(encoding="utf-8"))
NODES, WAYS, RELS = d["nodes"], d["ways"], d["relations"]
PED = {"footway", "path", "pedestrian", "steps", "cycleway"}

def pts_of(w):
    out = []
    for nid in w["nds"]:
        n = NODES.get(nid)
        if n:
            out.append([round(n["lat"], 5), round(n["lon"], 5)])
    return out

def area_m2(pts):
    if len(pts) < 3:
        return 0.0
    lat0 = sum(p[0] for p in pts) / len(pts)
    mx = 111320 * math.cos(math.radians(lat0))
    my = 110540
    s = 0.0
    for i in range(len(pts)):
        y1, x1 = pts[i]
        y2, x2 = pts[(i + 1) % len(pts)]
        s += (x1 * mx) * (y2 * my) - (x2 * mx) * (y1 * my)
    return abs(s) / 2

def centroid(pts):
    return round(sum(p[0] for p in pts) / len(pts), 6), round(sum(p[1] for p in pts) / len(pts), 6)

def simplify(pts, maxn=16):
    if len(pts) <= maxn:
        return pts
    step = (len(pts) - 1) / (maxn - 1)
    idx = sorted({int(round(i * step)) for i in range(maxn)})
    return [pts[i] for i in idx]

buildings, peds, steps, bridges = [], [], [], []
for wid, w in WAYS.items():
    t = w.get("tags", {})
    pts = pts_of(w)
    if len(pts) < 2:
        continue
    if "building" in t and t.get("building") != "no" and len(pts) >= 3:
        lv = t.get("building:levels", "")
        try:
            lv_n = int(float(lv))
        except Exception:
            lv_n = None
        a = area_m2(pts)
        if a < 12:
            continue
        buildings.append({
            "id": wid,
            "kind": t.get("building", "yes"),
            "levels": lv_n,
            "area": int(round(a)),
            "roof": t.get("roof:shape", ""),
            "roof_mat": t.get("roof:material", ""),
            "name": t.get("name", ""),
            "addr": (t.get("addr:street", "") + " " + t.get("addr:housenumber", "")).strip(),
            "lat": centroid(pts)[0],
            "lon": centroid(pts)[1],
            "geom": simplify(pts, 24),
        })
    hwy = t.get("highway", "")
    if hwy in PED or (t.get("bridge") and t.get("bridge") != "no"):
        entry = {
            "id": wid,
            "kind": hwy or "bridge",
            "name": t.get("name", ""),
            "bridge": bool(t.get("bridge") and t.get("bridge") != "no"),
            "steps": hwy == "steps",
            "geom": simplify(pts, 20),
        }
        peds.append(entry)
        if entry["steps"]:
            steps.append(entry)
        if entry["bridge"]:
            bridges.append(entry)

def dump(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(name, len(obj), "bytes", p.stat().st_size)

dump("osm_buildings.json", buildings)
dump("osm_pedways.json", peds)
print("steps", len(steps), "bridges", len(bridges))
print("buildings with levels", sum(1 for b in buildings if b["levels"]), "with roof shape", sum(1 for b in buildings if b["roof"]))
