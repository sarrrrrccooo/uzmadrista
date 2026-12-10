"""Umumiy yordamchi funksiyalar: matn, vaqt, heshteg, tekshiruvlar."""
import html
import re
from datetime import timedelta, timezone

TZ = timezone(timedelta(hours=5))  # Toshkent

MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust",
          "sentabr", "oktabr", "noyabr", "dekabr"]


def esc(s):
    return html.escape(str(s or ""), quote=False)


# ───────────────────── o'zbek lotin imlosi ─────────────────────
_APOS = "'`’ʻʼ‘´"
_OG = re.compile(r"([oOgG])[" + re.escape(_APOS) + r"]")
_TAGS = re.compile(r"(<[^>]+>)")


def norm_uz(s):
    """o' g' belgilarini yagona o‘ g‘ ko‘rinishiga keltiradi (teglarga tegmaydi)."""
    if not s:
        return s

    def fix(txt):
        txt = _OG.sub(lambda m: m.group(1) + "‘", txt)
        return re.sub(r"(?<=\w)'(?=\w)", "’", txt)  # tutuq belgisi: ma’no, sa’y

    return "".join(p if p.startswith("<") and p.endswith(">") else fix(p) for p in _TAGS.split(s))


def has_cyrillic(s):
    return bool(re.search(r"[Ѐ-ӿ]", s or ""))


def clean_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()


def strip_md(s):
    return re.sub(r"[*_`#]+", "", s or "").strip()


# ───────────────────── raqamlarni tekshirish (gallyutsinatsiyaga qarshi) ─────────────────────
def numbers_in(s):
    return {n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", s or "")}


def numbers_ok(out_text, source_text):
    """Chiqishdagi har bir raqam manbada bo'lishi shart."""
    return numbers_in(out_text) <= numbers_in(source_text)


# ───────────────────── o'xshashlik (takrorlarni oldini olish) ─────────────────────
def words(t):
    return {w for w in re.findall(r"\w+", (t or "").lower()) if len(w) > 3}


def similar(a, b, thr=0.6):
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= thr


# ───────────────────── heshteglar ─────────────────────
TAG_MAP = [
    ("real madrid", "#RealMadrid"), ("реал мадрид", "#RealMadrid"),
    ("barcelona", "#Barcelona"), ("atletico", "#Atletico"), ("atlético", "#Atletico"),
    ("manchester city", "#ManCity"), ("manchester united", "#ManUnited"),
    ("liverpool", "#Liverpool"), ("arsenal", "#Arsenal"), ("chelsea", "#Chelsea"),
    ("bayern", "#Bayern"), ("dortmund", "#Dortmund"), ("juventus", "#Juventus"),
    ("inter milan", "#Inter"), ("ac milan", "#Milan"), ("napoli", "#Napoli"),
    ("psg", "#PSG"), ("paris saint", "#PSG"),
    ("la liga", "#LaLiga"), ("premier league", "#PremierLeague"), ("bundesliga", "#Bundesliga"),
    ("serie a", "#SerieA"), ("ligue 1", "#Ligue1"),
    ("champions league", "#ChempionlarLigasi"), ("europa league", "#YevropaLigasi"),
    ("khusanov", "#Husanov"), ("husanov", "#Husanov"), ("xusanov", "#Husanov"),
    ("shomurodov", "#Shomurodov"), ("fayzullaev", "#Fayzullayev"), ("fayzullayev", "#Fayzullayev"),
    ("uzbekistan", "#Ozbekiston"), ("o'zbekiston", "#Ozbekiston"), ("o‘zbekiston", "#Ozbekiston"),
    ("узбекистан", "#Ozbekiston"),
    ("mbapp", "#Mbappe"), ("bellingham", "#Bellingham"), ("vinicius", "#Vinicius"),
    ("vinícius", "#Vinicius"), ("yamal", "#Yamal"), ("haaland", "#Haaland"), ("salah", "#Salah"),
    ("ufc", "#UFC"), ("boxing", "#Boks"), ("boks", "#Boks"), ("jalolov", "#Jalolov"),
    ("tennis", "#Tennis"), ("formula 1", "#Formula1"), ("olympic", "#Olimpiada"),
    ("transfer", "#Transfer"),
]


def hashtags(*texts, default=(), limit=3):
    blob = " ".join(t for t in texts if t).lower()
    found = []
    for key, tag in TAG_MAP:
        if key in blob and tag not in found:
            found.append(tag)
    for d in default:
        if d not in found:
            found.append(d)
    return " ".join(found[:limit])


# ───────────────────── tinch soatlar ─────────────────────
def _mins(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def in_quiet(local_dt, start="00:30", end="07:00"):
    cur = local_dt.hour * 60 + local_dt.minute
    a, b = _mins(start), _mins(end)
    return (a <= cur < b) if a <= b else (cur >= a or cur < b)


# ───────────────────── Telegram HTML xavfsiz qisqartirish ─────────────────────
_TAG_RE = re.compile(r"(<[^>]+>)")


def vlen(s):
    """Telegram hisoblaydigan ko'rinadigan uzunlik (teglarsiz, UTF-16 birliklarida)."""
    txt = html.unescape(_TAG_RE.sub("", s))
    return len(txt.encode("utf-16-le")) // 2


def html_truncate(s, limit):
    """Teglarni buzmasdan, ko'rinadigan uzunlik bo'yicha qisqartiradi."""
    if vlen(s) <= limit:
        return s
    out, n, stack = [], 0, []
    for part in _TAG_RE.split(s):
        if not part:
            continue
        if part.startswith("<") and part.endswith(">"):
            out.append(part)
            m = re.match(r"</?([a-zA-Z]+)", part)
            if m:
                if part.startswith("</"):
                    if stack and stack[-1] == m.group(1):
                        stack.pop()
                else:
                    stack.append(m.group(1))
            continue
        txt = html.unescape(part)
        size = len(txt.encode("utf-16-le")) // 2
        if n + size <= limit - 1:
            out.append(part)
            n += size
            continue
        cut = txt[:max(limit - 1 - n, 0)]
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        out.append(esc(cut.rstrip()) + "…")
        break
    return "".join(out) + "".join(f"</{t}>" for t in reversed(stack))
