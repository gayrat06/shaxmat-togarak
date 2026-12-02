"""Taqdimot (API) qatlami: HTTP so'rovlarni qabul qilib, servislarni chaqiradi."""
import json
import mimetypes
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from . import config
from .db import (AttendanceRepository, Database, GroupRepository,
                 NotificationRepository, ParentLinkRepository,
                 SubmissionRepository, TaskRepository, UserRepository)
from .errors import AppError, ForbiddenError, NotFoundError, ValidationError
from .events import EventBus
from .facade import TogarakFacade
from .models import ROLE_COACH, ROLE_STUDENT
from .scoring import get_strategy
from .security import LoginGuard, SessionStore
from .services import (AuthService, GroupService, NotificationService,
                       ProgressService, TaskService)


class App:
    """Barcha qatlamlarni bir-biriga ulaydigan konteyner (bog'liqliklarni kiritish)."""

    def __init__(self, db_path=config.DB_PATH, clock=datetime.now,
                 iterations=config.PBKDF2_ITERATIONS, scoring=config.SCORING_MODE):
        self.db = Database(db_path)
        users = UserRepository(self.db)
        groups = GroupRepository(self.db)
        links = ParentLinkRepository(self.db)
        tasks = TaskRepository(self.db)
        subs = SubmissionRepository(self.db)
        notes = NotificationRepository(self.db)
        attendance = AttendanceRepository(self.db)
        self.bus = EventBus()
        self.auth = AuthService(users, SessionStore(), LoginGuard(), iterations)
        self.groups = GroupService(groups, links, self.bus)
        self.scoring = get_strategy(scoring)          # Strategy: sozlamadan tanlanadi
        self.tasks = TaskService(tasks, subs, self.groups, self.bus, clock, self.scoring)
        self.progress = ProgressService(groups, tasks, subs, attendance, links,
                                        users, self.groups, clock)
        self.notifications = NotificationService(notes, groups, links, self.bus)
        self.facade = TogarakFacade(self.groups, self.tasks, self.progress,
                                    self.notifications)


ROUTES = []


def to_int(value, field: str) -> int:
    """Foydalanuvchi yuborgan qiymatni butun songa aylantiradi (aks holda 400)."""
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} butun son bo'lishi kerak") from None


def route(method, pattern, auth=True):
    """Marshrutni ro'yxatga qo'shuvchi dekorator."""
    def wrapper(func):
        ROUTES.append((method, re.compile(f"^{pattern}$"), auth, func))
        return func
    return wrapper


# ---------- Marshrutlar ----------
@route("POST", "/api/register", auth=False)
def register(app, user, body):
    new_user = app.auth.register(body.get("username"), body.get("full_name"),
                                 body.get("password"), body.get("role"))
    return 201, {"user": new_user.public()}


@route("POST", "/api/login", auth=False)
def login(app, user, body):
    token, logged = app.auth.login(body.get("username"), body.get("password"))
    return 200, {"token": token, "user": logged.public()}


@route("POST", "/api/logout")
def logout(app, user, body, token=None):
    app.auth.logout(token)
    return 200, {"ok": True}


@route("GET", "/api/me")
def me(app, user, body):
    return 200, {"user": user.public()}


@route("GET", "/api/groups")
def list_groups(app, user, body):
    return 200, {"groups": app.groups.list_for(user)}


@route("POST", "/api/groups")
def create_group(app, user, body):
    return 201, {"group": app.groups.create(user, body.get("name")).public(show_code=True)}


@route("POST", "/api/groups/join")
def join_group(app, user, body):
    return 200, {"group": app.groups.join(user, body.get("code")).public()}


@route("GET", r"/api/groups/(\d+)/tasks")
def list_tasks(app, user, body, group_id):
    return 200, {"tasks": app.tasks.list_for(user, int(group_id))}


@route("POST", r"/api/groups/(\d+)/tasks")
def create_task(app, user, body, group_id):
    task = app.tasks.create(user, int(group_id), body.get("title"), body.get("fen"),
                            body.get("answers"), body.get("deadline"),
                            body.get("difficulty"))
    return 201, {"task": task.public(show_answers=True)}


@route("GET", r"/api/groups/(\d+)/leaderboard")
def leaderboard(app, user, body, group_id):
    return 200, {"rows": app.progress.leaderboard(user, int(group_id))}


@route("GET", r"/api/groups/(\d+)/progress")
def progress(app, user, body, group_id):
    return 200, app.progress.progress(user, int(group_id))


@route("POST", r"/api/groups/(\d+)/attendance")
def attendance(app, user, body, group_id):
    app.progress.mark_attendance(user, int(group_id), to_int(body.get("student_id"), "student_id"),
                                 body.get("day"), bool(body.get("present")))
    return 200, {"ok": True}


@route("GET", r"/api/tasks/(\d+)")
def get_task(app, user, body, task_id):
    return 200, {"task": app.tasks.get(user, int(task_id))}


@route("POST", r"/api/tasks/(\d+)/submit")
def submit(app, user, body, task_id):
    return 200, app.tasks.submit(user, int(task_id), body.get("move"))


@route("GET", "/api/dashboard")
def dashboard(app, user, body):
    if user.role != ROLE_STUDENT:
        raise ForbiddenError("Bosh sahifa faqat o'quvchi uchun")
    data = app.facade.student_dashboard(user)
    data["scoring"] = app.scoring.title
    return 200, data


@route("GET", r"/api/groups/(\d+)/export\.(\w+)")
def export_group(app, user, body, group_id, fmt):
    if user.role != ROLE_COACH:
        raise ForbiddenError("Eksport faqat murabbiy uchun")
    data, ctype, filename = app.facade.export_group(user, int(group_id), fmt)
    return 200, data, ctype, filename


@route("GET", "/api/notifications")
def notifications(app, user, body):
    return 200, {"items": app.notifications.list_for(user)}


@route("POST", "/api/notifications/read")
def notifications_read(app, user, body):
    app.notifications.mark_all_read(user)
    return 200, {"ok": True}


@route("POST", "/api/parent/link")
def parent_link(app, user, body):
    return 200, {"child": app.progress.link_child(user, body.get("code"))}


@route("GET", "/api/parent/children")
def parent_children(app, user, body):
    return 200, {"children": app.progress.children_overview(user)}


# ---------- HTTP ishlovchi ----------
def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ShaxmatTogarak/1.0"

        def log_message(self, fmt, *args):  # konsolni ifloslamaslik uchun qisqa log
            print(f"[{self.log_date_time_string()}] {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}")

        def _send(self, status, payload, content_type="application/json; charset=utf-8",
                  filename=None):
            data = payload if isinstance(payload, bytes) else json.dumps(
                payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; style-src 'self' 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(data)

        def _read_body(self) -> dict:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise ValidationError("Content-Length noto'g'ri") from None
            if length < 0 or length > config.MAX_BODY_BYTES:
                raise ValidationError("So'rov hajmi juda katta")
            if length == 0:
                return {}
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                raise ValidationError("JSON noto'g'ri") from None
            if not isinstance(body, dict):
                raise ValidationError("JSON obyekt kutilgan")
            return body

        def _token(self):
            header = self.headers.get("Authorization", "")
            return header[7:] if header.startswith("Bearer ") else None

        def _api(self, method):
            path = urlparse(self.path).path
            try:
                for m, pattern, needs_auth, func in ROUTES:
                    match = pattern.match(path)
                    if m != method or not match:
                        continue
                    body = self._read_body() if method == "POST" else {}
                    token = self._token()
                    user = app.auth.current_user(token) if needs_auth else None
                    kwargs = {"token": token} if func is logout else {}
                    result = func(app, user, body, *match.groups(), **kwargs)
                    return self._send(*result)  # (status, payload[, content_type, filename])
                raise NotFoundError("Bunday manzil yo'q")
            except AppError as err:
                self._send(err.status, {"error": err.message})
            except Exception as err:  # kutilmagan xato: foydalanuvchiga tafsilot berilmaydi
                print("Ichki xato:", repr(err))
                self._send(500, {"error": "Serverda ichki xato"})

        def _static(self):
            path = urlparse(self.path).path
            name = "index.html" if path in ("/", "") else path.lstrip("/")
            file = (config.STATIC_DIR / name).resolve()
            if config.STATIC_DIR.resolve() not in file.parents or not file.is_file():
                return self._send(404, {"error": "Topilmadi"})
            ctype = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype.endswith("javascript"):
                ctype += "; charset=utf-8"
            self._send(200, file.read_bytes(), ctype)

        def do_GET(self):
            if self.path.startswith("/api/"):
                self._api("GET")
            else:
                self._static()

        def do_POST(self):
            self._api("POST")

    return Handler


def serve(app: App = None, host=config.HOST, port=config.PORT):
    app = app or App()
    httpd = ThreadingHTTPServer((host, port), make_handler(app))
    print(f"Shaxmat to'garagi ishga tushdi: http://{host}:{httpd.server_port}")
    return httpd
