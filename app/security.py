"""Xavfsizlik: parol xeshlash, sessiyalar, kirishni cheklash, kirish ma'lumotlarini tekshirish."""
import hashlib
import hmac
import re
import secrets
import threading
import time

from .config import (LOGIN_LOCK_SECONDS, LOGIN_MAX_FAILS, PBKDF2_ITERATIONS,
                     SESSION_TTL_SECONDS)
from .errors import TooManyRequestsError, ValidationError

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,20}$")
PASSWORD_MIN = 6
PASSWORD_MAX = 64
NAME_MIN = 2
NAME_MAX = 60
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # chalkash belgilar (0/O, 1/I) yo'q


def validate_username(username: str) -> str:
    if not isinstance(username, str) or not USERNAME_RE.match(username.strip().lower()):
        raise ValidationError("Login 3–20 belgi: kichik lotin harflari, raqam yoki '_'")
    return username.strip().lower()


def validate_password(password: str) -> None:
    if not isinstance(password, str):
        raise ValidationError("Parol kiritilmagan")
    if len(password) < PASSWORD_MIN or len(password) > PASSWORD_MAX:
        raise ValidationError(f"Parol {PASSWORD_MIN}–{PASSWORD_MAX} belgidan iborat bo'lishi kerak")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValidationError("Parolda kamida bitta harf va bitta raqam bo'lishi kerak")


def validate_text(value: str, field: str, min_len: int = NAME_MIN, max_len: int = NAME_MAX) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field} kiritilmagan")
    value = " ".join(value.split())
    if not min_len <= len(value) <= max_len:
        raise ValidationError(f"{field} {min_len}–{max_len} belgidan iborat bo'lishi kerak")
    return value


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS, salt: str = None) -> str:
    """PBKDF2-SHA256 bilan xeshlaydi. Natija: 'pbkdf2_sha256$iter$salt$hash'."""
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Parolni xesh bilan solishtiradi (vaqt bo'yicha hujumga chidamli)."""
    try:
        algo, iterations, salt, expected = stored.split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations))
    return hmac.compare_digest(digest.hex(), expected)


def new_code(length: int = 6) -> str:
    """Guruhga qo'shilish yoki ota-onani bog'lash uchun tasodifiy kod."""
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


class SessionStore:
    """Xotirada saqlanadigan sessiyalar: token -> (user_id, tugash vaqti)."""

    def __init__(self, ttl: int = SESSION_TTL_SECONDS, clock=time.time):
        self.ttl = ttl
        self.clock = clock
        self._sessions = {}
        self._lock = threading.Lock()

    def create(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._sessions[token] = (user_id, self.clock() + self.ttl)
        return token

    def get(self, token: str):
        with self._lock:
            item = self._sessions.get(token)
            if not item:
                return None
            user_id, expires = item
            if self.clock() > expires:
                del self._sessions[token]
                return None
            return user_id

    def delete(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token, None)


class LoginGuard:
    """Parolni taxmin qilishdan himoya: N marta xato -> login vaqtincha bloklanadi."""

    def __init__(self, max_fails: int = LOGIN_MAX_FAILS,
                 lock_seconds: int = LOGIN_LOCK_SECONDS, clock=time.time):
        self.max_fails = max_fails
        self.lock_seconds = lock_seconds
        self.clock = clock
        self._fails = {}        # username -> xatolar soni
        self._locked_until = {}  # username -> vaqt
        self._lock = threading.Lock()

    def check(self, username: str) -> None:
        with self._lock:
            until = self._locked_until.get(username, 0)
            if self.clock() < until:
                left = int(until - self.clock()) // 60 + 1
                raise TooManyRequestsError(
                    f"Juda ko'p xato urinish. {left} daqiqadan so'ng qayta urinib ko'ring")

    def fail(self, username: str) -> None:
        with self._lock:
            count = self._fails.get(username, 0) + 1
            self._fails[username] = count
            if count >= self.max_fails:
                self._locked_until[username] = self.clock() + self.lock_seconds
                self._fails[username] = 0

    def success(self, username: str) -> None:
        with self._lock:
            self._fails.pop(username, None)
            self._locked_until.pop(username, None)
