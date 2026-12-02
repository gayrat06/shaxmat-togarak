"""Shaxmat yordamchi funksiyalari testlari (FEN va yurish)."""
import unittest

from app.chess_utils import is_correct, normalize_move, parse_answers, parse_fen
from app.errors import ValidationError
from tests.helpers import START_FEN


class FenTests(unittest.TestCase):
    def test_start_position_parsed(self):
        parsed = parse_fen(START_FEN)
        self.assertEqual(parsed["turn"], "w")
        self.assertEqual(parsed["board"][0][4], "k")
        self.assertEqual(parsed["board"][7][4], "K")

    def test_invalid_fen_rejected(self):
        bad = [
            "",                                            # bo'sh
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP w",        # 7 qator
            "rnbqkbnr/pppppppp/9/8/8/8/PPPPPPPP/RNBQKBNR", # 9 — noto'g'ri raqam
            "rnbqkbnr/ppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR",  # qatorda 7 katak
            "rnbq1bnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR", # qora shoh yo'q
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR x",  # navbat noto'g'ri
        ]
        for fen in bad:
            with self.subTest(fen=fen), self.assertRaises(ValidationError):
                parse_fen(fen)


class MoveTests(unittest.TestCase):
    def test_normalize_variants(self):
        self.assertEqual(normalize_move(" Qxf7# "), "Qxf7")
        self.assertEqual(normalize_move("0-0"), "O-O")
        self.assertEqual(normalize_move("E2E4"), "e2e4")
        self.assertEqual(normalize_move("e7e8Q"), "e7e8q")

    def test_wrong_move_format_rejected(self):
        for move in ["", "z9", "Kx", "e2-e4-e5", "hello"]:
            with self.subTest(move=move), self.assertRaises(ValidationError):
                normalize_move(move)

    def test_answers_count_boundaries(self):
        self.assertEqual(len(parse_answers("Qxf7")), 1)                       # 1 — min
        self.assertEqual(len(parse_answers("a2a3,a2a4,b2b3,b2b4,c2c3")), 5)  # 5 — max
        with self.assertRaises(ValidationError):
            parse_answers(" , ")                                              # 0
        with self.assertRaises(ValidationError):
            parse_answers("a2a3,a2a4,b2b3,b2b4,c2c3,c2c4")                    # 6

    def test_is_correct_accepts_alternative_notation(self):
        answers = parse_answers("Qxf7, h5f7")
        self.assertTrue(is_correct("Qxf7#", answers))
        self.assertTrue(is_correct("H5F7", answers))
        self.assertFalse(is_correct("Qxe5", answers))


if __name__ == "__main__":
    unittest.main()
