"""自然输入、全国城市与经纬度兼容回归测试。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PLUGIN_DIR = Path(__file__).resolve().parents[1]
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

import args as args_mod  # noqa: E402
from args import parse_birth  # noqa: E402


class NaturalInputTests(unittest.TestCase):
    def test_natural_dates_times_and_cities(self):
        cases = {
            "1990年1月1日12点吉安": ("1990-01-01", 12, 0, 27.117, 114.979),
            "1990年1月1日 中午12点 江西吉安": ("1990-01-01", 12, 0, 27.117, 114.979),
            "1990年1月1日 中午12点 江西省吉安市": ("1990-01-01", 12, 0, 27.117, 114.979),
            "1990年1月1日 下午3点半 吉安市 男": ("1990-01-01", 15, 30, 27.117, 114.979),
            "1990 1 1 12 吉安": ("1990-01-01", 12, 0, 27.117, 114.979),
            "19900101 1200 吉安": ("1990-01-01", 12, 0, 27.117, 114.979),
            "1990.1.1 12点 吉安": ("1990-01-01", 12, 0, 27.117, 114.979),
            "1990/1/1 12点 吉安": ("1990-01-01", 12, 0, 27.117, 114.979),
            "1990年1月1日12点 出生在江西吉安": ("1990-01-01", 12, 0, 27.117, 114.979),
            "1990年1月1日12点 吉安县": ("1990-01-01", 12, 0, 27.05, 114.9),
        }
        for raw, (d, h, mi, lat, lon) in cases.items():
            with self.subTest(raw=raw):
                b = parse_birth(raw)
                self.assertEqual(b.dt_local.date().isoformat(), d)
                self.assertEqual((b.dt_local.hour, b.dt_local.minute), (h, mi))
                self.assertAlmostEqual(b.lat, lat, places=2)
                self.assertAlmostEqual(b.lon, lon, places=2)

    def test_province_and_suffix_variants(self):
        for raw in ("江西吉安", "吉安市", "江西省吉安市", "吉安"):
            with self.subTest(raw=raw):
                b = parse_birth(f"1990年1月1日 12点 {raw}")
                self.assertAlmostEqual(b.lat, 27.117, places=2)
                self.assertAlmostEqual(b.lon, 114.979, places=2)
        b = parse_birth("1990年1月1日 12点 江西")
        self.assertAlmostEqual(b.lat, 28.68, places=1)  # 省会南昌

    def test_coordinate_formats(self):
        for raw in (
            "27.1 114.9",
            "27.1,114.9",
            "27.1N 114.9E",
            "N27.1 E114.9",
            "北纬27.1 东经114.9",
            "经度114.9 纬度27.1",
            "114.9 27.1",
            "坐标 27.1 114.9",
        ):
            with self.subTest(raw=raw):
                b = parse_birth(f"1990年1月1日 12点 {raw}")
                self.assertAlmostEqual(b.lat, 27.1, places=2)
                self.assertAlmostEqual(b.lon, 114.9, places=2)

    def test_unknown_city_uses_online_fallback_and_can_fail_cleanly(self):
        with patch.object(
            args_mod, "_online_geocode", return_value=("测试城", 30.0, 110.0, "Asia/Shanghai")
        ):
            b = parse_birth("1990年1月1日 12点 测试城")
            self.assertEqual((b.lat, b.lon), (30.0, 110.0))
        with patch.object(args_mod, "_online_geocode", return_value=None):
            with self.assertRaises(Exception):
                parse_birth("1990年1月1日 12点 不存在的地名")

    def test_subtown_falls_back_to_parent_city(self):
        with patch.object(args_mod, "_online_geocode", return_value=None):
            b = parse_birth("1990年1月1日 12点 吉安永和镇")
            self.assertAlmostEqual(b.lat, 27.117, places=2)
            self.assertTrue(any("永和镇" in n for n in b.notes), b.notes)


if __name__ == "__main__":
    unittest.main()
