# ♞ Shaxmat to'garagi — uy vazifalari va natijalarni kuzatish tizimi

Shaxmat to'garagi murabbiyi o'quvchilarga uy vazifasi sifatida shaxmat masalalarini
(pozitsiya + to'g'ri yurish) beradi. O'quvchi masalani brauzerda taxtada yechadi,
tizim javobni **avtomatik tekshiradi** va ball qo'yadi. Murabbiy o'zlashtirish jadvalini,
ota-ona esa farzandining natijasi va davomatini ko'radi.

## Imkoniyatlar
- Ro'yxatdan o'tish va kirish (3 rol: murabbiy, o'quvchi, ota-ona)
- Murabbiy: guruh yaratish (qo'shilish kodi bilan), masala berish (FEN + javob + muddat + qiyinlik), o'zlashtirish jadvali, davomat, reyting
- O'quvchi: kod bilan guruhga qo'shilish, masalani taxtada bosib yechish, 3 ta urinish, ball (3/2/1), reyting
- Ota-ona: farzandni 8 belgili kod orqali bog'lash, natijalar va davomatni ko'rish
- Bildirishnomalar (Observer pattern): yangi masala, masala yechildi, guruhga qo'shildi
- Natijalar jadvalini CSV / HTML / JSON ko'rinishida yuklab olish (Factory Method)
- O'quvchining bosh sahifasidagi umumiy ko'rsatkichlar — `/api/dashboard` (Facade)
- Ball hisoblash rejimlari (Strategy): `standard` (3/2/1), `difficulty` (qiyinlik bonusi), `blitz` (faqat 1-urinish).
  Tanlash: `$env:TOGARAK_SCORING = "blitz"; python run.py`

## Ishga tushirish
Talab: Python 3.10+ (tashqi kutubxona kerak emas).

```powershell
python run.py
```
So'ng brauzerda: http://127.0.0.1:8080

Namuna ma'lumotlar bilan to'ldirish (ixtiyoriy):
```powershell
python seed_demo.py
```
Namuna loginlar: `murabbiy` / `Murabbiy2026`, `ali` / `Ali2026`, `ona_ali` / `Ona2026`.

## Testlar
```powershell
python -m pytest -v
```
(yoki `python -m unittest -v`)

## Tuzilma
```
app/
  config.py       — sozlamalar va chegaralar
  errors.py       — xato sinflari (HTTP status bilan)
  models.py       — domen sinflari (User, Group, Task, Submission, Notification)
  db.py           — ma'lumotlar qatlami: SQLite repozitoriylari
  events.py       — Observer: EventBus
  exporters.py    — Factory Method: natijalarni eksport qilish
  facade.py       — Facade: TogarakFacade
  scoring.py      — Strategy: ball hisoblash qoidalari
  access.py       — rolga qarab kirish qoidalari (RolePolicy)
  chess_utils.py  — FEN tekshirish, yurishni normallashtirish
  security.py     — parol xeshi, sessiya, LoginGuard
  services.py     — mantiq qatlami (biznes qoidalar)
  server.py       — API qatlami (HTTP marshrutlar)
static/           — ekran qatlami (HTML/CSS/JS)
tests/            — avtomatik testlar
docs/             — kod qoidalari va hujjatlar
```

## Git bilan ishlash
- Tarixni ko'rish: `git log --oneline`
- Eski versiyani ko'rish: `git checkout <kommit-xesh>`; qaytish: `git checkout main`
- Kommitni bekor qilish (tarixni o'chirmasdan): `git revert <kommit-xesh>`
