"""Testlar: python -m unittest discover -s tests -v   (internet va kalit kerak emas)"""
import os
import random
import sys
import time
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bot as botmod  # noqa: E402
import news  # noqa: E402
from tg import Telegram  # noqa: E402
from util import (TZ, hashtags, html_truncate, in_quiet, norm_uz, numbers_ok, vlen)  # noqa: E402


# ───────────────────────── util ─────────────────────────
class UtilTests(unittest.TestCase):
    def test_norm_uz(self):
        self.assertEqual(norm_uz("O'zbekiston g'alaba qozondi"), "O‘zbekiston g‘alaba qozondi")
        self.assertEqual(norm_uz("ma'no"), "ma’no")
        self.assertEqual(norm_uz('<a href="x?o\'k">o\'yin</a>'), '<a href="x?o\'k">o‘yin</a>')  # teg ichiga tegmaydi

    def test_numbers(self):
        self.assertTrue(numbers_ok("Real 2 ta gol urdi", "Real scored 2 goals"))
        self.assertFalse(numbers_ok("Real 3 ta gol urdi", "Real scored 2 goals"))
        self.assertTrue(numbers_ok("narx 2,5 mln", "price 2.5 million"))

    def test_truncate_keeps_html_valid(self):
        s = "<b>" + "so'z " * 400 + "</b> <a href=\"https://t.me/x\">havola</a>"
        out = html_truncate(s, 300)
        self.assertLessEqual(vlen(out), 300)
        self.assertTrue(out.count("<b>") == out.count("</b>"))
        self.assertTrue(out.count("<a ") == out.count("</a>"))
        self.assertEqual(html_truncate("<b>qisqa</b>", 300), "<b>qisqa</b>")

    def test_truncate_emoji_utf16(self):
        out = html_truncate("⚽️" * 600, 1000)
        self.assertLessEqual(vlen(out), 1000)

    def test_quiet(self):
        t = lambda h, m=0: datetime(2026, 12, 10, h, m, tzinfo=TZ)
        self.assertTrue(in_quiet(t(2)))
        self.assertTrue(in_quiet(t(0, 30)))
        self.assertFalse(in_quiet(t(0, 10)))
        self.assertFalse(in_quiet(t(7)))
        self.assertFalse(in_quiet(t(15)))

    def test_hashtags(self):
        h = hashtags("Real Madrid sign Mbappe in La Liga", default=["#Futbol"])
        self.assertIn("#RealMadrid", h)
        self.assertLessEqual(len(h.split()), 3)


# ───────────────────────── yangiliklar ─────────────────────────
def item(title, source, age_min=30, bucket="real", link=None, native=False):
    return {"title": title, "source": source, "ts": time.time() - age_min * 60,
            "link": link or f"https://x/{abs(hash(title + source))}", "native": native, "bucket": bucket}


class NewsTests(unittest.TestCase):
    def test_cluster_and_breaking(self):
        items = [item("Real Madrid sign striker Haaland in huge deal", s) for s in ("BBC", "Marca", "AS", "ESPN")]
        items.append(item("Arsenal beat Chelsea at Emirates stadium", "Sky"))
        groups = news.cluster(items)
        self.assertEqual(len(groups), 2)
        big = max(groups, key=lambda g: g["sources"])
        self.assertEqual(big["sources"], 4)
        self.assertTrue(news.is_breaking(big))
        small = min(groups, key=lambda g: g["sources"])
        self.assertGreater(news.score(big, 20), news.score(small, 20))

    def test_validate(self):
        src = "Real Madrid won 2 matches in a row"
        good = {"headline": "Real Madrid ketma-ket g‘alaba qozondi", "text": "Real Madrid 2 ta o‘yinda ketma-ket g‘alaba qozondi. Jamoa kayfiyati zo‘r! ⚽️🔥"}
        self.assertIsNotNone(news.validate(good, src))
        bad_num = dict(good, text=good["text"].replace("2 ta", "5 ta"))
        self.assertIsNone(news.validate(bad_num, src))
        cyr = dict(good, headline="Реал Мадрид ketma-ket g‘alaba")
        self.assertIsNone(news.validate(cyr, src))
        self.assertIsNone(news.validate({"headline": "x", "text": "y"}, src))
        self.assertIsNone(news.validate(dict(good, text=good["text"] + " https://spam.uz"), src))
        self.assertIsNone(news.validate(None, src))

    def test_validate_normalizes_apostrophes(self):
        d = news.validate({"headline": "Real Madrid g'alaba qozondi", "text": "Real Madrid o'yinda g'alaba qozondi va jamoa zo'r o'ynadi. Ajoyib natija!! ⚽️"}, "")
        self.assertIn("g‘alaba", d["headline"])

    def test_pick_avoids_repeats(self):
        random.seed(1)
        gb = {"real": news.cluster([item("Real Madrid story number one here", "A")]),
              "uz": news.cluster([item("Uzbekistan football story number two", "B", bucket="uz")])}
        counts = {"real": 0, "uz": 0}
        for _ in range(400):
            k, _g = news.pick(gb, {"real": 50, "uz": 50}, ["real", "real"], 20)
            counts[k] += 1
        self.assertGreater(counts["uz"], counts["real"] * 3)  # real ketma-ket 2 marta chiqqan: jarima


# ───────────────────────── viktorina ─────────────────────────
class QuizTests(unittest.TestCase):
    def rows(self):
        return [[i + 1, f"Team{i + 1}", 15, 10, 3, 2, "+5", 40 - 2 * i] for i in range(20)]

    def test_quiz_correct_answers(self):
        for seed in range(60):
            q, opts, ok, ex = botmod.make_quiz(self.rows(), "La Liga", random.Random(seed))
            self.assertEqual(len(opts), len(set(opts)))
            self.assertTrue(2 <= len(opts) <= 4)
            self.assertTrue(0 <= ok < len(opts))
            self.assertLessEqual(len(q) + 3, 300)
            self.assertLessEqual(len(ex), 195)
            if "1-o‘rinda kim" in q:
                self.assertEqual(opts[ok], "Team1")
            if "peshqadami" in q:
                self.assertEqual(opts[ok], "40 ochko")
            if "nechanchi" in q:
                team = q.split(": ")[1].split(" hozir")[0]
                self.assertEqual(opts[ok], f"{int(team[4:])}-o‘rin")

    def test_quiz_needs_data(self):
        self.assertIsNone(botmod.make_quiz(self.rows()[:3], "X", random.Random(0)))


# ───────────────────────── Telegram qatlami ─────────────────────────
class Resp:
    def __init__(self, code=200, data=None, text=""):
        self.status_code, self._d, self.text = code, data or {"ok": True, "result": {"message_id": 7}}, text
        self.ok = code < 400

    def json(self):
        return self._d


class FakeHTTP:
    def __init__(self, seq):
        self.seq, self.calls = list(seq), []

    def post(self, url, **kw):
        self.calls.append((url, kw))
        return self.seq.pop(0) if self.seq else Resp()


class TelegramTests(unittest.TestCase):
    def make(self, seq):
        http = FakeHTTP(seq)
        return Telegram("T", "@ch", "https://t.me/ch", "\n\n🎄 @x\n✈️ t.me/ch", admin="1", http=http), http

    def test_retry_on_429(self):
        import tg as tgm
        tgm.time.sleep = lambda s: None
        tg, http = self.make([Resp(429, {"parameters": {"retry_after": 1}}), Resp()])
        self.assertEqual(tg.send("salom"), 7)
        self.assertEqual(len(http.calls), 2)

    def test_caption_limit_and_markup(self):
        tg, http = self.make([Resp()])
        tg.send("<b>" + "x " * 2000 + "</b>", image=b"jpg", link="https://news.example/a")
        kw = http.calls[0][1]
        self.assertLessEqual(vlen(kw["data"]["caption"]), 1024)
        self.assertIn("Manbani ochish", kw["data"]["reply_markup"])
        self.assertIn("share", kw["data"]["reply_markup"])
        self.assertTrue(kw["data"]["caption"].count("<b>") == kw["data"]["caption"].count("</b>"))

    def test_edit_gone(self):
        tg, _ = self.make([Resp(400, text='{"description":"Bad Request: message to edit not found"}')])
        self.assertEqual(tg.edit(5, "x", b"j"), "gone")

    def test_quiz_poll_fields(self):
        tg, http = self.make([Resp()])
        tg.poll("Savol?", ["a", "b"], correct=1, explanation="Izoh")
        d = http.calls[0][1]["data"]
        self.assertEqual(d["type"], "quiz")
        self.assertEqual(d["correct_option_id"], "1")


# ───────────────────────── o'yin simulyatsiyasi ─────────────────────────
class FakeTG:
    def __init__(self):
        self.log, self.n = [], 100
        self.admin = None

    def send(self, body, image=None, link=None, silent=False, preview=False):
        self.n += 1
        self.log.append(("send", body, silent))
        return self.n

    def edit(self, mid, body, image, link=None):
        self.log.append(("edit", body, False))
        return True

    def poll(self, q, opts, correct=None, explanation=None, silent=False):
        self.n += 1
        self.log.append(("poll", q, silent))
        return self.n

    def alert(self, *a, **k):
        pass

    def member_count(self):
        return 1234

    def has(self, kind, text):
        return any(k == kind and text in b for k, b, _ in self.log)

    def count(self, kind, text=""):
        return sum(1 for k, b, _ in self.log if k == kind and text in b)


def ev(eid, home, away, date, state="pre", name="STATUS_SCHEDULED", hs=0, as_=0, details=None):
    def c(ha, n, tid, sc):
        return {"homeAway": ha, "score": str(sc), "team": {"id": tid, "displayName": n, "logo": None}}
    return {"id": eid, "date": date.strftime("%Y-%m-%dT%H:%MZ"),
            "status": {"displayClock": "67'", "type": {"state": state, "name": name}},
            "competitions": [{"competitors": [c("home", home, "1", hs), c("away", away, "2", as_)],
                              "details": details or []}]}


def roster(names_home, names_away):
    def side(ha, names):
        return {"homeAway": ha, "formation": "4-3-3", "roster": [
            {"athlete": {"displayName": n, "shortName": n.split()[-1]}, "starter": i < 11,
             "position": {"abbreviation": "G" if i == 0 else "M"}} for i, n in enumerate(names)]}
    return {"rosters": [side("home", names_home), side("away", names_away)],
            "boxscore": {"teams": [
                {"team": {"id": "1"}, "statistics": [{"name": "possessionPct", "displayValue": "58"},
                                                     {"name": "totalShots", "displayValue": "17"},
                                                     {"name": "shotsOnTarget", "displayValue": "8"}]},
                {"team": {"id": "2"}, "statistics": [{"name": "possessionPct", "displayValue": "42"},
                                                     {"name": "totalShots", "displayValue": "6"},
                                                     {"name": "shotsOnTarget", "displayValue": "2"}]}]}}


class SimTests(unittest.TestCase):
    def setUp(self):
        self.day = datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc)
        self.ko = self.day.replace(hour=15)  # 20:00 Toshkent
        self.world = {"real": ev("10", "Real Madrid", "Valencia", self.ko)}
        yday = self.day - timedelta(hours=12)
        self.extra = {
            "eng.1": [ev("20", "Liverpool", "Arsenal", yday, "post", "STATUS_FULL_TIME", 1, 1),
                      ev("21", "Chelsea", "Everton", self.day + timedelta(hours=17))],
            "ger.1": [ev("30", "Bayern Munich", "Borussia Dortmund", yday, "post", "STATUS_FULL_TIME", 3, 0)],
            "esp.copa_del_rey": [ev("40", "Barcelona", "Girona", self.day + timedelta(hours=12), "post",
                                    "STATUS_POSTPONED")],
        }
        self.lineups = None
        self.tg = FakeTG()
        self.now = self.day + timedelta(hours=3, minutes=30)
        settings = botmod.load_settings(os.path.join(os.path.dirname(__file__), "..", "settings.json"))
        settings["uz_players"] = [{"name": "Abduqodir Husanov", "match": ["khusanov"]}]
        self.cfg = botmod.Config(env={"BOT_TOKEN": "x", "CHANNEL": "@t"}, settings=settings)
        st = botmod.load_state("/nonexistent")
        self.bot = botmod.Bot(self.cfg, self.tg, None, st, get=self.get, clock=lambda: self.now)
        self.bot.FULL_EVERY = 0
        for target, empty in (("fetch_all", {}), ("fetch_youtube", [])):  # internetga chiqilmasin
            p = mock.patch.object(news, target, lambda *a, _e=empty, **k: _e)
            p.start()
            self.addCleanup(p.stop)

    def get(self, url):
        if "/scoreboard" in url:
            slug = url.split("/soccer/")[1].split("/")[0]
            evs = list(self.extra.get(slug, []))
            if slug == "esp.1":
                evs.append(self.world["real"])
            return {"events": evs}
        if "/summary" in url:
            if not self.lineups:
                return {"rosters": [], "boxscore": {"teams": []}}
            return self.lineups
        raise RuntimeError("noma'lum url " + url)

    def at(self, h, m=0):
        self.now = self.day + timedelta(hours=h, minutes=m)
        return self.bot.tick()

    def test_full_real_madrid_day(self):
        tg = self.tg
        self.at(3, 30)  # 08:30 Toshkent: faqat kechagi natijalar
        self.assertTrue(tg.has("send", "Kecha natijalari"))
        self.assertIn("Bayern Munich 3 : 0 Borussia Dortmund", tg.log[0][1])
        self.assertFalse(tg.has("send", "Bugungi o‘yinlar"))

        self.at(4, 5)  # 09:05
        self.assertTrue(tg.has("send", "Bugungi o‘yinlar"))
        digest = [b for k, b, _ in tg.log if "Bugungi o‘yinlar" in b][0]
        self.assertIn("👑", digest)
        self.assertIn("Real Madrid — Valencia", digest)
        self.assertNotIn("Barcelona — Girona", digest)  # kechiktirilgan o'yin
        self.assertTrue(tg.has("send", "Bugun Real Madrid o‘ynaydi"))
        self.assertEqual(tg.count("poll", "Kim yutadi?"), 1)

        n = len(tg.log)
        self.at(4, 15)  # takror post bo'lmasligi kerak
        self.assertEqual(len(tg.log), n)

        # tarkib e'lon qilindi (ko'rsatilgan o'zbek futbolchi bilan)
        home = [f"Player{i} H" for i in range(14)]
        away = [f"Player{i} A" for i in range(13)] + ["Abdukodir Khusanov"]
        away[3] = "Abdukodir Khusanov"
        self.lineups = roster(home, away)
        self.at(14, 10)
        self.assertTrue(tg.has("send", "Tarkiblar e’lon qilindi"))
        self.assertTrue(tg.has("send", "O‘zbekistonlik futbolchi"))
        self.assertEqual(tg.count("send", "Tarkiblar"), 1)

        # o'yin boshlandi, Real gol urdi
        det = [{"scoringPlay": True, "clock": {"displayValue": "12'"}, "team": {"id": "1"},
                "athletesInvolved": [{"displayName": "Kylian Mbappe"}]}]
        self.world["real"] = ev("10", "Real Madrid", "Valencia", self.ko, "in", "STATUS_FIRST_HALF", 0, 0)
        self.at(15, 5)
        self.assertFalse(tg.has("send", "REAL MADRID GOLI"))
        self.world["real"] = ev("10", "Real Madrid", "Valencia", self.ko, "in", "STATUS_FIRST_HALF", 1, 0, det)
        self.at(15, 20)
        self.assertTrue(tg.has("send", "REAL MADRID GOLI"))
        self.assertTrue(tg.has("send", "JONLI"))
        self.assertEqual(tg.count("send", "JONLI"), 1)  # bitta jonli post
        self.assertEqual(tg.count("edit", "1 : 0"), 1)  # gol -> o'sha post tahrirlandi
        # qizil kartochka -> jonli post tahrirlanadi, yangi post ochilmaydi
        det2 = det + [{"redCard": True, "clock": {"displayValue": "40'"}, "team": {"id": "2"},
                       "athletesInvolved": [{"displayName": "Valencia Defender"}]}]
        self.world["real"] = ev("10", "Real Madrid", "Valencia", self.ko, "in", "STATUS_FIRST_HALF", 1, 0, det2)
        self.at(15, 45)
        self.assertEqual(tg.count("send", "JONLI"), 1)  # yangi jonli post ochilmadi
        self.assertEqual(tg.count("edit", "🟥 40'"), 1)
        self.at(15, 50)  # o'zgarishsiz — tahrir ham bo'lmaydi
        self.assertEqual(tg.count("edit"), 2)

        # yakun
        det3 = det2 + [{"scoringPlay": True, "clock": {"displayValue": "70'"}, "team": {"id": "1"},
                        "athletesInvolved": [{"displayName": "Vinicius Junior"}]}]
        self.world["real"] = ev("10", "Real Madrid", "Valencia", self.ko, "post", "STATUS_FULL_TIME", 2, 0, det3)
        self.at(17, 0)
        self.assertTrue(tg.has("send", "O‘yin yakunlandi"))
        self.assertTrue(tg.has("send", "g‘alaba qozondi"))
        self.assertTrue(tg.has("send", "O‘yin statistikasi"))
        self.assertTrue(tg.has("send", "jamoasi o‘yini yakunlandi"))  # Husanov jamoasi
        self.assertEqual(tg.count("poll", "eng yaxshi futbolchisi"), 1)
        # takrorlanmaydi
        n = len(tg.log)
        self.at(17, 10)
        self.at(17, 20)
        self.assertEqual(len(tg.log), n)
        # kechiktirilgan o'yin uchun hech narsa chiqmagan
        self.assertFalse(tg.has("send", "Girona"))
        # HTML teglari to'g'ri
        for k, b, _ in tg.log:
            if k in ("send", "edit"):
                for t in ("b", "a"):
                    self.assertEqual(b.count(f"<{t}>") + b.count(f"<{t} "), b.count(f"</{t}>"), b)

    def test_restart_mid_match_does_not_replay_old_goals(self):
        det = [{"scoringPlay": True, "clock": {"displayValue": "12'"}, "team": {"id": "1"},
                "athletesInvolved": [{"displayName": "Kylian Mbappe"}]}]
        self.world["real"] = ev("10", "Real Madrid", "Valencia", self.ko, "in", "STATUS_SECOND_HALF", 1, 0, det)
        self.at(16, 0)  # o'yin boshlanganiga 60 daqiqa: bot endi ishga tushdi
        self.assertFalse(self.tg.has("send", "REAL MADRID GOLI"))
        self.assertTrue(self.tg.has("send", "JONLI"))

    def test_night_match_is_silent_for_non_fav(self):
        self.world["real"] = ev("10", "Real Madrid", "Valencia", self.ko + timedelta(days=9))
        night = self.day.replace(hour=20)  # 01:00 Toshkent
        self.extra["ger.1"] = [ev("31", "Bayern Munich", "Borussia Dortmund", night - timedelta(minutes=30),
                                  "in", "STATUS_FIRST_HALF", 1, 0)]
        self.now = night
        self.bot.tick()
        live = [x for x in self.tg.log if x[0] == "send" and "JONLI" in x[1]]
        self.assertEqual(len(live), 1)
        self.assertTrue(live[0][2])  # silent

    def test_slug_404_gets_blocked(self):
        calls = []

        class E(Exception):
            response = type("R", (), {"status_code": 404})()

        def bad(url):
            calls.append(url)
            raise E()
        self.bot.get = bad
        self.bot.tick()
        self.assertTrue(self.bot.blocked)
        n = len(calls)
        self.bot.tick()
        self.assertEqual(len(calls), n)  # bloklangan ligalar qayta so'ralmaydi


class NewsFlowTests(unittest.TestCase):
    def setUp(self):
        settings = botmod.load_settings(os.path.join(os.path.dirname(__file__), "..", "settings.json"))
        self.cfg = botmod.Config(env={"NEWS_EVERY_MIN": "20"}, settings=settings)
        self.tg = FakeTG()

        class G:
            calls = 0

            def ask_json(self_, prompt):
                self_.calls += 1
                return {"headline": "Real Madrid yangi futbolchini oldi",
                        "text": "Real Madrid yangi futbolchi bilan shartnoma imzoladi. Muxlislar xursand bo‘ldi! 🔥"}
        self.gem = G()
        st = botmod.load_state("/nonexistent")
        self.now = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)  # 13:00 Toshkent
        self.bot = botmod.Bot(self.cfg, self.tg, self.gem, st, get=lambda u: {"events": []}, clock=lambda: self.now)
        items = [item("Real Madrid sign new midfielder from Europe", s, link=f"https://n/{s}") for s in ("BBC", "Marca", "AS", "ESPN")]
        p = mock.patch.object(news, "fetch_all", lambda settings, age, http=None: {
            "real": items, "uz": [], "pl": [], "euro": [], "world": [], "sport": []})
        p.start()
        self.addCleanup(p.stop)
        p2 = mock.patch.object(news, "fetch_youtube", lambda *a, **k: [])
        p2.start()
        self.addCleanup(p2.stop)

    def test_posts_once_with_source_and_dedup(self):
        self.bot.run_news(self.now)
        self.assertEqual(self.tg.count("send", "Real Madrid yangi futbolchini oldi"), 1)
        body = self.tg.log[0][1]
        self.assertIn("#RealMadrid", body)
        self.assertIn("📰 Manba:", body)
        self.assertIn("SHOSHILINCH" if False else "⚡️", body)  # 4 manba -> shoshilinch
        self.bot.st["last_news"] = 0
        self.bot.news_cache = (0.0, None)
        self.bot.run_news(self.now)
        self.assertEqual(len(self.tg.log), 1)  # xuddi shu voqea qayta chiqmaydi

    def test_quiet_hours_and_cap(self):
        self.now = datetime(2026, 12, 10, 20, 0, tzinfo=timezone.utc)  # 01:00 Toshkent
        self.bot.run_news(self.now)
        self.assertEqual(self.tg.log, [])
        self.now = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)
        self.bot.st["stats"] = {"2026-12-10": {"news": 99}}
        self.bot.run_news(self.now)
        self.assertEqual(self.tg.log, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
