# -*- coding: utf-8 -*-
"""Отправляет ссылки на игры в скрытый секрет GitHub TG_LINKS (в открытый репозиторий их класть нельзя).
python -X utf8 обновить_ссылки.py          — отправить
python -X utf8 обновить_ссылки.py --check  — только посмотреть, что получится
Ссылки берутся из папки WhatsApp-бота: wa-bot/src/links.json, online.json и extra.json."""
import json
import re
import subprocess
import sys
from pathlib import Path

import delivery
import texts

SRC = Path(__file__).resolve().parent.parent / "wa-bot" / "src"


def build(prices):
    links = json.loads((SRC / "links.json").read_text(encoding="utf-8"))
    extra = json.loads((SRC / "extra.json").read_text(encoding="utf-8"))
    links |= {g: x["link"] for g, x in extra["игры"].items() if x.get("link")}
    online = json.loads((SRC / "online.json").read_text(encoding="utf-8"))
    for g, url in links.items():  # прямая ссылка на игру, потом папка на Яндексе
        folder = re.search(r"yadi\.sk|disk\.yandex", url)
        direct = extra["игры"].get(g, {}).get("online") or (online.get(g, []) if folder else [["", url]])
        rows = [f"▶️ Открыть онлайн{f' ({lang})' if lang else ''}:\n{u}" for lang, u in direct]
        links[g] = "\n".join(rows + ([f"📁 Папка с игрой:\n{url}"] if folder else []))
    for g in filter(delivery.is_site, prices):
        links[g] = next(url for name, url in extra["сайты"].items() if g.startswith(name))
    return links


if __name__ == "__main__":
    prices = texts.catalog()
    links = build(prices)
    print("игр в каталоге:", len(prices), "| со ссылкой:", len(links))
    print("с прямой ссылкой:", sum("▶️" in x for x in links.values()), "| сайтов:", sum(map(delivery.is_site, links)))
    print("файл из канала:", len(delivery.FILES))
    print("ни файла, ни ссылки (положите файл в «Избранное» с подписью «#игра Название»):",
          *[g for g in prices if g not in links and g not in delivery.FILES], sep="\n  - ")
    if "--check" not in sys.argv:
        subprocess.run(["gh", "secret", "set", "TG_LINKS", "-R", "kik198195-lab/tg-bot"],
                       input=json.dumps(links, ensure_ascii=False).encode("utf-8"), check=True)
        print("TG_LINKS: сохранено")
