# -*- coding: utf-8 -*-
"""Тексты автоответчика Telegram и выбор ответа по смыслу сообщения.

Настоящие тексты (с реквизитами) хранятся в СКРЫТОМ секрете GitHub TG_TEXTS,
а не здесь — репозиторий публичный. Менять их: файл «тексты_с_реквизитами.txt» на компьютере,
затем  python -X utf8 обновить_тексты.py
Цены игр берутся с сайта каталога (так же, как их считает сам каталог).
"""
import os
import re
import urllib.request

CATALOG = "https://kik198195-lab.github.io/katalog-igr/"

# Через сколько дней молчания здороваться с человеком снова
PAUSE_DAYS = 14

# Человек прислал заказ из каталога (в тексте есть эти слова)
ORDER_MARK = "хочу заказать из каталога"

# Запасные тексты — если секрета TG_TEXTS нет (реквизитов здесь нет специально)
DEFAULTS = {
    "ПРИВЕТСТВИЕ": ("🌸 Здравствуйте! Добро пожаловать!\n"
                    "🎮 Готовые интерактивные игры и тренажёры для уроков.\n\n"
                    f"📖 Каталог игр с ценами и видео:\n{CATALOG}"),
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

# ---------- что спрашивают ----------
_CHANNEL = re.compile(r"канал|все игры|всех игр|подписк", re.I)
_COURSE = re.compile(r"курс|научит|научиться|обуча\w* (созданию|делать|создавать)|"
                     r"(делать|создавать|создать|сделать) (такие |свои |подобные )?игр", re.I)

# как люди называют игры → точное название в каталоге
SYNONYMS = [
    (r"синтакс|член\w* предложени|разбор\w* предложени|словосочетани", ["Словосочетание и члены предложения"]),
    (r"фонетическ|звуко-?буквенн|фонетик", ["Фонетика: разбери слово"]),
    (r"морфемн|состав\w* слов|по составу", ["Морфемная лаборатория"]),
    (r"част\w* речи|морфологическ", ["Тренажёр «Части речи»"]),
    (r"слог|перенос|ударени", ["Слоги и ударение"]),
    (r"склонени", ["Доска для склонения"]),
    (r"орфограф|орфограмм|словарн\w* диктант", ["Орфографический тренажёр"]),
    (r"скорочтени|техник\w* чтени|читай и догоняй", ["Читай и догоняй! — скорочтение"]),
    (r"умн\w* доск", ["Умная доска"]),
    (r"акылды|ақылды", ["Ақылды тақта"]),
    (r"сво\w* игр", ["Своя игра — конструктор"]),
    (r"числярик", ["Числярики — сложение и вычитание до 100"]),
    (r"состав\w* числа", ["Состав числа — Вишнёвый сад", "Состав числа: до 10, до 20, с переходом"]),
    (r"падеж", ["Падежный квест", "Пингвины и снежки: падежи"]),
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
    rules, qi = [], 0
    *branches, default = expr.split(":")
    for b in branches:
        cond, const = b.rsplit("?", 1)
        n = cond.count("#")
        names = set(quoted[qi:qi + n]); qi += n
        for lst in re.findall(r"(\w+)\.includes\(g\.name\)", cond):
            names |= set(lists[lst])
        rules.append((names, consts[const.strip()]))
    default = consts[default.strip()]
    games = re.findall(r'name:"([^"]+)",\s*subject:', html)
    return {g: _money(next((p for names, p in rules if g in names), default)) for g in games}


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


def find_games(text, prices):
    t = (text or "").lower()
    found = []
    for pat, names in SYNONYMS:
        if re.search(pat, t):
            found += [n for n in names if n in prices]
    found += [n for n in prices if len(n) > 5 and n.lower() in t]
    return list(dict.fromkeys(found))


def pick_reply(text, prices=None):
    """(вид ответа, текст ответа). Части разделены строкой «---»."""
    S = SECTIONS
    t = (text or "").lower()
    pay = [S["РЕКВИЗИТЫ"], S["ПОСЛЕ ОПЛАТЫ"]]
    if ORDER_MARK in t:
        return "спасибо за заказ", join([S["СПАСИБО ЗА ЗАКАЗ"], *pay])
    prices = catalog() if prices is None else prices
    games = find_games(t, prices)
    blocks, kinds = [], []
    if games:
        kinds.append("игра")
        lines = "\n\n".join(f"🧩 **{g}**\n{prices[g]}" for g in games)
        blocks.append(f"🌸 Здравствуйте!\n\n{lines}\n\n📖 Все игры с видео — в каталоге:\n{CATALOG}")
    if _CHANNEL.search(t):
        kinds.append("канал")
        blocks.append(S["КАНАЛ"] if blocks else "🌸 Здравствуйте!\n\n" + S["КАНАЛ"])
    if _COURSE.search(t):
        kinds.append("курс")
        blocks.append(S["КУРС"] if blocks else "🌸 Здравствуйте!\n\n" + S["КУРС"])
    if not blocks:
        return "приветствие", join([S["ПРИВЕТСТВИЕ"], S["КАНАЛ"], *pay])
    return " + ".join(kinds), join([*blocks, *pay])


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
