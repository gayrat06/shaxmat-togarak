"""Namuna ma'lumotlar: murabbiy, 5 o'quvchi, ota-ona, 4 masala, urinishlar va davomat.

Ishlatish: python seed_demo.py   (eski data/togarak.db o'chiriladi!)
"""
from datetime import datetime, timedelta
from pathlib import Path

from app import config
from app.server import App

PUZZLES = [
    ("Mat 1 yurishda: «Bolalar mati»",
     "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", "Qxf7, h5f7", 1),
    ("Orqa qator mati",
     "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", "Rd8, d1d8", 2),
    ("Qora yuradi: tezkor mat",
     "rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2", "Qh4, d8h4", 2),
    ("Ot vilkasi: farzinni yutish",
     "q3k3/8/8/1N6/8/8/8/4K3 w - - 0 1", "Nc7, b5c7", 3),
]

STUDENTS = [("ali", "Ali Valiyev", "Ali2026"), ("madina", "Madina Rahimova", "Madina2026"),
            ("jasur", "Jasur Tursunov", "Jasur2026"), ("zarina", "Zarina Karimova", "Zarina2026"),
            ("bobur", "Bobur Sobirov", "Bobur2026")]

# (o'quvchi, masala raqami, yurishlar)
ATTEMPTS = [("ali", 0, ["Qxf7"]), ("ali", 1, ["Rd8"]), ("ali", 2, ["Qh5", "Qh4"]),
            ("madina", 0, ["Qxf7"]), ("madina", 1, ["Rd7", "d1d8"]),
            ("jasur", 0, ["Bxf7", "Qxe5", "Qxf7"]), ("jasur", 1, ["Rd7", "Rc1", "Re1"]),
            ("zarina", 0, ["h5f7"]), ("zarina", 1, ["Rd8"]), ("zarina", 2, ["Qh4"]),
            ("bobur", 0, ["Qxe5"])]


def main():
    db = Path(config.DB_PATH)
    if db.exists():
        db.unlink()
    now = [datetime.now().replace(second=0, microsecond=0) - timedelta(days=6)]
    app = App(str(db), clock=lambda: now[0])

    coach = app.auth.register("murabbiy", "Rustam Karimov", "Murabbiy2026", "coach")
    group = app.groups.create(coach, "Boshlovchilar (8–11 yosh)")
    app.groups.create(coach, "O'rta daraja")
    students = {}
    for username, name, pwd in STUDENTS:
        students[username] = app.auth.register(username, name, pwd, "student")
        app.groups.join(students[username], group.join_code)
    parent = app.auth.register("ona_ali", "Malika Valiyeva", "Ona2026", "parent")
    app.progress.link_child(parent, students["ali"].parent_code)

    tasks = []
    for i, (title, fen, answers, level) in enumerate(PUZZLES):
        deadline = (now[0] + timedelta(days=7 + i * 2)).strftime("%Y-%m-%dT20:00")
        tasks.append(app.tasks.create(coach, group.id, title, fen, answers, deadline, level))
        now[0] += timedelta(days=1, hours=2)

    for username, idx, moves in ATTEMPTS:
        for move in moves:
            now[0] += timedelta(minutes=37)
            app.tasks.submit(students[username], tasks[idx].id, move)

    for offset in (6, 4, 2):
        day = (datetime.now() - timedelta(days=offset)).strftime("%Y-%m-%d")
        for username, student in students.items():
            present = not (username == "bobur" and offset != 6) and not (username == "jasur" and offset == 2)
            app.progress.mark_attendance(coach, group.id, student.id, day, present)

    print("Namuna ma'lumotlar yozildi:", db)
    print("Guruh kodi:", group.join_code)
    print("Loginlar: murabbiy/Murabbiy2026, ali/Ali2026, ona_ali/Ona2026")


if __name__ == "__main__":
    main()
