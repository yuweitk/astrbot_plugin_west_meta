import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PLUGIN_DIR = Path(__file__).resolve().parents[1]
if str(PLUGIN_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_DIR))

import args as args_mod  # noqa: E402
from args import (  # noqa: E402
    ParseError,
    parse_birth,
    parse_date_only,
    parse_when,
    split_pair_text,
)


class TimezoneExtractionTests(unittest.TestCase):
    def test_timezone_is_removed_before_clock_extraction(self):
        expected = {
            "UTC+08:00": 8,
            "+5:30": 5.5,
            "UTC": 0,
            "GMT": 0,
            "Z": 0,
            "America/Argentina/Buenos_Aires": -3,
        }
        for zone, hours in expected.items():
            with self.subTest(zone=zone):
                b = parse_birth(f"2024-01-01 {zone} 12:00")
                self.assertEqual(b.dt_local.hour, 12)
                self.assertEqual(b.dt_local.utcoffset().total_seconds() / 3600, hours)
        self.assertEqual(parse_when("2024-01-01 12:00 UTC+08:00").dt_local.hour, 12)

    def test_invalid_timezone_fails(self):
        for zone in ("UTC+15", "GMT+14:01", "UTC+05:3", "Asia/BadCity"):
            with self.subTest(zone=zone), self.assertRaises(ParseError):
                parse_when(f"2024-01-01 12:00 {zone}")

    def test_dst_gap_and_fold_require_explicit_offset(self):
        for raw in (
            "2024-03-10 02:30 America/New_York",
            "2024-11-03 01:30 America/New_York",
        ):
            with self.subTest(raw=raw), self.assertRaises(ParseError):
                parse_when(raw)
        self.assertEqual(
            parse_when("2024-11-03 01:30 UTC-04:00")
            .dt_local.utcoffset()
            .total_seconds(),
            -14400,
        )


class InputValidationTests(unittest.TestCase):
    def test_coordinates_unknowns_and_duplicate_values_fail(self):
        with patch.object(args_mod, "_online_geocode", return_value=None):
            for raw in (
                "2024-01-01 999 999",
                "2024-01-01 39.9",
                "2024-01-01 北京 不存在的地名",
                "2024-01-01 time=12:00 time=13:00",
                "2024-01-01 custom=value",
                "2024-01-01 UTC UTC+08:00",
                "2024-01-01 12:00 13:00",
            ):
                with self.subTest(raw=raw), self.assertRaises(ParseError):
                    parse_birth(raw)

    def test_name_is_opt_in_and_explicit_name_supports_spaces(self):
        with self.assertRaises(ParseError):
            parse_birth("2024-01-01 Zhang San")
        self.assertEqual(
            parse_birth("2024-01-01 Zhang San", allow_name=True).name, "Zhang San"
        )
        self.assertEqual(parse_birth("2024-01-01 name=Zhang San").name, "Zhang San")

    def test_lunar_rejected_and_nfkc_normalized(self):
        with self.assertRaises(ParseError):
            parse_birth("农历1990年1月1日")
        b = parse_birth("２０２４－０１－０１　１２：００　UTC＋０８：００")
        self.assertEqual(
            (b.dt_local.hour, b.dt_local.utcoffset().total_seconds()), (12, 28800)
        )

    def test_noon_am_pm_and_mixed_date_pair_split(self):
        self.assertEqual(parse_birth("2024-01-01 中午11点").dt_local.hour, 11)
        self.assertEqual(parse_birth("2024-01-01 3:20 PM").dt_local.hour, 15)
        self.assertEqual(parse_birth("2024-01-01 AM 12").dt_local.hour, 0)
        self.assertEqual(
            split_pair_text("1990-01-01 12:00 北京; 31/01/1990 08:00 London"),
            ("1990-01-01 12:00 北京", "31/01/1990 08:00 London"),
        )

    def test_date_notes_optional_and_conflicts_rejected(self):
        notes = []
        self.assertEqual(
            parse_date_only("01/02/1990", notes=notes).isoformat(), "1990-02-01"
        )
        self.assertTrue(notes)
        with self.assertRaises(ParseError):
            parse_date_only("2024-01-01 2024-02-02")
        with self.assertRaises(ParseError):
            parse_birth("2024-01-01 date=2024-02-02")


if __name__ == "__main__":
    unittest.main()
