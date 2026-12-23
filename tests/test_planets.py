import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

PLUGIN_DIR = Path(__file__).resolve().parents[2]
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

from astrbot_plugin_west_meta.args import ParseError, parse_birth, parse_when  # noqa: E402
from astrbot_plugin_west_meta.astro import format_natal, format_synastry, format_transit  # noqa: E402
from astrbot_plugin_west_meta.human_design import _jd_to_dt_utc, _all_positions, format_human_design  # noqa: E402
from astrbot_plugin_west_meta.vedic import format_vedic  # noqa: E402
import swisseph as swe  # noqa: E402


class ChartFormattingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.birth = parse_birth("1990-01-01 12:00 Beijing")
        cls.other = parse_birth("1992-06-15 08:30 London")
        cls.when = parse_when("2025-01-01 12:00 UTC")

    def test_western_zodiacs_and_transit_consistency(self):
        for zodiac in ("tropical", "lahiri", "fagan"):
            with self.subTest(zodiac=zodiac):
                natal = format_natal(self.birth, hsys="P", zodiac=zodiac)
                transit = format_transit(self.birth, self.when, hsys="P", zodiac=zodiac)
                synastry = format_synastry(self.birth, self.other, hsys="P", zodiac=zodiac)
                self.assertIn(
                    {"tropical": "回归黄道", "lahiri": "Lahiri", "fagan": "Fagan/Bradley"}[zodiac],
                    natal,
                )
                self.assertIn("宫制：Placidus", natal)
                self.assertIn("宫制：Placidus", transit)
                self.assertIn("宫制：Placidus", synastry)
                self.assertIn("☉ 太阳", natal)
                self.assertIn("本命太阳", transit)

    def test_invalid_options_and_polar_fallback_are_explicit(self):
        with self.assertRaises(ParseError):
            format_natal(self.birth, zodiac="sidereal-ish")
        polar = parse_birth("2000-01-01 12:00 90,15")
        result = format_natal(polar, hsys="P")
        self.assertIn("极地高纬度", result)
        self.assertIn("Porphyry", result)

    def test_vedic_ayanamsa_nodes_and_nine_grahas(self):
        for ayanamsa in ("lahiri", "raman", "kp"):
            result = format_vedic(self.birth, datetime(2025, 1, 1, tzinfo=timezone.utc), ayanamsa)
            self.assertIn(f"恒星黄道：{'Krishnamurti (KP)' if ayanamsa == 'kp' else ayanamsa.title()}", result)
            self.assertIn("D1", result)
            self.assertIn("D9", result)
            self.assertIn("Rahu（罗睺）", result)
            self.assertIn("Ketu（计都）", result)
        with self.assertRaises(ParseError):
            format_vedic(self.birth, ayanamsa="unknown")
        self.assertIn("平均交点", format_vedic(self.birth, node="mean"))

    def test_human_design_node_and_jd_midnight_rounding(self):
        self.assertIn("真交点", format_human_design(self.birth, node="true"))
        self.assertIn("平均交点", format_human_design(self.birth, node="mean"))
        with patch("astrbot_plugin_west_meta.human_design.swe.revjul", return_value=(2024, 12, 31, 23.9999999)):
            self.assertEqual(
                _jd_to_dt_utc(0), datetime(2025, 1, 1, tzinfo=timezone.utc)
            )
        with self.assertRaises(ParseError):
            format_human_design(self.birth, node="invalid")

    def test_sidereal_modes_do_not_leak_between_calls(self):
        format_vedic(self.birth, ayanamsa="raman")
        tropical = format_natal(self.birth, zodiac="tropical")
        fagan = format_natal(self.birth, zodiac="fagan")
        self.assertNotEqual(tropical, fagan)
        true_node = dict(_all_positions(self.birth.jd_ut, swe.TRUE_NODE))["北交点"]
        mean_node = dict(_all_positions(self.birth.jd_ut, swe.MEAN_NODE))["北交点"]
        self.assertNotEqual(true_node, mean_node)


if __name__ == "__main__":
    unittest.main()
