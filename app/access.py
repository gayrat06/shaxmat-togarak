"""Rolga qarab guruhlarga kirish qoidalari (Strategy patterni, refaktoring).

Oldin GroupService ichida `if role == coach ... elif student ... else parent`
zanjirlari ikki joyda takrorlangan edi. Endi har bir rolning qoidasi alohida
sinfda; yangi rol (masalan, «markaz rahbari») qo'shilsa, faqat yangi sinf yoziladi.
"""
from abc import ABC, abstractmethod

from .models import ROLE_COACH, ROLE_PARENT, ROLE_STUDENT


class RolePolicy(ABC):
    @abstractmethod
    def visible_groups(self, groups, links, user) -> list:
        """Foydalanuvchiga ko'rinadigan guruhlar (public ko'rinishda)."""

    @abstractmethod
    def can_access(self, groups, links, user, group) -> bool:
        """Foydalanuvchi shu guruh ma'lumotlarini ko'ra oladimi."""


class CoachPolicy(RolePolicy):
    def visible_groups(self, groups, links, user):
        return [g.public(show_code=True) for g in groups.by_coach(user.id)]

    def can_access(self, groups, links, user, group):
        return group.coach_id == user.id


class StudentPolicy(RolePolicy):
    def visible_groups(self, groups, links, user):
        return [g.public() for g in groups.by_student(user.id)]

    def can_access(self, groups, links, user, group):
        return groups.is_member(group.id, user.id)


class ParentPolicy(RolePolicy):
    def visible_groups(self, groups, links, user):
        return [g.public() for child in links.children(user.id)
                for g in groups.by_student(child.id)]

    def can_access(self, groups, links, user, group):
        return any(groups.is_member(group.id, c.id) for c in links.children(user.id))


POLICIES = {ROLE_COACH: CoachPolicy(), ROLE_STUDENT: StudentPolicy(),
            ROLE_PARENT: ParentPolicy()}
