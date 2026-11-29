# -*- coding: utf-8 -*-
"""Один раз: входит в ваш Telegram для автоответчика и сохраняет ключ в секреты GitHub.

Запуск (в терминале, из этой папки):
    python -X utf8 вход.py

Спросит номер телефона, код из Telegram и облачный пароль (если включён).
Ключ входа НЕ показывается на экране — сразу уходит в секреты репозитория.
Новый вход появится в Telegram: Настройки → Устройства → «Автоответчик (GitHub)».
Чтобы отключить бота навсегда — завершите там этот сеанс.
"""
import asyncio
import configparser
import subprocess
import sys
from pathlib import Path

from telethon import TelegramClient
from telethon.sessions import StringSession

REPO = "kik198195-lab/tg-bot"
HERE = Path(__file__).resolve().parent
SETTINGS = HERE.parent / "telegram-yadisk" / "settings.ini"


def secret(name, value):
    subprocess.run(["gh", "secret", "set", name, "-R", REPO], input=value.encode(), check=True)


async def main():
    cfg = configparser.ConfigParser()
    cfg.read(SETTINGS, encoding="utf-8")
    api_id, api_hash = cfg.get("telegram", "api_id", fallback=""), cfg.get("telegram", "api_hash", fallback="")
    if not (api_id.strip() and api_hash.strip()):
        sys.exit(f"Нет api_id / api_hash в {SETTINGS}")
    client = TelegramClient(StringSession(), int(api_id), api_hash.strip(),
                            device_model="Автоответчик (GitHub)", app_version="1.0")
    await client.start()  # спросит телефон, код и пароль
    me = await client.get_me()
    session = client.session.save()
    await client.disconnect()
    secret("TG_API_ID", api_id.strip())
    secret("TG_API_HASH", api_hash.strip())
    secret("TG_SESSION", session)
    print(f"\nГотово ✅ Вход выполнен ({me.first_name}), ключ сохранён в секретах {REPO}.")


if __name__ == "__main__":
    asyncio.run(main())
