# -*- coding: utf-8 -*-
"""Один раз: входит в ваш Telegram для автоответчика.

Запуск (в терминале, из этой папки):
    python -X utf8 login.py        (или  python -X utf8 вход.py)

Спросит номер телефона, код из Telegram и облачный пароль (если включён).
Ключ входа НЕ показывается на экране: он сохраняется в файл _session.txt (его нет на GitHub),
Claude переносит его в скрытые секреты GitHub и удаляет файл.
Новый вход появится в Telegram: Настройки → Устройства → «Автоответчик (GitHub)».
Чтобы отключить бота навсегда — завершите там этот сеанс.
"""
import asyncio
import configparser
import sys
from pathlib import Path

from telethon import TelegramClient
from telethon.sessions import StringSession

REPO = "kik198195-lab/tg-bot"
HERE = Path(__file__).resolve().parent
SETTINGS = HERE.parent / "telegram-yadisk" / "settings.ini"
OUT = HERE / "_session.txt"


async def main():
    cfg = configparser.ConfigParser()
    cfg.read(SETTINGS, encoding="utf-8")
    api_id, api_hash = cfg.get("telegram", "api_id", fallback="").strip(), cfg.get("telegram", "api_hash", fallback="").strip()
    if not (api_id and api_hash):
        sys.exit(f"Нет api_id / api_hash в {SETTINGS}")
    client = TelegramClient(StringSession(), int(api_id), api_hash,
                            device_model="Автоответчик (GitHub)", app_version="1.0")
    await client.start()  # спросит телефон, код и пароль
    me = await client.get_me()
    OUT.write_text(client.session.save(), encoding="utf-8")
    await client.disconnect()
    print(f"\n✅ Вход выполнен ({me.first_name}). Напишите Claude «готово» — он включит бота.")


if __name__ == "__main__":
    asyncio.run(main())
