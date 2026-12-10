# UZ MADRISTA bot — v3

O'zbek tilidagi sport kanali uchun to'liq avtomatik bot: yangiliklar, kun dasturi, tarkiblar, jonli o'yin, natijalar, jadvallar, so'rovnoma va viktorinalar. Nimani nima uchun qilganimiz va kanalni №1 qilish rejasi — `STRATEGIYA.md` da.

## v2 dan farqi (qisqacha)

| Soha | v2 | v3 |
|---|---|---|
| Turnirlar | La Liga, APL, Bundesliga | + Chempionlar ligasi, Yevropa ligasi, Serie A, Ligue 1, Qirol kubogi, AFC, Jahon chempionati, Osiyo kubogi, do'stlik o'yinlari. **Real Madrid o'yini istalgan turnirda** (v2 da Chempionlar ligasi o'tib ketardi) |
| Sevimli jamoa | faqat Real Madrid | Real Madrid **va O'zbekiston terma jamoasi** (sozlanadi) |
| Yangiliklar | har 10 daqiqada eng yangisi, kuniga ~140 post | muhimlik bo'yicha tartib (nechta manba yozgani + yangiligi), kuniga ≤30, shoshilinchlari alohida, tinch soatlar |
| Yangilik manbasi | inglizcha RSS + 1 ta o'zbek RSS | + o'zbekcha va ruscha Google News nashrlari (O'zbekiston sporti, boks, UFC, tennis, F1) |
| AI nazorati | faqat prompt | chiqish tekshiriladi: manbada yo'q **raqam**, kirill harfi, havola bo'lsa — post rad etiladi; imlo (`o‘ g‘`) bir xillashtiriladi |
| Postlar | faqat matn + manba nomi | + heshteglar, **manba tugmasi**, «Do'stlarga yuborish» tugmasi |
| Kun tartibi | 09:00 har liga alohida | 08:00 kechagi natijalar, 09:00 bitta jamlangan kun dasturi, Du/Pa jadvallar, Chor/Sha viktorina |
| O'yin | gol, tanaffus, yakun | + qizil kartochka, katta o'yinlar uchun «Kim yutadi?», o'zbek futbolchi o'yin yakuni posti, kechiktirilgan o'yin xatosi tuzatildi |
| Ishonchlilik | 429 da post yo'qolardi | qayta urinish, HTML buzmasdan qisqartirish, ishlamaydigan liga avtomatik o'chiriladi, admin ogohlantirishi, kunlik hisobot |
| Sinov | yo'q | 22 ta avtomatik test (Real Madrid o'yinining butun kunini simulyatsiya qiladi) |

## Ishga tushirish

1. @BotFather da bot yarating, uni kanalga **admin** qiling (xabar yuborish va **tahrirlash** huquqi bilan).
2. Gemini bepul kaliti: https://aistudio.google.com/apikey
3. ```bash
   cp .env.example .env      # to'ldiring
   python -m venv venv && source venv/bin/activate
   pip install -r requirements.txt
   ```
4. Tekshirish (tartib bilan):
   ```bash
   python bot.py --check     # bot kanalda adminmi?
   python bot.py --demo      # rasmlar out/ papkaga
   python bot.py --dry --once   # hech narsa yubormaydi, nima chiqishini ko'rsatadi
   python bot.py --test      # kanalga bitta sinov post
   python bot.py             # doimiy ishga tushirish
   ```
   Doimiy ishlashi uchun: `uzmadrista.service` (systemd) yoki `Dockerfile`.

`ADMIN_ID` ni kiritsangiz (o'z Telegram ID raqamingiz, botga `/start` bosing) — bot ishga tushgani, xatolar va **har kuni 23:45 da hisobot** (nechta post, obunachilar +/-) sizga keladi.

## Kunlik jadval (Toshkent vaqti)

| Vaqt | Nima |
|---|---|
| 07:00–00:30 | Yangiliklar: kamida 20 daqiqa oralig'ida, kuniga ≤ 30 (shoshilinch +5) |
| 08:00 | 🏁 Kecha natijalari (rasm + ro'yxat) |
| 09:00 | 📅 Bugungi o'yinlar (bitta post, telekanal bilan) |
| 09:00 yoki o'yindan 1 soat oldin | Sevimli jamoa anonsi + «Kim yutadi?» |
| o'yindan ≤80 daq. oldin | Tarkiblar; ro'yxatdagi o'zbek futbolchi bo'lsa alohida post |
| o'yin vaqtida | Bitta jonli post o'zi yangilanadi (gol, qizil kartochka, tanaffus, yakun). Sevimli jamoa goli — yangi post |
| o'yindan keyin | Yakuniy post, statistika, «Eng yaxshi futbolchi kim?» (sevimli jamoa) |
| Dushanba, Payshanba 10:00 | 📊 Jadvallar |
| Chorshanba, Shanba 19:00 | 🧠 Viktorina (jadval ma'lumotidan, javobi to'g'ri) |
| 00:30–07:00 | Tinch soat: yangilik yo'q, ikkinchi darajali o'yin postlari ovozsiz |

## Sozlash

**`.env`** — kalitlar va chegaralar (har biri `.env.example` da izohlangan).

**`settings.json`** — kod tegmasdan tahrirlanadi:
- `favorites` — to'liq jonli yoritiladigan jamoalar (ESPN dagi nomi bilan: `Real Madrid`, `Uzbekistan`).
- `top_clubs` — «katta o'yin» hisoblanadigan jamoalar (jonli yangilanadi, so'rovnoma chiqadi).
- `digest_leagues` — kun dasturiga to'liq kiradigan ligalar (qolganlardan faqat katta o'yinlar).
- `tv` — telekanal nomlari. **Har mavsum boshida tekshiring** — xato ma'lumot ishonchni tushiradi. Bo'sh qoldirsangiz yozilmaydi.
- `uz_players` — o'zbekistonlik futbolchilar: `{"name": "Ism", "match": ["familiya_lotin"]}` (ESPN yozilishi bilan). Klublari o'zgargan bo'lsa ham ishlaydi, chunki ism bo'yicha qidiriladi — lekin ro'yxatni yangilab turing.
- `weights` — yangilik mavzulari ulushi: `real, uz, pl, euro, world, sport`.
- `footer` — har post tagidagi qatorlar (hozir: yangi yil tabrigi — mavsum o'tgach o'chiring).
- `rss_uz`, `youtube` — qo'shimcha o'zbekcha RSS va rasmiy YouTube kanallari (faqat havola joylanadi).
- `leagues` — turnir qo'shish/o'chirish: `"slug": ["Nomi", "🏆", "Qisqa"]`, o'chirish uchun `null`.

**Montserrat shrifti** `fonts/` papkada (OFL litsenziyasi, `fonts/OFL.txt`).

## Muammolar

| Belgi | Sabab / yechim |
|---|---|
| `Telegram ... not enough rights` | Botga kanalda «xabarlarni tahrirlash» huquqini bering |
| Jonli post yangilanmayapti | Xuddi shu huquq; bot o'chirilgan postni o'zi qayta yaratadi |
| `... vaqtincha o'chirildi (404)` | ESPN da bunday turnir kodi yo'q — `settings.json → leagues` da shu slug ni `null` qiling yoki to'g'rilang |
| Yangilik chiqmayapti | `GEMINI_API_KEY` tekshiring; Gemini limiti tugasa bot 10 daqiqa kutadi (post o'tkazib yuboriladi, xato bo'lmaydi) |
| Raqam/ism noto'g'ri deb rad etildi | Bu normal: AI manbada yo'q raqam yozsa, post chiqmaydi |

## Testlar

```bash
python -m unittest discover -s tests -v    # internet va kalit kerak emas
```
