import sys
import unittest
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parents[1]
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

from args import ParseError, parse_birth, parse_date_only, parse_when  # noqa: E402


class DateNormalizationTests(unittest.TestCase):
    def test_existing_year_first_formats_unchanged(self):
        for raw in (
            "1990-01-31 12:00 北京",
            "1990/1/31 12:00 北京",
            "1990.1.31 12:00 北京",
            "1990年1月31日 12:00 北京",
            "19900131 12:00 北京",
        ):
            with self.subTest(raw=raw):
                b = parse_birth(raw)
                self.assertEqual(b.dt_local.date().isoformat(), "1990-01-31")
                self.assertFalse(any("日期" in n for n in b.notes), b.notes)

    def test_year_first_obvious_swap_corrected_with_note(self):
        b = parse_birth("1990-31-01 12:00 北京")
        self.assertEqual(b.dt_local.date().isoformat(), "1990-01-31")
        self.assertTrue(any("纠正" in n for n in b.notes), b.notes)

    def test_day_first_with_separators_and_note(self):
        for raw in ("31/01/1990 12:00 北京", "31-01-1990 12:00 北京"):
            with self.subTest(raw=raw):
                b = parse_birth(raw)
                self.assertEqual(b.dt_local.date().isoformat(), "1990-01-31")
                self.assertTrue(
                    any("日/月" in n or "纠正" in n for n in b.notes), b.notes
                )

    def test_ambiguous_year_last_defaults_to_day_first_with_note(self):
        b = parse_birth("01/02/1990 12:00 北京")
        self.assertEqual(b.dt_local.date().isoformat(), "1990-02-01")
        self.assertTrue(any("歧义" in n and "日/月" in n for n in b.notes), b.notes)

    def test_month_first_only_interpretation_has_note(self):
        b = parse_birth("01/31/1990 12:00 北京")
        self.assertEqual(b.dt_local.date().isoformat(), "1990-01-31")
        self.assertTrue(any("月/日" in n for n in b.notes), b.notes)

    def test_out_of_range_date_raises_clear_error(self):
        for raw in (
            "32/13/1990 12:00 北京",
            "1990-13-45 12:00 北京",
            "1990-02-30 12:00 北京",
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(ParseError) as cm:
                    parse_birth(raw)
                msg = str(cm.exception)
                self.assertTrue("越界" in msg or "无效" in msg, msg)

    def test_parse_date_only_and_when_support_year_last(self):
        self.assertEqual(parse_date_only("31/01/1990").isoformat(), "1990-01-31")
        w = parse_when("01/02/1990 12:00")
        self.assertEqual(w.dt_local.date().isoformat(), "1990-02-01")


class CoordinateNormalizationTests(unittest.TestCase):
    def test_lon_lat_auto_swap_with_note(self):
        b = parse_birth("1990-01-01 12:00 116.4 39.9")
        self.assertAlmostEqual(b.lat, 39.9)
        self.assertAlmostEqual(b.lon, 116.4)
        self.assertTrue(any("经纬度" in n and "调整" in n for n in b.notes), b.notes)

    def test_lat_lon_order_preserved(self):
        b = parse_birth("1990-01-01 12:00 39.9 116.4")
        self.assertAlmostEqual(b.lat, 39.9)
        self.assertAlmostEqual(b.lon, 116.4)
        self.assertFalse(any("经纬度" in n for n in b.notes), b.notes)

    def test_explicit_kv_out_of_range_lat_not_auto_swapped(self):
        with self.assertRaises(ParseError) as cm:
            parse_birth("1990-01-01 12:00 lat=116.4 lon=39.9")
        self.assertIn("纬度", str(cm.exception))


class TimeNormalizationTests(unittest.TestCase):
    def test_chinese_ampm_with_half(self):
        b = parse_birth("1990-01-01 上午8点半 北京")
        self.assertEqual(b.dt_local.strftime("%H:%M:%S"), "08:30:00")

    def test_chinese_pm_colon_time(self):
        b = parse_birth("1990-01-01 下午3:20 北京")
        self.assertEqual(b.dt_local.strftime("%H:%M:%S"), "15:20:00")

    def test_chinese_pm_hour_only_and_noon_midnight(self):
        self.assertEqual(
            parse_birth("1990-01-01 下午3点 北京").dt_local.strftime("%H:%M"),
            "15:00",
        )
        self.assertEqual(
            parse_birth("1990-01-01 下午12点 北京").dt_local.strftime("%H:%M"),
            "12:00",
        )
        self.assertEqual(
            parse_birth("1990-01-01 上午12点 北京").dt_local.strftime("%H:%M"),
            "00:00",
        )

    def test_compact_time_still_works(self):
        b = parse_birth("1990-01-01 0830 北京")
        self.assertEqual(b.dt_local.strftime("%H:%M:%S"), "08:30:00")

    def test_iso_24h_still_works(self):
        b = parse_birth("1990-01-01 14:30:15 北京")
        self.assertEqual(b.dt_local.strftime("%H:%M:%S"), "14:30:15")

    def test_invalid_ampm_hour_raises(self):
        with self.assertRaises(ParseError):
            parse_birth("1990-01-01 下午13点 北京")


if __name__ == "__main__":
    unittest.main()
