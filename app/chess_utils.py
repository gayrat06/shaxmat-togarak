"""Shaxmat yordamchi funksiyalari: FEN tekshirish va yurishni normallashtirish."""
import re

from .config import MAX_ANSWERS
from .errors import ValidationError

PIECES = set("pnbrqkPNBRQK")

# Algebraik yozuv (SAN): Nf3, exd5, Qxh7, e8=Q, O-O, O-O-O
SAN_RE = re.compile(
    r"^(O-O(-O)?|[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|[a-h](x[a-h])?[1-8](=[QRBN])?)$")
# Koordinatali yozuv (UCI): e2e4, e7e8q
UCI_RE = re.compile(r"^[a-h][1-8][a-h][1-8][qrbn]?$")


def parse_fen(fen: str) -> dict:
    """FEN satrini taxta (8x8) va navbatga ajratadi. Noto'g'ri bo'lsa xato beradi."""
    if not isinstance(fen, str) or not fen.strip():
        raise ValidationError("FEN bo'sh bo'lmasligi kerak")
    parts = fen.strip().split()
    placement = parts[0]
    turn = parts[1] if len(parts) > 1 else "w"
    if turn not in ("w", "b"):
        raise ValidationError("FEN: navbat 'w' yoki 'b' bo'lishi kerak")
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValidationError("FEN: taxtada 8 ta qator bo'lishi kerak")
    board = [_parse_rank(rank) for rank in ranks]
    _check_kings(board)
    return {"board": board, "turn": turn}


# parse_fen V(G) = 16 edi (> 10). Metrika natijasiga ko'ra ikkita yordamchiga ajratildi.
def _parse_rank(rank: str) -> list:
    """Bitta qatorni (masalan, 'r1bqkb1r') 8 ta katakka aylantiradi."""
    row = []
    for ch in rank:
        if ch.isdigit() and 1 <= int(ch) <= 8:
            row.extend([""] * int(ch))
        elif ch in PIECES:
            row.append(ch)
        else:
            raise ValidationError(f"FEN: noma'lum belgi '{ch}'")
    if len(row) != 8:
        raise ValidationError("FEN: har bir qatorda 8 ta katak bo'lishi kerak")
    return row


def _check_kings(board: list) -> None:
    flat = [p for row in board for p in row]
    if flat.count("K") != 1 or flat.count("k") != 1:
        raise ValidationError("FEN: har tomonda bitta shoh bo'lishi kerak")


def normalize_fen(fen: str) -> str:
    """Tekshirilgan FENni to'liq ko'rinishga keltiradi."""
    parsed = parse_fen(fen)
    parts = fen.strip().split()
    placement = parts[0]
    rest = parts[2:] if len(parts) > 2 else ["-", "-", "0", "1"]
    return " ".join([placement, parsed["turn"], *rest])


def normalize_move(move: str) -> str:
    """Yurishni yagona ko'rinishga keltiradi: 'Qh5+' -> 'Qh5', '0-0' -> 'O-O', 'E2E4' -> 'e2e4'."""
    if not isinstance(move, str):
        raise ValidationError("Yurish matn bo'lishi kerak")
    m = move.strip().replace("0", "O").rstrip("+#!?")
    if UCI_RE.match(m.lower()):
        return m.lower()
    if SAN_RE.match(m):
        return m
    raise ValidationError(f"Yurish noto'g'ri yozilgan: '{move.strip()}'")


def parse_answers(text: str) -> list:
    """Vergul bilan ajratilgan javob variantlarini ro'yxatga aylantiradi (1..MAX_ANSWERS)."""
    if not isinstance(text, str):
        raise ValidationError("Javob matn bo'lishi kerak")
    items = [a for a in (x.strip() for x in text.split(",")) if a]
    if not 1 <= len(items) <= MAX_ANSWERS:
        raise ValidationError(f"Javob variantlari soni 1 dan {MAX_ANSWERS} gacha bo'lishi kerak")
    return [normalize_move(a) for a in items]


def _canonical(move: str) -> str:
    """Taqqoslash uchun: SAN'da urish belgisi 'x' ixtiyoriy (Qf7 == Qxf7). D-01 tuzatish."""
    return move if UCI_RE.match(move) else move.replace("x", "")


def is_correct(move: str, answers: list) -> bool:
    """O'quvchi yurishi to'g'ri javoblardan biriga mosmi."""
    return _canonical(normalize_move(move)) in {_canonical(a) for a in answers}
