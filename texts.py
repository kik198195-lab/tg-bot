# -*- coding: utf-8 -*-
"""Тексты автоответчика Telegram.

Настоящие тексты (с реквизитами) хранятся в СКРЫТЫХ секретах GitHub TG_GREETING и TG_ORDER_THANKS,
а не здесь — репозиторий публичный. Менять их: файл «тексты_с_реквизитами.txt» на компьютере,
затем  python -X utf8 обновить_тексты.py
Ниже — запасные тексты на случай, если секретов нет.
"""
import os

CATALOG = "https://kik198195-lab.github.io/katalog-igr/"

# Через сколько дней молчания здороваться с человеком снова
PAUSE_DAYS = 14

GREETING = os.environ.get("TG_GREETING", "").strip() or (
    "🌸 Здравствуйте! Добро пожаловать!\n"
    "🎮 Готовые интерактивные игры и тренажёры для уроков.\n\n"
    f"📖 Каталог игр с ценами и видео:\n{CATALOG}\n\n"
    "💌 Напишите мне — с радостью помогу!"
)

# Человек прислал заказ из каталога (в тексте есть эти слова)
ORDER_MARK = "хочу заказать из каталога"
ORDER_THANKS = os.environ.get("TG_ORDER_THANKS", "").strip() or (
    "Спасибо за заказ! 💛\n"
    "Я получила его и скоро отвечу вам лично."
)


def split(text):
    """Строка «---» делит текст на отдельные сообщения."""
    parts, cur = [], []
    for line in text.splitlines():
        if line.strip() == "---":
            parts.append("\n".join(cur).strip())
            cur = []
        else:
            cur.append(line)
    parts.append("\n".join(cur).strip())
    return [p for p in parts if p]
