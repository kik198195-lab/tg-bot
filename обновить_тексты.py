# -*- coding: utf-8 -*-
"""Отправляет тексты из «тексты_с_реквизитами.txt» в скрытые секреты GitHub.
python -X utf8 обновить_тексты.py
Бот подхватит новые тексты при следующем запуске (или сразу: Actions → Run workflow)."""
import subprocess
import sys
from pathlib import Path

REPO = "kik198195-lab/tg-bot"
SRC = Path(__file__).resolve().parent / "тексты_с_реквизитами.txt"
PARTS = {"=== ПРИВЕТСТВИЕ ===": "TG_GREETING", "=== СПАСИБО ЗА ЗАКАЗ ===": "TG_ORDER_THANKS"}


def parse(text):
    out, cur = {}, None
    for line in text.splitlines():
        if line.strip() in PARTS:
            cur = PARTS[line.strip()]
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


if __name__ == "__main__":
    parts = parse(SRC.read_text(encoding="utf-8"))
    for name in PARTS.values():
        if not parts.get(name):
            sys.exit(f"В файле нет раздела для {name}")
        if any(len(p) > 4000 for p in parts[name].split("\n---\n")):
            sys.exit(f"{name}: одно из сообщений длиннее 4000 символов — Telegram не отправит")
    for name, value in parts.items():
        subprocess.run(["gh", "secret", "set", name, "-R", REPO], input=value.encode("utf-8"), check=True)
        print(f"{name}: сохранено ({len(value)} символов)")
