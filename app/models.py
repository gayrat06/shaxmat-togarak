"""Domen modellari (sinf diagrammasidagi asosiy sinflar)."""
from dataclasses import dataclass, field


ROLE_COACH = "coach"      # murabbiy
ROLE_STUDENT = "student"  # o'quvchi
ROLE_PARENT = "parent"    # ota-ona
ROLES = (ROLE_COACH, ROLE_STUDENT, ROLE_PARENT)


@dataclass
class User:
    id: int
    username: str
    full_name: str
    role: str
    password_hash: str = field(repr=False)
    parent_code: str = ""

    def public(self) -> dict:
        """Parol xeshisiz, tashqariga beriladigan ko'rinish."""
        data = {"id": self.id, "username": self.username,
                "full_name": self.full_name, "role": self.role}
        if self.role == ROLE_STUDENT:
            data["parent_code"] = self.parent_code
        return data


@dataclass
class Group:
    id: int
    name: str
    coach_id: int
    join_code: str

    def public(self, show_code: bool = False) -> dict:
        data = {"id": self.id, "name": self.name, "coach_id": self.coach_id}
        if show_code:
            data["join_code"] = self.join_code
        return data


@dataclass
class Task:
    id: int
    group_id: int
    title: str
    fen: str
    answers: list
    difficulty: int
    deadline: str
    created_at: str

    def public(self, show_answers: bool = False) -> dict:
        data = {"id": self.id, "group_id": self.group_id, "title": self.title,
                "fen": self.fen, "difficulty": self.difficulty,
                "deadline": self.deadline, "created_at": self.created_at}
        if show_answers:
            data["answers"] = list(self.answers)
        return data


@dataclass
class Submission:
    id: int
    task_id: int
    student_id: int
    move: str
    is_correct: bool
    attempt: int
    score: int
    created_at: str


@dataclass
class Notification:
    id: int
    user_id: int
    text: str
    is_read: bool
    created_at: str
