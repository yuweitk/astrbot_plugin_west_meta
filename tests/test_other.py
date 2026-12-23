import random
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock

PLUGIN_DIR = Path(__file__).resolve().parents[1]
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

from lenormand import (  # noqa: E402
    CARDS,
    draw_spread,
    format_lenormand,
    normalize_spread,
)
from maya import format_maya  # noqa: E402
from numerology import compute_numerology, format_numerology, name_numbers  # noqa: E402


class MayaTests(unittest.TestCase):
    def test_dreamspell_default(self):
        d = date(2012, 12, 21)
        self.assertEqual(format_maya(d), format_maya(d, system="dreamspell"))
        self.assertIn("Kin：207", format_maya(d))
        self.assertIn("Hunab Ku", format_maya(date(2012, 2, 29)))

    def test_gmt_correlations(self):
        for system, count, tzolkin, haab in (
            ("gmt283", "13.0.0.0.0", "4 Ajaw", "3 K'ank'in"),
            ("gmt285", "12.19.19.17.18", "2 Etznab", "1 K'ank'in"),
        ):
            with self.subTest(system=system):
                text = format_maya(date(2012, 12, 21), system=system)
                self.assertIn(f"长纪历：{count}", text)
                self.assertIn(f"Tzolkin：{tzolkin}", text)
                self.assertIn(f"Haab：{haab}", text)
                self.assertNotIn("Dreamspell", text)
        self.assertIn("13.0.0.0.0", format_maya(date(2012, 12, 23), "gmt285"))

    def test_traditional_includes_leap_day(self):
        for d, number in (
            (date(2012, 2, 28), 6),
            (date(2012, 2, 29), 7),
            (date(2012, 3, 1), 8),
        ):
            self.assertIn(f"Tzolkin：{number} ", format_maya(d, "gmt283"))

    def test_unknown_system(self):
        with self.assertRaises(ValueError):
            format_maya(date(2012, 12, 21), "gmt")


class NumerologyTests(unittest.TestCase):
    birth = date(2000, 11, 9)
    ref = date(2026, 1, 2)

    def test_parts_preserves_master_month(self):
        args = (self.birth, "Alice", self.ref)
        original = format_numerology(*args)
        self.assertEqual(original, format_numerology(*args, method="sum"))
        self.assertIn("Life Path：4", original)  # 2 + 1 + 1 + 9 = 13
        self.assertIn("Expression：3", original)
        parts = format_numerology(*args, method="parts")
        self.assertIn("Life Path：22（主数）", parts)  # 2 + 11 + 9
        self.assertIn("Expression：3", parts)
        self.assertIn("Personal Year：3", parts)  # 1 + 11 + 9

    def test_chaldean_only_changes_name_mapping(self):
        args = (self.birth, "Alice", self.ref)
        standard = compute_numerology(*args)
        chaldean = compute_numerology(*args, method="chaldean")
        self.assertEqual(
            chaldean["name_numbers"], {"expression": 4, "soul": 7, "personality": 6}
        )
        for key in (
            "life_path",
            "birthday",
            "personal_year",
            "personal_month",
            "personal_day",
        ):
            self.assertEqual(standard[key], chaldean[key])
        text = format_numerology(*args, "chaldean")
        self.assertIn("迦勒底", text)
        self.assertIn("生日", text)
        self.assertIn("按公历出生日的日号归约", text)
        self.assertIn("sum", text)
        self.assertIn("Expression：4", text)

    def test_missing_letter_groups(self):
        for method in ("sum", "parts", "chaldean"):
            with self.subTest(method=method):
                self.assertIsNone(name_numbers("Rhythm", method)["soul"])
                text = format_numerology(self.birth, "Rhythm", self.ref, method)
                self.assertIn("无元音", text)
                self.assertNotIn("Soul Urge：0", text)
                self.assertIn(
                    "无辅音", format_numerology(self.birth, "Ae", self.ref, method)
                )

    def test_unknown_method_without_name(self):
        with self.assertRaises(ValueError):
            format_numerology(self.birth, method="unknown")


class LenormandTests(unittest.TestCase):
    def test_upright_spreads(self):
        self.assertEqual(format_lenormand().count("正位"), 3)
        for spread, size in (
            ("3", 3),
            ("5", 5),
            ("9", 9),
            ("十字", 5),
            ("36", 36),
            ("大牌阵", 36),
        ):
            with self.subTest(spread=spread):
                text = format_lenormand(spread)
                self.assertEqual(text.count("正位"), size)
                self.assertNotIn("逆位", text)
        cards = draw_spread("36张大牌阵")
        self.assertEqual({card["number"] for card in cards}, set(range(1, 37)))
        self.assertEqual(len({card["position"] for card in cards}), 36)

    def test_legacy_rng(self):
        self.assertEqual(
            format_lenormand("cross", random.Random(42)),
            format_lenormand("十字", rng=random.Random(42)),
        )

    def test_reversal_threshold_per_card(self):
        rng = Mock()
        rng.sample.return_value = CARDS[:3]
        format_lenormand("3", rng=rng)
        rng.random.assert_not_called()
        rng.random.side_effect = [0.49, 0.5, 0.99]
        text = format_lenormand("3", True, rng=rng)
        orientations = [
            line.split("— ")[-1] for line in text.splitlines() if "— " in line
        ]
        self.assertEqual(orientations, ["逆位", "正位", "正位"])

    def test_invalid_spreads_never_fall_back(self):
        for spread in ("", "  ", "4", "36x", "unknown", None):
            for func in (normalize_spread, draw_spread, format_lenormand):
                with self.subTest(spread=spread, func=func.__name__):
                    with self.assertRaises(ValueError):
                        func(spread)


if __name__ == "__main__":
    unittest.main()
