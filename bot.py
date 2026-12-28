# -*- coding: utf-8 -*-
"""Автоответчик для личного Telegram @dlya.urokov23 (как приветствие в WhatsApp Business).

Подключается к Telegram и ждёт сообщений — отвечает за несколько секунд.
Работает в GitHub Actions: один запуск держится ~5,5 часа, следующий стартует сразу за ним.

Кому отвечает: только в личных чатах, только людям НЕ из ваших контактов,
и только если вы сами не писали этому человеку последние PAUSE_DAYS дней.
Ботам, служебным аккаунтам Telegram и группам не отвечает.

Переменные окружения (секреты GitHub):
  TG_API_ID, TG_API_HASH — с my.telegram.org
  TG_SESSION             — ключ входа (создаёт вход.py на вашем компьютере)
  DRY_RUN=1              — пробный режим: ничего не отправляет, только пишет в журнал
  RUN_MINUTES            — сколько минут держать подключение (по умолчанию 340)
"""
import asyncio
import os
import sys
import time
from datetime import datetime, timedelta, timezone

from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl.types import User

import delivery
import texts

SERVICE_IDS = {777000, 42777}  # уведомления Telegram


def pick_reply(text):
    """(вид, текст) ответа на первое сообщение — по смыслу: канал, курс, игра, заказ или приветствие."""
    return texts.pick_reply(text)


def is_person(user):
    """Отвечаем только живым людям не из контактов."""
    return (isinstance(user, User) and not user.bot and not user.is_self and not user.contact
            and not getattr(user, "support", False) and user.id not in SERVICE_IDS
            and not getattr(user, "deleted", False))


def need_greeting(history, now, pause_days=None):
    """history — сообщения чата ДО нового (от новых к старым), у каждого .out и .date.
    Здороваемся, если за последние pause_days дней вы ни разу не писали этому человеку."""
    since = now - timedelta(days=texts.PAUSE_DAYS if pause_days is None else pause_days)
    for m in history:
        if m.date < since:
            break
        if m.out:
            return False
    return True


def need_reading(text, history, now, pause_days=None):
    """Человек уже получил приветствие бота и спрашивает про технику чтения — отвечаем и на это.
    Молчим, если разницу уже объясняли или последней писала сама Ильмира."""
    if not texts.is_reading(text):
        return False
    since = now - timedelta(days=texts.PAUSE_DAYS if pause_days is None else pause_days)
    out = [m for m in history if m.out and m.date >= since]
    if not out or any(texts.READING_MARK in (m.raw_text or "") for m in out):
        return False
    return texts.is_bot_text(out[0].raw_text)


class Bot:
    def __init__(self, client, dry):
        self.c, self.dry = client, dry
        self.busy = set()      # чаты, где ответ уже отправляется
        self.done = {}         # chat_id → время ответа в этом запуске
        self.sent = 0
        self.delivery = delivery.Delivery(client, dry)

    async def handle(self, msg):
        chat = msg.chat_id
        if chat in self.busy or (chat in self.done and not texts.is_reading(msg.raw_text) and not delivery.is_receipt(msg)):
            return
        self.busy.add(chat)
        try:
            user = await msg.get_sender()
            if not is_person(user):
                return
            history = [m async for m in self.c.iter_messages(chat, limit=40, max_id=msg.id)]
            if delivery.need_ack(msg, history):  # чек после наших реквизитов
                if not self.dry:
                    await self.c.send_message(chat, delivery.ack(msg, history, texts.catalog()))
                print("чек: ответили, что проверяем", flush=True)
                self.done[chat] = time.time()
                return
            if not need_greeting(history, msg.date) and not need_reading(msg.raw_text, history, msg.date):
                self.done[chat] = time.time()
                return
            kind, reply = pick_reply(msg.raw_text)
            # имена и тексты в журнал не пишем: журнал репозитория могут видеть другие
            if self.dry:
                print(f"[ПРОБНО] ответила бы: {kind}", flush=True)
            else:
                parts = texts.split(reply)
                for i, part in enumerate(parts):
                    if i:
                        await asyncio.sleep(1.2)  # по очереди, как живой человек
                    # **жирный** и `номер` (нажатием копируется); превью ссылки — только у каталога
                    await self.c.send_message(chat, part, parse_mode="md",
                                              link_preview=(i == 0 and texts.CATALOG in part))
                self.sent += 1
                print(f"отправлено: {kind} (всего за запуск: {self.sent})", flush=True)
            self.done[chat] = time.time()
        except Exception as e:  # одна ошибка не должна останавливать бота
            print("ошибка при ответе:", type(e).__name__, e, flush=True)
        finally:
            self.busy.discard(chat)

    async def command(self, msg):
        """Ваше «+» клиенту — отправить купленные игры."""
        if msg.chat_id in self.busy:
            return
        self.busy.add(msg.chat_id)
        try:
            user = await msg.get_chat()
            if isinstance(user, User) and not user.bot and not user.is_self:
                await self.delivery.command(msg)
        except Exception as e:
            print("ошибка при отправке игр:", type(e).__name__, e, flush=True)
            await self.delivery.note("Не получилось отправить игры по «+». Проверьте чат с клиентом и отправьте сами.")
        finally:
            self.busy.discard(msg.chat_id)

    async def catch_up(self, minutes=90):
        """Сообщения, пришедшие, пока бот перезапускался."""
        since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        async for d in self.c.iter_dialogs(limit=60):
            m = d.message
            if d.is_user and m and not m.out and d.unread_count and m.date >= since:
                await self.handle(m)
            elif d.is_user and m and m.out and (m.raw_text or "").startswith("+") and m.date >= since:
                await self.command(m)


async def main():
    api_id, api_hash, session = (os.environ.get(k, "").strip() for k in ("TG_API_ID", "TG_API_HASH", "TG_SESSION"))
    if not (api_id and api_hash and session):
        sys.exit("Нет секретов TG_API_ID / TG_API_HASH / TG_SESSION — запустите вход.py")
    dry = os.environ.get("DRY_RUN", "0").strip() == "1"
    minutes = float(os.environ.get("RUN_MINUTES", "340") or 340)

    client = TelegramClient(StringSession(session), int(api_id), api_hash,
                            device_model="Автоответчик (GitHub)", app_version="1.0")
    await client.connect()
    if not await client.is_user_authorized():
        sys.exit("Ключ входа больше не действует — запустите вход.py ещё раз")
    bot = Bot(client, dry)

    @client.on(events.NewMessage(incoming=True, func=lambda e: e.is_private))
    async def on_message(event):
        await bot.handle(event.message)

    @client.on(events.NewMessage(outgoing=True, func=lambda e: e.is_private and (e.raw_text or "").startswith("+")))
    async def on_command(event):
        await bot.command(event.message)

    print(("ПРОБНЫЙ режим — " if dry else "") + f"автоответчик подключён на {minutes:.0f} мин", flush=True)
    await bot.catch_up()
    try:
        await asyncio.wait_for(client.disconnected, timeout=minutes * 60)
    except asyncio.TimeoutError:
        pass
    await client.disconnect()
    print(f"смена окончена, отправлено ответов: {bot.sent}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
