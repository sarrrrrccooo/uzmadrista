"""Telegram Bot API qatlami: qayta urinish, 429 kutish, xavfsiz qisqartirish, admin ogohlantirish."""
import json
import logging
import time
from urllib.parse import quote

import requests

from util import html_truncate, norm_uz, vlen

log = logging.getLogger("uzmadrista.tg")

RIGHTS_ERRORS = ("not enough rights", "chat not found", "bot was kicked", "bot is not a member",
                 "have no rights", "CHAT_WRITE_FORBIDDEN", "Forbidden")


class Telegram:
    def __init__(self, token, channel, channel_url, footer_html="", admin=None, share_text="", http=None):
        self.api = f"https://api.telegram.org/bot{token}"
        self.channel = channel
        self.channel_url = channel_url
        self.footer = footer_html
        self.admin = admin
        self.share_text = share_text
        self.http = http or requests
        self.last_error = ""
        self._alerted = 0.0

    # ── past daraja ──
    def _call(self, method, retries=3, chat=None, **kw):
        self.last_error = ""
        for attempt in range(retries):
            try:
                r = self.http.post(f"{self.api}/{method}", timeout=60, **kw)
            except Exception as e:  # tarmoq xatosi
                self.last_error = f"network: {e}"
                log.warning("Telegram %s tarmoq xatosi (%s/%s): %s", method, attempt + 1, retries, e)
                time.sleep(2 * (attempt + 1))
                continue
            if r.status_code == 429:
                wait = 5
                try:
                    wait = int(r.json().get("parameters", {}).get("retry_after", 5))
                except Exception:
                    pass
                log.warning("Telegram 429: %s soniya kutiladi", wait)
                time.sleep(min(wait + 1, 70))
                continue
            if r.status_code >= 500:
                self.last_error = f"http {r.status_code}"
                time.sleep(2 * (attempt + 1))
                continue
            if not r.ok:
                self.last_error = r.text[:300]
                if "message is not modified" in r.text:
                    return {"ok": True}
                log.error("Telegram %s xato: %s", method, self.last_error)
                if any(k.lower() in r.text.lower() for k in RIGHTS_ERRORS) and chat is not False:
                    self.alert(f"❗️ Telegram xatosi ({method}): {self.last_error}\n"
                               "Botni kanalga ADMIN qilib, xabar yuborish/tahrirlash huquqini bering.")
                return None
            try:
                return r.json()
            except Exception:
                return {"ok": True}
        return None

    # ── admin ogohlantirish (soatiga 1 martadan ko'p emas) ──
    def alert(self, text, force=False):
        if not self.admin:
            return
        if not force and time.time() - self._alerted < 3600:
            return
        self._alerted = time.time()
        try:
            self.http.post(f"{self.api}/sendMessage", timeout=30,
                           data={"chat_id": self.admin, "text": text[:3500]})
        except Exception:
            pass

    # ── yordamchi ──
    def markup(self, link=None):
        share = (f"https://t.me/share/url?url={quote(self.channel_url, safe='')}"
                 f"&text={quote(self.share_text, safe='')}")
        rows = [[{"text": "✈️ UZ MADRISTA", "url": self.channel_url},
                 {"text": "📤 Do‘stlarga yuborish", "url": share}]]
        if link and link.startswith("http") and len(link) < 1500:
            rows.append([{"text": "📰 Manbani ochish", "url": link}])
        return json.dumps({"inline_keyboard": rows})

    def _body(self, body, limit):
        body = norm_uz(body)
        footer = norm_uz(self.footer)
        room = limit - vlen(footer) - 2
        return html_truncate(body, room) + footer

    # ── yuborish ──
    def send(self, body, image=None, link=None, silent=False, preview=False):
        """Yangi post. Muvaffaqiyatli bo'lsa message_id qaytaradi."""
        common = {"chat_id": self.channel, "parse_mode": "HTML", "reply_markup": self.markup(link),
                  "disable_notification": "true" if silent else "false"}
        if image:
            res = self._call("sendPhoto", data={**common, "caption": self._body(body, 1024)},
                             files={"photo": ("card.jpg", image)})
        else:
            res = self._call("sendMessage", data={**common, "text": self._body(body, 4096),
                                                  "disable_web_page_preview": "false" if preview else "true"})
        return (res or {}).get("result", {}).get("message_id")

    def edit(self, mid, body, image, link=None):
        """Mavjud rasmli postni yangilaydi. True / False / 'gone' (post o'chirilgan)."""
        media = {"type": "photo", "media": "attach://card", "caption": self._body(body, 1024),
                 "parse_mode": "HTML"}
        res = self._call("editMessageMedia", data={"chat_id": self.channel, "message_id": mid,
                                                   "media": json.dumps(media),
                                                   "reply_markup": self.markup(link)},
                         files={"card": ("card.jpg", image)})
        if res:
            return True
        if "message to edit not found" in self.last_error or "MESSAGE_ID_INVALID" in self.last_error:
            return "gone"
        return False

    def poll(self, question, options, correct=None, explanation=None, silent=False):
        data = {"chat_id": self.channel, "question": norm_uz(question)[:300],
                "options": json.dumps([norm_uz(o)[:100] for o in options[:10]], ensure_ascii=False),
                "is_anonymous": "true", "disable_notification": "true" if silent else "false"}
        if correct is not None:
            data.update(type="quiz", correct_option_id=str(correct))
            if explanation:
                data["explanation"] = norm_uz(explanation)[:195]
        res = self._call("sendPoll", data=data)
        return (res or {}).get("result", {}).get("message_id")

    def member_count(self):
        res = self._call("getChatMemberCount", retries=1, data={"chat_id": self.channel})
        return (res or {}).get("result")

    def check_rights(self):
        """Ishga tushganda: bot kanalda adminmi va huquqlari bormi."""
        me = self._call("getMe", retries=2, data={})
        if not me:
            return "Token noto'g'ri yoki internet yo'q"
        uid = me["result"]["id"]
        res = self._call("getChatMember", retries=2, chat=False, data={"chat_id": self.channel, "user_id": uid})
        if not res:
            return f"Kanalga kirish yo'q: {self.last_error}"
        r = res["result"]
        if r.get("status") not in ("administrator", "creator"):
            return "Bot kanalda ADMIN emas"
        missing = [k for k in ("can_post_messages", "can_edit_messages") if r.get(k) is False]
        return "Bot kanalda admin" + (f", lekin yetishmaydi: {', '.join(missing)}" if missing else " ✔")
