"""西洋占星计算：本命盘、行运盘、合盘（仅天文历算，不做解读）。"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from threading import RLock
from typing import Any

import swisseph as swe

from .args import BirthData, ParseError, WhenData

SIGNS = [
    "白羊",
    "金牛",
    "双子",
    "巨蟹",
    "狮子",
    "处女",
    "天秤",
    "天蝎",
    "射手",
    "摩羯",
    "水瓶",
    "双鱼",
]

PLANET_DEFS = [
    ("sun", "太阳", "☉", swe.SUN),
    ("moon", "月亮", "☽", swe.MOON),
    ("mercury", "水星", "☿", swe.MERCURY),
    ("venus", "金星", "♀", swe.VENUS),
    ("mars", "火星", "♂", swe.MARS),
    ("jupiter", "木星", "♃", swe.JUPITER),
    ("saturn", "土星", "♄", swe.SATURN),
    ("uranus", "天王星", "♅", swe.URANUS),
    ("neptune", "海王星", "♆", swe.NEPTUNE),
    ("pluto", "冥王星", "♇", swe.PLUTO),
]

HOUSE_SYSTEMS = {
    "P": "Placidus",
    "K": "Koch",
    "O": "Porphyry",
    "W": "Whole Sign",
    "E": "Equal",
    "R": "Regiomontanus",
    "C": "Campanus",
}

ZODIACS = {
    "tropical": ("回归黄道", None),
    "lahiri": ("恒星黄道 Lahiri", swe.SIDM_LAHIRI),
    "fagan": ("恒星黄道 Fagan/Bradley", swe.SIDM_FAGAN_BRADLEY),
}
NODES = {
    "true": ("真交点", swe.TRUE_NODE),
    "mean": ("平均交点", swe.MEAN_NODE),
}
_SWE_LOCK = RLock()


def option(value: str, choices: dict, key: str) -> str:
    normalized = value.strip().lower() if isinstance(value, str) else ""
    if normalized not in choices:
        raise ParseError(f"不支持的 {key}：{value!r}，可选：{'、'.join(choices)}")
    return normalized


@contextmanager
def sidereal_mode(mode: int | None) -> Iterator[bool]:
    # Swiss Ephemeris has no mode getter. Set it explicitly for every
    # sidereal batch, then return to the library default (Fagan = 0).
    with _SWE_LOCK:
        swe.set_sid_mode(mode if mode is not None else swe.SIDM_FAGAN_BRADLEY)
        try:
            yield mode is not None
        finally:
            swe.set_sid_mode(swe.SIDM_FAGAN_BRADLEY)


MAJOR_ASPECTS = [
    ("合", 0.0, 8.0),
    ("六合", 60.0, 6.0),
    ("刑", 90.0, 7.0),
    ("拱", 120.0, 7.0),
    ("冲", 180.0, 8.0),
]

TRANSIT_ASPECTS = [
    ("合", 0.0, 5.0),
    ("六合", 60.0, 3.0),
    ("刑", 90.0, 4.0),
    ("拱", 120.0, 4.0),
    ("冲", 180.0, 5.0),
]

SYNASTRY_ASPECTS = [
    ("合", 0.0, 7.0),
    ("六合", 60.0, 5.0),
    ("刑", 90.0, 6.0),
    ("拱", 120.0, 6.0),
    ("冲", 180.0, 7.0),
]


def sign_index(lon: float) -> int:
    return int((lon % 360.0) // 30.0) % 12


def fmt_deg(lon: float) -> str:
    lon = lon % 360.0
    si = sign_index(lon)
    within = lon - si * 30.0
    deg = int(within)
    minute = int(round((within - deg) * 60.0))
    if minute >= 60:
        minute = 0
        deg += 1
        if deg >= 30:
            deg = 0
            si = (si + 1) % 12
    return f"{SIGNS[si]} {deg}°{minute:02d}'"


def calc_position(
    jd_ut: float, code: int, sidereal: bool = False, notes: set[str] | None = None
) -> tuple[float, float]:
    flags = swe.FLG_SWIEPH | swe.FLG_SPEED
    if sidereal:
        flags |= swe.FLG_SIDEREAL
    with _SWE_LOCK:
        xx, returned = swe.calc_ut(jd_ut, code, flags)
    if notes is not None and returned & swe.FLG_MOSEPH:
        notes.add("提示：部分或全部星体计算已回退至 Moshier 星历。")
    return float(xx[0]) % 360.0, float(xx[3])


def calc_planets(
    jd_ut: float,
    sidereal: bool = False,
    *,
    notes: set[str] | None = None,
    bodies: list[tuple[str, str, str, int]] = PLANET_DEFS,
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for key, name, symbol, code in bodies:
        lon, speed = calc_position(jd_ut, code, sidereal, notes)
        result.append(
            {
                "key": key,
                "name": name,
                "symbol": symbol,
                "lon": lon,
                "sign": SIGNS[sign_index(lon)],
                "retro": speed < 0,
                "speed": speed,
            }
        )
    return result


def calc_houses(
    jd_ut: float, lat: float, lon: float, hsys: str = "P", sidereal: bool = False
) -> dict[str, Any]:
    house_flags = swe.FLG_SIDEREAL if sidereal else 0
    requested = hsys.strip().upper() if isinstance(hsys, str) else ""
    if requested not in HOUSE_SYSTEMS:
        raise ParseError(f"不支持的宫制 hsys：{hsys!r}，可选：{'、'.join(HOUSE_SYSTEMS)}")
    used = requested
    with _SWE_LOCK:
        try:
            cusps, ascmc = swe.houses_ex(
                jd_ut, lat, lon, used.encode("ascii"), house_flags
            )
        except swe.Error:
            if requested not in ("P", "K") or not 66 <= abs(lat) <= 90:
                raise
            used = "O"
            try:
                cusps, ascmc = swe.houses_ex(jd_ut, lat, lon, b"O", house_flags)
            except swe.Error:
                used = "W"
                cusps, ascmc = swe.houses_ex(jd_ut, lat, lon, b"W", house_flags)
    return {
        "cusps": [float(c) % 360.0 for c in cusps],
        "asc": float(ascmc[0]) % 360.0,
        "mc": float(ascmc[1]) % 360.0,
        "house_system": HOUSE_SYSTEMS[used],
        "requested_house": requested,
        "house_code": used,
    }


def calc_chart(
    bd: BirthData, sidereal: bool = False, hsys: str = "P", *, notes: set[str] | None = None
) -> dict[str, Any]:
    houses = calc_houses(bd.jd_ut, bd.lat, bd.lon, hsys=hsys, sidereal=sidereal)
    chart = {"planets": calc_planets(bd.jd_ut, sidereal=sidereal, notes=notes)}
    chart.update(houses)
    return chart


def house_of(lon: float, cusps: list[float]) -> int:
    lon = lon % 360.0
    for i in range(12):
        a = cusps[i] % 360.0
        b = cusps[(i + 1) % 12] % 360.0
        if a <= b:
            if a <= lon < b:
                return i + 1
        else:
            if lon >= a or lon < b:
                return i + 1
    return 1


def angle_diff(a: float, b: float) -> float:
    d = abs((a - b) % 360.0)
    return min(d, 360.0 - d)


def find_aspects(
    points_a: list[dict[str, Any]],
    points_b: list[dict[str, Any]] | None = None,
    aspect_defs: list[tuple[str, float, float]] | None = None,
) -> list[dict[str, Any]]:
    if aspect_defs is None:
        aspect_defs = MAJOR_ASPECTS
    found: list[dict[str, Any]] = []
    if points_b is None:
        for i in range(len(points_a)):
            for j in range(i + 1, len(points_a)):
                _match_aspect(points_a[i], points_a[j], aspect_defs, found)
    else:
        for pa in points_a:
            for pb in points_b:
                _match_aspect(pa, pb, aspect_defs, found)
    found.sort(key=lambda x: x["orb"])
    return found


def _match_aspect(
    pa: dict[str, Any],
    pb: dict[str, Any],
    aspect_defs: list[tuple[str, float, float]],
    out: list[dict[str, Any]],
) -> None:
    diff = angle_diff(pa["lon"], pb["lon"])
    for name, angle, orb in aspect_defs:
        delta = abs(diff - angle)
        if delta <= orb:
            out.append({"a": pa, "b": pb, "aspect": name, "orb": delta, "diff": diff})
            return


def _birth_line(bd: BirthData) -> str:
    city = f"（{bd.city}）" if bd.city else ""
    return (
        f"{bd.dt_local.strftime('%Y-%m-%d %H:%M')}（{bd.tz_label}）"
        f"｜UTC {bd.dt_utc.strftime('%Y-%m-%d %H:%M')}{city}"
    )


def _coord_line(bd: BirthData) -> str:
    ns = "N" if bd.lat >= 0 else "S"
    ew = "E" if bd.lon >= 0 else "W"
    return f"{abs(bd.lat):.2f}°{ns}, {abs(bd.lon):.2f}°{ew}"


def _header(
    title: str, zodiac: str, notes: set[str], **charts: dict[str, Any]
) -> list[str]:
    systems = {label: c["house_system"] for label, c in charts.items()}
    if len(set(systems.values())) == 1:
        houses = next(iter(systems.values()))
    else:
        houses = "、".join(f"{label} {name}" for label, name in systems.items())
    lines = [f"【{title}｜宫制：{houses}｜{zodiac}】"]
    for label, chart in charts.items():
        requested = chart["requested_house"]
        if requested != chart["house_code"]:
            lines.append(
                f"提示：{label}在极地高纬度无法使用 {HOUSE_SYSTEMS[requested]}，"
                f"已回退至 {chart['house_system']}。"
            )
    lines.extend(sorted(notes))
    return lines


def format_natal_ex(
    bd: BirthData, hsys: str = "P", zodiac: str = "tropical"
) -> tuple[str, dict]:
    """返回（本命盘文本, 本命盘原始数据），供轮盘图复用同一份计算结果。"""
    label, mode = ZODIACS[option(zodiac, ZODIACS, "zodiac")]
    notes: set[str] = set()
    with sidereal_mode(mode) as sidereal:
        chart = calc_chart(bd, sidereal, hsys, notes=notes)
    lines = _header("西洋本命盘", label, notes, 本命=chart)
    lines.append(f"出生：{_birth_line(bd)}")
    lines.append(f"坐标：{_coord_line(bd)}")
    if bd.name:
        lines.append(f"姓名：{bd.name}")
    for note in bd.notes:
        lines.append(f"提示：{note}")
    lines.append("")
    lines.append(f"上升 ASC：{fmt_deg(chart['asc'])}")
    lines.append(f"中天 MC：{fmt_deg(chart['mc'])}")
    lines.append("")
    lines.append("▍行星")
    for p in chart["planets"]:
        retro = " 逆行" if p["retro"] else ""
        h = house_of(p["lon"], chart["cusps"])
        lines.append(f"{p['symbol']} {p['name']}  {fmt_deg(p['lon'])}  {h}宫{retro}")
    lines.append("")
    lines.append("▍宫头")
    for i in range(0, 12, 2):
        lines.append(
            f"{i + 1}宫 {fmt_deg(chart['cusps'][i])}   "
            f"{i + 2}宫 {fmt_deg(chart['cusps'][i + 1])}"
        )
    lines.append("")
    lines.append("▍主要相位")
    points = [
        {"key": p["key"], "name": p["name"], "lon": p["lon"]}
        for p in chart["planets"]
    ]
    points += [
        {"key": "asc", "name": "上升", "lon": chart["asc"]},
        {"key": "mc", "name": "中天", "lon": chart["mc"]},
    ]
    aspects = find_aspects(points, aspect_defs=MAJOR_ASPECTS)
    aspects = [
        a
        for a in aspects
        if not (
            a["a"]["key"] in ("asc", "mc") and a["b"]["key"] in ("asc", "mc")
        )
    ]
    if aspects:
        for a in aspects[:30]:
            lines.append(
                f"{a['a']['name']} {a['aspect']} {a['b']['name']}（{a['orb']:.1f}°）"
            )
        if len(aspects) > 30:
            lines.append(f"…其余 {len(aspects) - 30} 个相位已省略")
    else:
        lines.append("无主要相位")
    lines.append("")
    return "\n".join(lines), chart


def format_natal(bd: BirthData, hsys: str = "P", zodiac: str = "tropical") -> str:
    return format_natal_ex(bd, hsys=hsys, zodiac=zodiac)[0]


def format_transit_ex(
    bd: BirthData, when: WhenData, hsys: str = "P", zodiac: str = "tropical"
) -> tuple[str, dict]:
    """返回（行运盘文本, 本命盘数据），让行运卡片复用本命轮盘图。"""
    label, mode = ZODIACS[option(zodiac, ZODIACS, "zodiac")]
    notes: set[str] = set()
    with sidereal_mode(mode) as sidereal:
        natal = calc_chart(bd, sidereal, hsys, notes=notes)
        t_planets = calc_planets(when.jd_ut, sidereal, notes=notes)
    lines = _header("西洋行运盘", label, notes, 本命=natal)
    lines.append(f"本命：{_birth_line(bd)}")
    lines.append(
        f"行运：{when.dt_local.strftime('%Y-%m-%d %H:%M')}（{when.tz_label}）"
    )
    if when.time_defaulted:
        lines.append("提示：未提供行运时间，默认按 12:00 计算")
    lines.append("")
    lines.append("▍行运行星（落入本命宫位）")
    for p in t_planets:
        retro = " 逆行" if p["retro"] else ""
        h = house_of(p["lon"], natal["cusps"])
        lines.append(f"{p['symbol']} {p['name']}  {fmt_deg(p['lon'])}  本命{h}宫{retro}")
    lines.append("")
    lines.append("▍行运对本命主要相位")
    natal_points = [
        {"key": p["key"], "name": "本命" + p["name"], "lon": p["lon"]}
        for p in natal["planets"]
    ]
    natal_points += [
        {"key": "asc", "name": "本命上升", "lon": natal["asc"]},
        {"key": "mc", "name": "本命中天", "lon": natal["mc"]},
    ]
    transit_points = [
        {"key": p["key"], "name": "行运" + p["name"], "lon": p["lon"]}
        for p in t_planets
    ]
    aspects = find_aspects(
        transit_points, natal_points, aspect_defs=TRANSIT_ASPECTS
    )
    if aspects:
        for a in aspects[:35]:
            lines.append(
                f"{a['a']['name']} {a['aspect']} {a['b']['name']}（{a['orb']:.1f}°）"
            )
        if len(aspects) > 35:
            lines.append(f"…其余 {len(aspects) - 35} 个相位已省略")
    else:
        lines.append("无主要相位（容许度内）")
    lines.append("")
    return "\n".join(lines), natal


def format_transit(
    bd: BirthData, when: WhenData, hsys: str = "P", zodiac: str = "tropical"
) -> str:
    return format_transit_ex(bd, when, hsys=hsys, zodiac=zodiac)[0]


def format_synastry_ex(
    bd_a: BirthData, bd_b: BirthData, hsys: str = "P", zodiac: str = "tropical"
) -> tuple[str, dict, dict]:
    """返回（合盘文本, A 盘数据, B 盘数据），用于绘制双人轮盘。"""
    label, mode = ZODIACS[option(zodiac, ZODIACS, "zodiac")]
    notes: set[str] = set()
    with sidereal_mode(mode) as sidereal:
        ca = calc_chart(bd_a, sidereal, hsys, notes=notes)
        cb = calc_chart(bd_b, sidereal, hsys, notes=notes)
    lines = _header("西洋合盘（比较盘）", label, notes, A=ca, B=cb)
    for label, bd, chart in (("A", bd_a, ca), ("B", bd_b, cb)):
        extra = f"｜{bd.name}" if bd.name else ""
        lines.append(f"{label}：{_birth_line(bd)}{extra}")
        sun = chart["planets"][0]
        moon = chart["planets"][1]
        lines.append(
            f"  太阳 {fmt_deg(sun['lon'])}｜月亮 {fmt_deg(moon['lon'])}"
            f"｜上升 {fmt_deg(chart['asc'])}｜中天 {fmt_deg(chart['mc'])}"
        )
    for bd in (bd_a, bd_b):
        for note in bd.notes:
            lines.append(f"提示：{note}")
    lines.append("")
    lines.append("▍跨盘主要相位")
    points_a = [
        {"key": p["key"], "name": "A" + p["name"], "lon": p["lon"]}
        for p in ca["planets"]
    ] + [
        {"key": "asc", "name": "A上升", "lon": ca["asc"]},
        {"key": "mc", "name": "A中天", "lon": ca["mc"]},
    ]
    points_b = [
        {"key": p["key"], "name": "B" + p["name"], "lon": p["lon"]}
        for p in cb["planets"]
    ] + [
        {"key": "asc", "name": "B上升", "lon": cb["asc"]},
        {"key": "mc", "name": "B中天", "lon": cb["mc"]},
    ]
    aspects = find_aspects(points_a, points_b, aspect_defs=SYNASTRY_ASPECTS)
    if aspects:
        for a in aspects[:40]:
            lines.append(
                f"{a['a']['name']} {a['aspect']} {a['b']['name']}（{a['orb']:.1f}°）"
            )
        if len(aspects) > 40:
            lines.append(f"…其余 {len(aspects) - 40} 个相位已省略")
    else:
        lines.append("无主要跨盘相位（容许度内）")
    lines.append("")
    return "\n".join(lines), ca, cb


def format_synastry(
    bd_a: BirthData, bd_b: BirthData, hsys: str = "P", zodiac: str = "tropical"
) -> str:
    return format_synastry_ex(bd_a, bd_b, hsys=hsys, zodiac=zodiac)[0]
