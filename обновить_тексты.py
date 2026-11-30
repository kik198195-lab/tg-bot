# -*- coding: utf-8 -*-
"""Отправляет тексты из «тексты_с_реквизитами.txt» в скрытый секрет GitHub TG_TEXTS.
python -X utf8 обновить_тексты.py
Бот подхватит новые тексты при следующем запуске (или сразу: Actions → Run workflow)."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from texts import parse_sections  # noqa: E402

REPO = "kik198195-lab/tg-bot"
SRC = Path(__file__).resolve().parent / "тексты_с_реквизитами.txt"
NEED = ["ПРИВЕТСТВИЕ", "КАНАЛ", "КУРС", "РЕКВИЗИТЫ", "ПОСЛЕ ОПЛАТЫ", "СПАСИБО ЗА ЗАКАЗ"]

if __name__ == "__main__":
    text = SRC.read_text(encoding="utf-8")
    parts = parse_sections(text)
    for name in NEED:
        if not parts.get(name):
            sys.exit(f"В файле нет раздела «=== {name} ===»")
        if any(len(p) > 4000 for p in parts[name].split("\n---\n")):
            sys.exit(f"{name}: одно из сообщений длиннее 4000 символов — Telegram не отправит")
    subprocess.run(["gh", "secret", "set", "TG_TEXTS", "-R", REPO], input=text.encode("utf-8"), check=True)
    print("TG_TEXTS: сохранено, разделы:", ", ".join(parts))
