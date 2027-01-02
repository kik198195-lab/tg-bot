# -*- coding: utf-8 -*-
"""Отправка купленных игр: вы пишете клиенту «+», бот присылает файлы из канала.

  +                — клиент прислал чек: отправить то, что он заказал
  + Попкорн        — отправить именно эту игру (можно несколько, каждая с новой строки)
  + доступ         — вы открыли доступ на сайт в «Мои доступы»: отправить ссылку и как войти

Файлы берутся из вашего канала (games.json: игра → номера сообщений), ссылки — из скрытого секрета TG_LINKS.
Чего нет в канале, бот ищет в «Избранном»: файл с подписью «#игра Название». Такой файл главнее канала.
Комплекты (games.json → «комплекты»: игра, ссылка и рабочий лист вместе) бот скачивает с сайта с играми.
Обычный «+» в разговоре без чека бот не трогает.
"""
import asyncio
import io
import json
import os
import re
import urllib.request
from collections import Counter
from pathlib import Path

import texts

_cfg = json.loads((Path(__file__).resolve().parent / "games.json").read_text(encoding="utf-8"))
CHANNEL, FILES, SITES = _cfg["канал"], _cfg["игры"], tuple(_cfg["сайты"])
LINKS = json.loads(os.environ.get("TG_LINKS") or "{}")  # игра → готовые строки со ссылками, сайт → адрес

DELIVERED = "✅ Оплату получила"
ACK = "Спасибо! 💛 Чек получила. Проверю оплату и сразу пришлю файлы."
ACK_SITE = "Спасибо! 💛 Чек получила. Проверю оплату и открою доступ."
ASK_MAIL = "Напишите, пожалуйста, вашу почту (лучше Google) — доступ к сайту открою на неё."
SHELF = "#игра"
_MAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_TERM = re.compile(r"\d+\s*(?:месяц\w*|мес\b|год\w*)|на год", re.I)



def sites():
    """Адреса сайтов с играми — из готовых ссылок на другие игры, самые частые первыми."""
    found = Counter(re.findall(r"https://[\w-]+\.github\.io/[\w-]+/(?=[\w-]+/)", "\n".join(map(str, LINKS.values()))))
    return [url for url, _ in found.most_common()]


def download(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def file_name(m):
    return (getattr(getattr(m, "file", None), "name", None) or "").replace("_", " ").lower()


def has_sheet(game):
    """К игре прилагается рабочий лист (PDF)."""
    return any(name.endswith(".pdf") for name in texts.SETS[game]["файлы"].values())


async def set_base(game):
    """Адрес папки комплекта. None — страница комплекта не открылась (адрес в журнал не пишем: он открытый)."""
    kit = texts.SETS[game]
    for url in sites():
        try:
            await asyncio.to_thread(download, f"{url}{kit['папка']}/{kit['страница']}")
            return f"{url}{kit['папка']}/"
        except Exception as e:
            print("страница комплекта не открылась:", type(e).__name__, flush=True)
    return None


def is_site(game):
    """Сайт по подписке: вместо файла — доступ на почту клиента."""
    return game.startswith(SITES)


def find_mail(history):
    """Последняя почта, которую написал клиент."""
    return next((x[0] for m in history if not m.out and (x := _MAIL.search(m.raw_text or ""))), None)


def find_term(site, history):
    """Срок подписки из заказа или из слов клиента."""
    for m in history:
        if m.out:
            continue
        for line in (m.raw_text or "").splitlines():
            if (site.split(" — ")[0] in line or texts.ORDER_MARK not in (m.raw_text or "").lower()) and (x := _TERM.search(line)):
                return x[0]
    return None


def is_receipt(m):
    """Фото, картинка или PDF от клиента — похоже на чек."""
    kind = type(getattr(m, "media", None)).__name__  # не m.photo: туда попадает и картинка-превью у ссылки
    if kind == "MessageMediaPhoto":
        return True
    return kind == "MessageMediaDocument" and m.file.mime_type in ("application/pdf", "image/jpeg", "image/png")


def need_ack(msg, history):
    """Клиенту с реквизитами от бота отвечаем «чек получила». Если переписку ведёте вы — молчим."""
    if not is_receipt(msg):
        return False
    last = next((m for m in history if m.out), None)
    return bool(last) and texts.is_bot_text(last.raw_text) and any(
        m.out and texts.has_payment(m.raw_text) for m in history)


def ack(msg, history, prices):
    """Ответ на чек. За сайт сразу просим почту, если клиент её ещё не написал."""
    games = (plan("+", [msg, *history], prices) or ([],))[0]
    if not any(map(is_site, games)):
        return ACK
    text = ACK_SITE if all(map(is_site, games)) else ACK
    return text if find_mail([msg, *history]) else f"{text}\n\n{ASK_MAIL}"


def access(command, history, prices):
    """«+ доступ» или «+ доступ Ёлка пожеланий» → сайты. None — это другая команда."""
    m = re.match(r"\s*\+\s*доступ\b(.*)", command, re.I | re.S)
    if not m:
        return None
    sites = lambda t: [g for g in prices if is_site(g) and g.split(" — ")[0].lower() in (t or "").lower()]
    if m[1].strip():
        return sites(m[1])
    return next((s for x in history if (not x.out or x.raw_text.startswith(DELIVERED)) and (s := sites(x.raw_text))), [])


def plan(command, history, prices):
    """Что отправить. history — сообщения чата до команды, от новых к старым.
    None — это не команда, сообщение не трогаем. Иначе (игры, остальное, вопрос вам)."""
    lines = [re.sub(r"^\s*\+\s*", "", x).strip() for x in command.splitlines()]
    lines = [x for x in lines if x]
    if lines:  # «+ название»
        games = []
        for x in lines:
            found = texts.find_games(x, prices, strict=True) if len(x) <= 80 else []
            if not found:
                return None
            if len(found) > 1:
                return [], [], f"«{x}» — подходит несколько: " + "; ".join(found)
            games += found
        return list(dict.fromkeys(games)), [], ""

    paid, asked, choice = False, [], None
    for m in history:
        text = m.raw_text or ""
        if m.out:
            if text.startswith(DELIVERED):
                break  # всё, что раньше, уже отправлено
            if texts.READING_MARK in text and not asked:  # «Что выбираете: 1 или 2?» — без ответа не угадываем
                asked = [g for g in prices if g.startswith(choice or ("Техника чтения", "Читай и догоняй"))]
            continue
        paid = paid or is_receipt(m)
        if texts.ORDER_MARK in text.lower():
            if not paid:
                return None  # чека после заказа нет
            games, other = texts.parse_order(text, prices)
            extra = [g for g in asked if g not in games]
            if extra:
                return [], [], "после заказа клиент спрашивал ещё про: " + "; ".join(extra)
            return games, other, ""
        if paid and not choice and (x := re.match(r"\s*(?:(1|сайт)|(2|файл))(?![\d\w])", text, re.I)):
            choice = "Техника чтения" if x[1] else "Читай и догоняй"
        if paid and not asked:
            asked = texts.find_games(text, prices, strict=True)
    if not paid:
        return None
    if len(asked) == 1:
        return asked, [], ""
    return [], [], ("клиент спрашивал про несколько игр: " + "; ".join(asked)) if asked else "не поняла, что заказано"


class Delivery:
    def __init__(self, client, dry=False):
        self.c, self.dry, self.channel = client, dry, None

    async def _channel(self):
        if self.channel is None:
            async for d in self.c.iter_dialogs():
                if getattr(d.entity, "id", None) == CHANNEL:
                    self.channel = d.entity
                    break
            else:
                raise RuntimeError("канал с играми не найден")
        return self.channel

    async def note(self, text):
        """Подсказка вам — в «Избранное»."""
        await self.c.send_message("me", "🤖 " + text, link_preview=False)

    async def command(self, msg):
        """Ваше «+» в чате с клиентом. True — это была команда."""
        chat = msg.chat_id
        history = [m async for m in self.c.iter_messages(chat, limit=100, max_id=msg.id)]
        prices, who = texts.catalog(), getattr(await msg.get_chat(), "first_name", None) or "клиент"
        sites = access(msg.raw_text or "", history, prices)
        if sites is not None:
            await self.open_sites(msg, who, sites, find_mail(history))
            return True
        p = plan(msg.raw_text or "", history, prices)
        if p is None:
            return False
        games, other, question = p
        if self.dry:
            print("[ПРОБНО] отправила бы игр:", len(games), "| вопрос:", bool(question), flush=True)
            return True
        if question:
            await self.note(f"{who}: ничего не отправлено — {question}.\nНапишите в чате с клиентом: + название игры")
            return True
        await msg.delete()  # «+» клиенту ни к чему
        await self.send(chat, who, games, other, history)
        return True

    async def open_sites(self, msg, who, sites, mail):
        """Доступ вы уже открыли — отправляем клиенту ссылку и как войти."""
        if self.dry:
            return print("[ПРОБНО] отправила бы ссылок на сайты:", len(sites), flush=True)
        ready = [g for g in sites if LINKS.get(g)]
        if not ready:
            return await self.note(f"{who}: ничего не отправлено — не поняла, на какой сайт доступ.\n"
                                   "Напишите в чате с клиентом, например: + доступ Техника чтения")
        await msg.delete()
        lines = "\n\n".join(f"**{g.split(' — ')[0]}**\n{LINKS[g]}" for g in ready)
        await self.c.send_message(msg.chat_id, f"🔑 Доступ открыт! 💛\n\n{lines}\n\nВойдите через Google или нажмите "
                                  "«Я здесь впервые — придумать пароль»." + (f"\nВаша почта для входа: {mail}" if mail else ""),
                                  parse_mode="md", link_preview=False)
        print("ссылок на сайты отправлено:", len(ready), flush=True)

    async def shelf(self, prices):
        """Файлы из «Избранного» с подписью «#игра Название»: игра → сообщения."""
        out = {}
        async for m in self.c.iter_messages("me", search=SHELF, limit=200):
            text = m.raw_text or ""
            if m.media and text.lower().startswith(SHELF):
                found = texts.find_games(text[len(SHELF):].splitlines()[0], prices, strict=True)
                if len(found) == 1:
                    out.setdefault(found[0], []).insert(0, m)
        return out

    async def send(self, chat, who, games, other, history=()):
        sites = [g for g in games if is_site(g)]
        games = [g for g in games if g not in sites]
        own = await self.shelf(texts.catalog()) if games else {}
        kits = {g: base for g in games if g in texts.SETS and (base := await set_base(g))}
        links = LINKS | {g: f"▶️ Открыть онлайн:\n{base}\n{'📄 Игра и рабочий лист на одной странице' if has_sheet(g) else '📥 Страница, где её скачать'}:\n{base}{texts.SETS[g]['страница']}"
                         for g, base in kits.items()}
        ready = [g for g in games if own.get(g) or FILES.get(g) or links.get(g)]
        manual = [g for g in games if g not in ready] + other
        failed, mail = [], find_mail(history)
        if ready or sites:
            text = f"{DELIVERED}, спасибо! 💛"
            for g in ready:
                block = f"\n\n🎮 **{g}**" + (f"\n{links[g]}" if links.get(g) else "")
                if len(text + block) > 3300:  # больше 4096 знаков Telegram не принимает
                    await self.c.send_message(chat, text, parse_mode="md", link_preview=False)
                    text = f"{DELIVERED} — продолжение заказа 👇"  # начало то же: по нему бот узнаёт отправленное
                text += block
            if any(own.get(g) or FILES.get(g) or g in kits for g in ready):
                text += "\n\nФайлы — ниже 👇 Сохраните их: игра открывается в браузере."
            if any(map(has_sheet, kits)):
                text += " Рабочий лист распечатайте: в нём задания для учеников и ответы для учителя."
            if sites:
                names = ", ".join(f"«{g.split(' — ')[0]}»" for g in sites)
                text += f"\n\n🔑 {names}: " + (f"открою доступ на почту {mail} и сразу напишу." if mail else ASK_MAIL[0].lower() + ASK_MAIL[1:])
            if manual:
                text += "\n\nОстальное пришлю вам лично чуть позже 💛"
            await self.c.send_message(chat, text, parse_mode="md", link_preview=False)
        for g in sites:
            await self.note(f"{who}: откройте доступ в «Мои доступы».\n• {g}\n• почта: {mail or 'клиент ещё не написал, я спросила'}\n"
                            f"• срок: {find_term(g, history) or 'не указан'}\nПотом напишите в чате с клиентом: + доступ")
        sent = set()  # названия отправленных файлов: из комплекта второй раз не шлём
        for g in ready:
            for m in own.get(g, []):
                try:
                    await self.c.send_file(chat, m.media)
                    sent.add(file_name(m))
                except Exception as e:
                    failed.append(f"{g}: файл из «Избранного» ({type(e).__name__})")
                await asyncio.sleep(1)
        ids = list(dict.fromkeys(i for g in ready if not own.get(g) for i in FILES.get(g, [])))
        if ids:
            for i, m in zip(ids, await self.c.get_messages(await self._channel(), ids=ids)):
                try:
                    if not (m and m.media):
                        raise RuntimeError("в канале нет этого сообщения")
                    await self.c.send_file(chat, m.media)
                    sent.add(file_name(m))
                except Exception as e:
                    failed.append(f"сообщение {i} из канала ({type(e).__name__})")
                await asyncio.sleep(1)
        for g in ready:
            for path, name in texts.SETS.get(g, {}).get("файлы", {}).items():
                if name.lower() in sent:
                    continue
                try:
                    if g not in kits:
                        raise RuntimeError("страница комплекта не открылась")
                    data = io.BytesIO(await asyncio.to_thread(download, kits[g] + path))
                    data.name = name
                    await self.c.send_file(chat, data, force_document=True)
                except Exception as e:
                    failed.append(f"{g}: «{name}» ({type(e).__name__})")
                await asyncio.sleep(1)
        print(f"игр отправлено: {len(ready)}, вручную: {len(manual)}, ошибок: {len(failed)}", flush=True)
        if manual or failed:
            await self.note(f"{who}: отправьте, пожалуйста, сами:\n" + "\n".join("• " + x for x in manual + failed))
