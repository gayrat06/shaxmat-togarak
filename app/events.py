"""Observer (kuzatuvchi) patterni: hodisalar shinasi.

Biror hodisa yuz bersa (yangi masala, masala yechildi), unga obuna
bo'lgan barcha "kuzatuvchilar" avtomatik xabardor qilinadi.
Masala yaratuvchi kod bildirishnoma qanday yuborilishini bilmaydi —
bu qismlar bir-biridan mustaqil bo'ladi.
"""
from collections import defaultdict

TASK_CREATED = "task_created"
TASK_SOLVED = "task_solved"
STUDENT_JOINED = "student_joined"


class EventBus:
    """Subject (kuzatiladigan obyekt)."""

    def __init__(self):
        self._subscribers = defaultdict(list)

    def subscribe(self, event: str, handler) -> None:
        """Kuzatuvchini (handler funksiyani) hodisaga obuna qiladi."""
        self._subscribers[event].append(handler)

    def publish(self, event: str, **payload) -> int:
        """Hodisani barcha obunachilarga yuboradi; nechta obunachi borligini qaytaradi."""
        handlers = self._subscribers.get(event, [])
        for handler in handlers:
            handler(**payload)
        return len(handlers)
