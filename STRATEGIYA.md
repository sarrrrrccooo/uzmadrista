# UZ MADRISTA — №1 o'zbekcha sport kanali strategiyasi

## 0. Halol eslatma: tahlil nimaga tayanadi

Men Telegram kanallarining ichki statistikasini (obunachi, ko'rishlar, ER) ko'ra olmadim: tgstat kabi saytlar mening muhitimda ochilmadi, Telegramning o'zida esa kanal statistikasi faqat egasiga ko'rinadi. Shuning uchun quyida **kanallar bo'yicha aniq raqamlar yo'q** — ularni to'qib chiqarmadim. Tahlil quyidagilarga tayanadi:

- ochiq manbalarda topilgan faktlar (pastda havolalar bilan);
- Telegram sport kanallarining umumiy, ma'lum ishlash qonuniyatlari;
- botning o'zini tuzishda qabul qilingan qarorlar.

Sizdan so'raladigan yagona ish: 2 hafta o'tgach o'z kanalingiz statistikasini (Telegram → kanal → Statistika) ko'rib, pastdagi 7-bo'limdagi ko'rsatkichlarga solishtirish.

## 1. Ma'lum faktlar

- O'zbekiston Telegram kanallari soni bo'yicha dunyoda 2-o'rinda deb yozilgan ([Kun.uz, 2023](https://kun.uz/en/news/2023/03/23/uzbekistan-ranks-second-in-the-world-in-terms-of-number-of-telegram-channels)) — raqobat katta, lekin auditoriya ham Telegramga o'rganib qolgan.
- Soxta obunachilar tozalanganda O'zbekiston kanallari ~4 mln soxta obunachidan ayrilgan ([Kun.uz, 2020](https://kun.uz/en/news/2020/02/17/telegram-deletes-false-accounts-channels-in-uzbekistan-lost-nearly-4-million-fake-subscribers)). **Obunachi sotib olmang:** son ko'rinadi, ko'rishlar va ishonch ko'rinmaydi.
- 2025/26 mavsumi uchun La Liga va Serie A translyatsiya huquqi MTRK va Zo'rTV da ([Anhor.uz, 2025-avgust](https://anhor.uz/uzl/sport/translyatsiya-huquqi/)). Premier Liga va Chempionlar ligasi haqida o'sha maqolada ma'lumot yo'q. **2026/27 uchun tekshirilmagan** — `settings.json → tv` ni qo'lda yangilang.

## 2. Raqobatchilar odatda nima qiladi (umumiy kuzatuv, tasdiqlanmagan)

Ko'pchilik o'zbekcha sport kanallari: (a) boshqa kanallardan nusxa ko'chiradi; (b) rasmni agentlikdan oladi; (c) kechikib post qiladi; (d) kuniga 80–150 post tashlab, o'zi obunachini charchatadi; (e) bahs/stavka reklamasiga suyanadi.

Bu — bizning imkoniyatimiz. Bot shu to'rttasini teskarisiga aylantiradi:

| Ular | Biz |
|---|---|
| Nusxa ko'chirish | Faqat fakt olinadi, AI o'z so'zi bilan yozadi, manba nomi va havolasi bor, raqam tekshiriladi |
| Agentlik rasmlari (huquq muammosi) | Faqat o'z brend kartochkamiz |
| Kech xabar | Jonli o'yin, tarkib e'loni, gol — daqiqalar ichida; shoshilinch yangilik klasteri alohida |
| Spam | Kuniga ≤30 yangilik, tinch soatlar, muhimlik tartibi |
| Reklama aralash | Toza kanal — ishonch (stavka reklamasi O'zbekistonda qonun bilan cheklangan; ishlatmang) |

## 3. Pozitsiya: nima uchun bu kanal №1 bo'la oladi

Bitta jumlada: **«O'zbek tilida, o'zbek auditoriyasi uchun, eng tez va eng ishonchli futbol + o'zbek sporti»**.

1. **Real Madrid + O'zbekiston terma jamoasi** — ikki mustahkam muxlislar jamoasi. O'zbekiston Jahon chempionatiga chiqdi, Husanov kabi o'zbek futbolchilar Yevropada — bu mahalliy mavzu hech bir xorijiy kanalda yo'q.
2. **Jonli o'yin tajribasi** — bitta post o'zi yangilanadi. Boshqa kanallar o'yin paytida 15 ta alohida post tashlaydi.
3. **Odat shakllantirish** — har kuni bir xil soatda bir xil format (08:00 natijalar, 09:00 dastur). Odat = obunachi saqlanishi.
4. **Ishonch** — telekanal ma'lumoti tekshirilgan, raqamlar manbadan, xato bo'lsa tuzatiladi.

## 4. Bot nima qilib beradi (v3)

Kontent ustunlari va ulushlar (`settings.json → weights`):

| Ustun | Ulush | Misollar |
|---|---|---|
| Real Madrid | 26% | yangilik, o'yinlar, tarkib, jonli, yakun, statistika, MVP so'rovnomasi |
| O'zbek sporti | 24% | terma jamoa, Superliga, o'zbek futbolchilar (Husanov va b.), boks, UFC, olimpiada |
| Premier Liga | 14% | yangilik, katta o'yinlar |
| Yevropa futboli | 14% | Chempionlar ligasi, Bundesliga, Serie A, Ligue 1 |
| Transferlar | 10% | tasdiqlangan xabarlar |
| Sport olami | 12% | UFC, boks, tennis, F1 |

Takrorlanadigan «rituallar»: kechagi natijalar, kun dasturi, jadvallar (Du/Pa), viktorina (Chor/Sha), «Kim yutadi?», «Eng yaxshi futbolchi kim?».

## 5. Bot qila olmaydigan, lekin eng muhim ishlar (qo'lda)

Ko'p kanal aynan shu yerda yutqazadi — bot o'rniga buni siz qilasiz.

1. **Izohlar (muhokama guruhi).** Kanalga muhokama guruhini ulang. Jadval va viktorina postlari «Izohlarda yozing» deb tugaydi — shu odat izoh yig'adi. Telegramning reaksiyalarini yoqing.
2. **Qisqa, esda qolarli @username** va tavsifda kalit so'zlar: «Real Madrid, O'zbekiston terma jamoasi, futbol yangiliklari o'zbek tilida». Qidiruvdan kelish bepul o'sish.
3. **Mahkamlangan (pinned) post:** kanal nima beradi + jadval (har kuni qaysi soatda nima).
4. **O'zaro reklama (SFS)** — o'xshash hajmdagi, **soxta bo'lmagan** kanallar bilan. Har kampaniya uchun alohida taklif havolasi oching: qaysi biri obunachi keltirayotganini ko'rasiz.
5. **Telegram Ads** — kichik byudjet bilan sinab ko'ring, lekin faqat 3–4 hafta kontent to'planganidan keyin (yangi kelgan odam yaxshi arxivni ko'rsin).
6. **Katta voqealarda** (Klasiko, Chempionlar ligasi, terma jamoa o'yini) — bir kun oldin do'stlar guruhlariga «Do'stlarga yuborish» tugmasi orqali tarqatish.
7. **Yaqin voqea:** Osiyo kubogi 2027 (yanvar–fevral, Saudiya Arabistoni deb rejalashtirilgan — sanani tasdiqlang). O'zbekiston o'yinlari uchun bot `afc.asian.cup` turnirini kuzatadi; bu kod ESPN da shunday ishlashini **ishga tushirgach `--dry` bilan tekshiring** (qo'yilmagan bo'lsa log'da ogohlantirish chiqadi).
8. **Haftasiga bir marta o'zingiz yozgan post** (tahlil, fikr, so'rov). AI yangiliklari asosiy oqim; shaxsiy ovoz brendni yaratadi. Bot uchun joy: ertalabki dastur va jadvaldan keyin.

## 6. Huquqiy va xavfsizlik (ertaga muammo chiqmasligi uchun)

| Mavzu | Qaror |
|---|---|
| Rasmlar | Faqat o'z kartochkamiz. Agentlik/ijtimoiy tarmoq rasmlari ishlatilmaydi |
| Matn | Sarlavhalardan fakt olinadi, AI qayta yozadi, ko'chirma yo'q, manba nomi + havola tugmasi |
| Video | Faqat rasmiy YouTube kanallari **havolasi** (qayta yuklanmaydi) |
| Jamoa logotiplari | Kartochkada klub nomini ko'rsatish uchun ishlatiladi. Ular tovar belgisi: ishlatmaslik uchun `USE_TEAM_LOGOS=0` (bosh harfli doira chiqadi) |
| O'yin ma'lumoti | ESPN ning ochiq, **norasmiy** API si. Tijoriy foydalanish uchun rasmiy shartnoma yo'q. Kanal daromad olsa — rasmiy provayderga (masalan, API-Football yoki football-data.org) o'tish kerak; kod `Bot.get`/`_fetch_league` orqali bir joyda |
| Yangiliklar | Google News RSS: faqat sarlavha va havola olinadi |
| AI | Raqam/ism to'qilmasligi uchun chiqish tekshiriladi; shubhali post chiqmaydi |
| Reklama | Stavka/qimor reklamasini olmang — qonun bilan cheklangan va Telegram kanalni bloklashi mumkin |
| Shrift | Montserrat — OFL litsenziyasi, arxivda `fonts/OFL.txt` |

## 7. 2 haftadan keyin nimani o'lchash kerak

Telegram → Kanal → Statistika (500+ obunachi bo'lsa ochiladi) va botning kunlik hisoboti:

| Ko'rsatkich | Yaxshi belgi |
|---|---|
| Postning 24 soatlik ko'rishi / obunachi | ≥ 30–40% (past bo'lsa postlar ko'p yoki mavzu mos emas) |
| Obunachi o'sishi − chiqib ketish | Har hafta musbat; katta o'yin kunlari sakrash |
| Eng ko'p ko'rilgan 5 post turi | Shu turni ko'paytiring, eng kam 5 tasini kamaytiring (`weights`) |
| Chiqib ketishlar kunlik | Yangilik ko'paygan kunlar chiqishni oshirsa — `NEWS_PER_DAY` ni kamaytiring |
| Viktorina/so'rovnoma ishtiroki | Yaxshi bo'lsa — haftasiga 3–4 tagacha ko'paytirish mumkin |

Qoida: **bot sozlamalarini bir vaqtda bittadan o'zgartiring**, 3–4 kun kuzating.

## 8. Keyingi bosqich (hozir qilinmadi — sabab bilan)

- Rasmiy ma'lumot provayderiga o'tish (daromad boshlanganda).
- Reaksiya/ovoz tugmalari (👍🔥) — botni doimiy `getUpdates` tinglovchi qilish kerak: murakkablik qo'shadi, hozircha Telegram reaksiyalari yetarli.
- Gol videosi — rasmiy ruxsatsiz joylamaslik uchun ataylab yo'q.
- O'zbekiston Superligasi natijalari/jadvali — barqaror, ruxsat etilgan ochiq API topilmadi. Hozircha o'zbek RSS va Google News orqali yangilik sifatida yoritiladi.
