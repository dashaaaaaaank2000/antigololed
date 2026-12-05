# -*- coding: utf-8 -*-
"""Быстрая эвристическая проверка фото на лёд, снег и мокрый асфальт.

Это не нейросеть и не заключение эксперта: модуль оценивает цвета и яркость
снимка и возвращает предварительную подсказку для карты. Человек всё равно
видит фото и может согласиться или нет.
"""
from __future__ import annotations

from io import BytesIO

from PIL import Image


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def analyze_photo(raw: bytes) -> dict:
    """Вернуть {kind, label, confidence, icy_ratio, note} по байтам изображения."""
    try:
        im = Image.open(BytesIO(raw)).convert("RGB")
        im.thumbnail((160, 160))
        hsv = im.convert("HSV")
        pixels = list(hsv.getdata())
    except Exception:
        return {
            "kind": "unknown",
            "label": "не удалось проверить",
            "confidence": 0.0,
            "icy_ratio": 0.0,
            "note": "Файл не похож на изображение.",
        }

    n = max(1, len(pixels))
    icy = 0          # светлые малонасыщенные пиксели — снег/лёд
    blue = 0         # голубоватые блики льда
    dark = 0         # тёмные пиксели — мокрый асфальт
    bright_sum = 0
    for h, s, v in pixels:
        bright_sum += v
        if v >= 145 and s <= 55:
            icy += 1
        if 115 <= h <= 185 and s <= 120 and v >= 120:
            blue += 1
        if v <= 80:
            dark += 1

    icy_ratio = icy / n
    blue_ratio = blue / n
    dark_ratio = dark / n
    brightness = bright_sum / n / 255.0

    ice_score = _clamp(0.62 * icy_ratio + 0.28 * blue_ratio + 0.10 * brightness)

    if ice_score >= 0.42:
        kind, label = "ice", "похоже на лёд или снег"
        confidence = _clamp(0.45 + ice_score * 0.55, 0.0, 0.92)
        note = "Светлые участки занимают заметную часть кадра — проверьте кромку и блеск."
    elif ice_score >= 0.24:
        kind, label = "possible", "возможно лёд или снег"
        confidence = _clamp(0.3 + ice_score * 0.5, 0.0, 0.7)
        note = "Есть светлые участки, но по фото однозначно не определить."
    elif dark_ratio >= 0.38 and brightness <= 0.42:
        kind, label = "wet", "похоже на мокрый асфальт"
        confidence = _clamp(0.35 + dark_ratio * 0.35, 0.0, 0.7)
        note = "Тёмное покрытие без выраженного блеска — скорее вода, чем лёд."
    else:
        kind, label = "none", "лёд не распознан"
        confidence = _clamp(0.25 + (1.0 - ice_score) * 0.4, 0.0, 0.65)
        note = "Признаков льда и снега на снимке мало."

    return {
        "kind": kind,
        "label": label,
        "confidence": round(confidence, 2),
        "icy_ratio": round(icy_ratio, 2),
        "blue_ratio": round(blue_ratio, 2),
        "dark_ratio": round(dark_ratio, 2),
        "note": note,
    }
