"""Facade (fasad) patterni: murakkab quyi tizimlarga bitta sodda kirish nuqtasi.

O'quvchining bosh sahifasi uchun guruhlar, masalalar, urinishlar, reyting va
bildirishnomalar kerak — bu 5 ta servis va 6 ta repozitoriy. Ekran qatlami
(server.py) ularning hammasini bilishi shart emas: u faqat
`facade.student_dashboard(user)` yoki `facade.export_group(...)` ni chaqiradi.
"""
from .exporters import ExporterFactory


class TogarakFacade:
    def __init__(self, groups, tasks, progress, notifications):
        self._groups = groups                # GroupService
        self._tasks = tasks                  # TaskService
        self._progress = progress            # ProgressService
        self._notifications = notifications  # NotificationService

    def student_dashboard(self, student) -> dict:
        """O'quvchi uchun bitta so'rovda: guruhlar, masalalar holati, jami ball, o'rin."""
        groups, solved, total, score = [], 0, 0, 0
        for g in self._groups.list_for(student):
            tasks = self._tasks.list_for(student, g["id"])
            board = self._progress.leaderboard(student, g["id"])
            me = next((r for r in board if r["student_id"] == student.id), None)
            groups.append({**g, "tasks": tasks, "place": me["place"] if me else None,
                           "members": len(board)})
            total += len(tasks)
            solved += sum(1 for t in tasks if t["status"]["solved"])
            score += sum(t["status"]["score"] for t in tasks)
        unread = sum(1 for n in self._notifications.list_for(student) if not n["is_read"])
        return {"summary": {"solved": solved, "total": total, "score": score,
                            "unread": unread}, "groups": groups}

    def export_group(self, coach, group_id: int, fmt: str) -> tuple:
        """Guruh natijalarini kerakli formatda qaytaradi: (baytlar, content_type, fayl nomi)."""
        exporter = ExporterFactory.create(fmt)          # Factory Method
        progress = self._progress.progress(coach, group_id)
        group = self._groups.get_owned(coach, group_id)
        rows = self._progress.leaderboard(coach, group_id)
        for row in rows:
            row["cells"] = {t["id"]: progress["cells"].get(f"{row['student_id']}:{t['id']}")
                            for t in progress["tasks"]}
        report = {"group": group.name, "tasks": progress["tasks"], "rows": rows}
        filename = f"guruh_{group.id}_natijalar.{exporter.extension}"
        return exporter.export(report), exporter.content_type, filename
