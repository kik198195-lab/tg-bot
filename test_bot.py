# -*- coding: utf-8 -*-
"""Проверка правил ответа без Telegram: python -X utf8 test_bot.py"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as M

from telethon.tl.types import User

import texts
from bot import is_person, need_answer, need_greeting, need_reading, pick_reply

now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
d = lambda days: now - timedelta(days=days)

# Новый человек — истории нет
assert need_greeting([], now)
# Человек писал раньше, вы не отвечали — здороваемся
assert need_greeting([M(out=False, date=d(1)), M(out=False, date=d(2))], now)
# Вы писали ему 3 дня назад — молчим, дальше переписка ваша
assert not need_greeting([M(out=False, date=d(1)), M(out=True, date=d(3))], now)
# Вы писали 20 дней назад — снова здороваемся
assert need_greeting([M(out=False, date=d(1)), M(out=True, date=d(20))], now)

# Ответ по смыслу (цены — как на сайте каталога)
PR = {"Морфемная лаборатория": "2 490 ₸", "Словосочетание и члены предложения": "2 490 ₸",
      "Фонетика: разбери слово": "2 490 ₸", "Попкорн": "1 590 ₸"}
k = lambda t: texts.pick_reply(t, PR)[0]
r = lambda t: texts.pick_reply(t, PR)[1]
assert k("Здравствуйте! Хочу заказать из каталога:\n1. Попкорн") == "спасибо за заказ"
assert k("Здравствуйте, нужен состав слова") == "игра"
assert "Морфемная лаборатория" in r("состав слова сколько стоит?") and "2 490" in r("состав слова")
assert texts.SECTIONS["КУРС"] not in r("Здравствуйте, нужен состав слова")
assert k("Сколько стоит синтаксический разбор?") == "игра"
assert k("Хочу тг канал") == "канал"
W = {"Зима в Простоквашино — правописание": "2 000 ₸", "Снегири на ветке — однородные члены": "2 000 ₸", **PR}
for q, g in [("ПРОСТОКВАШИНО", "Зима в Простоквашино — правописание"), ("Зима в Простоквашино", "Зима в Простоквашино — правописание"),
             ("снегири цена", "Снегири на ветке — однородные члены"), ("однородные члены предложения", "Снегири на ветке — однородные члены"),
             ("члены предложения", "Словосочетание и члены предложения")]:
    assert texts.find_games(q, W, strict=True) == [g], q
S = {"Солнечная система — космическая игра для 1–4 классов": "2 000 ₸", **W}
for q in ("КОСМОС", "сколько стоит солнечная система?", "есть игра про планеты?", "Солнечная система"):
    assert texts.find_games(q, S, strict=True) == [next(iter(S))] and "2 000 ₸" in texts.pick_reply(q, S)[1], q
for q in ("Солнечного вам дня!", "таблица умножения с космосом", "Попкорн"):
    assert next(iter(S)) not in texts.find_games(q, S), q
D = {"Доска по русскому языку — все виды разбора": "2 500 ₸", "Умная доска": "1", "Доска для склонения": "1", "Звуковой экспресс — разбор слова по звукам": "1", **W}
for q in ("РАЗБОР", "Разбор ✏️", "+ разбор", "хочу разбор", "доска по русскому", "Доска по русскому языку сколько стоит?", "все виды разбора"):
    assert texts.find_games(q, D, strict=True) == [next(iter(D))] and "2 500 ₸" in texts.pick_reply(q, D)[1], q
for q in ("разбор слова по составу", "разбор предложения", "морфологический разбор", "Звуковой экспресс — разбор слова по звукам", "Умная доска", "доска для склонения"):
    assert next(iter(D)) not in texts.find_games(q, D), q
assert texts.SECTIONS["КАНАЛ"] in r("Хочу тг канал") and texts.CATALOG not in r("Хочу тг канал")
assert k("Хочу на курс") == "курс"
assert texts.pick_reply("Ёлка пожеланий (подписка)", {"Ёлка пожеланий (подписка)": "1 ₸"})[0] == "игра" and k("подписка на канал") == "канал"
assert k("Как сделать заказ?") == "как купить" and texts.CATALOG in r("Как сделать заказ?")
assert r("Здравствуйте") == "Здравствуйте! 🌸 Какая игра вас интересует?"  # ни канала, ни реквизитов
assert "аталог" not in r("состав слова") and texts.SECTIONS["КАНАЛ"] not in r("состав слова")
assert k("Попкорн не открывается") == k("Хочу заказать рекламу") == "ответите вы"
assert r("Спасибо большое! 🌸") is None and r("ок 👍") is None and k("Окна есть?") == "приветствие"
assert k("Морфемная лаборатория и канал") == "игра + канал"
assert k(None) == "приветствие"
for t in ["скиньте реквизиты", "Хочу тг канал", "состав слова", "Хочу на курс"]:
    assert texts.SECTIONS["РЕКВИЗИТЫ"] in r(t)

# две разные игры: «Фонетика: разбери слово» и «Звуковой экспресс»
PF = {"Фонетика: разбери слово": "1", "Звуковой экспресс — разбор слова по звукам": "2", "Фонетика с кружочками": "3"}
for t, want in [("фонетика", [0, 1]), ("фонетический разбор сколько стоит", [0, 1]), ("Фонетика: разбери слово", [0]), ("фонетика разбери слово", [0]),
                ("Звуковой экспресс", [1]), ("Звуковой экспресс — разбор слова по звукам", [1]), ("звуковой экспресс цена", [1])]:
    for strict in (False, True):
        assert texts.find_games(t, PF, strict) == [list(PF)[i] for i in want], (t, strict, texts.find_games(t, PF, strict))

# цены разбираются по правилам каталога
HTML = '''const GAME = {kzt:1590, rub:350, uzs:46000, kgs:340};
const TRAINER = {kzt:2490, rub:550, uzs:73000, kgs:540};
const TRAINERS = ["Морфемная лаборатория", "Фонетика: разбери слово"];
const PRICE_2490 = [...TRAINERS, "Азбука-пазл"];
const SVOYA = {kzt:2700, rub:590, uzs:78000, kgs:580};
const priceOf = g => g.name==="Умная доска" ? SVOYA : PRICE_2490.includes(g.name) ? TRAINER : GAME;
{e:"x", name:"Умная доска", subject:"a"} {e:"x", name:"Фонетика: разбери слово", subject:"a"}
{e:"x", name:"Азбука-пазл", subject:"a"} {e:"x", name:"Попкорн", subject:"a"}'''
c = texts.parse_catalog(HTML)
assert "2 700 ₸" in c["Умная доска"] and "2 490 ₸" in c["Фонетика: разбери слово"]
assert "2 490 ₸" in c["Азбука-пазл"] and "1 590 ₸" in c["Попкорн"]
# подписка с несколькими сроками (так стало в каталоге 16.12.2026 — раньше бот из-за этого молчал о ценах)
HTML2 = HTML.replace('const priceOf = g => g.name==="Умная доска"',
    'const TCH = "Техника чтения";\nconst TCH_P1 = {kzt:1000, rub:220, uzs:29000, kgs:220};\n'
    'const TCH_P12 = {kzt:5000, rub:1100, uzs:148000, kgs:1100};\n'
    'const TCH_TARIFFS = [["1 месяц", TCH_P1], ["1 год", TCH_P12]];\n'
    'const priceOf = g => g.name===TCH ? TCH_TARIFFS[tch][1] : g.name==="Умная доска"') + \
    '\n{e:"x", name:"Техника чтения", subject:"a"}'
c = texts.parse_catalog(HTML2)
assert "2 700 ₸" in c["Умная доска"] and "1 590 ₸" in c["Попкорн"]
assert "1 месяц — 🇰🇿 1 000 ₸" in c["Техника чтения"] and "1 год — 🇰🇿 5 000 ₸" in c["Техника чтения"]

# Кому отвечаем
person = User(id=1, first_name="A", bot=False, is_self=False, contact=False)
assert is_person(person)
assert not is_person(User(id=2, first_name="B", contact=True))       # в контактах
assert not is_person(User(id=3, first_name="C", bot=True))           # бот
assert not is_person(User(id=777000, first_name="Telegram"))         # служебный
assert not is_person(User(id=4, first_name="D", is_self=True))       # вы сами
assert not is_person(None)

# «---» делит на отдельные сообщения
assert texts.split("а\n---\nб\n\n---\n\nв") == ["а", "б", "в"]
assert texts.split("одно сообщение") == ["одно сообщение"]
# Техника чтения: сайт и файл — разные товары
for q in ["Техника чтения", "Сколько стоит техника чтения?", "тренажёр скорочтения", "Читай и догоняй"]:
    assert k(q) == "техника чтения" and texts.READING_MARK in r(q) and "1 000 ₸" in r(q) and "2 490 ₸" in r(q), q
assert k("Техника чтения не открывается") != "техника чтения"
assert k("Хочу заказать из каталога:\n1. Техника чтения") == "спасибо за заказ"
hello = M(out=True, date=d(0), raw_text=texts.split(texts.SECTIONS["РЕКВИЗИТЫ"])[0].replace("*", ""))
hers = M(out=True, date=d(0), raw_text="Да, конечно, сейчас пришлю")
told = M(out=True, date=d(0), raw_text=texts.READING.replace("*", ""))
assert need_reading("техника чтения?", [hello], now)           # бот поздоровался — отвечаем на вопрос
assert not need_reading("техника чтения?", [hers], now)        # переписку ведёт Ильмира — молчим
assert not need_reading("техника чтения?", [hello, told], now) # уже объясняли
assert not need_reading("спасибо", [hello], now)
assert max(len(p) for p in texts.split(texts.READING)) < 4000

# бот спросил «Какая игра вас интересует?» — на ответ человека тоже отвечаем
texts._catalog = PR
ask, buy = (M(out=True, date=d(0), raw_text=x) for x in (texts.ASK_GAME, texts.HOW_TO_BUY))
assert texts.is_bot_text(ask.raw_text) and texts.is_bot_text(buy.raw_text)
for t in ["Попкорн", "канал", "скиньте реквизиты", "техника чтения", "Хочу заказать из каталога:\n1. Попкорн", "как купить?"]:
    assert need_answer(t, [ask], now), t
for t in ["спасибо", "а вы где живёте?", "файл не открывается"]:
    assert not need_answer(t, [ask], now), t
assert need_answer("Попкорн", [buy], now) and not need_answer("сколько стоит?", [buy], now)
assert not need_answer("Попкорн", [hers, ask], now) and not need_answer("Попкорн", [hello, ask], now)
assert not texts.pick_reply("Попкорн", PR, first=False)[1].startswith("🌸")

print("Все проверки пройдены ✅")
