"""Самопроверка MVP. Запуск: python check.py [base_url]"""
from __future__ import annotations

import base64
import json
import shutil
import sys
from pathlib import Path

import requests
from PIL import Image  # noqa: F401  (проверяем, что зависимость установлена)

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "data" / "reports.json"
ok = 0
fail = 0


def check(name: str, cond: bool, extra: str = "") -> None:
    global ok, fail
    if cond:
        ok += 1
        print(f"  PASS  {name}")
    else:
        fail += 1
        print(f"  FAIL  {name} {extra}")


print(f"Проверка {BASE}\n")

# 1. Страница
r = requests.get(BASE + "/", timeout=15)
check("Главная страница отвечает 200", r.status_code == 200, r.status_code)
check("HTML содержит название", "АнтиГололёд" in r.text)
check("HTML ссылается на Leaflet", "leaflet" in r.text.lower())
check("HTML содержит слой переходов", "Переходы" in r.text)

# 2. Улицы: теперь весь город из OpenStreetMap
r = requests.get(BASE + "/api/streets", timeout=15)
data = r.json()
check("API улиц отвечает 200", r.status_code == 200)
check("Улиц города >= 150", len(data.get("streets", [])) >= 150, len(data.get("streets", [])))
ids = {s["id"] for s in data["streets"]}
check("Приоритетные улицы распознаны", sum(1 for s in data["streets"] if s.get("priority")) >= 4)
check("У улиц есть геометрия", any(len(s.get("geom", [])) > 1 for s in data["streets"]))
street_id = data["streets"][0]["id"]

# 2b. Крыши: снег и риск схода
r = requests.get(BASE + "/api/roofs?scenario=real", timeout=60)
rf = r.json()
check("API крыш отвечает 200", r.status_code == 200)
check("Крыш >= 12000 (весь город)", len(rf.get("roofs", [])) >= 12000, len(rf.get("roofs", [])))
check("В ответе есть счётчик крыш", rf.get("count") == len(rf.get("roofs", [])))
check("Есть средний слой снега", rf.get("snow_cm", 0) >= 0)
check("У крыш есть вероятность схода", all(0 <= x["shed"] <= 1 for x in rf["roofs"][:50]))
check("Сводка по крышам", "max_shed" in rf.get("summary", {}))

# 2c. Пешеходные пути: переходы, лестницы, мосты
r = requests.get(BASE + "/api/pedways?scenario=real&role=pedestrian", timeout=30)
pd = r.json()
check("API пешеходных путей отвечает 200", r.status_code == 200)
check("Пешеходных путей >= 1000", len(pd.get("pedways", [])) >= 1000, len(pd.get("pedways", [])))
check("Лестницы найдены", pd.get("steps", 0) >= 30, pd.get("steps"))
check("Мосты найдены", pd.get("bridges", 0) >= 20, pd.get("bridges"))
check("У путей есть риск наледи", all(0 <= x["probability"] <= 1 for x in pd["pedways"][:50]))
check("У путей есть геометрия", any(len(x.get("geom", [])) > 1 for x in pd["pedways"][:50]))

# 2d. Демо «мороз»: лопаты там, где нужна уборка снега
r = requests.get(BASE + "/api/snowpiles?scenario=frost", timeout=20)
sp = r.json()
check("Демо «мороз»: завалы снега", r.status_code == 200 and sp.get("count", 0) >= 10, sp.get("count"))
check("Завалы только в демо «мороз»",
      requests.get(BASE + "/api/snowpiles?scenario=real", timeout=20).json().get("count") == 0)

# 3. Сценарии риска
expect = {"freezing_rain": "high", "thaw_freeze": "high", "frost": "high"}
for sc, lvl in expect.items():
    r = requests.get(f"{BASE}/api/risk?scenario={sc}&role=pedestrian", timeout=20)
    j = r.json()
    check(f"Сценарий {sc}: 200", r.status_code == 200)
    check(f"Сценарий {sc}: уровень {lvl}", j["zones"][0]["level"] == lvl, j["zones"][0]["level"])
    check(f"Сценарий {sc}: есть совет", bool(j["zones"][0]["advice"]))
    check(f"Сценарий {sc}: улицы города", len(j["zones"]) >= 80, len(j["zones"]))

# 4. Роль меняет рекомендации
p = requests.get(f"{BASE}/api/risk?scenario=freezing_rain&role=pedestrian", timeout=20).json()
d = requests.get(f"{BASE}/api/risk?scenario=freezing_rain&role=driver", timeout=20).json()
check("Роль «водитель» меняет текст", p["zones"][0]["advice"] != d["zones"][0]["advice"])

# 5. Отметка + фото
backup = None
if REPORTS.exists():
    backup = REPORTS.read_text(encoding="utf-8")
try:
    png = base64.b64encode(bytes.fromhex(
        "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
        "0000000d49444154789c6360000002000100ffff03000006000557bfabd40000000049454e44ae426082"
    )).decode()
    r = requests.post(BASE + "/api/reports", timeout=20, json={
        "street_id": street_id, "type": "ice", "comment": "check", "photo": "data:image/png;base64," + png,
    })
    check("Создание отметки 201", r.status_code == 201, r.text[:120])
    rec = r.json().get("report", {})
    check("Отметка сохранила фото", bool(rec.get("photo")))
    if rec.get("photo"):
        ph = requests.get(BASE + rec["photo"], timeout=15)
        check("Фото доступно по ссылке", ph.status_code == 200, ph.status_code)

    j = requests.get(f"{BASE}/api/risk?scenario=real&role=pedestrian", timeout=20).json()
    zone = next(z for z in j["zones"] if z["id"] == street_id)
    check("Подтверждение поднимает участок", zone["status"] == "confirmed" and zone["probability"] >= 0.85, zone)
finally:
    if backup is not None:
        REPORTS.write_text(backup, encoding="utf-8")
    elif REPORTS.exists():
        REPORTS.unlink()

print(f"\nИтог: {ok} PASS, {fail} FAIL")
sys.exit(1 if fail else 0)
