"""Rasm kartochkalar (Pillow). Shrift: fonts/Montserrat; logo: logo.png."""
import hashlib
import io
import os
import time
from functools import lru_cache

import requests
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from util import norm_uz

BASE = os.path.dirname(os.path.abspath(__file__))
W = H = 1080
GOLD = (212, 175, 55)
RED = (226, 56, 56)
WHITE = (245, 245, 245)
GREY = (170, 170, 170)

BRAND = {"text": "UZ MADRISTA  •  t.me/uzmardista"}
USE_LOGOS = os.getenv("USE_TEAM_LOGOS", "1") != "0"
LOGO_CACHE = os.path.join(BASE, "cache")

_FONT_FILES = {
    True: ["Montserrat[wght].ttf", "Montserrat-Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "arialbd.ttf"],
    False: ["Montserrat[wght].ttf", "Montserrat-Regular.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "arial.ttf"],
}
_DIRS = [
    os.path.join(BASE, "fonts"),
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/truetype/liberation",
    "C:/Windows/Fonts",
    "/Library/Fonts",
    "/System/Library/Fonts/Supplemental",
]


@lru_cache(maxsize=256)
def font(size, bold=True):
    size = int(size)
    for d in _DIRS:
        for n in _FONT_FILES[bold]:
            p = os.path.join(d, n)
            if os.path.exists(p):
                f = ImageFont.truetype(p, size)
                if "[wght]" in n:
                    try:
                        f.set_variation_by_name("Bold" if bold else "Medium")
                    except Exception:
                        pass
                return f
    return ImageFont.load_default()


def N(s):
    return norm_uz(str(s))


def tw(d, t, f):
    return d.textlength(N(t), font=f)


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in N(text).split():
        t = (cur + " " + w).strip()
        if tw(d, t, f) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(d, text, maxw, maxlines, start, minsize=26, bold=True):
    size = start
    while size >= minsize:
        f = font(size, bold)
        lines = wrap(d, text, f, maxw)
        if len(lines) <= maxlines and all(tw(d, l, f) <= maxw for l in lines):
            return f, lines
        size -= 4
    f = font(minsize, bold)
    lines = wrap(d, text, f, maxw)[:maxlines]
    if lines and tw(d, lines[-1], f) > maxw:  # juda uzun so'z: qirqib, ko'p nuqta qo'yamiz
        t = lines[-1]
        while t and tw(d, t + "…", f) > maxw:
            t = t[:-1]
        lines[-1] = t + "…"
    return f, lines or [""]


def center(d, text, f, y, fill, x0=0, x1=W):
    d.text(((x0 + x1 - tw(d, text, f)) / 2, y), N(text), font=f, fill=fill)


def _circle(img, size):
    img = img.convert("RGBA").resize((size, size))
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    img.putalpha(mask)
    return img


@lru_cache(maxsize=1)
def _brand_logo():
    p = os.path.join(BASE, "logo.png")
    return _circle(Image.open(p), 180) if os.path.exists(p) else None


def base():
    img = Image.new("RGB", (W, H), (6, 6, 6))
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse((190, -260, 890, 440), fill=(82, 60, 8))
    g.ellipse((-200, 820, 500, 1300), fill=(36, 27, 4))
    g.ellipse((580, 820, 1280, 1300), fill=(36, 27, 4))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = ImageChops.add(img, glow)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((22, 22, W - 22, H - 22), radius=44, outline=GOLD, width=5)
    d.rounded_rectangle((36, 36, W - 36, H - 36), radius=34, outline=(90, 72, 20), width=1)
    logo = _brand_logo()
    if logo:
        img.paste(logo, ((W - 180) // 2, 60), logo)
    center(d, BRAND["text"], font(30), H - 96, GOLD)
    return img, d


def pill(d, text, y, f=None, color=GOLD, ink=(10, 10, 10)):
    f = f or font(34)
    w = tw(d, text, f)
    x0, x1 = (W - w) / 2 - 34, (W + w) / 2 + 34
    d.rounded_rectangle((x0, y, x1, y + 64), radius=32, fill=color)
    d.text(((W - w) / 2, y + 11), N(text), font=f, fill=ink)


def to_bytes(img):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=92)
    return buf.getvalue()


def _fetch_logo(url):
    """Jamoa logosini yuklaydi va diskda 14 kun saqlaydi (har safar tarmoqqa chiqmaydi)."""
    os.makedirs(LOGO_CACHE, exist_ok=True)
    path = os.path.join(LOGO_CACHE, hashlib.sha1(url.encode()).hexdigest() + ".png")
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < 14 * 86400:
        return Image.open(path).convert("RGBA")
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    im = Image.open(io.BytesIO(r.content)).convert("RGBA")
    im.save(path)
    return im


def team_logo(name, url, size):
    if url and USE_LOGOS:
        try:
            im = _fetch_logo(url)
            im.thumbnail((size, size), Image.LANCZOS)
            return im
        except Exception:
            pass
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, size - 4, size - 4), outline=GOLD, width=6)
    ini = "".join(w[0] for w in name.split()[:2]).upper() or "?"
    f = font(size * 0.38)
    d.text(((size - tw(d, ini, f)) / 2, size * 0.3), N(ini), font=f, fill=WHITE)
    return im


# ───────────────────────── kartochkalar ─────────────────────────
def news_card(title, tag, breaking=False):
    img, d = base()
    if breaking:
        pill(d, tag, 272, color=RED, ink=WHITE)
    else:
        pill(d, tag, 272)
    d.line((440, 360, 640, 360), fill=GOLD, width=5)
    f, lines = fit(d, title, 900, 7, 84, 38)
    lh = int(f.size * 1.22)
    y = 390 + (540 - lh * len(lines)) / 2
    for l in lines:
        center(d, l, f, y, WHITE)
        y += lh
    return to_bytes(img)


def match_card(league, home, away, hs, as_, headline, sub="", live=False):
    """home/away: {"name":..., "logo":...}; hs/as_ None bo'lsa 'VS' chiqadi."""
    img, d = base()
    pill(d, league.upper(), 272)
    accent = RED if live else GOLD
    f, lines = fit(d, headline, 860 if live else 900, 1, 76, 40)
    center(d, lines[0], f, 362, accent)
    if live:  # qizil nuqta (shriftda "●" belgisi bo'lmasligi mumkin, shuning uchun chizamiz)
        x = (W - tw(d, lines[0], f)) / 2 - 56
        cy = 362 + f.size * 0.62
        d.ellipse((x, cy - 15, x + 30, cy + 15), fill=RED)
    size = 250
    for cx, t in ((235, home), (845, away)):
        lg = team_logo(t["name"], t.get("logo"), size)
        img.paste(lg, (int(cx - lg.width / 2), int(470 + (size - lg.height) / 2)), lg)
        nf, nl = fit(d, t["name"], 340, 2, 44, 28)
        y = 750
        for l in nl:
            center(d, l, nf, y, WHITE, cx - 175, cx + 175)
            y += int(nf.size * 1.2)
    if hs is None:
        center(d, "VS", font(110), 540, WHITE, 380, 700)
    else:
        center(d, f"{hs} : {as_}", font(130), 520, WHITE, 350, 730)
    if sub:
        sf, sl = fit(d, sub, 900, 1, 40, 24, bold=False)
        center(d, sl[0], sf, 880, GREY)
    return to_bytes(img)


def digest_card(title, date_text, rows):
    """rows: [(vaqt, uy, mehmon, liga_qisqa), ...] — eng ko'pi bilan 9 ta."""
    img, d = base()
    pill(d, title.upper(), 272)
    center(d, "BUGUNGI O‘YINLAR", font(60), 356, GOLD)
    center(d, date_text, font(30, False), 432, GREY)
    rows = rows[:9]
    n = max(1, len(rows))
    rh = min(64, 470 // n)
    y = 490
    size = min([fit(d, f"{h}  —  {a}", 560, 1, int(rh * 0.6), 18)[0].size for _, h, a, _ in rows] or [30])
    f = font(size)  # barcha qatorlar bir xil o'lchamda
    for t, h, a, lg in rows:
        text = fit(d, f"{h}  —  {a}", 560, 1, size, size)[1][0]
        yy = y + (rh - f.size) / 2 - 4
        d.text((86, yy), N(t), font=f, fill=GOLD)
        d.text((230, yy), text, font=f, fill=WHITE)
        sf = font(max(16, int(rh * 0.36)), False)
        d.text((W - 86 - tw(d, lg, sf), y + (rh - sf.size) / 2 - 2), N(lg), font=sf, fill=GREY)
        y += rh
    return to_bytes(img)


def roundup_card(date_text, rows):
    """rows: [(liga_qisqa, uy, uy_gol, mehmon_gol, mehmon, ajratish), ...] — 8 tagacha."""
    img, d = base()
    pill(d, "KECHA NATIJALARI", 272)
    center(d, date_text, font(30, False), 352, GREY)
    rows = rows[:8]
    n = max(1, len(rows))
    rh = min(78, 560 // n)
    y = 410
    for lg, h, hs, as_, a, hl in rows:
        if hl:
            d.rounded_rectangle((60, y - 2, W - 60, y + rh - 8), radius=14, fill=GOLD)
        ink = (12, 12, 12) if hl else WHITE
        nf = font(int(rh * 0.42))
        hf, hl_ = fit(d, h, 330, 1, nf.size, 18)
        af, al_ = fit(d, a, 330, 1, nf.size, 18)
        ty = y + (rh - 8 - hf.size) / 2 - 3
        d.text((90, ty), hl_[0], font=hf, fill=ink)
        d.text((W - 90 - tw(d, al_[0], af), ty), N(al_[0]), font=af, fill=ink)
        center(d, f"{hs} : {as_}", font(int(rh * 0.5)), y + (rh - 8 - rh * 0.5) / 2 - 6, ink, 440, 640)
        y += rh
    return to_bytes(img)


def stats_card(league, home, away, hs, as_, rows, headline="O‘YIN STATISTIKASI"):
    """rows: [(nom, uy_qiymat, mehmon_qiymat), ...] (6 tagacha)"""
    img, d = base()
    pill(d, league.upper(), 272)
    f, lines = fit(d, headline, 900, 1, 60, 36)
    center(d, lines[0], f, 352, GOLD)
    for cx, t in ((190, home), (890, away)):
        lg = team_logo(t["name"], t.get("logo"), 150)
        img.paste(lg, (int(cx - lg.width / 2), 430), lg)
        nf, nl = fit(d, t["name"], 300, 1, 30, 20)
        center(d, nl[0], nf, 592, WHITE, cx - 160, cx + 160)
    center(d, f"{hs} : {as_}", font(120), 440, WHITE, 340, 740)
    y = 650
    for label, hv, av in rows[:6]:
        center(d, label, font(30, False), y + 8, GREY, 340, 740)
        d.text((150, y), N(hv), font=font(42), fill=WHITE)
        w = tw(d, str(av), font(42))
        d.text((930 - w, y), N(av), font=font(42), fill=WHITE)
        d.line((140, y + 58, 940, y + 58), fill=(60, 48, 12), width=1)
        y += 64
    return to_bytes(img)


def table_card(league, rows, highlight="Real Madrid", title="JADVAL"):
    """rows: [(o'rin, jamoa, o'yin, g', d, m, gollar_farqi, ochko), ...]"""
    img, d = base()
    pill(d, league.upper(), 272)
    center(d, title, font(50), 344, GOLD)
    cols = [("#", 100), ("", 0), ("O", 610), ("G", 680), ("D", 750), ("M", 820), ("+/-", 895), ("Och", 985)]
    hf = font(26, False)
    for name, cx in cols:
        if name:
            center(d, name, hf, 410, GREY, cx - 40, cx + 40)
    y = 448
    rf = font(32)
    for r in rows[:10]:
        hl = highlight and highlight.lower() in r[1].lower()
        if hl:
            d.rounded_rectangle((70, y - 2, W - 70, y + 46), radius=14, fill=GOLD)
        col = (12, 12, 12) if hl else WHITE
        center(d, str(r[0]), rf, y + 2, col, 60, 140)
        tf, tl = fit(d, r[1], 400, 1, 32, 20)
        d.text((165, y + 2), tl[0], font=tf, fill=col)
        for (name, cx), val in zip(cols[2:], r[2:]):
            center(d, str(val), rf, y + 2, col, cx - 40, cx + 40)
        y += 52
    return to_bytes(img)
