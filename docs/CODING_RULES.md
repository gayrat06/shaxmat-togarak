# Kod yozish qoidalari (loyiha uchun)

| № | Qoida | Misol |
|---|-------|-------|
| K1 | **Nomlash.** O'zgaruvchi va funksiyalar `snake_case`, sinflar `PascalCase`, konstantalar `UPPER_CASE`. Nom nima qilishini aytadi. | `calc_score()`, `TaskService`, `MAX_ATTEMPTS` |
| K2 | **Izohlar.** Har bir modul va har bir ochiq (public) funksiya boshida o'zbekcha qisqa docstring. Izoh "nima uchun"ni tushuntiradi, "nima"ni emas. | `"""Ball: 1-urinishda 3, ..."""` |
| K3 | **Qatlamlar chegarasi.** `server.py` faqat servislarni chaqiradi; SQL faqat `db.py` da; qoidalar faqat `services.py` da. | API ichida SQL yozilmaydi |
| K4 | **Sehrli sonlar yo'q.** Barcha chegaralar `config.py` da. | `MAX_ATTEMPTS = 3` |
| K5 | **Xavfsiz kod.** SQL faqat `?` parametrlar bilan; parol faqat xeshlangan holda; brauzerda matn faqat `textContent` orqali. | `execute("... WHERE id = ?", (id,))` |
| K6 | **Xatolar.** Foydalanuvchi xatosi uchun `AppError` avlodlari (`ValidationError`, `ForbiddenError`...), ichki xato tafsiloti foydalanuvchiga ko'rsatilmaydi. | `raise ValidationError("Muddat ...")` |
| K7 | **Funksiya hajmi.** Bitta funksiya ≤ 40 qator, V(G) ≤ 10. | |
| K8 | **Kommitlar.** Bitta kommit = bitta mantiqiy o'zgarish. Xabar formati: `tur(soha): qisqa tavsif` (`feat`, `fix`, `test`, `docs`, `security`, `refactor`). Kommitdan oldin testlar o'tishi shart. | `security(auth): parolni PBKDF2 bilan xeshlash` |
