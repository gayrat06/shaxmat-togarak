"""Dizayn patternlari va 3-amaliy ishda topilgan nuqsonlar (D-01, D-03) testlari."""
import json
import threading
import unittest
import urllib.error
import urllib.request

from app.chess_utils import is_correct
from app.errors import ForbiddenError, ValidationError
from app.exporters import CsvExporter, ExporterFactory, JsonExporter, ProgressExporter
from app.scoring import (DifficultyBonusScoring, FirstAttemptOnlyScoring,
                         StandardScoring, get_strategy)
from app.server import App, serve
from tests.helpers import MATE_FEN, FakeClock, make_world


class StrategyTests(unittest.TestCase):
    def test_standard(self):
        s = StandardScoring()
        self.assertEqual([s.score(a, True) for a in (1, 2, 3, 4)], [3, 2, 1, 0])
        self.assertEqual(s.score(1, False), 0)

    def test_difficulty_bonus(self):
        s = DifficultyBonusScoring()
        self.assertEqual(s.score(1, True, difficulty=5), 7)   # 3 + 4
        self.assertEqual(s.score(3, True, difficulty=1), 1)
        self.assertEqual(s.score(1, False, difficulty=5), 0)

    def test_blitz(self):
        s = FirstAttemptOnlyScoring()
        self.assertEqual(s.score(1, True), 3)
        self.assertEqual(s.score(2, True), 0)

    def test_unknown_strategy(self):
        with self.assertRaises(ValidationError):
            get_strategy("nomalum")

    def test_service_uses_injected_strategy(self):
        """TaskService strategiyani bilmaydi — App orqali almashtiriladi."""
        clock = FakeClock()
        app = App(":memory:", clock=clock, iterations=1000, scoring="difficulty")
        coach = app.auth.register("murabbiy", "Rustam Karimov", "secret1", "coach")
        ali = app.auth.register("ali", "Ali Valiyev", "parol123", "student")
        group = app.groups.create(coach, "Guruh")
        app.groups.join(ali, group.join_code)
        task = app.tasks.create(coach, group.id, "Mat", MATE_FEN, "Qxf7", "2026-11-03T20:00", 4)
        self.assertEqual(app.tasks.submit(ali, task.id, "Qxf7")["score"], 6)  # 3 + (4 - 1)


class FactoryMethodTests(unittest.TestCase):
    def test_factory_returns_right_class(self):
        self.assertIsInstance(ExporterFactory.create("csv"), CsvExporter)
        self.assertIsInstance(ExporterFactory.create("JSON"), JsonExporter)
        with self.assertRaises(ValidationError):
            ExporterFactory.create("pdf")

    def test_register_new_format(self):
        class TxtExporter(ProgressExporter):
            extension, content_type = "txt", "text/plain"

            def export(self, report):
                return report["group"].encode()
        ExporterFactory.register("txt", TxtExporter)
        try:
            self.assertEqual(ExporterFactory.create("txt").export({"group": "A"}), b"A")
        finally:
            ExporterFactory._registry.pop("txt")


class FacadeTests(unittest.TestCase):
    def test_student_dashboard(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        app.tasks.submit(ali, task.id, "Qxf7")
        d = app.facade.student_dashboard(ali)
        self.assertEqual(d["summary"]["solved"], 1)
        self.assertEqual(d["summary"]["score"], 3)
        self.assertEqual(d["groups"][0]["place"], 1)
        self.assertEqual(d["summary"]["unread"], 1)   # «Yangi masala» bildirishnomasi

    def test_export_csv_and_rights(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        app.tasks.submit(ali, task.id, "Qxe5")
        app.tasks.submit(ali, task.id, "Qxf7")
        data, ctype, name = app.facade.export_group(coach, group.id, "csv")
        text = data.decode("utf-8-sig")
        self.assertIn("Ali Valiyev;+2 (2 urinish);1;2", text)
        self.assertTrue(name.endswith(".csv"))
        with self.assertRaises(ForbiddenError):
            app.facade.export_group(ali, group.id, "csv")   # o'quvchi eksport qilolmaydi


class DefectFixTests(unittest.TestCase):
    def test_d01_capture_sign_optional(self):
        """D-01: «Qf7» va «Qxf7» bir xil yurish deb qabul qilinishi kerak."""
        self.assertTrue(is_correct("Qf7", ["Qxf7"]))
        self.assertTrue(is_correct("Qxf7+", ["Qf7"]))
        self.assertFalse(is_correct("Qf6", ["Qxf7"]))
        self.assertTrue(is_correct("h5f7", ["h5f7"]))

    def test_d03_attendance_future_date(self):
        """D-03: kelajakdagi kun uchun davomat belgilanmaydi (bugun — mumkin)."""
        app, clock, coach, ali, *_rest = make_world()
        group = _rest[-2]
        app.progress.mark_attendance(coach, group.id, ali.id, "2026-11-02", True)
        with self.assertRaises(ValidationError):
            app.progress.mark_attendance(coach, group.id, ali.id, "2026-11-03", True)


class HttpPatternTests(unittest.TestCase):
    def test_export_and_dashboard_endpoints(self):
        app, clock, coach, ali, vali, parent, group, task = make_world()
        httpd = serve(app, "127.0.0.1", 0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{httpd.server_port}"
        try:
            def call(path, token=None, body=None):
                req = urllib.request.Request(base + path, method="POST" if body else "GET",
                                             data=json.dumps(body).encode() if body else None)
                if token:
                    req.add_header("Authorization", "Bearer " + token)
                return urllib.request.urlopen(req)
            t_coach = json.load(call("/api/login", body={"username": "murabbiy", "password": "secret1"}))["token"]
            t_ali = json.load(call("/api/login", body={"username": "ali", "password": "parol123"}))["token"]
            r = call(f"/api/groups/{group.id}/export.csv", t_coach)
            self.assertIn("attachment", r.headers["Content-Disposition"])
            self.assertEqual(json.load(call("/api/dashboard", t_ali))["summary"]["total"], 1)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                call(f"/api/groups/{group.id}/export.xls", t_coach)
            self.assertEqual(ctx.exception.code, 400)
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
