import sys
import unittest
from copy import deepcopy
from itertools import combinations
from math import dist
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

PLUGINS = str(Path(__file__).resolve().parents[2])
if PLUGINS not in sys.path:
    sys.path.insert(0, PLUGINS)

from astrbot_plugin_west_meta import astro  # noqa: E402
from astrbot_plugin_west_meta.args import parse_birth  # noqa: E402
from astrbot_plugin_west_meta.wheel import natal_svg  # noqa: E402


class WheelTests(unittest.TestCase):
    def setUp(self):
        self.chart = astro.calc_chart(parse_birth("1990-01-01 12:00 Beijing"), hsys="W")

    def test_chart_is_read_only_and_self_contained(self):
        original = deepcopy(self.chart)
        with (
            patch.object(astro, "calc_position", side_effect=AssertionError),
            patch.object(astro, "calc_houses", side_effect=AssertionError),
        ):
            svg = natal_svg(self.chart)
        self.assertEqual(self.chart, original)
        root = ET.fromstring(svg)
        self.assertEqual(root.get("width"), "760")
        labels = set(root.itertext())
        self.assertTrue(set(astro.SIGNS) <= labels)
        self.assertTrue({str(i) for i in range(1, 13)} <= labels)
        self.assertTrue({p["name"] for p in original["planets"]} <= labels)
        self.assertNotRegex(svg, r"href|url\(|<script|<image|foreignObject")
        bad = "</text><script>alert(1)</script>"
        self.chart.update(house_system=bad, name=bad)
        self.chart["planets"][0].update(name=bad, sign=bad, symbol=bad)
        self.chart["planets"].append({"key": bad, "lon": 1})
        self.assertEqual(svg, natal_svg(self.chart))

    def test_angles_and_major_aspects(self):
        # 故意使上升与第一宫头不同，黄经 +90° 应在正下方。
        self.chart.update(asc=17, mc=287, cusps=list(range(0, 360, 30)))
        self.chart["planets"] = [
            {"key": key, "lon": 17 + offset}
            for (key, *_), offset in zip(astro.PLANET_DEFS, [0, 1, 60, 90, 120, 180])
        ]
        root = ET.fromstring(natal_svg(self.chart))
        paths = {p.get("d") for p in root.findall(".//{*}path")}
        self.assertIn("M229.00,380.00L84.00,380.00", paths)  # ASC
        self.assertIn("M380.00,229.00L380.00,84.00", paths)  # MC
        self.assertIn("M229.00,380.00L380.00,531.00", paths)  # 刑
        self.assertIn("M229.00,380.00L531.00,380.00", paths)  # 冲
        self.assertIn("M229.00,380.00L304.50,510.77", paths)  # 六合
        self.assertIn("M229.00,380.00L455.50,510.77", paths)  # 拱
        self.assertTrue(
            any(d.startswith("M229.00,380.00L243.00,380.00L") for d in paths)
        )  # 合

    def test_collision_across_zero_and_exact_conjunction(self):
        self.chart["asc"] = 0
        for step in (0, 0.1):
            for i, p in enumerate(self.chart["planets"]):
                p["lon"] = ((i - 5) * step) % 360
            root = ET.fromstring(natal_svg(self.chart))
            circles = root.findall(".//{*}circle")
            badges = [
                (float(c.get("cx")), float(c.get("cy")))
                for c in circles
                if c.get("r") == "35"
            ]
            self.assertEqual(len(badges), 10)
            self.assertGreater(min(dist(a, b) for a, b in combinations(badges, 2)), 72)
            dots = [c for c in circles if c.get("r") == "4.5"]
            self.assertEqual(len(dots), 10)
            self.assertTrue(all(abs(float(c.get("cx")) - 229) < 0.01 for c in dots))

    def test_invalid_angles(self):
        for value in (float("nan"), float("inf"), '0" onload="x'):
            with self.assertRaises(ValueError):
                natal_svg(dict(self.chart, asc=value))
        with self.assertRaises(ValueError):
            natal_svg(dict(self.chart, cusps=[0] * 11))


if __name__ == "__main__":
    unittest.main()
