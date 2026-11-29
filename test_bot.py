# -*- coding: utf-8 -*-
"""Проверка правил ответа без Telegram: python -X utf8 test_bot.py"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as M

from telethon.tl.types import User

import texts
from bot import is_person, need_greeting, pick_reply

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

# Заказ из каталога → «спасибо за заказ»
assert pick_reply("Здравствуйте! Хочу заказать из каталога:\n1. Попкорн") is texts.ORDER_THANKS
assert pick_reply("Здравствуйте, сколько стоит игра?") is texts.GREETING
assert pick_reply(None) is texts.GREETING

# Кому отвечаем
person = User(id=1, first_name="A", bot=False, is_self=False, contact=False)
assert is_person(person)
assert not is_person(User(id=2, first_name="B", contact=True))       # в контактах
assert not is_person(User(id=3, first_name="C", bot=True))           # бот
assert not is_person(User(id=777000, first_name="Telegram"))         # служебный
assert not is_person(User(id=4, first_name="D", is_self=True))       # вы сами
assert not is_person(None)

assert texts.CATALOG in texts.GREETING

# «---» делит на отдельные сообщения
assert texts.split("а\n---\nб\n\n---\n\nв") == ["а", "б", "в"]
assert texts.split("одно сообщение") == ["одно сообщение"]
print("Все проверки пройдены ✅")
