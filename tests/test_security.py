"""Xavfsizlik testlari: parol xeshi, kirishni cheklash, huquqlar."""
import unittest

from app.errors import (AuthError, ForbiddenError, TooManyRequestsError,
                        ValidationError)
from app.security import (LoginGuard, SessionStore, hash_password,
                          validate_password, verify_password)
from tests.helpers import MATE_FEN, make_world


class PasswordTests(unittest.TestCase):
    def test_password_is_not_stored_in_plain_text(self):
        app, *_ = make_world()
        user = app.auth.users.by_username("ali")
        self.assertNotIn("parol123", user.password_hash)
        self.assertTrue(user.password_hash.startswith("pbkdf2_sha256$"))

    def test_same_password_gives_different_hashes(self):
        h1, h2 = hash_password("abc123", 1000), hash_password("abc123", 1000)
        self.assertNotEqual(h1, h2)  # tuz (salt) har safar yangi
        self.assertTrue(verify_password("abc123", h1))
        self.assertFalse(verify_password("abc124", h1))

    def test_password_boundaries(self):
        validate_password("abcde1")           # 6 — minimal ruxsat
        validate_password("a1" * 32)          # 64 — maksimal ruxsat
        with self.assertRaises(ValidationError):
            validate_password("abcd1")        # 5 — juda qisqa
        with self.assertRaises(ValidationError):
            validate_password("a1" * 32 + "x")  # 65 — juda uzun
        with self.assertRaises(ValidationError):
            validate_password("abcdefgh")     # raqamsiz


class LoginGuardTests(unittest.TestCase):
    def test_login_blocked_after_five_failures(self):
        now = [1000.0]
        guard = LoginGuard(max_fails=5, lock_seconds=300, clock=lambda: now[0])
        for _ in range(4):
            guard.fail("ali")
        guard.check("ali")                    # 4 ta xato — hali ruxsat
        guard.fail("ali")                     # 5-xato — blok
        with self.assertRaises(TooManyRequestsError):
            guard.check("ali")
        now[0] += 301                         # 5 daqiqadan keyin ochiladi
        guard.check("ali")

    def test_wrong_password_rejected_and_counted(self):
        app, *_ = make_world()
        for _ in range(5):
            with self.assertRaises(AuthError):
                app.auth.login("ali", "notogri1")
        with self.assertRaises(TooManyRequestsError):
            app.auth.login("ali", "parol123")  # to'g'ri parol ham bloklangan

    def test_session_expires(self):
        now = [0.0]
        store = SessionStore(ttl=60, clock=lambda: now[0])
        token = store.create(7)
        self.assertEqual(store.get(token), 7)
        now[0] = 61
        self.assertIsNone(store.get(token))


class AccessTests(unittest.TestCase):
    def test_student_cannot_create_task(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        with self.assertRaises(ForbiddenError):
            app.tasks.create(ali, group.id, "Soxta", MATE_FEN, "Qxf7", "2026-11-05T10:00", 1)

    def test_student_does_not_see_answers(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        data = app.tasks.get(ali, task.id)
        self.assertNotIn("answers", data)
        listed = app.tasks.list_for(ali, group.id)
        self.assertNotIn("answers", listed[0])

    def test_other_coach_cannot_see_progress(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        other = app.auth.register("boshqa", "Boshqa Murabbiy", "secret1", "coach")
        with self.assertRaises(ForbiddenError):
            app.progress.progress(other, group.id)

    def test_parent_sees_only_linked_child(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        app.progress.link_child(parent, ali.parent_code)
        names = [c["full_name"] for c in app.progress.children_overview(parent)]
        self.assertEqual(names, ["Ali Valiyev"])


if __name__ == "__main__":
    unittest.main()
