"""MAX-бот «АнтиГололёд».

Запуск (из корня проекта):
    set MAX_BOT_TOKEN=ваш_токен
    python bot/max_bot.py

Токен выдаётся в MAX для бизнеса: «Чат-боты» → «Настройки».
API: platform-api2.max.ru, заголовок Authorization: <token>.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from app.risk import build_zones, level_of  # noqa: E402
from app.weather import TZ, get_weather, forecast_summary  # noqa: E402

API = "https://platform-api2.max.ru"
TOKEN = os.environ.get("MAX_BOT_TOKEN", "").strip()
STATE_FILE = BASE / "data" / "bot_users.json"
STATE_FILE.parent.mkdir(exist_ok=True)

ROLES = {"1": "pedestrian", "2": "driver"}
ROLE_RU = {"pedestrian": "пешеход", "driver": "водитель"}
LEVEL_RU = {"high": "высокий", "medium": "средний", "low": "низкий"}


def api(method: str, path: str, **kwargs):
    headers = {"Authorization": TOKEN}
    r = requests.request(method, API + path, headers=headers, timeout=60, **kwargs)
    r.raise_for_status()
    try:
        return r.json()
    except Exception:
        return {"raw": r.text}


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def send(chat_id: int | str, text: str) -> None:
    try:
        api("POST", "/messages", params={"chat_id": chat_id}, json={"text": text})
    except Exception as e:
        print("send error:", e)


HELP = (
    "❄ АнтиГололёд — прогноз наледи.\n\n"
    "Я предупреждаю об опасных участках и присылаю сводку в выбранное время.\n\n"
    "Выберите, кто вы:\n"
    "1 — пешеход\n"
    "2 — водитель\n\n"
    "Потом укажите время утренней сводки, например: 07:30\n"
    "Команды: /role, /time 07:30, /forecast, /stop"
)


def forecast_text(role: str = "pedestrian") -> str:
    w = get_weather("real")
    zones = build_zones(w, role)
    top = zones[0]
    max_p = top["probability"]
    lvl = level_of(max_p)
    lines = [
        f"❄ АнтиГололёд · {datetime.now(TZ):%d.%m %H:%M}",
        f"Воздух {w.temperature:.1f}°C, покрытие ≈ {top['surface_temp']:.1f}°C, осадки {w.precipitation:.1f} мм",
        "",
        f"Максимальный риск: {LEVEL_RU[lvl]} ({round(max_p*100)}%)",
        f"Опаснее всего: {top['name']} — {top['check'].lower()}",
        "",
        top["advice"],
        "",
        "Данные: Open-Meteo + предупреждение Гидрометцентра.",
    ]
    return "\n".join(lines)


def handle_update(upd: dict, state: dict) -> None:
    msg = upd.get("message") or {}
    chat_id = (msg.get("recipient") or {}).get("chat_id")
    text = ((msg.get("body") or {}).get("text") or "").strip()
    if not chat_id or not text:
        return

    key = str(chat_id)
    user = state.setdefault(key, {"role": "pedestrian", "time": "07:30", "alerts": True, "last_alert": 0})

    if text.startswith("/start"):
        send(chat_id, HELP)
        return
    if text in ROLES:
        user["role"] = ROLES[text]
        send(chat_id, f"Готово: роль — {ROLE_RU[user['role']]}. Теперь пришлите время сводки, например 07:30.")
        save_state(state)
        return
    if text.startswith("/role"):
        send(chat_id, "Кто вы?\n1 — пешеход\n2 — водитель")
        return
    if text.startswith("/time"):
        parts = text.split()
        if len(parts) == 2 and len(parts[1]) == 5 and parts[1][2] == ":":
            user["time"] = parts[1]
            send(chat_id, f"Сводка будет приходить в {parts[1]}.")
            save_state(state)
        else:
            send(chat_id, "Формат: /time 07:30")
        return
    if text.startswith("/forecast"):
        send(chat_id, forecast_text(user["role"]))
        return
    if text.startswith("/stop"):
        user["alerts"] = False
        save_state(state)
        send(chat_id, "Оповещения выключены. Вернуть: /start")
        return

    if len(text) == 5 and text[2] == ":":
        user["time"] = text
        save_state(state)
        send(chat_id, f"Принято. Сводка — в {text}.")
        return

    send(chat_id, "Не понял. /start — меню, /forecast — прогноз сейчас.")


def poll_loop(state: dict) -> None:
    marker = None
    print("MAX bot: long polling started")
    while True:
        try:
            params = {"timeout": 30, "limit": 100}
            if marker is not None:
                params["marker"] = marker
            data = api("GET", "/updates", params=params)
            for upd in data.get("updates", []):
                handle_update(upd, state)
            marker = data.get("marker", marker)
        except Exception as e:
            print("poll error:", e)
            time.sleep(5)


def scheduler_loop(state: dict) -> None:
    """Утренняя сводка + алерт при смене погоды."""
    last_day = ""
    while True:
        try:
            now = datetime.now(TZ)
            for chat_id, user in list(state.items()):
                if not user.get("alerts", True):
                    continue
                # утренняя сводка
                if now.strftime("%H:%M") == user.get("time", "07:30") and last_day != now.strftime("%Y-%m-%d") + chat_id:
                    send(chat_id, forecast_text(user.get("role", "pedestrian")))
                    last_day = now.strftime("%Y-%m-%d") + chat_id
                # алерт при смене погоды: около нуля или осадки
                w = get_weather("real")
                risky = (-2.0 <= w.temperature <= 2.0) or w.precipitation > 0.1
                if risky and time.time() - user.get("last_alert", 0) > 3 * 3600:
                    zones = build_zones(w, user.get("role", "pedestrian"))
                    top = zones[0]
                    send(chat_id, "⚠️ Смена погоды: возможна наледь.\n" + top["advice"])
                    user["last_alert"] = time.time()
                    save_state(state)
        except Exception as e:
            print("scheduler error:", e)
        time.sleep(30)


def main() -> None:
    if not TOKEN:
        print("Не задан MAX_BOT_TOKEN. Пример: set MAX_BOT_TOKEN=xxxx && python bot/max_bot.py")
        return
    try:
        me = api("GET", "/me")
        print("Бот:", me.get("name") or me.get("username") or me)
    except Exception as e:
        print("Не удалось подключиться к MAX API:", e)
        return

    state = load_state()
    threading.Thread(target=scheduler_loop, args=(state,), daemon=True).start()
    poll_loop(state)


if __name__ == "__main__":
    main()
