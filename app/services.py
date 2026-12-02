"""Mantiq qatlami (servislar): dasturning barcha qoidalari shu yerda.

Servislar HTTP haqida hech narsa bilmaydi — ularni testlarda to'g'ridan-to'g'ri
chaqirish mumkin. Ma'lumotlar bazasiga faqat repozitoriylar orqali murojaat qilinadi.
"""
import threading
from datetime import datetime

from . import events
from .chess_utils import is_correct, normalize_fen, normalize_move, parse_answers
from .config import MAX_ATTEMPTS, PBKDF2_ITERATIONS
from .errors import (AuthError, ConflictError, ForbiddenError, NotFoundError,
                     ValidationError)
from .models import ROLE_COACH, ROLE_PARENT, ROLE_STUDENT, ROLES, User
from .security import (LoginGuard, SessionStore, hash_password, new_code,
                       validate_password, validate_text, validate_username,
                       verify_password)

DATETIME_FMT = "%Y-%m-%dT%H:%M"
DIFFICULTY_MIN = 1
DIFFICULTY_MAX = 5


def calc_score(attempt: int, correct: bool) -> int:
    """Ball: 1-urinishda 3, 2-urinishda 2, 3-urinishda 1, aks holda 0."""
    if not correct:
        return 0
    if attempt > MAX_ATTEMPTS:
        return 0
    return MAX_ATTEMPTS + 1 - attempt


def parse_deadline(value: str) -> datetime:
    try:
        return datetime.strptime(value, DATETIME_FMT)
    except (TypeError, ValueError):
        raise ValidationError("Muddat formati: YYYY-MM-DDTHH:MM") from None


def require_role(user: User, *roles: str) -> None:
    if user.role not in roles:
        raise ForbiddenError("Bu amal sizning rolingiz uchun ruxsat etilmagan")


class AuthService:
    def __init__(self, users, sessions: SessionStore, guard: LoginGuard,
                 iterations: int = PBKDF2_ITERATIONS):
        self.users = users
        self.sessions = sessions
        self.guard = guard
        self.iterations = iterations
        # Mavjud bo'lmagan login uchun ham xesh hisoblanadi — javob vaqti bir xil bo'ladi
        self._dummy_hash = hash_password("dummy-password", iterations)

    def register(self, username, full_name, password, role) -> User:
        username = validate_username(username)
        full_name = validate_text(full_name, "Ism-familiya")
        validate_password(password)
        if role not in ROLES:
            raise ValidationError("Rol noto'g'ri tanlangan")
        if self.users.by_username(username):
            raise ConflictError("Bu login band")
        parent_code = new_code(8) if role == ROLE_STUDENT else ""
        return self.users.add(username, full_name, role,
                              hash_password(password, self.iterations), parent_code)

    def login(self, username, password) -> tuple:
        username = (username or "").strip().lower()
        self.guard.check(username)
        user = self.users.by_username(username)
        stored = user.password_hash if user else self._dummy_hash
        if not verify_password(password or "", stored) or not user:
            self.guard.fail(username)
            raise AuthError("Login yoki parol noto'g'ri")
        self.guard.success(username)
        return self.sessions.create(user.id), user

    def logout(self, token) -> None:
        self.sessions.delete(token)

    def current_user(self, token) -> User:
        user_id = self.sessions.get(token) if token else None
        user = self.users.by_id(user_id) if user_id else None
        if not user:
            raise AuthError("Avval tizimga kiring")
        return user


class GroupService:
    def __init__(self, groups, parent_links, bus: events.EventBus):
        self.groups = groups
        self.parent_links = parent_links
        self.bus = bus

    def create(self, coach: User, name: str):
        require_role(coach, ROLE_COACH)
        name = validate_text(name, "Guruh nomi", 2, 40)
        return self.groups.add(name, coach.id, new_code(6))

    def join(self, student: User, code: str):
        require_role(student, ROLE_STUDENT)
        group = self.groups.by_code((code or "").strip().upper())
        if not group:
            raise NotFoundError("Bunday kodli guruh topilmadi")
        if self.groups.is_member(group.id, student.id):
            raise ConflictError("Siz allaqachon shu guruhdasiz")
        self.groups.add_member(group.id, student.id)
        self.bus.publish(events.STUDENT_JOINED, group=group, student=student)
        return group

    def list_for(self, user: User) -> list:
        if user.role == ROLE_COACH:
            return [g.public(show_code=True) for g in self.groups.by_coach(user.id)]
        if user.role == ROLE_STUDENT:
            return [g.public() for g in self.groups.by_student(user.id)]
        result = []
        for child in self.parent_links.children(user.id):
            result.extend(g.public() for g in self.groups.by_student(child.id))
        return result

    def get_accessible(self, user: User, group_id: int):
        """Guruhni qaytaradi, agar foydalanuvchining unga huquqi bo'lsa."""
        group = self.groups.by_id(group_id)
        if not group:
            raise NotFoundError("Guruh topilmadi")
        if user.role == ROLE_COACH and group.coach_id == user.id:
            return group
        if user.role == ROLE_STUDENT and self.groups.is_member(group.id, user.id):
            return group
        if user.role == ROLE_PARENT and any(
                self.groups.is_member(group.id, c.id)
                for c in self.parent_links.children(user.id)):
            return group
        raise ForbiddenError("Bu guruhga kirish huquqingiz yo'q")

    def get_owned(self, coach: User, group_id: int):
        require_role(coach, ROLE_COACH)
        group = self.get_accessible(coach, group_id)
        return group


class TaskService:
    def __init__(self, tasks, submissions, group_service: GroupService,
                 bus: events.EventBus, clock=datetime.now):
        self.tasks = tasks
        self.submissions = submissions
        self.group_service = group_service
        self.bus = bus
        self.clock = clock
        self._submit_lock = threading.Lock()  # bir vaqtdagi javoblar urinish sonini buzmasin

    def create(self, coach: User, group_id: int, title, fen, answers_text,
               deadline, difficulty):
        group = self.group_service.get_owned(coach, group_id)
        title = validate_text(title, "Masala nomi", 3, 80)
        fen = normalize_fen(fen)
        answers = parse_answers(answers_text)
        due = parse_deadline(deadline)
        if due <= self.clock():
            raise ValidationError("Muddat hozirgi vaqtdan keyin bo'lishi kerak")
        try:
            difficulty = int(difficulty)
        except (TypeError, ValueError):
            raise ValidationError("Qiyinlik son bo'lishi kerak") from None
        if not DIFFICULTY_MIN <= difficulty <= DIFFICULTY_MAX:
            raise ValidationError(f"Qiyinlik {DIFFICULTY_MIN}–{DIFFICULTY_MAX} oralig'ida")
        task = self.tasks.add(group.id, title, fen, answers, difficulty,
                              due.strftime(DATETIME_FMT),
                              self.clock().strftime(DATETIME_FMT))
        self.bus.publish(events.TASK_CREATED, group=group, task=task)
        return task

    def _status(self, task, student_id) -> dict:
        subs = self.submissions.for_task_student(task.id, student_id)
        solved = any(s.is_correct for s in subs)
        return {"attempts": len(subs), "solved": solved,
                "score": sum(s.score for s in subs),
                "attempts_left": 0 if solved else MAX_ATTEMPTS - len(subs)}

    def list_for(self, user: User, group_id: int) -> list:
        group = self.group_service.get_accessible(user, group_id)
        is_owner = user.role == ROLE_COACH
        result = []
        for task in self.tasks.by_group(group.id):
            item = task.public(show_answers=is_owner)
            if user.role == ROLE_STUDENT:
                item["status"] = self._status(task, user.id)
            result.append(item)
        return result

    def get(self, user: User, task_id: int) -> dict:
        task = self.tasks.by_id(task_id)
        if not task:
            raise NotFoundError("Masala topilmadi")
        self.group_service.get_accessible(user, task.group_id)
        data = task.public(show_answers=user.role == ROLE_COACH)
        if user.role == ROLE_STUDENT:
            data["status"] = self._status(task, user.id)
            subs = self.submissions.for_task_student(task.id, user.id)
            data["status"]["moves"] = [s.move for s in subs]
            if data["status"]["attempts_left"] == 0:
                data["answers"] = list(task.answers)  # yechildi yoki urinish tugadi
        return data

    def submit(self, student: User, task_id: int, move: str) -> dict:
        with self._submit_lock:
            return self._submit(student, task_id, move)

    def _submit(self, student: User, task_id: int, move: str) -> dict:
        require_role(student, ROLE_STUDENT)
        task = self.tasks.by_id(task_id)
        if not task:
            raise NotFoundError("Masala topilmadi")
        group = self.group_service.get_accessible(student, task.group_id)
        now = self.clock()
        if now > parse_deadline(task.deadline):
            raise ValidationError("Masala muddati tugagan")
        status = self._status(task, student.id)
        if status["solved"]:
            raise ConflictError("Masala allaqachon yechilgan")
        if status["attempts_left"] <= 0:
            raise ConflictError("Urinishlar tugagan")
        move = normalize_move(move)
        attempt = status["attempts"] + 1
        correct = is_correct(move, task.answers)
        score = calc_score(attempt, correct)
        self.submissions.add(task.id, student.id, move, correct, attempt, score,
                             now.strftime(DATETIME_FMT))
        if correct:
            self.bus.publish(events.TASK_SOLVED, group=group, task=task,
                             student=student, attempt=attempt, score=score)
        left = 0 if correct else MAX_ATTEMPTS - attempt
        return {"correct": correct, "attempt": attempt, "score": score,
                "attempts_left": left,
                "answers": list(task.answers) if left == 0 else None}


class ProgressService:
    def __init__(self, groups, tasks, submissions, attendance, parent_links,
                 users, group_service: GroupService):
        self.groups = groups
        self.tasks = tasks
        self.submissions = submissions
        self.attendance = attendance
        self.parent_links = parent_links
        self.users = users
        self.group_service = group_service

    def leaderboard(self, user: User, group_id: int) -> list:
        group = self.group_service.get_accessible(user, group_id)
        totals = {m.id: {"student_id": m.id, "full_name": m.full_name,
                         "username": m.username, "score": 0, "solved": 0}
                  for m in self.groups.members(group.id)}
        for sub in self.submissions.for_group(group.id):
            row = totals.get(sub.student_id)
            if row:
                row["score"] += sub.score
                row["solved"] += int(sub.is_correct)
        rows = sorted(totals.values(), key=lambda r: (-r["score"], r["username"]))
        for place, row in enumerate(rows, start=1):
            row["place"] = place
        return rows

    def progress(self, coach: User, group_id: int) -> dict:
        group = self.group_service.get_owned(coach, group_id)
        tasks = self.tasks.by_group(group.id)
        members = self.groups.members(group.id)
        cells = {}
        for sub in self.submissions.for_group(group.id):
            key = f"{sub.student_id}:{sub.task_id}"
            cell = cells.setdefault(key, {"attempts": 0, "solved": False, "score": 0})
            cell["attempts"] += 1
            cell["solved"] = cell["solved"] or sub.is_correct
            cell["score"] += sub.score
        return {"tasks": [{"id": t.id, "title": t.title} for t in tasks],
                "students": [{"id": m.id, "full_name": m.full_name} for m in members],
                "cells": cells,
                "attendance": self.attendance.for_group(group.id)}

    def mark_attendance(self, coach: User, group_id: int, student_id: int,
                        day: str, present: bool) -> None:
        group = self.group_service.get_owned(coach, group_id)
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except (TypeError, ValueError):
            raise ValidationError("Sana formati: YYYY-MM-DD") from None
        if not self.groups.is_member(group.id, student_id):
            raise ValidationError("O'quvchi bu guruhda emas")
        self.attendance.set(group.id, student_id, day, bool(present))

    def link_child(self, parent: User, code: str) -> dict:
        require_role(parent, ROLE_PARENT)
        child = self.users.by_parent_code((code or "").strip().upper())
        if not child:
            raise NotFoundError("Bunday kodli o'quvchi topilmadi")
        self.parent_links.add(parent.id, child.id)
        return child.public()

    def children_overview(self, parent: User) -> list:
        require_role(parent, ROLE_PARENT)
        result = []
        for child in self.parent_links.children(parent.id):
            subs = self.submissions.recent_for_student(child.id, limit=10)
            att = self.attendance.for_student(child.id)
            result.append({
                "id": child.id, "full_name": child.full_name,
                "groups": [g.name for g in self.groups.by_student(child.id)],
                "recent": [{"title": s["title"], "move": s["move"],
                            "correct": s["is_correct"], "score": s["score"],
                            "at": s["created_at"]} for s in subs],
                "attendance": {"present": sum(1 for a in att if a["present"]),
                               "total": len(att),
                               "last": att[:5]},
            })
        return result


class NotificationService:
    """Kuzatuvchi (Observer): hodisalarga obuna bo'lib bildirishnoma yaratadi."""

    def __init__(self, notifications, groups, parent_links, bus: events.EventBus):
        self.notifications = notifications
        self.groups = groups
        self.parent_links = parent_links
        bus.subscribe(events.TASK_CREATED, self.on_task_created)
        bus.subscribe(events.TASK_SOLVED, self.on_task_solved)
        bus.subscribe(events.STUDENT_JOINED, self.on_student_joined)

    def on_task_created(self, group, task):
        for student in self.groups.members(group.id):
            self.notifications.add(
                student.id, f"Yangi masala: «{task.title}» ({group.name}). "
                            f"Muddat: {task.deadline.replace('T', ' ')}")

    def on_task_solved(self, group, task, student, attempt, score):
        self.notifications.add(
            group.coach_id, f"{student.full_name} «{task.title}» masalasini "
                            f"{attempt}-urinishda yechdi (+{score} ball)")
        for parent_id in self.parent_links.parents_of(student.id):
            self.notifications.add(
                parent_id, f"Farzandingiz {student.full_name} «{task.title}» "
                           f"masalasini yechdi (+{score} ball)")

    def on_student_joined(self, group, student):
        self.notifications.add(
            group.coach_id, f"{student.full_name} «{group.name}» guruhiga qo'shildi")

    def list_for(self, user: User) -> list:
        return [n.__dict__ for n in self.notifications.for_user(user.id)]

    def mark_all_read(self, user: User) -> None:
        self.notifications.mark_all_read(user.id)
