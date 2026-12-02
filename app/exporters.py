"""Factory Method (fabrika usuli) patterni: o'zlashtirish hisobotini eksport qilish.

Murabbiy guruh natijalarini CSV (Excel uchun), HTML (chop etish uchun) yoki
JSON (boshqa dasturlar uchun) ko'rinishida yuklab oladi. Qaysi sinf obyekti
yaratilishini `ExporterFactory.create()` hal qiladi — chaqiruvchi kod aniq
sinf nomlarini bilmaydi. Yangi format (masalan, XLSX) qo'shish uchun yangi
sinf yozib, `register()` orqali ro'yxatga qo'shish kifoya.
"""
import csv
import html
import io
import json
from abc import ABC, abstractmethod

from .errors import ValidationError


class ProgressExporter(ABC):
    """Mahsulot (Product) interfeysi."""
    extension = ""
    content_type = ""

    @abstractmethod
    def export(self, report: dict) -> bytes:
        """report: {"group", "tasks", "rows"} -> fayl baytlari."""

    @staticmethod
    def _cell(row: dict, task_id: int) -> str:
        cell = row["cells"].get(task_id)
        if not cell:
            return "—"
        if cell["solved"]:
            return f"+{cell['score']} ({cell['attempts']} urinish)"
        return f"yechilmadi ({cell['attempts']} urinish)"


class CsvExporter(ProgressExporter):
    extension = "csv"
    content_type = "text/csv; charset=utf-8"

    def export(self, report):
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=";")
        writer.writerow(["O'rin", "O'quvchi"] + [t["title"] for t in report["tasks"]]
                        + ["Yechgan", "Ball"])
        for r in report["rows"]:
            writer.writerow([r["place"], r["full_name"]]
                            + [self._cell(r, t["id"]) for t in report["tasks"]]
                            + [r["solved"], r["score"]])
        return ("﻿" + buf.getvalue()).encode("utf-8")  # BOM — Excel o'zbekcha harflarni to'g'ri ochadi


class HtmlExporter(ProgressExporter):
    extension = "html"
    content_type = "text/html; charset=utf-8"

    def export(self, report):
        e = html.escape
        head = "".join(f"<th>{e(t['title'])}</th>" for t in report["tasks"])
        body = "".join(
            f"<tr><td>{r['place']}</td><td>{e(r['full_name'])}</td>"
            + "".join(f"<td>{e(self._cell(r, t['id']))}</td>" for t in report["tasks"])
            + f"<td>{r['solved']}</td><td><b>{r['score']}</b></td></tr>"
            for r in report["rows"])
        return (f"<!doctype html><meta charset='utf-8'><title>{e(report['group'])}</title>"
                "<style>body{font-family:sans-serif}table{border-collapse:collapse}"
                "td,th{border:1px solid #999;padding:4px 8px}</style>"
                f"<h2>{e(report['group'])} — o'zlashtirish jadvali</h2>"
                f"<table><tr><th>#</th><th>O'quvchi</th>{head}<th>Yechgan</th><th>Ball</th></tr>"
                f"{body}</table>").encode("utf-8")


class JsonExporter(ProgressExporter):
    extension = "json"
    content_type = "application/json; charset=utf-8"

    def export(self, report):
        rows = [{k: v for k, v in r.items() if k != "cells"} for r in report["rows"]]
        return json.dumps({"group": report["group"], "tasks": report["tasks"], "rows": rows},
                          ensure_ascii=False, indent=2).encode("utf-8")


class ExporterFactory:
    """Yaratuvchi (Creator): format nomi bo'yicha kerakli eksportchini yaratadi."""
    _registry = {"csv": CsvExporter, "html": HtmlExporter, "json": JsonExporter}

    @classmethod
    def create(cls, fmt: str) -> ProgressExporter:
        exporter_cls = cls._registry.get((fmt or "").lower())
        if not exporter_cls:
            raise ValidationError(f"Format qo'llab-quvvatlanmaydi: {fmt}. "
                                  f"Mavjud: {', '.join(sorted(cls._registry))}")
        return exporter_cls()

    @classmethod
    def register(cls, fmt: str, exporter_cls) -> None:
        cls._registry[fmt.lower()] = exporter_cls

    @classmethod
    def formats(cls) -> list:
        return sorted(cls._registry)
