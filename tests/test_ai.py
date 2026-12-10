import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import news


class R:
    def __init__(self, code, body=None):
        self.status_code, self.body = code, body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def json(self):
        return self.body


GROQ = R(200, {"choices": [{"message": {"content": '{"a": 1}'}}]})


class Http:
    def __init__(self, gemini):
        self.gemini, self.urls = gemini, []

    def post(self, url, **kw):
        self.urls.append(url)
        return GROQ if "groq" in url else self.gemini


class Fallback(unittest.TestCase):
    def test_gemini_limit(self):
        g = news.Gemini("k", ["m"], http=Http(R(429)), groq_key="q")
        self.assertEqual(g.ask_json("json"), {"a": 1})

    def test_gemini_error(self):
        g = news.Gemini("k", ["m"], http=Http(R(500)), groq_key="q")
        self.assertEqual(g.ask_json("json"), {"a": 1})

    def test_gemini_ok_groq_not_used(self):
        ok = R(200, {"candidates": [{"content": {"parts": [{"text": '{"b": 2}'}]}}]})
        h = Http(ok)
        self.assertEqual(news.Gemini("k", ["m"], http=h, groq_key="q").ask_json("json"), {"b": 2})
        self.assertFalse(any("groq" in u for u in h.urls))

    def test_no_groq_key(self):
        self.assertIsNone(news.Gemini("k", ["m"], http=Http(R(429))).ask_json("json"))
