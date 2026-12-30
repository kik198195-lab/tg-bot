# -*- coding: utf-8 -*-
"""Проверка постов в канал без Telegram: python -X utf8 test_posts.py"""
import asyncio
import contextlib
import io
import re
import struct
from types import SimpleNamespace as NS

from telethon.extensions import markdown

import channel_posts as cp
import delivery
import texts

LINKS = {"Попкорн": "▶️ Открыть онлайн:\nhttps://user.github.io/sekret/popkorn/\n📁 Папка с игрой:\nhttps://disk.yandex.kz/d/x",
         "Другая": "▶️ Открыть онлайн:\nhttps://user.github.io/sekret/drugaya/", "Сайт": "https://site.test/"}
POST, SRC = next(x for x in cp.load() if x[1].stem == "stroenie-cvetka")
POST = {k: v for k, v in POST.items() if k != "ждать"}
TITLE = "🌸 Новая игра: «Строение цветка — 3D-модель и опыление»"


class Fake:
    def __init__(self, old=(), broken=None):
        self.old, self.log, self.notes, self.broken = list(old), [], [], broken

    async def iter_dialogs(self, limit=None):
        yield NS(entity=NS(id=delivery.CHANNEL))

    async def iter_messages(self, entity, limit):
        assert entity.id == delivery.CHANNEL
        for m in self.old[::-1][:limit]:
            yield m

    async def send_message(self, chat, text, **k):
        if chat == "me":
            self.notes.append(text)
            return
        assert chat.id == delivery.CHANNEL
        m = NS(id=300 + len(self.old), raw_text=markdown.parse(text)[0], file=None, entities=[])
        self.old.append(m)
        self.log.append(("текст", k))
        return m

    async def send_file(self, entity, file, **k):
        assert entity.id == delivery.CHANNEL
        if self.broken == file.name:
            raise ConnectionError("https://user.github.io/sekret/")
        text = markdown.parse(k["caption"])[0] if k.get("caption") else ""
        m = NS(id=300 + len(self.old), raw_text=text, file=NS(name=file.name), entities=[])
        self.old.append(m)
        self.log.append((file.name, k))
        return m


def go(c, dry=False, links=LINKS, missing=(), **more):
    """→ (что выложено, журнал)"""
    asked = []

    def download(url):
        asked.append(url)
        if any(x in url for x in missing):
            raise OSError(url)
        return b"data"
    delivery.LINKS.clear(); delivery.LINKS.update(links)
    delivery.FILES.pop(POST["игра"], None)
    cp.download, cp.load = download, lambda: [(POST | more, SRC)]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        asyncio.run(cp.run(delivery.Delivery(c, dry)))
    assert "github.io" not in out.getvalue(), "адрес попал в открытый журнал"
    return [x[0] for x in c.log], asked


V, F = "Строение цветка.mp4", "Строение цветка.html"
# первый раз: видео с текстом, потом файл; «+» сразу знает номер файла
c = Fake([NS(id=1, raw_text=None, file=None), NS(id=2, raw_text="Старый пост", file=NS(name=None))])
sent, asked = go(c)
assert sent == [V, F] and not c.notes
assert asked == ["https://user.github.io/sekret/stroenie-cvetka/kanal.mp4", "https://user.github.io/sekret/stroenie-cvetka/stroenie-cvetka.html"]
assert c.old[2].raw_text.startswith(TITLE) and c.log[0][1]["attributes"][0].h == 1920 and c.log[1][1]["force_document"]
assert delivery.FILES[POST["игра"]] == [303]
# следующая смена: второй раз не выкладываем, номер помним
n = len(c.log)
go(c); assert len(c.log) == n and delivery.FILES[POST["игра"]] == [303]
# вы выложили файл сами — не повторяем
c = Fake([NS(id=9, raw_text="моё описание", file=NS(name="Строение_цветка.html"))])
assert go(c)[0] == [] and delivery.FILES[POST["игра"]] == [9]
# видео ушло, а файл нет: подсказка вам, в следующую смену — только файл
c = Fake(broken=F)
assert go(c)[0] == [V] and len(c.notes) == 1 and "github" not in c.notes[0] and POST["игра"] not in delivery.FILES
c.broken = None
assert go(c)[0] == [V, F]
# файла игры нет на сайте или нет секрета — в канал не попадает половина поста
c = Fake(); assert go(c, missing=("html",))[0] == [] and len(c.notes) == 1
c = Fake(); assert go(c, links={})[0] == [] and len(c.notes) == 1
# пробный режим ничего не выкладывает
c = Fake(); assert go(c, dry=True)[0] == [] and not c.notes

# пост на паузе не выкладываем
c = Fake(); assert go(c, **{"ждать": True})[0] == [] and not c.notes

# сам пост: влезает в подпись, название и цена есть в каталоге, инстаграм кликабелен, ссылок на игру нет
text, marks = markdown.parse(POST["текст"])
assert len(text.encode("utf-16-le")) // 2 <= 1024, len(text)
assert text.startswith(TITLE) and "Курбаниязова Ильмира Климентовна" in text
assert [m.url for m in marks if hasattr(m, "url")] == ["https://www.instagram.com/dlya.urokov23/"]
assert "github.io" not in SRC.read_text(encoding="utf-8")
assert POST["игра"] in texts.catalog()
jpg = SRC.with_suffix(".jpg").read_bytes()
h, w = struct.unpack(">HH", re.search(rb"\xff[\xc0\xc2]..\x08(.{4})", jpg, re.S)[1])
assert len(jpg) < 200_000 and max(w, h) <= 320, (w, h, len(jpg))

# объявление: один раз, только текст, после срока не выходит
def say(c, dry=False, до="2999-01-01", ждать=False):
    cp.load = lambda: [({"текст": "🎄 **С Новым годом!**\n\nВыходной", "до": до, "ждать": ждать}, SRC.with_name("novyy-god.json"))]
    with contextlib.redirect_stdout(io.StringIO()):
        asyncio.run(cp.run(delivery.Delivery(c, dry)))
    return [x[0] for x in c.log]


c = Fake(); assert say(c) == ["текст"] == say(c) and not c.notes and c.log[0][1]["link_preview"] is False
assert say(Fake([NS(id=5, raw_text="🎄 С Новым годом!\nсвой текст", file=NS(name=None))])) == []
assert say(Fake(), dry=True) == say(Fake(), до="2020-01-01") == say(Fake(), ждать=True) == []
print("посты в канал: ok")
