# -*- coding: utf-8 -*-
"""Тексты автоответчика Telegram и выбор ответа по смыслу сообщения.

Настоящие тексты (с реквизитами) хранятся в СКРЫТОМ секрете GitHub TG_TEXTS,
а не здесь — репозиторий публичный. Менять их: файл «тексты_с_реквизитами.txt» на компьютере,
затем  python -X utf8 обновить_тексты.py
Цены игр берутся с сайта каталога (так же, как их считает сам каталог).
"""
import json
import os
import re
import urllib.request
from pathlib import Path

CATALOG = "https://kik198195-lab.github.io/katalog-igr/"

# Игры, к которым прилагается ещё что-то (рабочий лист): games.json → «комплекты»
SETS = json.loads((Path(__file__).resolve().parent / "games.json").read_text(encoding="utf-8")).get("комплекты", {})

# Через сколько дней молчания здороваться с человеком снова
PAUSE_DAYS = 14
# На «Здравствуйте» ждём столько секунд: вдруг человек сам допишет, что ему нужно
HELLO_WAIT = 60

# Ответы короткие: название, цена, способ оплаты. О канале — только если спросили.
HI = "🌸 Здравствуйте!\n\n"
ASK_GAME = "Здравствуйте! 🌸 Какая игра вас интересует?"
HOW_TO_BUY = (f"Выберите игру в каталоге — там цены и видео 👇\n{CATALOG}\n\n"
              "Или просто напишите её название — пришлю цену и реквизиты 💛")
WILL_ANSWER = "Получила ваше сообщение 💛 Скоро отвечу вам лично."

# Человек прислал заказ из каталога (в тексте есть эти слова)
ORDER_MARK = "хочу заказать из каталога"

# Запасные тексты — если секрета TG_TEXTS нет (реквизитов здесь нет специально)
DEFAULTS = {
    "КАНАЛ": "📚 **TELEGRAM-КАНАЛ СО ВСЕМИ ИГРАМИ**\nДоступ до 31 августа 2027 года",
    "КУРС": "🎓 **Курс по созданию интерактивных игр**",
    "РЕКВИЗИТЫ": "💳 Реквизиты для оплаты пришлю вам лично.",
    "ПОСЛЕ ОПЛАТЫ": "💌 Есть вопросы? Напишите — с радостью помогу!",
    "СПАСИБО ЗА ЗАКАЗ": "Спасибо за заказ! 💛\nЯ получила его и скоро отвечу вам лично.",
}


def parse_sections(text):
    """«=== НАЗВАНИЕ ===» начинает раздел; всё до первого раздела — пояснения, их пропускаем."""
    out, cur = {}, None
    for line in (text or "").splitlines():
        m = re.fullmatch(r"\s*===\s*(.+?)\s*===\s*", line)
        if m:
            cur = m.group(1).upper()
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items() if "\n".join(v).strip()}


SECTIONS = {**DEFAULTS, **parse_sections(os.environ.get("TG_TEXTS", ""))}
# «Техника чтения» — подписка, в канал тоже не входит
SECTIONS["КАНАЛ"] = SECTIONS["КАНАЛ"].replace(
    "В канал не входит только тренажёр «Читай и догоняй!» — его можно купить отдельно.",
    "В канал не входят «Читай и догоняй!» и сайт «Техника чтения» — они продаются отдельно.")

# ---------- техника чтения: два РАЗНЫХ тренажёра ----------
READING_MARK = "Что выбираете: 1 или 2?"
READING = (
    "1️⃣ **«Техника чтения»** — сайт, проверка скорости\n"
    "💰 1 месяц — 1 000 ₸ / 220 ₽ / 29 000 сум / 220 сом\n"
    "💰 3 месяца — 2 500 ₸ / 550 ₽ / 73 000 сум / 540 сом\n"
    "💰 1 год — 5 000 ₸ / 1 100 ₽ / 148 000 сум / 1 100 сом\n\n"
    "2️⃣ **«Читай и догоняй!»** — файл для доски, тренировка\n"
    "💰 2 490 ₸ / 550 ₽ / 73 000 сум / 540 сом\n\n"
    f"**{READING_MARK}**\n"
    "Если сайт — напишите срок и вашу почту."
)
_READING = re.compile(r"техник\w*\s+чтени|скорочт|(скорост|проверк)\w*\s+чтени|чита[йи]\w*\s+и\s+догон|"
                      r"оқу\s+(техника|жылдамды)|o[‘'`ʻ]?qish\s+(texnika|tezli)", re.I)
# жалобы и разговоры после покупки — рекламу не шлём
_TROUBLE = re.compile(r"не\s*(работа|открыва|заход|захож|могу\s*(войти|зайти)|приш|вид)|ошибк|оплатил|перевел|перевёл|"
                      r"\bчек\b|возврат|закончил|продл", re.I)


def is_reading(text):
    t = text or ""
    return bool(_READING.search(t)) and not _TROUBLE.search(t) and ORDER_MARK not in t.lower()


def is_bot_text(text):
    """Это сообщение отправил бот (а не Ильмира сама)? Узнаём по первой строке."""
    norm = lambda s: re.sub(r"[*`]", "", (s or "").strip()).split("\n")[0].strip()
    first = norm(text)
    own = {norm(p) for s in SECTIONS.values() for p in split(s)}
    return first.startswith("🌸 Здравствуйте") or first in own or is_ask(text)


def is_ask(text):
    """Бот спросил, какая игра нужна, — значит, на следующее сообщение тоже надо ответить."""
    return any(x in (text or "") for x in ("Какая игра вас интересует?", "просто напишите её название"))

# ---------- что спрашивают ----------
_CHANNEL = re.compile(r"канал|все игры|всех игр|подписк", re.I)
_COURSE = re.compile(r"\bкурс|научит|научиться|обуча\w* (созданию|делать|создавать)|"
                     r"(делать|создавать|создать|сделать) (такие |свои |подобные )?игр", re.I)
_PAY = re.compile(r"реквизит|номер\w* карт|куда (платить|оплат|перев|скин)|как (мне )?(оплат|заплат)|каспи|kaspi", re.I)
_BUY = re.compile(r"как (можно |мне )?(купить|заказать|приобрести|получить|сделать заказ|сделать|можно)|сколько сто[ия]т|"
                  r"\bцен[аыу]|прайс|каталог|хочу купить|қанша|қалай ал|қалай жаса|qancha|qanday|кантип|канча", re.I)
_POLITE = re.compile(r"[\W_]*(?:(?:спасибо\w*|рахмет|rahmat|благодарю|хорошо|ок|okay|ok|ладно|понятно|понял[аи]?|жду|да|нет|"
                     r"отлично|супер|большое|огромное|вам|большой)\b[\W_]*)*", re.I)

# как люди называют игры → точное название в каталоге
SYNONYMS = [
    (r"(?<!\w)цвет(ок|ка|ку)(?!\w)|опылени", ["Строение цветка"]),
    # игра на заказ «с космосом» и «таблица умножения с ракетами» — не эта игра
    (r"^(?![\s\S]*(на заказ|таблиц|умножен))[\s\S]*((?<!\w)солнечн\w*\s+(систем|бур)|(?<!\w)космос|(?<!\w)космическ|"
     r"(?<!\w)планет(?!ар)|(?<!\w)астроном|(?<!\w)kosmos|фаз\w*\s+луны)", ["Солнечная система"]),
    (r"простокваш|матроскин", ["Зима в Простоквашино"]),
    (r"снегир|однородн", ["Снегири на ветке"]),
    # слово из рилса «РАЗБОР»; «разбор по составу», «разбор предложения» — это другие игры
    (r"^[^а-яё]*((хочу|можно|слово)[^а-яё]+)?разбор[ыа]?([^а-яё]+(пожалуйста|цена|хочу|можно|сколько стоит))?[^а-яё]*$|вид\w*\s+разбор|доск\w*\s+(по|для)\s+(урок\w*\s+)?русск", ["Доска по русскому языку"]),
    (r"синтакс|(?<!однородны[ехй] )(?<!однородными )(?<!однородным )член\w* предложени|разбор\w* предложени|словосочетани", ["Словосочетание и члены предложения"]),
    # просто «фонетика» — это обе игры; названа одна из них — только она
    (r"фонетическ|звуко-?буквенн|фонетик(?!\w*\W+(разбери|с круж))", ["Фонетика: разбери слово", "Звуковой экспресс"]),
    (r"морфемн|состав\w* слов|по составу", ["Морфемная лаборатория"]),
    (r"част\w* речи|морфологическ", ["Тренажёр «Части речи»"]),
    (r"слог|перенос|ударени", ["Слоги и ударение"]),
    (r"склонени", ["Доска для склонения"]),
    (r"орфограф|орфограмм|словарн\w* диктант", ["Орфографический тренажёр"]),
    (r"умн\w* доск", ["Умная доска"]),
    (r"акылды|ақылды", ["Ақылды тақта"]),
    (r"сво\w* игр", ["Своя игра — конструктор"]),
    (r"числярик", ["Числярики — сложение и вычитание до 100"]),
    (r"состав\w* числа", ["Состав числа — Вишнёвый сад", "Состав числа: до 10, до 20, с переходом"]),
    (r"падеж", ["Падежный квест", "Пингвины и снежки: падежи"]),
    (r"формул\w* сч[её]т", ["Формула счёта"]),
    (r"гонк", ["Формула счёта", "Гонки"]),
    (r"\bквиз|викторин", ["Новогодний квиз 2027"]),
]

# ---------- цены из каталога ----------
_catalog = None


def _money(p):
    f = lambda v: f"{v:,}".replace(",", " ")
    return f"🇰🇿 {f(p['kzt'])} ₸ · 🇷🇺 {f(p['rub'])} ₽ · 🇺🇿 {f(p['uzs'])} сум · 🇰🇬 {f(p['kgs'])} сом"


def parse_catalog(html):
    """{название игры: цена} — по тем же правилам, что на сайте (функция priceOf в каталоге)."""
    consts = {k: {a: int(b) for a, b in re.findall(r"(\w+):(\d+)", v)}
              for k, v in re.findall(r"const (\w+) = \{(kzt:[^}]*)\}", html)}
    lists = {}
    for k, v in re.findall(r"const (\w+) = \[([^\]]*)\];", html):
        names = re.findall(r'"([^"]+)"', v)
        for spread in re.findall(r"\.\.\.(\w+)", v):
            names = lists.get(spread, []) + names
        lists[k] = names
    expr = re.search(r"const priceOf = g => (.+?);\s*$", html, re.M).group(1)
    # названия, вынесенные в константы: const ZK = "Зимняя копилка…", ZK_MINI = "…";
    strs = dict(re.findall(r'\b([A-Z][A-Z0-9_]*) = "([^"]*)"', html))
    expr = re.sub(r"g\.name===([A-Z][A-Z0-9_]*)\b",
                  lambda m: f'g.name==="{strs[m.group(1)]}"' if m.group(1) in strs else m.group(0), expr)
    quoted = re.findall(r'"([^"]*)"', expr)
    expr = re.sub(r'"[^"]*"', "#", expr)  # в названиях бывает «:» — убираем их до разбора
    # подписки с несколькими сроками: const TCH_TARIFFS = [["1 месяц", TCH_P1], ...]
    tariffs = {k: re.findall(r'\["([^"]+)",\s*(\w+)\]', v)
               for k, v in re.findall(r"const (\w+) = (\[\[.*?\]\]);", html)}

    def price(value):
        value = value.strip()
        if value in consts:
            return _money(consts[value])
        t = re.fullmatch(r"(\w+)\[\w+\]\[1\]", value)  # TCH_TARIFFS[tch][1] — цена выбранного срока
        if t and t.group(1) in tariffs:
            return "\n".join(f"{term} — {_money(consts[c])}" for term, c in tariffs[t.group(1)] if c in consts)
        return None  # непонятное правило — эту игру просто не называем

    rules, qi = [], 0
    *branches, default = re.split(r":(?![^\[]*\])", expr)  # «:» внутри [..] не делит ветки
    for b in branches:
        cond, value = b.rsplit("?", 1)
        n = cond.count("#")
        names = set(quoted[qi:qi + n]); qi += n
        for lst in re.findall(r"(\w+)\.includes\(g\.name\)", cond):
            names |= set(lists.get(lst, []))
        rules.append((names, price(value)))
    default = price(default)
    games = re.findall(r'name:"([^"]+)",\s*subject:', html)
    out = {g: next((p for names, p in rules if g in names), default) for g in games}
    # подписки на сайты: цена за 1 месяц, как подписано в каталоге
    return {g: p + (" · за 1 месяц" if "(подписка)" in g else "") for g, p in out.items() if p}


def catalog():
    global _catalog
    if _catalog is None:
        try:
            with urllib.request.urlopen(CATALOG, timeout=20) as r:
                _catalog = parse_catalog(r.read().decode("utf-8", "replace"))
        except Exception as e:  # каталог недоступен — про игры отвечаем общим приветствием
            print("каталог недоступен:", type(e).__name__, e, flush=True)
            _catalog = {}
    return _catalog


def find_games(text, prices, strict=False):
    """strict — для отправки файлов: если игра названа полностью, похожие не добавляем."""
    t = (text or "").lower()
    found = []
    short = lambda n: re.split(r" — | · |: | \(", n)[0].strip()  # «Ёлка пожеланий — видео…» → «Ёлка пожеланий»
    if strict:
        flat = lambda s: re.sub(r"[«»\"!]", "", s.lower().replace("ё", "е"))
        full = [n for n in prices if flat(n) in flat(t)]
        full = [n for n in full if not any(n != x and flat(n) in flat(x) for x in full)]
        if full:
            return full
    for pat, names in SYNONYMS:
        if re.search(pat, t):
            found += [p for n in names for p in prices if p == n or short(p) == n]
    norm = lambda s: re.sub(r"[«»\"!]", "", s.lower().replace("ё", "е"))
    found += [n for n in prices if len(short(n)) > 5 and norm(short(n)) in norm(t)]
    return list(dict.fromkeys(found))


def parse_order(text, prices):
    """Заказ из каталога → (игры, остальное). Строка: «1. Тренажёр Название (Предмет, 1–4 кл.) — …»"""
    games, other = [], []
    for line in (text or "").splitlines():
        m = re.match(r"\s*\d+\.\s+(.+)", line)
        if m:
            body = m.group(1).strip()
            fit = [n for n in prices if body.startswith(n) or body.startswith("Тренажёр " + n)]
            games.append(max(fit, key=len)) if fit else other.append(body)
        elif line.startswith("⭐"):
            other.append("доступ к Telegram-каналу")
        elif line.startswith("🎓"):
            other.append("курс по созданию игр")
        elif line.startswith(("Игра на заказ", "📣")):
            other.append(line.strip())
    return games, other


def has_payment(text):
    """В этом сообщении были реквизиты?"""
    norm = lambda s: re.sub(r"[*`]", "", s or "").strip().split("\n")[0].strip()
    return bool(norm(text)) and norm(text) == norm(SECTIONS["РЕКВИЗИТЫ"])


def pick_reply(text, prices=None, first=True):
    """(вид ответа, текст ответа). Части разделены строкой «---». Текст None — отвечать не нужно.
    first — человек пишет впервые, начинаем с «Здравствуйте»."""
    S, hi = SECTIONS, HI if first else ""
    t = (text or "").lower()
    pay = [S["РЕКВИЗИТЫ"], S["ПОСЛЕ ОПЛАТЫ"].split("\n")[0]]
    if ORDER_MARK in t:
        return "спасибо за заказ", join([S["СПАСИБО ЗА ЗАКАЗ"].split("\n")[0], *pay])
    if "хочу заказать рекламу" in t or _TROUBLE.search(t):
        return "ответите вы", hi + WILL_ANSWER
    prices = catalog() if prices is None else prices
    if is_reading(t):
        return "техника чтения", join([hi + READING, *pay])
    games = find_games(t, prices)
    t = t.replace("(подписка)", "")  # это из названия сайта, а не вопрос о канале
    blocks, kinds = [], []
    if games:
        kinds.append("игра")
        lines = "\n\n".join(f"🧩 **{g}**\n{prices[g]}" + (f"\n{SETS[g]['о комплекте']}" if SETS.get(g, {}).get("о комплекте") else "") for g in games[:4])
        blocks.append(hi + lines + (f"\n\n📖 Остальные — в каталоге:\n{CATALOG}" if len(games) > 4 else ""))
    if _CHANNEL.search(t):
        kinds.append("канал")
        blocks.append(S["КАНАЛ"] if blocks else hi + S["КАНАЛ"])
    if _COURSE.search(t):
        kinds.append("курс")
        blocks.append(S["КУРС"] if blocks else hi + S["КУРС"])
    if blocks:
        return " + ".join(kinds), join([*blocks, *pay])
    if _PAY.search(t):
        return "реквизиты", join([hi.strip(), *pay])
    if _BUY.search(t):
        return "как купить", hi + HOW_TO_BUY
    if t.strip() and _POLITE.fullmatch(t):
        return "вежливость", None
    return "приветствие", ASK_GAME


def join(parts):
    return "\n---\n".join(p for p in parts if p)


def split(text):
    """Строка «---» делит текст на отдельные сообщения."""
    parts, cur = [], []
    for line in text.splitlines():
        if line.strip() == "---":
            parts.append("\n".join(cur).strip())
            cur = []
        else:
            cur.append(line)
    parts.append("\n".join(cur).strip())
    return [p for p in parts if p]
