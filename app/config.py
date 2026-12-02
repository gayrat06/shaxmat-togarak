"""Dastur sozlamalari (konfiguratsiya).

Barcha "sehrli sonlar" shu yerda saqlanadi (kod qoidasi K4).
Muhit o'zgaruvchilari orqali qiymatlarni o'zgartirish mumkin.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = os.environ.get("TOGARAK_DB", str(BASE_DIR / "data" / "togarak.db"))
STATIC_DIR = BASE_DIR / "static"
HOST = os.environ.get("TOGARAK_HOST", "127.0.0.1")
PORT = int(os.environ.get("TOGARAK_PORT", "8080"))

# Masala yechish qoidalari
MAX_ATTEMPTS = 3            # bitta masalaga urinishlar soni
MAX_ANSWERS = 5             # bitta masalaning to'g'ri javob variantlari soni
SCORING_MODE = os.environ.get("TOGARAK_SCORING", "standard")  # standard | difficulty | blitz

# Xavfsizlik
SESSION_TTL_SECONDS = 8 * 60 * 60   # sessiya 8 soat amal qiladi
LOGIN_MAX_FAILS = 5                 # ketma-ket xato parollar soni
LOGIN_LOCK_SECONDS = 5 * 60         # bloklash muddati (5 daqiqa)
PBKDF2_ITERATIONS = 200_000         # parol xeshlash iteratsiyalari
MAX_BODY_BYTES = 16 * 1024          # so'rov tanasi chegarasi (16 KB)
