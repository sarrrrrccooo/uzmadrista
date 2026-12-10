#!/usr/bin/env python3
"""UZ MADRISTA v3 — o'zbek sport kanali uchun to'liq avtomatik bot.

    python bot.py            # doimiy ishlaydi
    python bot.py --once     # bir marta tekshirib chiqadi
    python bot.py --dry      # hech narsa yubormaydi, postlarni ekranga chiqaradi
    python bot.py --check    # bot kanalda adminligini tekshiradi
    python bot.py --demo     # Telegramsiz, out/ papkaga namunaviy rasmlar yasaydi
    python bot.py --test     # kanalga bitta sinov post yuboradi
"""
import json
import logging
import os
import random
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

import cards
import extra
import news
from tg import Telegram
from util import MONTHS, TZ, esc, hashtags, in_quiet, norm_uz, similar

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
ESPN_V2 = "https://site.api.espn.com/apis/v2/sports/soccer"
UA = {"User-Agent": "Mozilla/5.0 (UzMadristaBot)"}

ENG = "\U0001F3F4\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F"
DEFAULT_LEAGUES = {  # slug: (to'liq nom, emoji, qisqa nom)
    "esp.1": ("La Liga", "🇪🇸", "La Liga"),
    "eng.1": ("Premier League", ENG, "PL"),
    "ger.1": ("Bundesliga", "🇩🇪", "Bundesliga"),
    "ita.1": ("Serie A", "🇮🇹", "Serie A"),
    "fra.1": ("Ligue 1", "🇫🇷", "Ligue 1"),
    "uefa.champions": ("Chempionlar ligasi", "🏆", "Chempionlar l."),
    "uefa.europa": ("Yevropa ligasi", "🏆", "Yevropa l."),
    "esp.copa_del_rey": ("Qirol kubogi", "🇪🇸", "Kubok"),
    "esp.super_cup": ("Ispaniya superkubogi", "🇪🇸", "Superkubok"),
    "afc.champions": ("AFC Chempionlar ligasi", "🌏", "AFC"),
    "fifa.world": ("Jahon chempionati", "🌍", "JCH"),
    "fifa.worldq.afc": ("JCH saralash (Osiyo)", "🌏", "Saralash"),
    "afc.asian.cup": ("Osiyo kubogi", "🌏", "Osiyo kubogi"),
    "fifa.friendly": ("Do‘stlik o‘yinlari", "🤝", "Do‘stlik"),
}

DEFAULT_SETTINGS = {
    "favorites": ["Real Madrid", "Uzbekistan"],
    "cheers": {"Real Madrid": "¡Hala Madrid! 👑", "Uzbekistan": "Olg‘a, O‘zbekiston! 🇺🇿"},
    "top_clubs": ["Real Madrid", "Barcelona", "Atlético Madrid", "Atletico Madrid", "Manchester City",
                  "Manchester United", "Liverpool", "Arsenal", "Chelsea", "Tottenham Hotspur",
                  "Bayern Munich", "Borussia Dortmund", "Bayer Leverkusen", "Paris Saint-Germain",
                  "Juventus", "Inter Milan", "AC Milan", "Napoli", "Uzbekistan", "Brazil", "Argentina",
                  "France", "England", "Spain", "Germany", "Portugal", "Japan", "South Korea"],
    "leagues": {},
    "digest_leagues": ["esp.1", "eng.1", "ger.1", "uefa.champions", "uefa.europa"],
    "tv": {},
    "uz_players": [],
    "rss_uz": [], "uz_keywords": ["futbol"],
    "youtube": [], "youtube_keywords": ["highlights", "goals"],
    "weights": {},
    "footer": [],
    "tables": {"0": ["esp.1", "eng.1"], "3": ["ger.1", "ita.1"]},
    "quiz_days": [2, 5],
    "share_text": "O‘zbekcha futbol va sport yangiliklari",
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("uzmadrista")


def load_settings(path=None):
    cfg = json.loads(json.dumps(DEFAULT_SETTINGS))
    try:
        with open(path or os.path.join(HERE, "settings.json"), encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        log.warning("settings.json o'qilmadi, standart sozlamalar ishlatiladi")
    return cfg


def _i(env, name, default):
    try:
        return int(env.get(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    def __init__(self, env=None, settings=None):
        env = os.environ if env is None else env
        self.s = settings or load_settings()
        self.token = env.get("BOT_TOKEN", "")
        self.channel = env.get("CHANNEL", "@uzmardista")
        self.channel_url = env.get("CHANNEL_URL") or f"https://t.me/{self.channel.lstrip('@')}"
        self.admin = env.get("ADMIN_ID", "")
        self.gemini_key = env.get("GEMINI_API_KEY", "")
        self.gemini_models = [m for m in (env.get("GEMINI_MODEL", "gemini-flash-latest"),
                                          env.get("GEMINI_FALLBACK", "gemini-flash-lite-latest")) if m]
        self.groq_key = env.get("GROQ_API_KEY", "")
        self.groq_model = env.get("GROQ_MODEL") or "openai/gpt-oss-120b"
        self.news_every = _i(env, "NEWS_EVERY_MIN", 20)
        self.news_per_day = _i(env, "NEWS_PER_DAY", 30)
        self.max_age_h = _i(env, "MAX_NEWS_AGE_H", 20)
        self.detail_mode = env.get("DETAIL_MODE", "top")  # all | top | real
        self.digest_hour = _i(env, "DIGEST_HOUR", 9)
        self.table_hour = _i(env, "TABLE_HOUR", 10)
        self.quiz_hour = _i(env, "QUIZ_HOUR", 19)
        self.quiet_from = env.get("QUIET_FROM", "00:30")
        self.quiet_to = env.get("QUIET_TO", "07:00")
        self.leagues = dict(DEFAULT_LEAGUES)
        for slug, v in (self.s.get("leagues") or {}).items():
            if v:
                self.leagues[slug] = tuple(v) if isinstance(v, (list, tuple)) else (v, "⚽️", v)
            else:
                self.leagues.pop(slug, None)
        self.favorites = list(self.s["favorites"])
        self.top = set(self.s["top_clubs"]) | set(self.favorites)


def footer_html(cfg):
    lines = cfg.s.get("footer") or []
    handle = cfg.channel_url.replace("https://", "")
    link = f'✈️ <a href="{cfg.channel_url}">{esc(handle)}</a>'
    return "\n\n" + "\n".join([esc(l) for l in lines] + [link])


class ConsoleTG:
    """--dry rejimi: hech narsa yubormaydi, nima chiqishini ko'rsatadi."""
    def __init__(self):
        self.sent, self.n = [], 1000

    def send(self, body, image=None, link=None, silent=False, preview=False):
        self.n += 1
        self.sent.append(("send", body, bool(image), silent))
        print(f"\n┌── POST #{self.n} {'(rasm)' if image else ''} {'(ovozsiz)' if silent else ''}\n{body}\n└──")
        return self.n

    def edit(self, mid, body, image, link=None):
        self.sent.append(("edit", body, True, False))
        print(f"\n┌── TAHRIR #{mid}\n{body}\n└──")
        return True

    def poll(self, question, options, correct=None, explanation=None, silent=False):
        self.n += 1
        self.sent.append(("poll", question, False, silent))
        print(f"\n┌── SO'ROVNOMA #{self.n}: {question}\n   {options}  to'g'ri={correct}\n└──")
        return self.n

    def alert(self, text, force=False):
        print("ADMIN:", text)

    def member_count(self):
        return None

    def check_rights(self):
        return "dry-run"


# ───────────────────────── ESPN ─────────────────────────
def get_json(url):
    r = requests.get(url, timeout=20, headers=UA)
    r.raise_for_status()
    return r.json()


def parse_dt(s):
    s = s.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M%z")


def parse_event(ev, lg, league):
    comp = (ev.get("competitions") or [{}])[0]
    teams = {}
    for c in comp.get("competitors", []):
        t = c.get("team", {})
        teams[c.get("homeAway")] = {"id": str(t.get("id", "")), "name": t.get("displayName", "?"),
                                    "logo": t.get("logo"), "score": int(c.get("score") or 0)}
    if "home" not in teams or "away" not in teams:
        return None
    goals, reds, yellows = [], [], []
    for dt in comp.get("details") or []:
        ath = dt.get("athletesInvolved") or [{}]
        base = {"minute": (dt.get("clock") or {}).get("displayValue", ""),
                "who": ath[0].get("displayName", ""), "team": str((dt.get("team") or {}).get("id", ""))}
        if dt.get("scoringPlay"):
            goals.append({**base, "scorer": base["who"], "own": bool(dt.get("ownGoal")),
                          "pen": bool(dt.get("penaltyKick"))})
        elif dt.get("redCard"):
            reds.append(base)
        elif dt.get("yellowCard"):
            yellows.append(base)
    stype = (ev.get("status") or {}).get("type", {})
    return {"id": f"{lg}:{ev['id']}", "eid": ev["id"], "lg": lg, "league": league,
            "ko": parse_dt(ev["date"]),
            "state": stype.get("state", "pre"), "sname": stype.get("name", ""),
            "home": teams["home"], "away": teams["away"], "goals": goals, "reds": reds, "yellows": yellows,
            "clock": (ev.get("status") or {}).get("displayClock", "")}


BAD_STATUS = ("POSTPONED", "CANCEL", "ABANDON", "SUSPENDED", "FORFEIT", "DELAY")


def cancelled(m):
    """Kechiktirilgan / bekor qilingan o'yin (ESPN buni ham 'post' holatida beradi)."""
    return any(b in m["sname"] for b in BAD_STATUS)


def finished(m):
    return m["state"] == "post" and not cancelled(m)


class Bot:
    FULL_EVERY = 600

    def __init__(self, cfg, tg, gemini, st, get=get_json, clock=None):
        self.cfg, self.tg, self.gemini, self.st, self.get = cfg, tg, gemini, st, get
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.fix, self.last_full = {}, 0.0
        self.blocked = {}       # slug -> vaqt (ishlamayotgan liga vaqtincha o'chiriladi)
        self.fails = {}
        self.news_cache = (0.0, None)

    # ───────── yordamchilar ─────────
    @property
    def S(self):
        return self.cfg.s

    def stat(self, kind, now=None):
        day = (now or self.clock()).astimezone(TZ).date().isoformat()
        d = self.st["stats"].setdefault(day, {})
        d[kind] = d.get(kind, 0) + 1

    def count(self, kind, now):
        return self.st["stats"].get((now.astimezone(TZ)).date().isoformat(), {}).get(kind, 0)

    def post(self, kind, body, image=None, link=None, silent=False, preview=False, now=None):
        mid = self.tg.send(body, image, link=link, silent=silent, preview=preview)
        if mid:
            self.stat(kind, now)
        return mid

    def quiet(self, now):
        return in_quiet(now.astimezone(TZ), self.cfg.quiet_from, self.cfg.quiet_to)

    def tv_line(self, slug):
        tv = (self.S.get("tv") or {}).get(self.cfg.leagues.get(slug, ("",))[0], "") or \
             (self.S.get("tv") or {}).get(slug, "")
        return f"\n📺 Telekanal: {esc(tv)}" if tv else ""

    def fav_name(self, m):
        for f in self.cfg.favorites:
            if f in (m["home"]["name"], m["away"]["name"]):
                return f
        return None

    def importance(self, m):
        if self.fav_name(m):
            return 100
        top = sum(1 for n in (m["home"]["name"], m["away"]["name"]) if n in self.cfg.top)
        base = {2: 70, 1: 40, 0: 10}[top]
        if m["lg"] == "uefa.champions":
            base = max(base + 10, 40)
        return min(base, 99)

    def detail(self, m):
        mode = self.cfg.detail_mode
        if mode == "all":
            return True
        if mode == "real":
            return bool(self.fav_name(m))
        return self.importance(m) >= 40

    def hhmm(self, dt):
        return dt.astimezone(TZ).strftime("%H:%M")

    @staticmethod
    def vs(m):
        return f"{m['home']['name']} — {m['away']['name']}"

    @staticmethod
    def score_line(m):
        return f"{m['home']['name']} {m['home']['score']} : {m['away']['score']} {m['away']['name']}"

    def card(self, m, headline, sub="", scores=True, live=False):
        return cards.match_card(m["league"], m["home"], m["away"],
                                m["home"]["score"] if scores else None,
                                m["away"]["score"] if scores else None, headline, sub, live=live)

    # ───────── fixtures ─────────
    def _fetch_league(self, slug, now):
        today = now.date()
        rng = f"{(today - timedelta(days=1)):%Y%m%d}-{(today + timedelta(days=1)):%Y%m%d}"
        try:
            data = self.get(f"{ESPN}/{slug}/scoreboard?dates={rng}&limit=100")
        except Exception as e:
            code = getattr(getattr(e, "response", None), "status_code", None)
            self.fails[slug] = self.fails.get(slug, 0) + 1
            if code == 404 or self.fails[slug] >= 5:
                self.blocked[slug] = time.time() + (6 * 3600 if code == 404 else 3600)
                log.warning("%s vaqtincha o'chirildi (%s)", slug, code or "xatolar")
            return None
        self.fails[slug] = 0
        out = []
        for ev in data.get("events", []):
            try:
                m = parse_event(ev, slug, self.cfg.leagues[slug][0])
            except Exception:
                m = None
            if m:
                out.append(m)
        return out

    def needs_attention(self, m, now):
        if m["state"] == "in":
            return True
        if m["state"] == "pre":
            return timedelta(0) <= m["ko"] - now <= timedelta(minutes=100)
        return now - m["ko"] < timedelta(hours=4)

    def refresh_fixtures(self, now):
        full = time.time() - self.last_full >= self.FULL_EVERY or not self.fix
        hot = {m["lg"] for m in self.fix.values() if self.detail(m) and self.needs_attention(m, now)}
        slugs = list(self.cfg.leagues) if full else [s for s in self.cfg.leagues if s in hot]
        for slug in slugs:
            if self.blocked.get(slug, 0) > time.time():
                continue
            ms = self._fetch_league(slug, now)
            if ms is None:
                continue
            for m in ms:
                self.fix[m["id"]] = m
        if full:
            self.last_full = time.time()
        cutoff = now - timedelta(days=3)
        self.fix = {k: v for k, v in self.fix.items() if v["ko"] > cutoff}
        return list(self.fix.values())

    def next_sleep(self, now):
        ms = [m for m in self.fix.values() if self.detail(m)]
        if any(m["state"] == "in" for m in ms):
            return 60
        if any(m["state"] == "pre" and timedelta(0) <= m["ko"] - now <= timedelta(minutes=100) for m in ms):
            return 90
        if any(m["state"] == "post" and now - m["ko"] < timedelta(hours=4) for m in ms):
            return 150
        return 300

    # ───────── kunlik dastur ─────────
    def run_digest(self, now, fixtures):
        local = now.astimezone(TZ)
        if local.hour < self.cfg.digest_hour:
            return
        today = local.date()
        key = today.isoformat()
        if key in self.st["digest"]:
            return
        dl = set(self.S["digest_leagues"])
        ms = sorted((m for m in fixtures if m["ko"].astimezone(TZ).date() == today and not cancelled(m)
                     and (m["lg"] in dl or self.importance(m) >= 40)), key=lambda m: m["ko"])
        if not ms:
            self.st["digest"][key] = 1
            return
        order = list(self.cfg.leagues)
        groups = {}
        for m in ms:
            groups.setdefault(m["lg"], []).append(m)
        lines, shown = [], 0
        for slug in sorted(groups, key=lambda s: order.index(s)):
            name, emoji, _ = self.cfg.leagues[slug]
            lines.append(f"\n{emoji} <b>{esc(name)}</b>")
            for m in groups[slug]:
                if shown >= 14:
                    break
                fav = self.fav_name(m)
                row = f"⏰ <b>{self.hhmm(m['ko'])}</b> — {esc(self.vs(m))}"
                lines.append(("👑 " + row) if fav else row)
                shown += 1
            tv = self.tv_line(slug)
            if tv:
                lines.append(tv.strip())
        extra = len(ms) - shown
        body = (f"📅 <b>Bugungi o‘yinlar</b> — {today.day}-{MONTHS[today.month - 1]}\n"
                + "\n".join(lines) + (f"\n\n…va yana {extra} ta o‘yin" if extra > 0 else "")
                + "\n\n🕐 Vaqt Toshkent bo‘yicha")
        top = sorted(ms, key=lambda m: -self.importance(m))[:9]
        rows = [(self.hhmm(m["ko"]), m["home"]["name"], m["away"]["name"], self.cfg.leagues[m["lg"]][2])
                for m in sorted(top, key=lambda m: m["ko"])]
        card = cards.digest_card("Kun dasturi", f"{today.day}-{MONTHS[today.month - 1]}  •  Toshkent vaqti", rows)
        if self.post("digest", body, card, now=now):
            self.st["digest"][key] = 1

    def run_roundup(self, now, fixtures):
        local = now.astimezone(TZ)
        if local.hour < max(self.cfg.digest_hour - 1, 0):
            return
        key = local.date().isoformat()
        if key in self.st["roundup"]:
            return
        dl = set(self.S["digest_leagues"])
        ms = []
        for m in fixtures:
            rec = self.st["matches"].get(m["id"], {})
            if (finished(m) and not rec.get("rounded") and timedelta(hours=1) < now - m["ko"] < timedelta(hours=30)
                    and (m["lg"] in dl or self.importance(m) >= 40)):
                ms.append(m)
        if len(ms) < 2:
            if local.hour >= self.cfg.digest_hour:
                self.st["roundup"][key] = 1
            return
        order = list(self.cfg.leagues)
        groups = {}
        for m in sorted(ms, key=lambda m: m["ko"]):
            groups.setdefault(m["lg"], []).append(m)
        lines, shown = [], 0
        for slug in sorted(groups, key=lambda s: order.index(s)):
            name, emoji, _ = self.cfg.leagues[slug]
            lines.append(f"\n{emoji} <b>{esc(name)}</b>")
            for m in groups[slug]:
                if shown >= 16:
                    break
                row = esc(self.score_line(m))
                lines.append(f"👑 <b>{row}</b>" if self.fav_name(m) else f"▫️ {row}")
                shown += 1
        body = "🏁 <b>Kecha natijalari</b>\n" + "\n".join(lines)
        top = sorted(ms, key=lambda m: -self.importance(m))[:8]
        rows = [(self.cfg.leagues[m["lg"]][2], m["home"]["name"], m["home"]["score"], m["away"]["score"],
                 m["away"]["name"], bool(self.fav_name(m))) for m in top]
        card = cards.roundup_card(f"{local.day}-{MONTHS[local.month - 1]}", rows)
        if self.post("roundup", body, card, now=now):
            self.st["roundup"][key] = 1
            for m in ms:
                self.st["matches"].setdefault(m["id"], {"ts": time.time()})["rounded"] = 1

    # ───────── jadvallar va viktorina ─────────
    def fetch_table(self, lg):
        data = self.get(f"{ESPN_V2}/{lg}/standings")
        entries = data["children"][0]["standings"]["entries"]
        rows = []
        for e in entries:
            s = {x.get("name"): x.get("value", x.get("displayValue")) for x in e.get("stats", [])}

            def num(k):
                try:
                    return int(float(s.get(k)))
                except (TypeError, ValueError):
                    return 0
            gd = num("pointDifferential")
            rows.append([num("rank"), (e.get("team") or {}).get("displayName", "?"), num("gamesPlayed"),
                         num("wins"), num("ties"), num("losses"), f"{gd:+d}" if gd else "0", num("points")])
        if not any(r[0] for r in rows):
            rows.sort(key=lambda r: -r[7])
            for i, r in enumerate(rows, 1):
                r[0] = i
        rows.sort(key=lambda r: r[0])
        return rows

    def run_tables(self, now):
        local = now.astimezone(TZ)
        slugs = (self.S.get("tables") or {}).get(str(local.weekday()), [])
        if not slugs or local.hour < self.cfg.table_hour:
            return
        iso = local.isocalendar()
        fav = self.cfg.favorites[0]
        for lg in slugs:
            if lg not in self.cfg.leagues:
                continue
            key = f"{iso[0]}-{iso[1]}:{lg}"
            if key in self.st["tables"]:
                continue
            try:
                rows = self.fetch_table(lg)
            except Exception:
                log.warning("Jadval (standings) olinmadi: %s", lg)
                continue
            if not rows:
                continue
            league = self.cfg.leagues[lg][0]
            body = f"📊 <b>{esc(league)} jadvali</b> — {local.day}-{MONTHS[local.month - 1]}\n"
            mine = next((r for r in rows if r[1] == fav), None)
            if mine:
                body += f"\n⚪️ {esc(fav)}: {mine[0]}-o‘rin, {mine[7]} ochko ({mine[2]} o‘yin)"
            top = rows[0]
            body += f"\n🥇 Peshqadam: {esc(top[1])} — {top[7]} ochko"
            body += "\n\n💬 Sizningcha, kim chempion bo‘ladi? Izohlarda yozing!"
            if self.post("table", body, cards.table_card(league, rows, fav, f"{league.upper()} JADVALI"), now=now):
                self.st["tables"][key] = 1

    def run_quiz(self, now):
        local = now.astimezone(TZ)
        if local.weekday() not in self.S.get("quiz_days", []) or local.hour < self.cfg.quiz_hour:
            return
        key = local.date().isoformat()
        if key in self.st["quiz"]:
            return
        pool = [s for s in ("esp.1", "eng.1", "ger.1", "ita.1") if s in self.cfg.leagues]
        if not pool:
            return
        lg = pool[(local.isocalendar()[1] + local.weekday()) % len(pool)]
        try:
            q = make_quiz(self.fetch_table(lg), self.cfg.leagues[lg][0], random.Random(key))
        except Exception:
            log.warning("Viktorina uchun jadval olinmadi: %s", lg)
            self.st["quiz"][key] = 1
            return
        if not q:
            self.st["quiz"][key] = 1
            return
        question, options, correct, expl = q
        if self.tg.poll("🧠 " + question, options, correct=correct, explanation=expl):
            self.stat("quiz", now)
            self.st["quiz"][key] = 1

    # ───────── tarkib, jonli o'yin ─────────
    def get_lineups(self, m):
        try:
            data = self.get(f"{ESPN}/{m['lg']}/summary?event={m['eid']}")
        except Exception:
            return None
        res = {}
        for r in data.get("rosters", []):
            pl = []
            for p in r.get("roster", []):
                a = p.get("athlete") or {}
                pl.append({"name": a.get("displayName") or a.get("shortName") or "?",
                           "short": a.get("shortName") or a.get("displayName") or "?",
                           "pos": ((p.get("position") or {}).get("abbreviation") or "").upper(),
                           "starter": bool(p.get("starter"))})
            res[r.get("homeAway")] = {"formation": r.get("formation") or "", "players": pl}
        ok = all(len([p for p in res.get(s, {}).get("players", []) if p["starter"]]) >= 11
                 for s in ("home", "away"))
        return res if ok else None

    def get_stats(self, m):
        try:
            data = self.get(f"{ESPN}/{m['lg']}/summary?event={m['eid']}")
        except Exception:
            return None
        vals = {}
        for t in (data.get("boxscore") or {}).get("teams", []):
            vals[str((t.get("team") or {}).get("id", ""))] = {
                s.get("name"): s.get("displayValue") for s in t.get("statistics", [])}
        h, a = vals.get(m["home"]["id"]), vals.get(m["away"]["id"])
        if not h or not a:
            return None
        spec = [("possessionPct", "To‘p egallash", "%"), ("totalShots", "Zarbalar", ""),
                ("shotsOnTarget", "Aniq zarbalar", ""), ("wonCorners", "Burchak zarbalari", ""),
                ("foulsCommitted", "Qoidabuzarlik", ""), ("yellowCards", "Sariq kartochka", "")]
        rows = []
        for k, label, suf in spec:
            if k in h and k in a and h[k] not in (None, "") and a[k] not in (None, ""):
                def fmt(v):
                    try:
                        return f"{round(float(v))}{suf}"
                    except ValueError:
                        return f"{v}{suf}"
                rows.append((label, fmt(h[k]), fmt(a[k])))
        return rows if len(rows) >= 3 else None

    def lineup_text(self, m, lu):
        def block(side, icon):
            names = ", ".join(esc(p["short"]) for p in lu[side]["players"] if p["starter"])
            f = lu[side]["formation"]
            return f"{icon} <b>{esc(m[side]['name'])}</b>{f' ({esc(f)})' if f else ''}\n{names}"
        return (f"📋 <b>Tarkiblar e’lon qilindi!</b>\n🏆 {esc(m['league'])} • ⏰ {self.hhmm(m['ko'])}\n\n"
                + block("home", "🏠") + "\n\n" + block("away", "🚌") + self.tv_line(m["lg"]))

    def handle_lineup(self, m, rec, detail, now):
        ko = m["ko"]
        if not (timedelta(0) < ko - now <= timedelta(minutes=80)):
            return
        fav = self.fav_name(m)
        need_post = detail and not rec.get("lineup")
        need_uz = bool(self.S["uz_players"]) and not rec.get("uz_done")
        need_xi = bool(fav) and not rec.get("fav_xi")
        if not (need_post or need_uz or need_xi):
            return
        lu = self.get_lineups(m)
        if not lu:
            return
        if need_post:
            def xi(side):
                return extra.lineup_card(m[side]["name"], lu[side]["formation"], lu[side]["players"])
            if self.post("lineup", self.lineup_text(m, lu), xi("home"), now=now):
                rec["lineup"] = 1
                self.post("lineup", f"📋 <b>{esc(m['away']['name'])}</b> — asosiy tarkib", xi("away"),
                          silent=True, now=now)
        if need_xi:
            side = "home" if m["home"]["name"] == fav else "away"
            rec["fav_xi"] = [p["name"] for p in lu[side]["players"]
                             if p["starter"] and p["pos"] not in ("G", "GK")][:10]
        if need_uz:
            found = []
            for side in ("home", "away"):
                for p in lu[side]["players"]:
                    low = p["name"].lower()
                    for u in self.S["uz_players"]:
                        if any(k in low for k in u["match"]):
                            found.append((u["name"], m[side]["name"], p["starter"]))
            if not found:
                rec["uz_done"] = 1
            else:
                rec["uz_found"] = [f[0] for f in found]
                lines = [f"👤 <b>{esc(n)}</b> — {esc(t)}: " + ("boshlang‘ich tarkibda ✅" if s else "zaxirada")
                         for n, t, s in found]
                body = ("🇺🇿 <b>O‘zbekistonlik futbolchi o‘ynaydi!</b>\n\n" + "\n".join(lines)
                        + f"\n\n🏆 {esc(m['league'])} • ⏰ {self.hhmm(ko)} (Toshkent)\n⚽️ {esc(self.vs(m))}"
                        + self.tv_line(m["lg"]))
                head = "O‘ZBEK FUTBOLCHI TARKIBDA" if any(f[2] for f in found) else "O‘ZBEK FUTBOLCHI ZAXIRADA"
                if self.post("uz_player", body, self.card(m, head, found[0][0], scores=False), now=now):
                    rec["uz_done"] = 1

    def goal_line(self, m, g):
        if not g:
            return "⚽️ GOL!"
        team = m["home"]["name"] if g["team"] == m["home"]["id"] else (
            m["away"]["name"] if g["team"] == m["away"]["id"] else "")
        who = g["scorer"] or "Gol"
        extra = " (o‘z darvozasiga)" if g["own"] else (" (penalti)" if g["pen"] else "")
        return f"⚽️ {g['minute']} {who}{extra}" + (f" — {team}" if team else "")

    def sync_goals(self, m, rec):
        total = m["home"]["score"] + m["away"]["score"]
        ev, n, new = rec.setdefault("events", []), rec.get("n", 0), []
        if total > n:
            for i in range(n, total):
                line = self.goal_line(m, m["goals"][i] if i < len(m["goals"]) else None).strip()
                ev.append(line)
                new.append(line)
        elif total < n:
            ev.append("🚩 VAR: gol bekor qilindi")
        rec["n"] = total
        # qizil kartochkalar
        seen = rec.setdefault("reds", [])
        for r in m.get("reds", []):
            k = f"{r['minute']}|{r['who']}"
            if k not in seen:
                seen.append(k)
                team = m["home"]["name"] if r["team"] == m["home"]["id"] else (
                    m["away"]["name"] if r["team"] == m["away"]["id"] else "")
                ev.append(f"🟥 {r['minute']} {r['who']}" + (f" — {team}" if team else ""))
        return new

    @staticmethod
    def live_status(m):
        if m["state"] == "post":
            return "ft"
        return "ht" if m["sname"] == "STATUS_HALFTIME" else "live"

    def push_live(self, m, rec, now):
        status = self.live_status(m)
        sig = f"{status}|{m['home']['score']}|{m['away']['score']}|{len(rec.get('events', []))}"
        if sig == rec.get("sig"):
            return True
        head = {"live": "🔴 <b>JONLI</b>", "ht": "⏸ <b>TANAFFUS</b>", "ft": "🏁 <b>O‘YIN YAKUNLANDI</b>"}[status]
        body = f"{head} • {esc(m['league'])}\n\n<b>{esc(self.score_line(m))}</b>"
        if status == "live" and m["clock"]:
            body += f"  ({esc(m['clock'])})"
        if rec.get("events"):
            body += "\n\n" + "\n".join(esc(x) for x in rec["events"][-10:])
        title = {"live": "JONLI", "ht": "TANAFFUS", "ft": "YAKUNIY HISOB"}[status]
        img = self.card(m, title, m["clock"] if status == "live" else m["league"], live=status == "live")
        ok = False
        if rec.get("live_mid"):
            res = self.tg.edit(rec["live_mid"], body, img)
            if res == "gone":
                rec["live_mid"] = None
            ok = res is True
        if not rec.get("live_mid") and not ok:
            mid = self.post("live", body, img, silent=self.quiet(now) and not self.fav_name(m), now=now)
            if mid:
                rec["live_mid"] = mid
                ok = True
        if ok:
            rec["sig"] = sig
        return ok

    def process_match(self, m, now):
        rec = self.st["matches"].setdefault(m["id"], {"ts": time.time()})
        fav = self.fav_name(m)
        imp = self.importance(m)
        detail = self.detail(m)
        ko = m["ko"]
        hs, as_ = m["home"]["score"], m["away"]["score"]
        silent = self.quiet(now) and not fav

        if m["state"] == "pre":
            if fav and not rec.get("preview") and now < ko:
                due = min(ko.astimezone(TZ).replace(hour=self.cfg.digest_hour, minute=0, second=0, microsecond=0),
                          ko.astimezone(TZ) - timedelta(minutes=60))
                if now.astimezone(TZ) >= due:
                    cheer = (self.S.get("cheers") or {}).get(fav, "")
                    body = (f"🔥 <b>Bugun {esc(fav)} o‘ynaydi!</b>\n\n⚪️ {esc(self.vs(m))}\n"
                            f"🏆 {esc(m['league'])}\n⏰ {self.hhmm(ko)} (Toshkent vaqti){self.tv_line(m['lg'])}\n\n{esc(cheer)}")
                    if self.post("preview", body, self.card(m, "BUGUN O‘YIN!", f"{self.hhmm(ko)} • Toshkent vaqti",
                                                            scores=False), now=now):
                        rec["preview"] = 1
            ready = rec.get("preview") if fav else (imp >= 70 and timedelta(0) < ko - now <= timedelta(hours=3))
            if ready and not rec.get("poll1") and now < ko:
                if self.tg.poll(f"Kim yutadi? {self.vs(m)}", [m["home"]["name"], "Durang", m["away"]["name"]],
                                silent=silent):
                    rec["poll1"] = 1
                    self.stat("poll", now)
            self.handle_lineup(m, rec, detail, now)

        elif m["state"] == "in":
            if not detail:
                return
            if not rec.get("started"):
                # o'yin endigina boshlangan bo'lsa — hisob 0:0 dan; bot o'rtada ishga tushgan bo'lsa —
                # eski gollar qayta e'lon qilinmasligi uchun joriy hisobni boshlang'ich deb olamiz
                fresh_start = timedelta(0) <= now - ko <= timedelta(minutes=15)
                rec["score"] = [0, 0] if fresh_start else [hs, as_]
                rec["n"] = 0
                rec["started"] = 1
            new = self.sync_goals(m, rec)
            if fav:
                prev, cur = rec.get("score", [0, 0]), [hs, as_]
                side = "home" if m["home"]["name"] == fav else "away"
                i = 0 if side == "home" else 1
                if cur[i] > prev[i]:
                    line = new[-1] if new else "⚽️ GOL!"
                    body = (f"⚽️ <b>{esc(fav.upper())} GOLI! GOOOL!</b> 🔥\n\n{esc(line)}\n\n"
                            f"<b>{esc(self.score_line(m))}</b>")
                    if self.post("goal", body, self.card(m, "GOOOL!", m["clock"], live=True), now=now):
                        rec["score"] = cur
                else:
                    rec["score"] = cur
            else:
                rec["score"] = [hs, as_]
            self.push_live(m, rec, now)

        elif finished(m):
            if now - ko >= timedelta(hours=6):
                return
            if detail and not rec.get("ft"):
                if not rec.get("started"):
                    rec["started"] = 1
                    rec["n"] = 0
                self.sync_goals(m, rec)
                if self.push_live(m, rec, now):
                    rec["ft"] = 1
            if detail and not rec.get("protocol") and (m["goals"] or m["reds"] or m["yellows"]):
                if self.post("protocol", f"📝 <b>O‘yin qaydnomasi</b>\n{esc(self.score_line(m))}",
                             extra.protocol_card(m), silent=True, now=now):
                    rec["protocol"] = 1
            if rec.get("uz_found") and not rec.get("uz_ft"):
                body = (f"🇺🇿 <b>{esc(', '.join(rec['uz_found']))}</b> jamoasi o‘yini yakunlandi\n\n"
                        f"<b>{esc(self.score_line(m))}</b>\n🏆 {esc(m['league'])}")
                if self.post("uz_player", body, self.card(m, "YAKUNIY HISOB", m["league"]), now=now):
                    rec["uz_ft"] = 1
            if fav:
                if not rec.get("final_post"):
                    mine, theirs = (hs, as_) if m["home"]["name"] == fav else (as_, hs)
                    res = (f"✅ {esc(fav)} g‘alaba qozondi! 👑" if mine > theirs
                           else "🤝 Durang" if mine == theirs else f"❌ {esc(fav)} mag‘lub bo‘ldi")
                    body = (f"🏁 <b>O‘yin yakunlandi</b>\n\n<b>{esc(self.score_line(m))}</b>\n"
                            f"🏆 {esc(m['league'])}\n\n{res}")
                    if self.post("final", body, self.card(m, "YAKUNIY HISOB", m["league"]), now=now):
                        rec["final_post"] = 1
                if rec.get("final_post") and not rec.get("stats") and rec.get("stats_tries", 0) < 6:
                    rec["stats_tries"] = rec.get("stats_tries", 0) + 1
                    rows = self.get_stats(m)
                    if rows and self.post("stats", f"📊 <b>O‘yin statistikasi</b>\n{esc(self.vs(m))}",
                                          cards.stats_card(m["league"], m["home"], m["away"], hs, as_, rows),
                                          now=now):
                        rec["stats"] = 1
                if rec.get("final_post") and not rec.get("poll2") and rec.get("fav_xi"):
                    if self.tg.poll("Bugungi o‘yinning eng yaxshi futbolchisi kim? 👑", rec["fav_xi"]):
                        rec["poll2"] = 1
                        self.stat("poll", now)

    # ───────── yangiliklar ─────────
    def _news_items(self):
        ts, cached = self.news_cache
        if cached is not None and time.time() - ts < 540:
            return cached
        data = news.fetch_all(self.S, self.cfg.max_age_h)
        self.news_cache = (time.time(), data)
        return data

    def run_news(self, now):
        if self.quiet(now):
            return
        since = time.time() - self.st.get("last_news", 0)
        cap = self.cfg.news_per_day
        done = self.count("news", now)
        if since < 300 or done >= cap + 5:
            return
        seen = [set(x) for x in self.st["titles"]]
        links = set(self.st["links"])
        by_bucket, any_breaking = {}, False
        for key, items in self._news_items().items():
            groups = []
            for g in news.cluster([dict(i) for i in items]):
                if any(i["link"] in links for i in g["items"] if i["link"]):
                    continue
                if any(similar(g["w"], s) for s in seen):
                    continue
                groups.append(g)
                any_breaking = any_breaking or news.is_breaking(g)
            by_bucket[key] = groups
        if since < self.cfg.news_every * 60 and not any_breaking:
            return
        if done >= cap and not any_breaking:
            return
        weights = self.S.get("weights") or {}
        recent = self.st["buckets"]
        for _ in range(3):
            chosen = news.pick(by_bucket, weights, recent, self.cfg.max_age_h)
            if not chosen:
                return
            key, g = chosen
            by_bucket[key].remove(g)
            data = news.write_post(self.gemini, g, ask=random.random() < 0.3)
            if not data:
                continue
            head = g["items"][0]
            breaking = news.is_breaking(g)
            tag = "SHOSHILINCH" if breaking else news.BUCKETS[key]["tag"]
            who = extra.match_story(self.S.get("stories", []), data["headline"])
            pic = extra.photo(who["wiki"]) if who else None
            img = (extra.photo_card(pic[0], pic[1], data["headline"], tag) if pic
                   else cards.news_card(data["headline"], tag, breaking=breaking))
            body = (f"{'⚡️ ' if breaking else ''}<b>{esc(data['headline'])}</b>\n\n{esc(data['text'])}\n\n"
                    f"{news.tags_for(g, key, data)}")
            if head["source"]:
                body += f"\n📰 Manba: {esc(head['source'])}"
            if pic:
                body += f'\n<a href="{esc(pic[2])}">{esc(pic[1])}</a>'
            if self.post("news", body, img, link=head["link"], now=now):
                for i in g["items"][:5]:
                    self.st["titles"].append(sorted(news.words(i["title"])))
                    if i["link"]:
                        self.st["links"].append(i["link"])
                recent.append(key)
                self.st["last_news"] = time.time()
                log.info("Yangilik joylandi [%s]%s: %s", key, " (SHOSHILINCH)" if breaking else "", head["title"])
                return

    def run_story(self, now):
        """Kuniga bitta: futbolchi hayoti yoki klub tarixidan fakt (manba: Vikipediya)."""
        stories = self.S.get("stories") or []
        local = now.astimezone(TZ)
        day = local.date().isoformat()
        hour = self.S.get("story_hour", 14)
        if not stories or day in self.st["story"] or not hour <= local.hour < hour + 3:
            return
        i = self.st.get("story_i", 0)
        item = stories[i % len(stories)]
        src = extra.summary(item["wiki"])
        data = None
        if src:
            data = news.validate(self.gemini.ask_json(
                f"{news.STYLE}\nFaqat JSON qaytar: " '{"headline": "...", "text": "..."}\n'
                "headline 70 belgigacha; text 3-4 jumla, 200-500 belgi: qiziqarli faktlar. "
                "Faqat quyidagi matnga tayan, o'zingdan raqam yoki sana qo'shma.\n\n" + src), src)
        if not data:
            self.st["story_i"] = i + 1
            return
        pic = extra.photo(item["wiki"])
        tag = item.get("tag", "BILASIZMI?")
        img = (extra.photo_card(pic[0], pic[1], data["headline"], tag) if pic
               else cards.news_card(data["headline"], tag))
        body = f"📚 <b>{esc(data['headline'])}</b>\n\n{esc(data['text'])}\n\n📰 Manba: Vikipediya"
        if pic:
            body += f'\n<a href="{esc(pic[2])}">{esc(pic[1])}</a>'
        if self.post("story", body, img, now=now):
            self.st["story"][day] = 1
            self.st["story_i"] = i + 1

    def run_youtube(self, now):
        if self.quiet(now) or self.count("video", now) >= 3:
            return
        for v in news.fetch_youtube(self.S, self.st["yt"]):
            body = f"🎬 <b>Rasmiy lavha</b>\n\n{esc(v['title'])}\n\n▶️ {esc(v['link'])}\n📺 Manba: {esc(v['channel'])}"
            if self.post("video", body, None, preview=True, now=now):
                self.st["yt"].append(v["id"])
                return

    # ───────── hisobot ─────────
    def run_report(self, now):
        local = now.astimezone(TZ)
        if local.hour < 23 or local.minute < 45:
            return
        key = local.date().isoformat()
        if key in self.st["report"]:
            return
        self.st["report"][key] = 1
        members = self.tg.member_count()
        if members:
            self.st["members"][key] = members
        prev = self.st["members"].get((local.date() - timedelta(days=1)).isoformat())
        stats = self.st["stats"].get(key, {})
        lines = [f"📈 Kunlik hisobot — {key}"]
        if members:
            lines.append(f"Obunachilar: {members}" + (f" ({members - prev:+d} kun davomida)" if prev else ""))
        names = {"news": "yangilik", "live": "jonli", "goal": "gol", "digest": "kun dasturi",
                 "roundup": "natijalar", "table": "jadval", "poll": "so‘rovnoma", "quiz": "viktorina",
                 "lineup": "tarkib", "preview": "anons", "final": "yakun", "stats": "statistika",
                 "uz_player": "o‘zbek futbolchi", "video": "video", "story": "fakt", "protocol": "qaydnoma"}
        lines.append("Postlar: " + (", ".join(f"{names.get(k, k)} {v}" for k, v in stats.items()) or "yo‘q"))
        self.tg.alert("\n".join(lines), force=True)

    # ───────── asosiy tsikl ─────────
    def tick(self):
        now = self.clock()
        fixtures = self.refresh_fixtures(now)
        for fn in (lambda: self.run_roundup(now, fixtures), lambda: self.run_digest(now, fixtures),
                   lambda: self.run_tables(now), lambda: self.run_quiz(now), lambda: self.run_story(now), lambda: self.run_report(now)):
            try:
                fn()
            except Exception:
                log.exception("Reja bo'yicha post xatosi")
        for m in sorted(fixtures, key=lambda x: x["ko"]):
            try:
                self.process_match(m, now)
            except Exception:
                log.exception("O'yin xato: %s", m["id"])
        for fn in (self.run_news, self.run_youtube):
            try:
                fn(now)
            except Exception:
                log.exception("Yangilik xatosi")
        return self.next_sleep(now)


# ───────────────────────── viktorina ─────────────────────────
def make_quiz(rows, league, rnd):
    """Jadval ma'lumotidan viktorina: (savol, variantlar, to'g'ri_indeks, izoh) yoki None."""
    rows = [r for r in rows if r[0]]
    if len(rows) < 8:
        return None
    kind = rnd.choice(["leader", "rank", "points"])
    lead = rows[0]
    if kind == "leader":
        opts = [r[1] for r in rows[:4]]
        rnd.shuffle(opts)
        return (f"{league}: hozir jadvalda 1-o‘rinda kim?", opts, opts.index(lead[1]),
                f"{lead[1]} — {lead[7]} ochko ({lead[2]} o‘yin).")
    if kind == "rank":
        r = rnd.choice(rows[:8])
        pos = r[0]
        pool = [p for p in range(max(1, pos - 3), min(len(rows), pos + 3) + 1) if p != pos]
        opts = sorted(rnd.sample(pool, min(3, len(pool))) + [pos])
        return (f"{league}: {r[1]} hozir nechanchi o‘rinda?", [f"{p}-o‘rin" for p in opts], opts.index(pos),
                f"{r[1]} — {pos}-o‘rin, {r[7]} ochko.")
    pts = lead[7]
    opts = sorted({pts, pts + 2, max(pts - 2, 0), pts + 4, max(pts - 3, 0)})[:4]
    if pts not in opts:
        opts[0] = pts
        opts.sort()
    return (f"{league} peshqadami ({lead[1]}) hozir necha ochko to‘plagan?", [f"{p} ochko" for p in opts],
            opts.index(pts), f"{lead[1]} — {lead[7]} ochko ({lead[2]} o‘yin).")


# ───────────────────────── holat ─────────────────────────
STATE_FILE = os.getenv("STATE_PATH") or os.path.join(HERE, "state.json")
STATE_DEFAULTS = (("titles", []), ("links", []), ("matches", {}), ("digest", {}), ("tables", {}),
                  ("yt", []), ("roundup", {}), ("quiz", {}), ("stats", {}), ("members", {}),
                  ("report", {}), ("buckets", []), ("story", {}))


def load_state(path=STATE_FILE):
    try:
        with open(path, encoding="utf-8") as f:
            st = json.load(f)
    except Exception:
        st = {}
    for k, v in STATE_DEFAULTS:
        st.setdefault(k, type(v)())
    return st


def save_state(st, path=STATE_FILE):
    st["titles"] = st["titles"][-600:]
    st["links"] = st["links"][-600:]
    st["yt"] = st["yt"][-200:]
    st["buckets"] = st["buckets"][-10:]
    cutoff = time.time() - 4 * 86400
    st["matches"] = {k: v for k, v in st["matches"].items() if v.get("ts", time.time()) > cutoff}
    for k in ("digest", "roundup", "quiz", "report", "story"):
        st[k] = dict(sorted(st[k].items())[-14:])
    st["stats"] = dict(sorted(st["stats"].items())[-60:])
    st["members"] = dict(sorted(st["members"].items())[-60:])
    st["tables"] = dict(sorted(st["tables"].items())[-20:])
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(tmp, path)


# ───────────────────────── ishga tushirish ─────────────────────────
def demo():
    os.makedirs("out", exist_ok=True)
    home, away = {"name": "Real Madrid", "logo": None}, {"name": "FC Barcelona", "logo": None}

    def w(n, b):
        with open(f"out/{n}.jpg", "wb") as fh:
            fh.write(b)

    w("news", cards.news_card("Mbappe Chempionlar ligasida yangi rekord o'rnatdi", "REAL MADRID • LA LIGA"))
    w("breaking", cards.news_card("Real Madrid yangi murabbiyni rasman e'lon qildi", "SHOSHILINCH", breaking=True))
    w("match", cards.match_card("La Liga", home, away, 2, 1, "JONLI", "67'", live=True))
    w("digest", cards.digest_card("Kun dasturi", "10-dekabr  •  Toshkent vaqti", [
        ("17:00", "Getafe", "Sevilla", "La Liga"), ("20:00", "Real Madrid", "Valencia", "La Liga"),
        ("22:30", "Atletico Madrid", "Real Sociedad", "La Liga"), ("23:00", "Liverpool", "Arsenal", "PL"),
        ("01:00", "Bayern Munich", "Borussia Dortmund", "Bundesliga")]))
    w("roundup", cards.roundup_card("10-dekabr", [
        ("La Liga", "Real Madrid", 2, 1, "Valencia", True), ("PL", "Liverpool", 1, 1, "Arsenal", False),
        ("Bundesliga", "Bayern Munich", 3, 0, "Borussia Dortmund", False),
        ("Serie A", "Inter Milan", 2, 2, "AC Milan", False)]))
    w("stats", cards.stats_card("La Liga", home, away, 2, 1, [
        ("To'p egallash", "58%", "42%"), ("Zarbalar", "17", "6"), ("Aniq zarbalar", "8", "2"),
        ("Burchak zarbalari", "7", "3")]))
    teams = ["Real Madrid", "Barcelona", "Villarreal", "Atletico Madrid", "Getafe",
             "Real Betis", "Athletic Club", "Sevilla", "Osasuna", "Celta Vigo"]
    w("table", cards.table_card("La Liga", [(i + 1, t, 15, 10 - i // 2, 3, 2, f"+{12 - i}", 33 - 2 * i)
                                            for i, t in enumerate(teams)]))
    print("Rasmlar out/ papkasida")


def build(dry=False, env=None):
    cfg = Config(env)
    if dry:
        tg = ConsoleTG()
    else:
        tg = Telegram(cfg.token, cfg.channel, cfg.channel_url, footer_html(cfg), cfg.admin or None,
                      cfg.s.get("share_text", ""))
    cards.BRAND["text"] = f"UZ MADRISTA  •  {cfg.channel_url.replace('https://', '')}"
    gem = news.Gemini(cfg.gemini_key, cfg.gemini_models,
                      groq_key=cfg.groq_key, groq_model=cfg.groq_model)
    return cfg, tg, gem


def main():
    argv = sys.argv[1:]
    if "--demo" in argv:
        return demo()
    dry = "--dry" in argv
    cfg, tg, gem = build(dry)
    if not cfg.token and not dry:
        sys.exit("BOT_TOKEN topilmadi (.env faylni tekshiring)")
    if "--check" in argv:
        return print(tg.check_rights())
    if "--test" in argv:
        mid = tg.send("✅ <b>Sinov post</b>\n\nBot ishlayapti!", cards.news_card("Bot muvaffaqiyatli ulandi", "SINOV"))
        return print("Yuborildi" if mid else "Xato — loglarga qarang")
    st = load_state()
    bot = Bot(cfg, tg, gem, st)
    log.info("Bot ishga tushdi: %s | %s", cfg.channel, tg.check_rights())
    if not dry and cfg.admin:
        tg.alert("🟢 UZ MADRISTA boti ishga tushdi", force=True)
    while True:
        sleep = 300
        try:
            sleep = bot.tick()
            if not dry:
                save_state(st)
        except Exception:
            log.exception("Asosiy sikl xatosi")
            tg.alert("❗️ Bot siklida xato — loglarni tekshiring")
        if "--once" in argv:
            break
        time.sleep(sleep)


if __name__ == "__main__":
    main()
