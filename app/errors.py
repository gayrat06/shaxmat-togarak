"""Dastur xatoliklari. Har bir xato HTTP status kodiga ega."""


class AppError(Exception):
    """Barcha biznes-xatolarning ota sinfi."""

    status = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    """Kiritilgan ma'lumot noto'g'ri."""

    status = 400


class AuthError(AppError):
    """Foydalanuvchi tizimga kirmagan yoki login/parol xato."""

    status = 401


class ForbiddenError(AppError):
    """Foydalanuvchining bu amalga huquqi yo'q."""

    status = 403


class NotFoundError(AppError):
    """So'ralgan obyekt topilmadi."""

    status = 404


class ConflictError(AppError):
    """Obyekt allaqachon mavjud yoki holat ziddiyatli."""

    status = 409


class TooManyRequestsError(AppError):
    """Juda ko'p urinish (masalan, parolni taxmin qilish)."""

    status = 429
