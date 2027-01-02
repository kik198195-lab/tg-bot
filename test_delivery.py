# -*- coding: utf-8 -*-
"""Проверка отправки игр без Telegram: python -X utf8 test_delivery.py"""
import asyncio
import contextlib
import io
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import texts

HERE_TEXTS = "тексты_с_реквизитами.txt"
if os.path.exists(HERE_TEXTS):  # с настоящими текстами, если они есть на этом компьютере
    texts.SECTIONS.update(texts.parse_sections(open(HERE_TEXTS, encoding="utf-8").read()))
import delivery
from bot import Bot
from telethon.tl.types import MessageMediaDocument, MessageMediaPhoto, MessageMediaWebPage, User

PR = texts.catalog()
assert len(PR) > 40, "каталог не прочитался"
now = datetime.now(timezone.utc)
photo = MessageMediaPhoto()
n = 0


def msg(text="", out=False, media=None, mime=None):
    global n
    n += 1
    return NS(id=n, out=out, raw_text=text, media=media, file=NS(mime_type=mime), date=now + timedelta(seconds=n), chat_id=5)


ORDER = msg("Здравствуйте! Хочу заказать из каталога:\n⭐ Telegram-канал со всеми играми — 12 000 ₸\n1. Попкорн (Русский язык, 1–4 кл.)\n"
            "2. Тренажёр Морфемная лаборатория (Русский язык, 2–4 кл.)\nИтого за 2 игр(ы): 4 080 ₸")
PAY = msg(texts.SECTIONS["РЕКВИЗИТЫ"].replace("**", "").replace("`", ""), out=True)
CHECK = msg(media=photo)
plan = lambda cmd, *old: delivery.plan(cmd, list(old)[::-1], PR)  # old — от старых к новым

# чек по заказу
assert plan("+", ORDER, PAY, CHECK) == (["Попкорн", "Морфемная лаборатория"], ["доступ к Telegram-каналу"], "")
# чек PDF; вопрос об одной игре
assert plan("+", msg("сколько стоит Попкорн?"), PAY, msg(media=MessageMediaDocument(), mime="application/pdf"))[0] == ["Попкорн"]
# обычный «+» в разговоре — не команда
assert plan("+", msg("Придёшь завтра?")) is None
assert plan("+", ORDER, PAY, msg("можно вечером оплачу?")) is None                       # заказ есть, чека нет
assert plan("+", CHECK, msg("спасибо!", out=True), ORDER, PAY) is None                   # старый чек, новый заказ не оплачен
assert plan("+", ORDER, PAY, CHECK, msg(delivery.DELIVERED + ", спасибо!", out=True)) is None  # уже отправлено
assert plan("+", ORDER, PAY, msg("https://site.kz", media=MessageMediaWebPage(webpage=None))) is None  # превью ссылки — не чек
assert plan("+", ORDER, PAY, msg("голос", media=MessageMediaDocument(), mime="audio/ogg")) is None
assert plan("+7 776 785 05 25") is None and plan("+ хорошо") is None and plan("+ давай завтра") is None
# непонятно, что именно, — спрашиваем, а не угадываем
assert plan("+", msg("есть про падежи?"), PAY, CHECK)[0] == [] and plan("+", msg("есть про падежи?"), PAY, CHECK)[2]
assert plan("+", msg("Здравствуйте"), PAY, CHECK)[2]
assert plan("+", ORDER, PAY, msg("а Звуковички есть?"), CHECK)[2]
# «+ название»
assert plan("+ Попкорн\n+ звуковички")[0] == ["Попкорн", "Звуковички"]
assert plan("+ падежи")[2] and not plan("+ падежи")[0]
for g in PR:
    assert plan("+ " + g)[0] == [g], g
    assert texts.parse_order(f"1. {g} (Предмет, 1–4 кл.)", PR)[0] == [g], g
assert set(delivery.FILES) <= set(PR), set(delivery.FILES) - set(PR)

# чего нет в канале: «Читай и догоняй!» — файл, «Техника чтения» — сайт с доступом на почту
TECH, READ = (next(g for g in PR if g.startswith(x)) for x in ("Техника чтения", "Читай и догоняй"))
assert plan("+ Читай и догоняй")[0] == [READ] and plan("+ техника чтения")[0] == [TECH]
ask = msg(texts.READING.replace("**", ""), out=True)
assert texts.READING_MARK in ask.raw_text
assert plan("+", msg("нужна техника чтения"), ask, msg("1, на 3 месяца, aigul@gmail.com"), CHECK)[0] == [TECH]
assert plan("+", msg("нужна техника чтения"), ask, msg("2"), CHECK)[0] == [READ]
assert plan("+", msg("нужна техника чтения"), ask, msg("20 человек в классе"), CHECK)[2]
SITE_ORDER = msg("Здравствуйте! Хочу заказать из каталога:\n1. " + TECH + " (Литературное чтение, 1–4 кл.) — подписка на 3 месяца: 2 500 ₸")
assert plan("+", SITE_ORDER, PAY, CHECK)[0] == [TECH]
assert delivery.find_term(TECH, [SITE_ORDER]) == "3 месяца" and delivery.find_term(TECH, [ORDER]) is None
assert delivery.find_mail([msg("a@b.kz", out=True), msg("моя почта: aigul.k@mail.ru спасибо")]) == "aigul.k@mail.ru"
assert delivery.ASK_MAIL in delivery.ack(CHECK, [PAY, SITE_ORDER], PR) and "открою доступ" in delivery.ack(CHECK, [PAY, SITE_ORDER], PR)
assert delivery.ASK_MAIL not in delivery.ack(CHECK, [msg("aigul@gmail.com"), PAY, SITE_ORDER], PR)
assert delivery.ack(CHECK, [PAY, ORDER], PR) == delivery.ACK
acc = lambda cmd, *old: delivery.access(cmd, list(old)[::-1], PR)
assert acc("+") is None and acc("+ Попкорн") is None and acc("+ доступ", ORDER) == []
assert acc("+ доступ", SITE_ORDER, PAY, CHECK) == [TECH] and acc("+ доступ ёлка пожеланий")[0].startswith("Ёлка пожеланий")

# ошибки в словах: «реквизиты» — не «квиз», «конкурс» — не «курс»
assert texts.pick_reply("скиньте реквизиты", PR)[0] == "реквизиты"
assert texts.pick_reply("у нас конкурс", PR)[0] == "приветствие"
assert texts.pick_reply("Хочу квиз", PR)[0] == "игра" and texts.pick_reply("хочу на курс", PR)[0] == "курс"


# ---- весь путь с ненастоящим Telegram ----
class Fake:
    def __init__(self, history):
        self.history, self.log, self.saved = history, [], []

    async def iter_messages(self, chat, limit, max_id=10 ** 9, search=None, min_id=0):
        if chat == "me":
            assert search == delivery.SHELF
            for m in self.saved:
                yield m
            return
        for m in [x for x in self.history if min_id < x.id < max_id][::-1][:limit]:
            yield m

    async def iter_dialogs(self, limit=None):
        yield NS(entity=NS(id=1))
        yield NS(entity=NS(id=delivery.CHANNEL))

    async def get_messages(self, entity, ids):
        assert entity.id == delivery.CHANNEL
        return [NS(media=f"файл{i}") if i != 159 else None for i in ids]  # 159 — «удалили из канала»

    async def send_message(self, chat, text, **k):
        self.log.append((chat, text))

    async def send_file(self, chat, media, force_document=False):
        self.log.append((chat, media))


def person(contact=False):
    return User(id=5, first_name="Айгуль", contact=contact)


async def run():
    async def nap(_):  # без ожиданий
        return
    delivery.asyncio.sleep = nap
    deleted = []

    def cmd(text):
        m = msg(text, out=True)
        async def chat(): return person(True)
        async def delete(): deleted.append(m.id)
        m.get_chat, m.delete = chat, delete
        return m

    c = Fake([ORDER, PAY, CHECK]); b = Bot(c, False)
    await b.command(cmd("+"))
    text = c.log[0][1]
    assert c.log[0][0] == 5 and text.startswith(delivery.DELIVERED) and "Попкорн" in text and "Остальное пришлю" in text
    assert c.log[1] == (5, "файл88") and len([x for x in c.log if x[0] == 5]) == 2 and len(deleted) == 1
    assert c.log[-1][0] == "me" and "Telegram-каналу" in c.log[-1][1] and "159" in c.log[-1][1]  # подсказка вам

    # «Читай и догоняй!» — из «Избранного»; без файла там — просит отправить вас; заметки без файла не мешают
    c = Fake([msg("Читай и догоняй сколько стоит"), PAY, CHECK]); b = Bot(c, False)
    c.saved = [msg("#игра Читай и догоняй!", media="ФАЙЛ-ЧИТАЙ"), msg("#игра Читай и догоняй!"), msg("#игра непонятно что", media="НЕ ТО")]
    await b.command(cmd("+"))
    assert (5, "ФАЙЛ-ЧИТАЙ") in c.log and not any(x[1] == "НЕ ТО" for x in c.log) and not any(x[0] == "me" for x in c.log)
    c = Fake([ORDER, PAY, CHECK]); b = Bot(c, False)
    c.saved = [msg("#игра Попкорн", media="НОВЫЙ-ПОПКОРН")]  # файл из «Избранного» главнее канала
    await b.command(cmd("+ Попкорн")); assert (5, "НОВЫЙ-ПОПКОРН") in c.log and (5, "файл88") not in c.log
    c = Fake([]); b = Bot(c, False)
    await b.command(cmd("+ Читай и догоняй")); assert [x[0] for x in c.log] == ["me"] and "Читай и догоняй" in c.log[0][1]

    # сайт: «+» → вам почта и срок, клиенту — «открою доступ»; «+ доступ» → ссылка и как войти
    delivery.LINKS[TECH] = "https://site.test/"
    c = Fake([SITE_ORDER, PAY, CHECK, msg("aigul@gmail.com")]); b = Bot(c, False)
    await b.command(cmd("+"))
    assert "aigul@gmail.com" in c.log[0][1] and "site.test" not in c.log[0][1], c.log
    assert c.log[1][0] == "me" and "aigul@gmail.com" in c.log[1][1] and "3 месяца" in c.log[1][1] and len(c.log) == 2
    c.log.clear(); await b.command(cmd("+ доступ"))
    assert len(c.log) == 1 and c.log[0][0] == 5 and "https://site.test/" in c.log[0][1] and "aigul@gmail.com" in c.log[0][1]
    c = Fake([ORDER]); b = Bot(c, False)
    await b.command(cmd("+ доступ")); assert [x[0] for x in c.log] == ["me"]
    deleted[1:] = []

    # большой заказ: сообщение делится на части, каждая влезает в Telegram, ни одна игра не теряется
    import importlib
    upd, all_games = importlib.import_module("обновить_ссылки"), [g for g in PR if g in delivery.FILES]
    # папка wa-bot есть только на компьютере Ильмиры; без неё проверяем на придуманных ссылках
    links = upd.build(PR) if (upd.SRC / "links.json").exists() else {
        g: f"▶️ Открыть онлайн:\nhttps://user.github.io/x/{i}/\n📁 Папка с игрой:\nhttps://disk.yandex.kz/d/{'x' * 14}" for i, g in enumerate(PR)}
    old = dict(delivery.LINKS); delivery.LINKS.update(links); delivery.LINKS[TECH] = "https://site.test/"
    c = Fake([]); await delivery.Delivery(c).send(5, "Айгуль", all_games + [TECH], [], [])
    parts = [x[1] for x in c.log if x[0] == 5 and str(x[1]).startswith(delivery.DELIVERED)]
    assert len(parts) > 1 and all(len(p.encode("utf-16-le")) // 2 < 4096 for p in parts), [len(p) for p in parts]
    assert all(f"🎮 **{g}**" in "".join(parts) for g in all_games) and "🔑" in parts[-1]
    one = delivery.LINKS["Звуковички"]
    assert one.index("▶️") < one.index("📁") and one in "".join(parts)
    delivery.LINKS.clear(); delivery.LINKS.update(old); deleted[1:] = []

    # комплект: игра, ссылка и рабочий лист вместе
    KIT = "Строение цветка — 3D-модель и опыление"
    GAME, LIST = "Строение цветка.html", "Рабочий лист Строение цветка.pdf"
    old, load = dict(delivery.LINKS), delivery.download
    asked, broken = [], []
    def download(url):
        asked.append(url)
        if any(x in url for x in broken):
            raise OSError(url)
        return b"data"
    delivery.download = download
    delivery.LINKS.clear()
    delivery.LINKS.update({"Попкорн": "▶️\nhttps://user.github.io/a/popkorn/", "Б": "https://user.github.io/a/b/", "В": "https://user.github.io/b/v/"})
    names = lambda c: [getattr(x[1], "name", x[1]) for x in c.log if x[0] == 5][1:]
    buy = [msg("Строение цветка сколько стоит"), PAY, CHECK]
    c = Fake(buy); b = Bot(c, False); out = io.StringIO()
    with contextlib.redirect_stdout(out):
        await b.command(cmd("+"))
    text = c.log[0][1]
    assert text.startswith(delivery.DELIVERED) and "https://user.github.io/a/stroenie-cvetka/\n" in text
    assert "https://user.github.io/a/stroenie-cvetka/komplekt.html" in text and "Рабочий лист" in text, text
    assert names(c) == [GAME, LIST] and not any(x[0] == "me" for x in c.log), c.log
    assert "github.io" not in out.getvalue(), "адрес попал в открытый журнал"
    # игра лежит на втором сайте; файл игры из «Избранного» главнее, лист добавляем сами
    broken[:] = ["/a/stroenie"]
    c = Fake(buy); b = Bot(c, False)
    c.saved = [msg("#игра Строение цветка", media="МОЯ-ИГРА")]; c.saved[0].file = NS(name="Строение_цветка.html")
    await b.command(cmd("+")); assert names(c) == ["МОЯ-ИГРА", LIST] and "user.github.io/b/stroenie-cvetka/" in c.log[0][1]
    # лист не скачался — игра ушла, вам подсказка; сайт не открылся совсем — клиенту ничего не обещаем, подсказка вам
    broken[:] = [".pdf"]
    c = Fake(buy); b = Bot(c, False)
    await b.command(cmd("+")); assert names(c) == [GAME] and c.log[-1][0] == "me" and LIST in c.log[-1][1] and "github" not in c.log[-1][1]
    broken[:] = ["stroenie"]
    c = Fake(buy); b = Bot(c, False)
    await b.command(cmd("+ цветок")); assert [x[0] for x in c.log] == ["me"] and KIT in c.log[0][1]
    # обычная игра — без рабочего листа
    c = Fake([ORDER, PAY, CHECK]); b = Bot(c, False)
    await b.command(cmd("+ Попкорн")); assert "абочий лист" not in c.log[0][1] and names(c) == ["файл88"]
    # «Солнечная система»: файл из канала один раз, ссылка на страницу, без рабочего листа
    SOLN = "Солнечная система — космическая игра для 1–4 классов"
    broken[:] = []
    PR.setdefault(SOLN, "🇰🇿 2 000 ₸")
    for command, hist in (("+", [msg("КОСМОС"), PAY, CHECK]), ("+ Солнечная система", [PAY, CHECK])):
        c = Fake(hist); b = Bot(c, False)
        await b.command(cmd(command))
        assert c.log[0][1].startswith(delivery.DELIVERED) and "/a/solnechnaya-sistema/komplekt.html" in c.log[0][1], c.log
        assert "абочий лист" not in c.log[0][1] and not any(x[0] == "me" for x in c.log), c.log
        assert "файл288" in names(c), names(c)
    assert "абочий лист" not in texts.pick_reply("космос", PR)[1]
    # на вопрос о цене бот говорит и про лист
    for q in ("ЦВЕТОК", "сколько стоит строение цветка?", "есть про опыление?"):
        r = texts.pick_reply(q, PR)
        assert r[0] == "игра" and KIT in r[1] and "рабочий лист" in r[1] and "2 500 ₸" in r[1], (q, r)
    assert "рабочий лист" not in texts.pick_reply("Попкорн", PR)[1] and KIT not in texts.pick_reply("короны 5 цветов", PR)[1]
    delivery.download = load; delivery.LINKS.clear(); delivery.LINKS.update(old); deleted[1:] = []

    c = Fake([msg("Придёшь завтра?")]); b = Bot(c, False)
    await b.command(cmd("+"))
    assert not c.log and len(deleted) == 1  # обычный «+» остался на месте

    c = Fake([ORDER, PAY, CHECK]); b = Bot(c, True)
    await b.command(cmd("+"))
    assert not c.log  # пробный режим ничего не шлёт

    # чек после реквизитов бота → «чек получила»; второй снимок — молчим; если ответили вы — тоже
    def inc(**k):
        m = msg(**k)
        async def sender(): return person()
        m.get_sender = sender
        return m
    after = msg(texts.split(texts.SECTIONS["ПОСЛЕ ОПЛАТЫ"])[0], out=True)
    hist = [ORDER, PAY, after]; c = Fake(hist); b = Bot(c, False)
    await b.handle(inc(media=photo)); assert c.log == [(5, delivery.ACK)]
    hist.append(msg(delivery.ACK, out=True))
    await b.handle(inc(media=photo)); assert len(c.log) == 1
    c = Fake([ORDER, PAY, after, msg("Да, это я, Ильмира", out=True)]); b = Bot(c, False)
    await b.handle(inc(media=photo)); assert not c.log

    # «Здравствуйте» → ждём вопроса → «Какая игра вас интересует?» → цена и реквизиты → дальше отвечаете вы
    def chat():
        c = Fake([])
        async def send(who, text, **k):
            c.log.append((who, text)); c.history.append(msg(text.replace("**", "").replace("`", ""), out=True))
        c.send_message = send
        b = Bot(c, False); gate = asyncio.Event()
        async def wait(sec):
            if sec > 5: await gate.wait()
        delivery.asyncio.sleep = wait
        async def says(text):
            m = inc(text=text); c.history.append(m); await b.handle(m); return [x[1] for x in c.log]
        async def minute():
            gate.set()
            for t, _ in list(b.waiting.values()): await t
            gate.clear(); return [x[1] for x in c.log]
        return c, b, says, minute
    c, b, says, minute = chat()
    assert await says("Здравствуйте") == [] and await minute() == [texts.ASK_GAME] and not b.waiting
    assert len(await says("ой, сейчас посмотрю")) == 1
    out = (await says("Попкорн сколько стоит"))[1:]
    assert out[0].startswith("🧩 **Попкорн**") and out[1] == texts.SECTIONS["РЕКВИЗИТЫ"] and len(out) == 3, out
    assert len(await says("а Звуковички?")) == 4  # дальше — вы
    c, b, says, minute = chat()  # дописал вопрос сам — приветствие не нужно
    await says("Здравствуйте"); out = await says("Попкорн сколько стоит")
    assert out[0].startswith("🌸 Здравствуйте!\n\n🧩 **Попкорн**") and len(out) == 3 and len(await minute()) == 3
    c, b, says, minute = chat()  # вы ответили раньше бота
    await says("Здравствуйте"); c.history.append(msg("Добрый день!", out=True)); assert await minute() == []
    c, b, says, minute = chat()  # вопрос пришёл, пока бот был занят, — в конце ожидания он его видит
    await says("Здравствуйте"); c.history.append(msg("Звуковички")); assert "Звуковички" in (await minute())[0]
    assert texts.ASK_GAME not in [x[1] for x in c.log]
    c, b, says, minute = chat()
    assert await says("спасибо") == [] and not b.waiting
    c, b, says, minute = chat()  # после «Здравствуйте» только смайлик — всё равно спрашиваем
    await says("Здравствуйте"); await says("🌸"); assert await minute() == [texts.ASK_GAME]


asyncio.run(run())
print("Отправка игр: все проверки пройдены ✅ (игр с файлами:", len(delivery.FILES), "из", len(PR), ")")
