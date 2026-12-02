"""Asosiy funksiyalar testlari: guruh, masala, javob, ball, reyting, bildirishnoma."""
import json
import threading
import unittest
import urllib.request

from app.errors import ConflictError, NotFoundError, ValidationError
from app.server import App, serve
from app.services import calc_score
from tests.helpers import MATE_FEN, make_world


class ScoreTests(unittest.TestCase):
    def test_calc_score_all_paths(self):
        # V(G) = 3 -> kamida 3 ta yo'lni tekshiramiz
        self.assertEqual(calc_score(1, False), 0)  # 1-yo'l: noto'g'ri
        self.assertEqual(calc_score(4, True), 0)   # 2-yo'l: urinish chegaradan oshgan
        self.assertEqual(calc_score(1, True), 3)   # 3-yo'l: to'g'ri
        self.assertEqual(calc_score(2, True), 2)
        self.assertEqual(calc_score(3, True), 1)   # chegara: oxirgi ruxsat etilgan urinish


class GroupTests(unittest.TestCase):
    def test_join_with_wrong_code(self):
        app, clock, coach, ali, *_ = make_world()
        with self.assertRaises(NotFoundError):
            app.groups.join(ali, "XXXXXX")

    def test_join_twice_rejected(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        with self.assertRaises(ConflictError):
            app.groups.join(ali, group.join_code.lower())  # kod katta-kichik harfga sezgir emas


class SubmitTests(unittest.TestCase):
    def test_correct_answer_first_attempt(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        result = app.tasks.submit(ali, task.id, "Qxf7#")
        self.assertTrue(result["correct"])
        self.assertEqual(result["score"], 3)

    def test_three_attempts_then_locked(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        for expected_left in (2, 1, 0):
            r = app.tasks.submit(ali, task.id, "Qxe5")
            self.assertEqual(r["attempts_left"], expected_left)
        self.assertEqual(r["answers"], ["Qxf7"])     # urinish tugagach javob ko'rsatiladi
        with self.assertRaises(ConflictError):
            app.tasks.submit(ali, task.id, "Qxf7")    # 4-urinish taqiqlangan

    def test_cannot_submit_after_solved(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        app.tasks.submit(ali, task.id, "Qxf7")
        with self.assertRaises(ConflictError):
            app.tasks.submit(ali, task.id, "Qxf7")    # ballni ko'paytirib bo'lmaydi

    def test_deadline_boundary(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        clock.now = clock.now.replace(day=3, hour=20, minute=0)   # aynan muddat
        self.assertTrue(app.tasks.submit(ali, task.id, "Qxf7")["correct"])
        clock.advance(minutes=1)                                  # muddatdan 1 daqiqa keyin
        with self.assertRaises(ValidationError):
            app.tasks.submit(vali, task.id, "Qxf7")

    def test_deadline_must_be_in_future(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        with self.assertRaises(ValidationError):
            app.tasks.create(coach, group.id, "Eski", MATE_FEN, "Qxf7", "2026-11-02T10:00", 1)

    def test_difficulty_boundaries(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        for level in (1, 5):
            app.tasks.create(coach, group.id, "Chegara", MATE_FEN, "Qxf7", "2026-11-05T10:00", level)
        for level in (0, 6, "abc"):
            with self.subTest(level=level), self.assertRaises(ValidationError):
                app.tasks.create(coach, group.id, "Chegara", MATE_FEN, "Qxf7",
                                 "2026-11-05T10:00", level)


class ConcurrencyTests(unittest.TestCase):
    def test_parallel_submits_do_not_exceed_attempts(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        errors = []

        def worker():
            try:
                app.tasks.submit(ali, task.id, "Qxe5")
            except ConflictError:
                errors.append(1)

        threads = [threading.Thread(target=worker) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        attempts = app.tasks.get(ali, task.id)["status"]["attempts"]
        self.assertEqual(attempts, 3)
        self.assertEqual(len(errors), 3)


class ProgressTests(unittest.TestCase):
    def test_leaderboard_order(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        app.tasks.submit(vali, task.id, "Qxe5")
        app.tasks.submit(vali, task.id, "Qxf7")       # 2 ball
        app.tasks.submit(ali, task.id, "Qxf7")        # 3 ball
        rows = app.progress.leaderboard(coach, group.id)
        self.assertEqual([r["username"] for r in rows], ["ali", "vali"])
        self.assertEqual([r["score"] for r in rows], [3, 2])

    def test_notifications_observer(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        app.progress.link_child(parent, ali.parent_code)
        app.tasks.submit(ali, task.id, "Qxf7")
        ali_notes = [n["text"] for n in app.notifications.list_for(ali)]
        coach_notes = [n["text"] for n in app.notifications.list_for(coach)]
        parent_notes = [n["text"] for n in app.notifications.list_for(parent)]
        self.assertTrue(any("Yangi masala" in t for t in ali_notes))
        self.assertTrue(any("yechdi" in t for t in coach_notes))
        self.assertTrue(any("Farzandingiz" in t for t in parent_notes))

    def test_attendance_only_for_members(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        app.progress.mark_attendance(coach, group.id, ali.id, "2026-11-02", True)
        app.progress.mark_attendance(coach, group.id, ali.id, "2026-11-02", False)  # yangilanadi
        att = app.progress.progress(coach, group.id)["attendance"]
        self.assertEqual(len(att), 1)
        self.assertEqual(att[0]["present"], 0)
        with self.assertRaises(ValidationError):
            app.progress.mark_attendance(coach, group.id, parent.id, "2026-11-02", True)


class HttpTests(unittest.TestCase):
    """Butun zanjir: HTTP -> API -> servis -> baza."""

    def test_api_login_and_forbidden(self):
        app = App(":memory:", iterations=1000)
        httpd = serve(app, "127.0.0.1", 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{httpd.server_port}"

        def call(method, path, body=None, token=None):
            req = urllib.request.Request(base + path, method=method,
                                         data=json.dumps(body).encode() if body else None,
                                         headers={"Content-Type": "application/json"})
            if token:
                req.add_header("Authorization", "Bearer " + token)
            try:
                with urllib.request.urlopen(req) as res:
                    return res.status, json.loads(res.read())
            except urllib.error.HTTPError as err:
                with err:
                    return err.code, json.loads(err.read())

        try:
            self.assertEqual(call("POST", "/api/register", {
                "username": "ali", "full_name": "Ali Valiyev",
                "password": "parol123", "role": "student"})[0], 201)
            status, data = call("POST", "/api/login", {"username": "ali", "password": "parol123"})
            self.assertEqual(status, 200)
            self.assertEqual(call("GET", "/api/me")[0], 401)                      # tokensiz
            self.assertEqual(call("POST", "/api/groups", {"name": "X"}, data["token"])[0], 403)
            # kod ko'rigidan keyin: noto'g'ri son 500 emas, 400 qaytarishi kerak
            self.assertEqual(call("POST", "/api/groups/1/attendance",
                                  {"student_id": "abc"}, data["token"])[0], 400)
        finally:
            httpd.shutdown()
            httpd.server_close()
            app.db.close()


if __name__ == "__main__":
    unittest.main()
