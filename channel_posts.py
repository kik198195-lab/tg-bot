# -*- coding: utf-8 -*-
"""Новые посты в ваш канал: видео с текстом и файл игры.

posts/<имя>.json: {"игра": название из каталога, "текст": пост, "папка": папка игры на сайте, "видео": {...}, "файл": {...}}
"ждать": true — пока не выкладывать.
Объявление: {"текст": пост, "до": "2027-01-01"} — только текст; после этой даты уже не выкладываем.
Бот проверяет папку posts в начале каждой смены и выкладывает то, чего в канале ещё нет.
Адрес сайта с играми берётся из скрытого секрета TG_LINKS: в открытый репозиторий ссылки на игры класть нельзя,
поэтому и в журнал (он открытый) адреса не пишем.
"""
import asyncio
import io
import json
import re
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

from telethon.tl.types import DocumentAttributeVideo

import delivery

HERE = Path(__file__).resolve().parent / "posts"
LOOK = 300  # сколько последних сообщений канала просматриваем


def load():
    return [(json.loads(f.read_text(encoding="utf-8")), f) for f in sorted(HERE.glob("*.json"))]


def site():
    """Адрес сайта с играми — из готовых ссылок на другие игры."""
    found = Counter(re.findall(r"https://[\w-]+\.github\.io/[\w-]+/(?=[\w-]+/)", "\n".join(map(str, delivery.LINKS.values()))))
    if not found:
        raise RuntimeError("в TG_LINKS нет адреса сайта с играми")
    return found.most_common(1)[0][0]


def download(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def plain(text):
    """Первая строка поста без разметки — по ней узнаём, что пост уже в канале."""
    return re.sub(r"[*`_]", "", (text or "").strip().split("\n")[0]).strip().lower()


def file_name(m):
    return (getattr(getattr(m, "file", None), "name", None) or "").replace("_", " ").lower()


async def fetch(post, item):
    data = io.BytesIO(await asyncio.to_thread(download, f"{site()}{post['папка']}/{item['адрес']}"))
    data.name = item["имя"]
    return data


async def publish(d, post, src):
    """Выкладывает недостающее и возвращает номер сообщения с файлом игры."""
    channel, video, file = await d._channel(), post["видео"], post["файл"]
    old = [m async for m in d.c.iter_messages(channel, limit=LOOK)]
    ready = next((m for m in old if file_name(m) == file["имя"].lower()), None)
    if ready:
        return ready.id  # файл выкладываем последним: раз он есть, пост готов
    if d.dry:
        print("[ПРОБНО] выложила бы в канал пост", src.stem, flush=True)
        return None
    if not any(plain(m.raw_text) == plain(post["текст"]) for m in old):
        # сначала скачиваем всё: если чего-то нет, в канале не останется половины поста
        clip, game = await fetch(post, video), await fetch(post, file)
        m = await d.c.send_file(channel, clip, caption=post["текст"], parse_mode="md", supports_streaming=True,
                                thumb=str(src.with_suffix(".jpg")),
                                attributes=[DocumentAttributeVideo(video["секунд"], video["ширина"], video["высота"], supports_streaming=True)])
        print("пост в канале: сообщение", m.id, [type(e).__name__ for e in m.entities or []], flush=True)
    else:
        game = await fetch(post, file)
    m = await d.c.send_file(channel, game, force_document=True)
    print("файл игры в канале: сообщение", m.id, "— впишите в games.json:", post["игра"], flush=True)
    return m.id


async def announce(d, post, src):
    """Объявление без видео и файла."""
    channel = await d._channel()
    if any([plain(m.raw_text) == plain(post["текст"]) async for m in d.c.iter_messages(channel, limit=LOOK)]):
        print("объявление уже в канале:", src.stem, flush=True)
    elif d.dry:
        print("[ПРОБНО] выложила бы в канал объявление", src.stem, flush=True)
    else:
        m = await d.c.send_message(channel, post["текст"], parse_mode="md", link_preview=False)
        print("объявление в канале: сообщение", m.id, flush=True)


async def run(d):
    """d — Delivery. Ошибка поста не должна мешать автоответчику."""
    for post, src in load():
        if post.get("ждать"):  # пост готовится, пока не выкладываем
            print("пост ждёт:", src.stem, flush=True)
            continue
        if post.get("до") and date.today().isoformat() > post["до"]:
            print("объявление устарело:", src.stem, flush=True)
            continue
        try:
            if "файл" not in post:
                await announce(d, post, src)
                continue
            number = await publish(d, post, src)
            if number:
                delivery.FILES.setdefault(post["игра"], [number])  # чтобы «+» сразу отправлял новую игру
        except Exception as e:
            print("пост не выложен:", src.stem, type(e).__name__, flush=True)
            try:
                await d.note(f"Не получилось выложить в канал пост «{post.get('игра', src.stem)}». Проверьте канал.")
            except Exception as e2:
                print("подсказка не отправлена:", type(e2).__name__, flush=True)
