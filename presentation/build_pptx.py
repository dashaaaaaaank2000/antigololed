from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "Презентация_АнтиГололёд.pptx"

BG = RGBColor(0x0D, 0x13, 0x21)
PANEL = RGBColor(0x16, 0x1F, 0x34)
PANEL2 = RGBColor(0x1B, 0x25, 0x40)
LINE = RGBColor(0x2A, 0x38, 0x57)
TEXT = RGBColor(0xE8, 0xED, 0xF7)
MUTED = RGBColor(0x93, 0xA1, 0xBE)
BLUE = RGBColor(0x4B, 0x8D, 0xFF)
CYAN = RGBColor(0x7D, 0xE1, 0xFF)
RED = RGBColor(0xFF, 0x5A, 0x5F)
YELLOW = RGBColor(0xFF, 0xB0, 0x20)
GREEN = RGBColor(0x2F, 0xC4, 0x7A)

W, H = Inches(13.333), Inches(7.5)
prs = Presentation()
prs.slide_width, prs.slide_height = W, H


def blank():
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    bg.fill.solid(); bg.fill.fore_color.rgb = BG
    bg.line.fill.background(); bg.shadow.inherit = False
    return s


def text(slide, s, left, top, width, height, size=18, color=TEXT, bold=False,
         align=PP_ALIGN.LEFT, font="Arial", line_spacing=1.0, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.02)
    tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    run = p.add_run(); run.text = s
    f = run.font; f.size = Pt(size); f.bold = bold; f.name = font; f.color.rgb = color
    return box


def bullets(slide, items, left, top, width, height, size=17, color=TEXT, gap=8, bullet_color=BLUE):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.02)
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        p.line_spacing = 1.05
        if isinstance(item, tuple):
            head, body = item
            r1 = p.add_run(); r1.text = "•  "
            r1.font.size = Pt(size); r1.font.color.rgb = bullet_color; r1.font.bold = True; r1.font.name = "Arial"
            r2 = p.add_run(); r2.text = head
            r2.font.size = Pt(size); r2.font.bold = True; r2.font.color.rgb = color; r2.font.name = "Arial"
            if body:
                r3 = p.add_run(); r3.text = " — " + body
                r3.font.size = Pt(size); r3.font.color.rgb = MUTED; r3.font.name = "Arial"
        else:
            r1 = p.add_run(); r1.text = "•  "
            r1.font.size = Pt(size); r1.font.color.rgb = bullet_color; r1.font.bold = True; r1.font.name = "Arial"
            r2 = p.add_run(); r2.text = item
            r2.font.size = Pt(size); r2.font.color.rgb = color; r2.font.name = "Arial"
    return box


def header(slide, title, kicker=None, num=None):
    if kicker:
        text(slide, kicker.upper(), Inches(0.75), Inches(0.45), Inches(10), Inches(0.3),
             size=11, color=BLUE, bold=True)
    text(slide, title, Inches(0.75), Inches(0.72), Inches(11.8), Inches(0.8),
         size=30, bold=True)
    ln = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.78), Inches(1.48), Inches(0.9), Pt(3))
    ln.fill.solid(); ln.fill.fore_color.rgb = BLUE; ln.line.fill.background()
    if num is not None:
        text(slide, f"{num:02d}", Inches(12.1), Inches(0.45), Inches(0.6), Inches(0.4),
             size=12, color=MUTED, align=PP_ALIGN.RIGHT)


def card(slide, left, top, width, height, title, body, accent=BLUE, title_size=16, body_size=13):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    sh.fill.solid(); sh.fill.fore_color.rgb = PANEL
    sh.line.color.rgb = LINE; sh.line.width = Pt(1)
    sh.adjustments[0] = 0.06
    bar = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Pt(4), height)
    bar.fill.solid(); bar.fill.fore_color.rgb = accent; bar.line.fill.background()
    text(slide, title, left + Inches(0.18), top + Inches(0.13), width - Inches(0.3), Inches(0.35),
         size=title_size, bold=True)
    text(slide, body, left + Inches(0.18), top + Inches(0.5), width - Inches(0.3), height - Inches(0.6),
         size=body_size, color=MUTED, line_spacing=1.12)


def table(slide, rows, left, top, width, height, widths=None, size=12):
    cols = len(rows[0])
    t = slide.shapes.add_table(len(rows), cols, left, top, width, height).table
    if widths:
        for i, w in enumerate(widths):
            t.columns[i].width = w
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = t.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = PANEL2 if r == 0 else PANEL
            cell.margin_left = Inches(0.08); cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.03); cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame; tf.word_wrap = True
            p = tf.paragraphs[0]
            run = p.add_run(); run.text = str(val)
            run.font.size = Pt(size)
            run.font.name = "Arial"
            run.font.bold = r == 0
            run.font.color.rgb = TEXT if r == 0 else MUTED
    return t


def footer(slide, text_value="АнтиГололёд · Ханты-Мансийск · MVP"):
    text(slide, text_value, Inches(0.75), Inches(7.02), Inches(9), Inches(0.3), size=9, color=MUTED)


# ---------------------------------------------------------------- 1. Титул
s = blank()
glow = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(8.2), Inches(-2.2), Inches(7.5), Inches(7.5))
glow.fill.solid(); glow.fill.fore_color.rgb = RGBColor(0x14, 0x2A, 0x55); glow.line.fill.background()
text(s, "❄", Inches(0.75), Inches(0.9), Inches(1), Inches(1), size=44, color=CYAN)
text(s, "АнтиГололёд", Inches(0.72), Inches(1.9), Inches(9), Inches(1.2), size=54, bold=True)
text(s, "Прогноз наледи и персональные оповещения\nдля пешеходов и водителей", Inches(0.78), Inches(3.1),
     Inches(8.5), Inches(1.2), size=21, color=MUTED, line_spacing=1.2)
pill = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.78), Inches(4.55), Inches(5.6), Inches(0.5))
pill.fill.solid(); pill.fill.fore_color.rgb = PANEL2; pill.line.color.rgb = LINE
text(s, "MAX-бот + интерактивная карта риска · Python", Inches(0.98), Inches(4.66), Inches(5.4), Inches(0.3),
     size=13, color=CYAN)
text(s, "Ханты-Мансийск · MVP · защита 05.12.2026", Inches(0.78), Inches(6.55), Inches(8), Inches(0.4),
     size=12, color=MUTED)
text(s, "Команда: [ФИО участников]", Inches(0.78), Inches(6.9), Inches(8), Inches(0.4), size=12, color=MUTED)

# ---------------------------------------------------------------- 2. Проблема
s = blank(); header(s, "Проблема: предупреждение опаздывает", "Проблематика", 2)
bullets(s, [
    ("Гололёдица в Ханты-Мансийске", "4 декабря действует предупреждение Гидрометцентра, опасный период — до 7 декабря 2026"),
    ("Люди узнают об опасности слишком поздно", "выходя из дома или уже находясь на дороге"),
    ("Общий прогноз погоды не показывает локальный риск", "непонятно, какой конкретно тротуар, спуск или переход опасен"),
    ("Страдают обе группы", "пешеходы — травмы и госпитализации, водители — ДТП на спусках и перекрёстках"),
    ("Нет обратной связи", "жители не могут сообщить, где лёд, а службы — увидеть реальную картину"),
], Inches(0.8), Inches(1.9), Inches(6.2), Inches(4.6), size=17, gap=14)
card(s, Inches(7.4), Inches(1.9), Inches(5.0), Inches(1.75), "⚠️ Предупреждение",
     "«На 4 декабря в Ханты-Мансийске действует предупреждение Гидрометцентра о гололедице».\nДо 7 декабря 2026.", accent=YELLOW)
card(s, Inches(7.4), Inches(3.85), Inches(5.0), Inches(1.55), "Улицы особого внимания",
     "Ленина · Гагарина · Чехова · Мира и ещё 180 улиц города", accent=RED, body_size=14)
card(s, Inches(7.4), Inches(5.6), Inches(5.0), Inches(1.1), "Что проверять",
     "Тротуары, переходы, остановки, спуски, лестницы, перекрёстки", accent=BLUE, body_size=13)
footer(s)

# ---------------------------------------------------------------- 3. Цель и задачи
s = blank(); header(s, "Цель и задачи проекта", "Целеполагание", 3)
card(s, Inches(0.8), Inches(1.9), Inches(5.7), Inches(1.75), "🎯 Цель",
     "Снизить количество травм и госпитализаций из-за гололёдицы, а также риск ДТП — до и после внедрения сервиса.", accent=GREEN, body_size=15)
card(s, Inches(0.8), Inches(3.9), Inches(5.7), Inches(2.6), "📊 Как измеряем",
     "• обращение к сервису до выхода из дома\n• подтверждённые отметки опасных участков\n• динамика травм/ДТП по статистике региона\n• опрос пользователей «стало ли безопаснее»", accent=BLUE, body_size=14)
bullets(s, [
    ("Собрать данные", "погода Open-Meteo + предупреждения Гидрометцентра"),
    ("Рассчитать риск", "математическая модель температуры покрытия и вероятности наледи"),
    ("Показать карту", "187 улиц и 12,5 тыс. зданий города, цветовые зоны риска"),
    ("Оповестить", "MAX-бот: утренняя сводка и алерт при смене погоды"),
    ("Собрать факты", "отметки «есть лёд» / «обработано» с фото"),
], Inches(6.9), Inches(1.95), Inches(5.6), Inches(4.6), size=17, gap=14)
footer(s)

# ---------------------------------------------------------------- 4. ЦА
s = blank(); header(s, "Целевая аудитория", "Пользователи", 4)
card(s, Inches(0.8), Inches(1.9), Inches(3.8), Inches(4.2), "👵 Пешеходы",
     "Пожилые люди, школьники, родители с колясками.\n\nЗадача: не упасть по дороге в поликлинику, школу, магазин.\n\nСценарий: утреннее уведомление «высокий риск, наденьте нескользящую обувь».", accent=GREEN, body_size=14)
card(s, Inches(4.75), Inches(1.9), Inches(3.8), Inches(4.2), "🚗 Водители",
     "Личный и служебный транспорт, такси, доставка.\n\nЗадача: вовремя узнать о смене погоды и гололёде на маршруте.\n\nСценарий: алерт «дождь → −1 °C, возможна наледь, снизьте скорость».", accent=BLUE, body_size=14)
card(s, Inches(8.7), Inches(1.9), Inches(3.8), Inches(4.2), "🏛 Городские службы",
     "Дорожные службы и Гидрометцентр Югры (перспектива).\n\nЗадача: видеть реальную картину и приоритеты обработки.\n\nСценарий: карта подтверждённых точек льда и обработанных участков.", accent=YELLOW, body_size=14)
footer(s)

# ---------------------------------------------------------------- 5. Аналоги
s = blank(); header(s, "Аналоги и наше отличие", "Конкурентный анализ", 5)
table(s, [
    ["Решение", "Что даёт", "Ограничение"],
    ["Яндекс.Карты / навигаторы", "пробки, ДТП, маршруты", "нет прогноза наледи для пешеходов"],
    ["Погодные приложения", "температура, осадки", "нет локального риска и простых алертов"],
    ["Apple Maps (MapKit JS)", "картографическая подложка, зоны, маркеры", "не даёт данные о гололёде"],
    ["OpenWeather Road Risk API", "гололёд, температура покрытия", "Black Ice ограничен США и ЕС"],
    ["Данные дорожных служб Югры", "реальная обработка дорог", "нет единого публичного интерфейса"],
], Inches(0.8), Inches(1.95), Inches(11.7), Inches(3.5), size=12.5)
card(s, Inches(0.8), Inches(5.7), Inches(11.7), Inches(1.05), "Наше отличие",
     "Не «ещё один прогноз погоды», а персональный риск наледи по конкретным улицам + оповещение в MAX + подтверждение фактов жителями и службами.", accent=CYAN, body_size=13)
footer(s)

# ---------------------------------------------------------------- 6. Данные
s = blank(); header(s, "Какие данные используем", "Данные и источники", 6)
bullets(s, [
    ("Метеоданные Open-Meteo", "температура, точка росы, осадки, облачность, ветер — обновление каждые 10 минут"),
    ("Предупреждения Гидрометцентра", "официальный статус гололёдицы по Ханты-Мансийску"),
    ("Перечень участков", "187 улиц, 12 589 зданий и 1 376 пешеходных путей из OpenStreetMap — весь город"),
    ("Отметки пользователей", "«есть лёд» / «обработано», комментарий и фото"),
    ("Картографическая подложка", "OpenStreetMap / Apple Maps (MapKit JS) для отображения зон"),
], Inches(0.8), Inches(1.9), Inches(6.6), Inches(4.6), size=16.5, gap=15)
card(s, Inches(7.7), Inches(1.9), Inches(4.8), Inches(2.15), "Легенда карты",
     "🔴 красный — подтверждённое обледенение\n🟡 жёлтый — предполагаемый риск\n🟢 зелёный — обработанный участок", accent=RED, body_size=14)
card(s, Inches(7.7), Inches(4.25), Inches(4.8), Inches(2.25), "Честное ограничение",
     "Пока это карта вероятности, а не подтверждённые замеры на дорогах. Факты собираем от пользователей и служб.", accent=YELLOW, body_size=13)
footer(s)

# ---------------------------------------------------------------- 7. Математика
s = blank(); header(s, "Математическая модель риска", "Особенность проекта", 7)
text(s, "1. Оценка температуры покрытия (упрощённый тепловой баланс)", Inches(0.8), Inches(1.9), Inches(11.5), Inches(0.4), size=15, bold=True, color=CYAN)
f1 = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(2.35), Inches(11.7), Inches(0.8))
f1.fill.solid(); f1.fill.fore_color.rgb = PANEL2; f1.line.color.rgb = LINE
text(s, "Ts = T − 2.5·(1 − cloud)·(1 − solar) + 3.0·solar·(1 − cloud) + 0.15·max(0, wind − 2)/10",
     Inches(1.0), Inches(2.55), Inches(11.3), Inches(0.4), size=14, color=TEXT, font="Consolas")
text(s, "T — температура воздуха, cloud — облачность, wind — ветер, solar — высота солнца по часу суток.",
     Inches(0.8), Inches(3.2), Inches(11.5), Inches(0.4), size=12, color=MUTED)

text(s, "2. Вероятность гололёдицы (логистическая регрессия)", Inches(0.8), Inches(3.75), Inches(11.5), Inches(0.4), size=15, bold=True, color=CYAN)
f2 = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(4.2), Inches(11.7), Inches(1.15))
f2.fill.solid(); f2.fill.fore_color.rgb = PANEL2; f2.line.color.rgb = LINE
text(s, "p = σ( −2.4 + 3.1·freeze + 2.0·wet + 1.2·refreeze − 1.0·dry_frost )",
     Inches(1.0), Inches(4.38), Inches(11.3), Inches(0.4), size=14, color=TEXT, font="Consolas")
text(s, "freeze = σ((0.8 − Ts)/1.2) · wet = влажность/осадки · refreeze = подмерзание после оттепели",
     Inches(1.0), Inches(4.78), Inches(11.3), Inches(0.4), size=12, color=MUTED)
text(s, "σ(x) = 1 / (1 + e⁻ˣ)", Inches(1.0), Inches(5.05), Inches(3), Inches(0.3), size=12, color=BLUE, font="Consolas")

card(s, Inches(0.8), Inches(5.55), Inches(5.7), Inches(1.2), "Порог риска",
     "p < 0.35 — низкий · 0.35–0.65 — средний · ≥ 0.65 — высокий", accent=GREEN, body_size=13)
card(s, Inches(6.75), Inches(5.55), Inches(5.75), Inches(1.2), "Калибровка",
     "Коэффициенты подбираются по фактическим отметкам льда; для MVP — экспертные веса.", accent=BLUE, body_size=13)
footer(s)

# ---------------------------------------------------------------- 8. Архитектура
s = blank(); header(s, "Архитектура решения", "Как это работает", 8)
blocks = [
    ("1. Данные", "Open-Meteo\nГидрометцентр\nOSM: улицы, здания, пути", BLUE),
    ("2. Модель", "температура покрытия\nвероятность наледи\nуровень риска", YELLOW),
    ("3. API", "FastAPI\n/api/risk\n/api/reports", CYAN),
    ("4. Интерфейсы", "веб-карта\nMAX-бот\nуведомления", GREEN),
]
x = 0.8
for i, (t, b, c) in enumerate(blocks):
    card(s, Inches(x), Inches(2.0), Inches(2.75), Inches(1.9), t, b, accent=c, body_size=13)
    if i < 3:
        text(s, "→", Inches(x + 2.78), Inches(2.7), Inches(0.45), Inches(0.5), size=26, color=MUTED)
    x += 3.0
card(s, Inches(0.8), Inches(4.35), Inches(5.7), Inches(2.0), "Хранение",
     "SQLite/JSON для MVP: пользователи бота, настройки, отметки, фото.\nВ проде: PostgreSQL + PostGIS + TimescaleDB.", accent=BLUE, body_size=13)
card(s, Inches(6.75), Inches(4.35), Inches(5.75), Inches(2.0), "Стек",
     "Python · FastAPI · Leaflet · Open-Meteo · MAX Bot API.\nЗапуск: python -m uvicorn app.main:app", accent=CYAN, body_size=13)
footer(s)

# ---------------------------------------------------------------- 9. MVP
s = blank(); header(s, "Что уже реализовано в MVP", "Продукт", 9)
bullets(s, [
    ("Интерактивная карта", "187 улиц, 12 589 крыш и 1 376 пешеходных путей Ханты-Мансийска"),
    ("Снег на крышах", "слой зданий: снег и сход; отдельно лестницы и мосты"),
    ("Легенда и статусы", "подтверждено · предполагаемый риск · обработано"),
    ("Две роли", "пешеход и водитель — разные рекомендации"),
    ("Отметки жителей", "«есть лёд» / «обработано», комментарий и фото"),
    ("Демо-сценарии", "реальная погода, ледяной дождь, оттепель → заморозок, сильный мороз"),
], Inches(0.8), Inches(1.9), Inches(6.4), Inches(4.7), size=15.5, gap=12)
card(s, Inches(7.5), Inches(1.9), Inches(5.0), Inches(2.1), "MAX-бот",
     "/start → выбор роли → время сводки.\nУтренний прогноз + алерт при смене погоды.", accent=GREEN, body_size=13)
card(s, Inches(7.5), Inches(4.2), Inches(5.0), Inches(2.3), "Почему это MVP",
     "Работает без токенов карт, на бесплатных данных, запускается одной командой. Легко расширяется до продакшена.", accent=BLUE, body_size=13)
footer(s)

# ---------------------------------------------------------------- 10. Интерфейс
s = blank(); header(s, "Интерфейс продукта", "Как выглядит карта", 10)
pic = s.shapes.add_picture(str(BASE / "presentation" / "screen_ice.png"),
                           Inches(2.27), Inches(1.55), width=Inches(8.8))
text(s, "Демо-сценарий «ледяной дождь»: все участки — высокий риск, видны рекомендации и отметки.",
     Inches(0.8), Inches(7.12), Inches(11.7), Inches(0.3), size=10, color=MUTED)

# ---------------------------------------------------------------- 11. Кейсы
s = blank(); header(s, "Проработка кейсов", "Сценарии использования", 11)
card(s, Inches(0.8), Inches(1.9), Inches(5.7), Inches(4.5), "👵 Мария, 68 лет",
     "Идёт в поликлинику в 8:30.\n\nВ 7:30 бот присылает:\n«Высокий риск наледи, −2 °C, ночью был мокрый снег. Наденьте нескользящую обувь, держитесь за поручни, избегайте спусков и лестниц».\n\nМария выбирает обработанный маршрут на карте.", accent=GREEN, body_size=14)
card(s, Inches(6.75), Inches(1.9), Inches(5.75), Inches(4.5), "🚗 Игорь, водитель",
     "Выезд в 6:00.\n\nБот присылает:\n«Смена погоды: дождь → −1 °C, возможна наледь. Снизьте скорость, увеличьте дистанцию, плавно тормозите».\n\nНа карте видит опасный спуск на Гагарина и объезжает его.", accent=BLUE, body_size=14)
footer(s)

# ---------------------------------------------------------------- 12. Демо
s = blank(); header(s, "Демонстрация продукта", "Live-демо", 12)
steps = [
    ("1", "Открываем карту", "реальная погода Ханты-Мансийска и текущий уровень риска"),
    ("2", "Переключаем сценарий", "«ледяной дождь» — карта становится красной"),
    ("3", "Клик по участку", "вероятность, температура покрытия, рекомендация"),
    ("4", "Слой крыш и путей", "12,5 тыс. крыш, лестницы и мосты"),
    ("5", "Отправляем отметку", "«есть лёд» + фото → участок подтверждён"),
    ("6", "Показываем MAX-бота", "утренняя сводка и алерт при смене погоды"),
]
y = 1.95
for n, t, b in steps:
    circ = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.85), Inches(y), Inches(0.45), Inches(0.45))
    circ.fill.solid(); circ.fill.fore_color.rgb = BLUE; circ.line.fill.background()
    text(s, n, Inches(0.85), Inches(y + 0.06), Inches(0.45), Inches(0.3), size=15, bold=True, align=PP_ALIGN.CENTER)
    text(s, t, Inches(1.5), Inches(y - 0.02), Inches(3.2), Inches(0.4), size=17, bold=True)
    text(s, b, Inches(4.8), Inches(y), Inches(7.6), Inches(0.4), size=15, color=MUTED)
    y += 0.72
card(s, Inches(0.8), Inches(6.05), Inches(11.7), Inches(0.82), "Если нет интернета",
     "запасные скриншоты и записанное видео демонстрации", accent=YELLOW, title_size=13, body_size=11)
footer(s)

# ---------------------------------------------------------------- 13. Метрики
s = blank(); header(s, "Метрики и эффект", "Оценка результата", 13)
table(s, [
    ["Метрика", "До", "После", "Как считаем"],
    ["Травмы на льду", "базовый уровень", "−20% за сезон", "статистика региона"],
    ["ДТП из-за гололёдицы", "базовый уровень", "−15%", "данные ГИБДД"],
    ["Доля подтверждённых алертов", "—", "≥ 60%", "отметки пользователей"],
    ["Прочтение утренней сводки", "—", "≥ 50%", "аналитика бота"],
    ["Время реакции служб", "—", "−30%", "пилот с дорожными службами"],
], Inches(0.8), Inches(1.95), Inches(11.7), Inches(3.4), size=12.5)
card(s, Inches(0.8), Inches(5.6), Inches(5.7), Inches(1.2), "Продуктовые метрики",
     "DAU/WAU, удержание, число отметок, конверсия в алерт", accent=BLUE, body_size=13)
card(s, Inches(6.75), Inches(5.6), Inches(5.75), Inches(1.2), "Социальный эффект",
     "меньше травм и госпитализаций, безопаснее дорога в школу и поликлинику", accent=GREEN, body_size=13)
footer(s)

# ---------------------------------------------------------------- 14. Риски
s = blank(); header(s, "Ограничения и риски", "Честно о проекте", 14)
bullets(s, [
    ("Нет подтверждённых замеров на дорогах", "решение: отметки пользователей, данные служб, датчики в перспективе"),
    ("Погрешность модели", "калибровка по фактам, дисклеймер «рекомендательный сервис»"),
    ("Мало отметок на старте", "простой UX в один клик, стимулы, партнёрство с городом"),
    ("Правовые ограничения", "не заменяет официальные предупреждения, персональные данные не собираем"),
    ("Зависимость от внешних API", "кэширование, офлайн-фолбэк, несколько источников"),
], Inches(0.8), Inches(1.9), Inches(7.0), Inches(4.7), size=17, gap=16)
card(s, Inches(8.1), Inches(1.9), Inches(4.4), Inches(4.4), "Ключевой вывод",
     "MVP уже показывает риск и собирает факты. Точность растёт с каждым подтверждённым участком — это сетевой эффект данных.", accent=CYAN, body_size=15)
footer(s)

# ---------------------------------------------------------------- 15. Дорожная карта
s = blank(); header(s, "Дорожная карта", "Развитие", 15)
phases = [
    ("Сейчас", "MVP: карта, риск, отметки, MAX-бот", GREEN),
    ("После защиты", "история отметок, реальная карта города, калибровка модели", BLUE),
    ("Зима", "пилот с дорожными службами и Гидрометцентром Югры", YELLOW),
    ("Далее", "датчики покрытия, API для служб, B2G/B2B", CYAN),
]
x = 0.8
for t, b, c in phases:
    card(s, Inches(x), Inches(2.2), Inches(2.75), Inches(2.6), t, b, accent=c, body_size=13)
    x += 3.0
text(s, "Партнёры: Гидрометцентр Югры · дорожные службы · MAX · Apple Maps (подложка)",
     Inches(0.8), Inches(5.4), Inches(11.7), Inches(0.5), size=14, color=MUTED)
card(s, Inches(0.8), Inches(5.95), Inches(11.7), Inches(0.92), "Ближайший шаг",
     "подключить реальные данные дорожных служб и провести пилот на 1–2 улицах", accent=GREEN, title_size=13, body_size=11)
footer(s)

# ---------------------------------------------------------------- 15. Финал
s = blank()
text(s, "Спасибо за внимание!", Inches(0.8), Inches(2.2), Inches(11.5), Inches(1.0), size=48, bold=True)
text(s, "Вопросы?", Inches(0.8), Inches(3.4), Inches(6), Inches(0.6), size=24, color=MUTED)
line = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.83), Inches(4.2), Inches(1.5), Pt(3))
line.fill.solid(); line.fill.fore_color.rgb = BLUE; line.line.fill.background()
text(s, "Проект «АнтиГололёд» · Ханты-Мансийск\nКоманда: [ФИО] · 05.12.2026",
     Inches(0.8), Inches(4.5), Inches(8), Inches(0.8), size=14, color=MUTED, line_spacing=1.4)
text(s, "❄", Inches(10.9), Inches(2.2), Inches(1.5), Inches(1.5), size=64, color=CYAN)

prs.save(OUT)
print("SAVED:", OUT)
