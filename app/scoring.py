"""Strategy (strategiya) patterni: ball hisoblash qoidalari.

Murabbiy to'garakda turli rejimlarni ishlatadi: oddiy uy vazifasi (3/2/1 ball),
qiyinlikka qarab qo'shimcha ball yoki «tezkor turnir» (faqat birinchi urinish).
Har bir qoida alohida sinf — TaskService qaysi qoida ishlayotganini bilmaydi,
faqat `score()` usulini chaqiradi. Yangi qoida qo'shish uchun mavjud kod o'zgarmaydi.
"""
from abc import ABC, abstractmethod

from .config import MAX_ATTEMPTS
from .errors import ValidationError


class ScoringStrategy(ABC):
    """Strategiya interfeysi."""
    code = ""
    title = ""

    @abstractmethod
    def score(self, attempt: int, correct: bool, difficulty: int = 1) -> int:
        """Urinish raqami, natija va qiyinlikka qarab ball qaytaradi."""


class StandardScoring(ScoringStrategy):
    """1-urinish — 3 ball, 2-urinish — 2 ball, 3-urinish — 1 ball."""
    code = "standard"
    title = "Oddiy: 3 / 2 / 1 ball"

    def score(self, attempt, correct, difficulty=1):
        if not correct or attempt > MAX_ATTEMPTS:
            return 0
        return MAX_ATTEMPTS + 1 - attempt


class DifficultyBonusScoring(ScoringStrategy):
    """Oddiy ball + qiyinlik bonusi (qiyinlik 1 bo'lsa bonus 0, 5 bo'lsa 4)."""
    code = "difficulty"
    title = "Qiyinlik bonusi bilan"

    def __init__(self):
        self._base = StandardScoring()

    def score(self, attempt, correct, difficulty=1):
        base = self._base.score(attempt, correct)
        return base + (difficulty - 1) if base else 0


class FirstAttemptOnlyScoring(ScoringStrategy):
    """Tezkor turnir: ball faqat birinchi urinishda (3 ball)."""
    code = "blitz"
    title = "Tezkor turnir: faqat 1-urinish"

    def score(self, attempt, correct, difficulty=1):
        return MAX_ATTEMPTS if correct and attempt == 1 else 0


STRATEGIES = {cls.code: cls for cls in
              (StandardScoring, DifficultyBonusScoring, FirstAttemptOnlyScoring)}


def get_strategy(code: str) -> ScoringStrategy:
    """Sozlamadagi nom bo'yicha strategiya obyektini qaytaradi."""
    try:
        return STRATEGIES[code]()
    except KeyError:
        raise ValidationError(f"Noma'lum ball rejimi: {code}") from None
