"""Testlar uchun umumiy tayyorgarlik: xotiradagi baza va soxta soat."""
from datetime import datetime, timedelta

from app.server import App

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
MATE_FEN = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"


class FakeClock:
    """Vaqtni qo'lda boshqarish mumkin bo'lgan soat."""

    def __init__(self, now=datetime(2026, 11, 2, 10, 0)):
        self.now = now

    def __call__(self):
        return self.now

    def advance(self, **kwargs):
        self.now += timedelta(**kwargs)


def make_world():
    """Murabbiy, 2 o'quvchi, ota-ona, guruh va bitta masaladan iborat 'olam'."""
    clock = FakeClock()
    app = App(":memory:", clock=clock, iterations=1000)
    coach = app.auth.register("murabbiy", "Rustam Karimov", "secret1", "coach")
    ali = app.auth.register("ali", "Ali Valiyev", "parol123", "student")
    vali = app.auth.register("vali", "Vali Aliyev", "parol123", "student")
    parent = app.auth.register("ona_ali", "Malika Valiyeva", "parol123", "parent")
    group = app.groups.create(coach, "Boshlovchilar")
    app.groups.join(ali, group.join_code)
    app.groups.join(vali, group.join_code)
    task = app.tasks.create(coach, group.id, "1 yurishda mat", MATE_FEN,
                            "Qxf7", "2026-11-03T20:00", 1)
    return app, clock, coach, ali, vali, parent, group, task
