"""Erkin litsenziyali foto (Wikimedia Commons), foto-kartochka va maydondagi tarkib rasmi."""
import io
import re

import requests
from PIL import Image, ImageDraw, ImageOps

import cards
from util import clean_html

API = "https://en.wikipedia.org/w/api.php"
UA = {"User-Agent": "UzMadristaBot/3.1 (Telegram sport channel bot)"}
FREE = ("cc by", "cc0", "public domain", "pd")


def _query(**params):
    r = requests.get(API, params={"action": "query", "format": "json", "formatversion": 2,
                                  "redirects": 1, **params}, headers=UA, timeout=20)
    r.raise_for_status()
    return r.json()["query"]["pages"][0]


def summary(title):
    return (_query(titles=title, prop="extracts", exintro=1, explaintext=1).get("extract") or "")[:1800]


def photo(title):
    """(rasm, mualliflik yozuvi, fayl havolasi) yoki None. Faqat erkin litsenziya."""
    try:
        name = _query(titles=title, prop="pageimages", piprop="name", pilicense="free").get("pageimage")
        if not name:
            return None
        info = _query(titles="File:" + name, prop="imageinfo", iiprop="url|extmetadata",
                      iiurlwidth=1280)["imageinfo"][0]
        meta = info.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "")
        if not lic.lower().startswith(FREE):
            return None
        author = clean_html(meta.get("Artist", {}).get("value", "")).strip()[:50] or "noma'lum muallif"
        r = requests.get(info.get("thumburl") or info["url"], headers=UA, timeout=30)
        r.raise_for_status()
        img = Image.open(io.BytesIO(r.content)).convert("RGB")
        return img, f"Foto: {author} / {lic} / Wikimedia Commons", info.get("descriptionurl", "")
    except Exception:
        return None


def match_story(stories, text):
    low = text.lower()
    for s in stories:
        if any(re.search(rf"\b{re.escape(k)}", low) for k in s.get("match", [])):
            return s
    return None


def photo_card(pic, credit, title, tag):
    W = cards.W
    img = ImageOps.fit(pic, (W, W), Image.LANCZOS, centering=(0.5, 0.2))
    shade = Image.new("L", (1, W))
    shade.putdata([int(max(0, min(1, (y - 480) / 330)) * 235) for y in range(W)])
    img.paste((0, 0, 0), (0, 0), shade.resize((W, W)))
    d = ImageDraw.Draw(img)
    logo = cards._brand_logo()
    if logo:
        small = logo.resize((120, 120), Image.LANCZOS)
        img.paste(small, (40, 40), small)
    cards.pill(d, tag, 660)
    f, lines = cards.fit(d, title, 960, 4, 66, 36)
    y = 750
    for line in lines:
        cards.center(d, line, f, y, cards.WHITE)
        y += int(f.size * 1.18)
    cards.center(d, cards.BRAND["text"], cards.font(28), W - 80, cards.GOLD)
    cards.center(d, credit, cards.font(16, False), W - 36, cards.GREY)
    return cards.to_bytes(img)


def _line(pos):
    base = pos.split("-")[0]
    if base in ("G", "GK"):
        return 0
    if base in ("LB", "RB", "CB", "CD", "D", "SW", "LWB", "RWB"):
        return 1
    if base.endswith("DM"):
        return 2
    if base.endswith("AM"):
        return 4
    if base in ("F", "CF", "ST", "LF", "RF", "LW", "RW", "W", "S"):
        return 5
    return 3


def _side(pos):
    if pos.startswith("L"):
        return -2
    if pos.startswith("R"):
        return 2
    return -1 if pos.endswith("-L") else 1 if pos.endswith("-R") else 0


def lineup_card(team, formation, players):
    W = cards.W
    img = Image.new("RGB", (W, W), (8, 52, 30))
    d = ImageDraw.Draw(img)
    white = (150, 185, 165)
    d.rectangle((40, 170, W - 40, 990), outline=white, width=3)
    d.line((40, 580, W - 40, 580), fill=white, width=3)
    d.ellipse((430, 470, 650, 690), outline=white, width=3)
    d.rectangle((290, 860, 790, 990), outline=white, width=3)
    d.rectangle((290, 170, 790, 300), outline=white, width=3)
    cards.center(d, f"{team.upper()}  {formation}", cards.font(48), 40, cards.WHITE)
    cards.center(d, "ASOSIY TARKIB", cards.font(30), 112, cards.GOLD)
    xi = sorted((p for p in players if p["starter"]), key=lambda p: _line(p["pos"]))
    shape = [int(n) for n in re.findall(r"\d", formation)]
    rows = {}
    if len(xi) == 11 and sum(shape) == 10:
        start = 0
        for k, n in enumerate([1] + shape):
            rows[k], start = xi[start:start + n], start + n
    else:
        for p in xi:
            rows.setdefault(_line(p["pos"]), []).append(p)
    keys = sorted(rows)
    for i, k in enumerate(keys):
        y = 910 - i * (670 / max(1, len(keys) - 1))
        row = sorted(rows[k], key=lambda p: _side(p["pos"]))
        for j, p in enumerate(row):
            x = 40 + (W - 80) * (j + 0.5) / len(row)
            d.ellipse((x - 30, y - 42, x + 30, y + 18), fill=cards.GOLD, outline=cards.WHITE, width=3)
            f, name = cards.fit(d, p["short"], (W - 100) / len(row), 1, 28, 18)
            d.text((x - cards.tw(d, name[0], f) / 2, y + 24), cards.N(name[0]), font=f, fill=cards.WHITE)
    logo = cards._brand_logo()
    if logo:
        small = logo.resize((110, 110), Image.LANCZOS)
        img.paste(small, (40, 35), small)
    cards.center(d, cards.BRAND["text"], cards.font(30), 1022, cards.GOLD)
    return cards.to_bytes(img)


def protocol_card(m):
    """O'yin qaydnomasi: hisob, gollar va kartochkalar daqiqasi bilan."""
    img, d = cards.base()
    home, away = m["home"], m["away"]
    cards.pill(d, "O‘YIN QAYDNOMASI", 262)
    f, lines = cards.fit(d, f"{home['name']}  {home['score']}:{away['score']}  {away['name']}", 960, 1, 48, 26)
    cards.center(d, lines[0], f, 345, cards.WHITE)
    events = [(g, "O‘Z DARVOZASIGA" if g["own"] else "GOL (PEN.)" if g["pen"] else "GOL", cards.GOLD)
              for g in m["goals"]]
    events += [(r, "QIZIL", cards.RED) for r in m["reds"]]
    events += [(y, "SARIQ", (240, 210, 40)) for y in m.get("yellows", [])]
    events.sort(key=lambda e: [int(n) for n in re.findall(r"\d+", e[0]["minute"])])
    # joy yetmasa, avval sariq kartochkalar tushirib qoldiriladi
    while len(events) > 13 and any(e[1] == "SARIQ" for e in events):
        events.remove([e for e in events if e[1] == "SARIQ"][-1])
    for i, (e, kind, color) in enumerate(events[:13]):
        y = 430 + i * 42
        team = home["name"] if e["team"] == home["id"] else away["name"]
        d.text((90, y), e["minute"], font=cards.font(26), fill=cards.GREY)
        d.text((200, y), cards.N(kind), font=cards.font(22), fill=color)
        nf, name = cards.fit(d, f"{e['who']} ({team})", 540, 1, 26, 18)
        d.text((450, y), cards.N(name[0]), font=nf, fill=cards.WHITE)
    return cards.to_bytes(img)
