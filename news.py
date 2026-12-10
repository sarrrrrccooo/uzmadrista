"""Yangiliklar: yig'ish, takrorlarni birlashtirish, muhimlik bo'yicha tartiblash, AI orqali o'zbekcha yozish.

Faqat sarlavha + qisqa mazmun olinadi, matn AI tomonidan o'z so'zlari bilan qayta yoziladi,
har postda manba nomi va havolasi ko'rsatiladi. Rasm sifatida faqat o'z kartochkamiz ishlatiladi.
"""
import calendar
import json
import logging
import random
import re
import time
from urllib.parse import quote

import requests

from util import (clean_html, hashtags, has_cyrillic, norm_uz, numbers_ok, similar, strip_md, words)

log = logging.getLogger("uzmadrista.news")
UA = {"User-Agent": "Mozilla/5.0 (UzMadristaBot)"}

EDITIONS = {
    "en": "hl=en-US&gl=US&ceid=US:en",
    "uz": "hl=uz&gl=UZ&ceid=UZ:uz",
    "ru": "hl=ru&gl=UZ&ceid=UZ:ru",
}

# Har bir "paket": ulushi (w), rasm yorlig'i, heshteglar, qidiruv so'rovlari (so'rov, nashr tili)
BUCKETS = {
    "real": {"w": 26, "tag": "REAL MADRID • LA LIGA", "tags": ["#RealMadrid", "#LaLiga"],
             "q": [("Real Madrid", "en"), ("Real Madrid players", "en"), ("La Liga", "en"),
                   ("Real Madrid", "uz"), ("Реал Мадрид", "ru")]},
    "uz": {"w": 24, "tag": "O‘ZBEK SPORTI", "tags": ["#Ozbekiston", "#Sport"],
           "q": [("Uzbekistan national football team", "en"), ("Uzbekistan football", "en"),
                 ("O'zbekiston terma jamoasi futbol", "uz"), ("Superliga futbol", "uz"),
                 ("Husanov Shomurodov Fayzullayev", "uz"), ("сборная Узбекистана футбол", "ru"),
                 ("Суперлига Узбекистана футбол", "ru")]},
    "pl": {"w": 14, "tag": "PREMIER LEAGUE", "tags": ["#PremierLeague"],
           "q": [("Premier League", "en"), ("Premier League", "uz")]},
    "euro": {"w": 14, "tag": "YEVROPA FUTBOLI", "tags": ["#Futbol"],
             "q": [("Champions League", "en"), ("Bundesliga", "en"), ("Serie A", "en"),
                   ("Ligue 1", "en"), ("Chempionlar ligasi", "uz")]},
    "world": {"w": 10, "tag": "TRANSFERLAR", "tags": ["#Transfer"],
              "q": [("football transfer news", "en"), ("transfer rasmiy futbol", "uz")]},
    "sport": {"w": 12, "tag": "SPORT OLAMI", "tags": ["#Sport"],
              "q": [("UFC", "en"), ("boxing Uzbekistan", "en"), ("Bakhodir Jalolov", "en"),
                    ("Uzbekistan athletes", "en"), ("tennis ATP WTA", "en"), ("Formula 1", "en"),
                    ("boks UFC sport yangiliklari", "uz"), ("бокс Узбекистан", "ru")]},
}

BOOST = ("official", "confirmed", "agree", "sacked", "injur", "ruled out", "record", "hat-trick",
         "signs", "deal", "rasmiy", "rekord", "jarohat", "официально", "травм", "рекорд")


# ───────────────────── yig'ish ─────────────────────
def _parse(content):
    import feedparser  # kechiktirilgan import
    return feedparser.parse(content)


def _ts(e):
    return calendar.timegm(e.published_parsed) if e.get("published_parsed") else time.time()


def gnews_url(q, edition, when="1d"):
    return f"https://news.google.com/rss/search?q={quote(q + ' when:' + when)}&{EDITIONS[edition]}"


def fetch_bucket(key, max_age_h, http=requests):
    items = []
    for q, ed in BUCKETS[key]["q"]:
        try:
            feed = _parse(http.get(gnews_url(q, ed), timeout=20, headers=UA).content)
        except Exception:
            log.warning("RSS olinmadi: %s (%s)", q, ed)
            continue
        for e in feed.entries:
            title = e.get("title", "")
            source = (e.get("source") or {}).get("title", "")
            if " - " in title:
                title, src = title.rsplit(" - ", 1)
                source = source or src
            ts = _ts(e)
            if time.time() - ts > max_age_h * 3600:
                continue
            items.append({"title": title.strip(), "source": source.strip(), "ts": ts,
                          "link": e.get("link", ""), "native": ed != "en", "bucket": key})
    return items


def fetch_rss_uz(settings, max_age_h, http=requests):
    """settings.json -> rss_uz: o'zbek saytlarining o'z RSS lentalari (futbolga oid so'zlar bo'yicha)."""
    items, kws = [], [k.lower() for k in settings.get("uz_keywords", [])]
    for url in settings.get("rss_uz", []):
        try:
            feed = _parse(http.get(url, timeout=20, headers=UA).content)
        except Exception:
            log.warning("O'zbek RSS olinmadi: %s", url)
            continue
        src = (feed.feed.get("title") or re.sub(r"^https?://([^/]+).*", r"\1", url)).strip()
        for e in feed.entries:
            title, summ = e.get("title", "").strip(), clean_html(e.get("summary", ""))[:600]
            if kws and not any(k in (title + " " + summ).lower() for k in kws):
                continue
            ts = _ts(e)
            if time.time() - ts > max_age_h * 3600:
                continue
            items.append({"title": title, "source": src, "ts": ts, "summary": summ,
                          "link": e.get("link", ""), "native": True, "bucket": "uz"})
    return items


def fetch_all(settings, max_age_h, http=requests):
    out = {k: fetch_bucket(k, max_age_h, http) for k in BUCKETS}
    out["uz"] += fetch_rss_uz(settings, max_age_h, http)
    return out


def fetch_youtube(settings, seen_ids, http=requests):
    """Rasmiy YouTube kanallaridagi so'nggi lavhalar (faqat havola; video ko'chirilmaydi)."""
    kws = [k.lower() for k in settings.get("youtube_keywords", [])]
    res = []
    for ch in settings.get("youtube", []):
        try:
            url = f"https://www.youtube.com/feeds/videos.xml?channel_id={ch['channel_id']}"
            feed = _parse(http.get(url, timeout=20, headers=UA).content)
        except Exception:
            continue
        for e in feed.entries:
            vid = e.get("yt_videoid") or e.get("id")
            ts = _ts(e) if e.get("published_parsed") else 0
            if not vid or vid in seen_ids or time.time() - ts > 24 * 3600:
                continue
            title = e.get("title", "")
            if kws and not any(k in title.lower() for k in kws):
                continue
            res.append({"id": vid, "title": title, "link": e.get("link", ""), "channel": ch.get("name", "YouTube")})
    return res


# ───────────────────── klasterlash va reyting ─────────────────────
def cluster(items):
    """O'xshash sarlavhalarni bitta voqeaga birlashtiradi."""
    groups = []
    for it in sorted(items, key=lambda x: -x["ts"]):
        w = words(it["title"])
        it["w"] = w
        for g in groups:
            if similar(w, g["w"]):
                g["items"].append(it)
                break
        else:
            groups.append({"w": w, "items": [it]})
    for g in groups:
        g["sources"] = len({i["source"] or i["link"] for i in g["items"]})
    return groups


def score(g, max_age_h, now=None):
    now = now or time.time()
    head = g["items"][0]
    age_h = max(0.0, (now - head["ts"]) / 3600)
    fresh = max(0.0, 6 * (1 - age_h / max_age_h))
    blob = " ".join(i["title"].lower() for i in g["items"])
    boost = 2 if any(b in blob for b in BOOST) else 0
    native = 2 if head.get("native") else 0
    return g["sources"] * 3 + fresh + boost + native


def pick(groups_by_bucket, weights, recent_buckets, max_age_h, now=None):
    """Paket tanlaydi (og'irlik + takrorni kamaytirish), paket ichidan eng muhim voqeani qaytaradi."""
    keys = [k for k, g in groups_by_bucket.items() if g]
    if not keys:
        return None
    w = []
    for k in keys:
        base = weights.get(k, BUCKETS[k]["w"])
        penalty = 0.35 ** sum(1 for r in recent_buckets[-2:] if r == k)
        w.append(max(base * penalty, 0.5))
    key = random.choices(keys, w)[0]
    best = max(groups_by_bucket[key], key=lambda g: score(g, max_age_h, now))
    return key, best


def is_breaking(g, now=None):
    now = now or time.time()
    return g["sources"] >= 4 and now - g["items"][0]["ts"] < 3600


# ───────────────────── AI ─────────────────────
class Gemini:
    """Asosiy AI — Gemini, zaxira — Groq (GROQ_API_KEY kiritilgan bo'lsa)."""

    def __init__(self, key, models, http=requests, groq_key="", groq_model="openai/gpt-oss-120b"):
        self.key, self.models, self.http = key, models, http
        self.groq_key, self.groq_model = groq_key, groq_model
        self.blocked_until = 0.0
        self.groq_blocked_until = 0.0

    def ask_json(self, prompt):
        if not self.key and not self.groq_key:
            log.error("GEMINI_API_KEY ham, GROQ_API_KEY ham yo'q")
            return None
        data = self._ask_gemini(prompt)
        return data if data is not None else self._ask_groq(prompt)

    def _ask_gemini(self, prompt):
        if not self.key or time.time() < self.blocked_until:
            return None
        for model in self.models:
            try:
                r = self.http.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": self.key, "Content-Type": "application/json"},
                    json={"contents": [{"parts": [{"text": prompt}]}],
                          "generationConfig": {"responseMimeType": "application/json", "temperature": 0.5}},
                    timeout=60)
                if r.status_code == 429:
                    log.warning("Gemini limit (%s), 10 daqiqa kutiladi", model)
                    self.blocked_until = time.time() + 600
                    continue
                r.raise_for_status()
                cand = (r.json().get("candidates") or [{}])[0]
                txt = ((cand.get("content") or {}).get("parts") or [{}])[0].get("text", "")
                data = _parse_json(txt)
                if data is not None:
                    return data
            except Exception:
                log.exception("Gemini xato (%s)", model)
        return None

    def _ask_groq(self, prompt):
        if not self.groq_key or time.time() < self.groq_blocked_until:
            return None
        try:
            r = self.http.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.groq_key}", "Content-Type": "application/json"},
                json={"model": self.groq_model,
                      "messages": [{"role": "user", "content": prompt}],
                      "response_format": {"type": "json_object"},
                      "temperature": 0.5},
                timeout=60)
            if r.status_code == 429:
                log.warning("Groq limit, 2 daqiqa kutiladi")
                self.groq_blocked_until = time.time() + 120
                return None
            r.raise_for_status()
            choice = (r.json().get("choices") or [{}])[0]
            return _parse_json((choice.get("message") or {}).get("content") or "")
        except Exception:
            log.exception("Groq xato")
            return None


def _parse_json(txt):
    m = re.search(r"\{.*\}", txt or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


STYLE = (
    "Sen o'zbek tilidagi eng mashhur futbol/sport Telegram kanalining bosh muharririsan. "
    "Lotin alifbosida yoz (o‘ va g‘ harflari bilan). Uslub: jonli, aniq, qisqa — ammo bo‘lmag‘ur "
    "ta’riflar, 'sensatsiya', 'shok' kabi bo‘rttirmalarsiz. Birinchi jumlada asosiy yangilik bo‘lsin."
)


def build_prompt(group, ask):
    head = group["items"][0]
    titles = []
    for i in group["items"][:4]:
        if i["title"] not in titles:
            titles.append(i["title"])
    facts = "\n".join(f"- {t}" for t in titles)
    extra = f"\nQisqacha mazmun: {head['summary']}" if head.get("summary") else ""
    lang = ("Sarlavhalar o'zbek yoki rus tilida bo'lishi mumkin." if head.get("native")
            else "Sarlavhalar inglizcha.")
    end = ("Oxirgi jumla o'quvchiga savol bo'lsin (fikr bildirishga undasin)." if ask
           else "Savol bilan tugatma.")
    return (
        f"{STYLE}\nFaqat JSON qaytar: " '{"headline": "...", "text": "..."}\n'
        "headline: rasm uchun jarangdor sarlavha, 70 belgigacha.\n"
        f"text: 2-3 jumla, 150-380 belgi, 1-2 ta mos emoji. {end}\n"
        "QATIY QOIDALAR: (1) faqat quyidagi faktlarga tayan; (2) o'zingdan ism, raqam, natija, "
        "iqtibos, sana qo'shma; (3) bilmaganingni taxmin qilma; (4) manba matnini ko'chirma — "
        "o'z so'zlaring bilan yoz; (5) manba nomi, havola, heshteg yozma; (6) kirill harfi ishlatma.\n\n"
        f"{lang}\nVoqea haqida sarlavhalar:\n{facts}{extra}"
    )


def source_blob(group):
    head = group["items"][0]
    return " ".join([i["title"] for i in group["items"][:4]] + [head.get("summary", "")])


def validate(data, src):
    if not isinstance(data, dict):
        return None
    h = norm_uz(strip_md(str(data.get("headline", ""))))
    t = norm_uz(strip_md(str(data.get("text", ""))))
    if not (10 <= len(h) <= 95) or not (60 <= len(t) <= 560):
        return None
    if has_cyrillic(h + t) or re.search(r"https?://|www\.|#\w", h + t):
        return None
    if not numbers_ok(h + " " + t, src):
        return None
    return {"headline": h, "text": t}


def write_post(gemini, group, ask=False, attempts=2):
    src = source_blob(group)
    for _ in range(attempts):
        ok = validate(gemini.ask_json(build_prompt(group, ask)), src)
        if ok:
            return ok
    return None


def tags_for(group, key, data):
    return hashtags(" ".join(i["title"] for i in group["items"][:3]), data["headline"],
                    default=BUCKETS[key]["tags"], limit=3)
