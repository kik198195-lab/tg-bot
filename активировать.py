# -*- coding: utf-8 -*-
"""Один раз: включает автоответчик полностью.
python -X utf8 активировать.py

1) GitHub попросит разрешение «workflow» (откроется браузер — нажмите Authorize).
2) Загрузит файл автозапуска бота.
3) Вход в Telegram: номер телефона, код из Telegram, облачный пароль (если есть).
4) Запустит бота.
"""
import asyncio
import subprocess
from pathlib import Path

import вход

HERE = Path(__file__).resolve().parent
REPO = вход.REPO


def run(*cmd, **kw):
    print("→", " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=HERE, **kw)


print("\nШаг 1 из 4. Разрешение GitHub на автозапуск (откроется браузер)…")
run("gh", "auth", "refresh", "-h", "github.com", "-s", "workflow", check=True)

print("\nШаг 2 из 4. Загружаю файл автозапуска…")
if run("git", "ls-files", "--error-unmatch", ".github/workflows/bot.yml", capture_output=True).returncode:
    run("git", "add", ".github/workflows/bot.yml", check=True)
    run("git", "commit", "-q", "-m", "Автозапуск бота в GitHub Actions", check=True)
run("git", "push", "-q", "origin", "main", check=True)

print("\nШаг 3 из 4. Вход в Telegram…")
asyncio.run(вход.main())

print("\nШаг 4 из 4. Запускаю бота…")
run("gh", "workflow", "run", "bot.yml", "-R", REPO, check=True)
print("\n✅ Автоответчик включён. Напишите Claude «готово».")
