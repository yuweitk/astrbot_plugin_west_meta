"""印度占星基础计算（pyswisseph 恒星黄道 Lahiri）。

输出：Lagna、Rasi（D1）、Nakshatra、Navamsa（D9）、Vimshottari Dasha 当前大运/小运。
仅做确定性计算，不做解读。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import swisseph as swe

from .args import BirthData
from .astro import (
    SIGNS,
    calc_planets,
    calc_houses,
    fmt_deg,
    house_of,
    sign_index,
    NODES,
    option,
    sidereal_mode,
)

NAKSHATRAS = [
    ("Ashwini", "阿什维尼", "Ketu"),
    ("Bharani", "婆罗尼", "Venus"),
    ("Krittika", "克里提卡", "Sun"),
    ("Rohini", "罗希尼", "Moon"),
    ("Mrigashira", "弥伽尸罗", "Mars"),
    ("Ardra", "阿陀罗", "Rahu"),
    ("Punarvasu", "富那婆苏", "Jupiter"),
    ("Pushya", "普沙", "Saturn"),
    ("Ashlesha", "阿湿列沙", "Mercury"),
    ("Magha", "摩伽", "Ketu"),
    ("Purva Phalguni", "布哇帕尔古尼", "Venus"),
    ("Uttara Phalguni", "北帕尔古尼", "Sun"),
    ("Hasta", "诃萨陀", "Moon"),
    ("Chitra", "质多罗", "Mars"),
    ("Swati", "娑婆提", "Rahu"),
    ("Vishakha", "毗舍佉", "Jupiter"),
    ("Anuradha", "阿奴罗陀", "Saturn"),
    ("Jyeshtha", "阇耶什陀", "Mercury"),
    ("Mula", "穆罗", "Ketu"),
    ("Purva Ashadha", "布哇阿沙陀", "Venus"),
    ("Uttara Ashadha", "北阿沙陀", "Sun"),
    ("Shravana", "室罗伐那", "Moon"),
    ("Dhanishta", "檀尼什陀", "Mars"),
    ("Shatabhisha", "舍多毗沙", "Rahu"),
    ("Purva Bhadrapada", "布哇帕陀罗", "Jupiter"),
    ("Uttara Bhadrapada", "北帕陀罗", "Saturn"),
    ("Revati", "罗伐提", "Mercury"),
]

LORD_ORDER = [
    "Ketu",
    "Venus",
    "Sun",
    "Moon",
    "Mars",
    "Rahu",
    "Jupiter",
    "Saturn",
    "Mercury",
]
LORD_CN = {
    "Ketu": "计都",
    "Venus": "金星",
    "Sun": "太阳",
    "Moon": "月亮",
    "Mars": "火星",
    "Rahu": "罗睺",
    "Jupiter": "木星",
    "Saturn": "土星",
    "Mercury": "水星",
}
LORD_YEARS = {
    "Ketu": 7,
    "Venus": 20,
    "Sun": 6,
    "Moon": 10,
    "Mars": 7,
    "Rahu": 18,
    "Jupiter": 16,
    "Saturn": 19,
    "Mercury": 17,
}
YEAR_DAYS = 365.25
NAK_SPAN = 360.0 / 27.0
PADA_SPAN = NAK_SPAN / 4.0


def nakshatra_info(lon: float) -> dict[str, Any]:
    lon = lon % 360.0
    idx = int(lon / NAK_SPAN) % 27
    within = lon - idx * NAK_SPAN
    pada = int(within / PADA_SPAN) + 1
    pada = max(1, min(4, pada))
    en, cn, lord = NAKSHATRAS[idx]
    return {
        "index": idx + 1,
        "name_en": en,
        "name_cn": cn,
        "lord": lord,
        "lord_cn": LORD_CN[lord],
        "pada": pada,
        "fraction": within / NAK_SPAN,
    }


def navamsa_sign(lon: float) -> int:
    lon = lon % 360.0
    sign = int(lon // 30.0)
    part = int((lon % 30.0) / (30.0 / 9.0))
    part = max(0, min(8, part))
    return (sign * 9 + part) % 12


def _maha_sequence(start_lord_idx: int):
    i = start_lord_idx
    while True:
        yield i, LORD_ORDER[i % 9]
        i += 1


def vimshottari_dasha(
    moon_lon: float,
    birth_utc: datetime,
    target_utc: datetime,
) -> dict[str, Any]:
    idx = int((moon_lon % 360.0) / NAK_SPAN) % 27
    nak = NAKSHATRAS[idx]
    frac = ((moon_lon % 360.0) % NAK_SPAN) / NAK_SPAN
    start_lord_idx = idx % 9
    first_lord = LORD_ORDER[start_lord_idx]
    balance_years = LORD_YEARS[first_lord] * (1.0 - frac)

    cursor = birth_utc - timedelta(
        days=frac * LORD_YEARS[first_lord] * YEAR_DAYS
    )
    current_maha = None
    current_antar = None
    for step in range(40):
        lord_idx = start_lord_idx + step
        lord = LORD_ORDER[lord_idx % 9]
        maha_days = LORD_YEARS[lord] * YEAR_DAYS
        maha_end = cursor + timedelta(days=maha_days)
        if cursor <= target_utc < maha_end:
            sub_start = cursor
            for sub_step in range(9):
                sub_lord = LORD_ORDER[(lord_idx + sub_step) % 9]
                sub_days = maha_days * LORD_YEARS[sub_lord] / 120.0
                sub_end = sub_start + timedelta(days=sub_days)
                if sub_start <= target_utc < sub_end:
                    current_antar = {
                        "lord": sub_lord,
                        "lord_cn": LORD_CN[sub_lord],
                        "start": sub_start,
                        "end": sub_end,
                    }
                    break
                sub_start = sub_end
            current_maha = {
                "lord": lord,
                "lord_cn": LORD_CN[lord],
                "start": cursor,
                "end": maha_end,
            }
            break
        cursor = maha_end
    return {
        "nakshatra_lord": nak[2],
        "nakshatra_lord_cn": LORD_CN[nak[2]],
        "balance_years": balance_years,
        "maha": current_maha,
        "antar": current_antar,
    }


def _local_date(dt_utc: datetime, bd: BirthData) -> str:
    return dt_utc.astimezone(bd.dt_local.tzinfo).strftime("%Y-%m-%d")


AYANAMSAS = {
    "lahiri": ("Lahiri", swe.SIDM_LAHIRI),
    "raman": ("Raman", swe.SIDM_RAMAN),
    "kp": ("Krishnamurti (KP)", swe.SIDM_KRISHNAMURTI),
}
VEDIC_BODIES = [
    ("sun", "太阳", "☉", swe.SUN),
    ("moon", "月亮", "☽", swe.MOON),
    ("mars", "火星", "♂", swe.MARS),
    ("mercury", "水星", "☿", swe.MERCURY),
    ("jupiter", "木星", "♃", swe.JUPITER),
    ("venus", "金星", "♀", swe.VENUS),
    ("saturn", "土星", "♄", swe.SATURN),
]


def format_vedic_ex(
    bd: BirthData,
    target_dt: datetime | None = None,
    ayanamsa: str = "lahiri",
    node: str = "true",
) -> tuple[str, dict]:
    ayanamsa = option(ayanamsa, AYANAMSAS, "ayanamsa")
    node = option(node, NODES, "node")
    if target_dt is None:
        target_dt = datetime.now(timezone.utc)
    elif target_dt.tzinfo is None:
        target_dt = target_dt.replace(tzinfo=timezone.utc)
    target_utc = target_dt.astimezone(timezone.utc)

    notes: set[str] = set()
    node_name, node_code = NODES[node]
    bodies = VEDIC_BODIES + [
        ("rahu", "Rahu（罗睺）", "☊", node_code),
        ("ketu", "Ketu（计都）", "☋", node_code),
    ]
    with sidereal_mode(AYANAMSAS[ayanamsa][1]) as sidereal:
        planets = calc_planets(bd.jd_ut, sidereal, notes=notes, bodies=bodies)
        houses = calc_houses(bd.jd_ut, bd.lat, bd.lon, "P", sidereal)
    rahu = next(p for p in planets if p["key"] == "rahu")
    ketu = next(p for p in planets if p["key"] == "ketu")
    ketu["lon"] = (rahu["lon"] + 180.0) % 360.0
    ketu["sign"] = SIGNS[sign_index(ketu["lon"])]
    asc = houses["asc"]
    asc_sign = sign_index(asc)
    asc_nak = nakshatra_info(asc)
    moon = planets[1]
    moon_nak = nakshatra_info(moon["lon"])

    lines: list[str] = [
        f"【印度占星｜恒星黄道：{AYANAMSAS[ayanamsa][0]}｜交点：{node_name}｜宫制：整宫制】"
    ]
    lines.extend(sorted(notes))
    lines.append(
        f"出生：{bd.dt_local.strftime('%Y-%m-%d %H:%M')}（{bd.tz_label}）"
        + (f"（{bd.city}）" if bd.city else "")
    )
    if bd.name:
        lines.append(f"姓名：{bd.name}")
    for note in bd.notes:
        lines.append(f"提示：{note}")
    lines.append("")
    lines.append(
        f"Lagna（上升）：{fmt_deg(asc)}｜Rasi {SIGNS[asc_sign]}｜"
        f"Navamsa {SIGNS[navamsa_sign(asc)]}"
    )
    lines.append(
        f"Lagna Nakshatra：{asc_nak['name_en']} {asc_nak['name_cn']} "
        f"第{asc_nak['pada']} Pada（主：{asc_nak['lord_cn']}）"
    )
    lines.append("")
    lines.append("▍Rasi（D1 本命盘）")
    for p in planets:
        retro = " 逆行" if p["retro"] else ""
        h = house_of(p["lon"], houses["cusps"])
        # 使用整宫制显示宫位更符合印度占星惯例
        whole_house = ((sign_index(p["lon"]) - asc_sign) % 12) + 1
        lines.append(
            f"{p['name']}  {fmt_deg(p['lon'])}  {whole_house}宫{retro}"
        )
    lines.append("")
    lines.append("▍Navamsa（D9）")
    for p in planets:
        d9 = SIGNS[navamsa_sign(p["lon"])]
        lines.append(f"{p['name']}  {d9}")
    lines.append(f"Lagna  {SIGNS[navamsa_sign(asc)]}")
    lines.append("")
    lines.append("▍Nakshatra")
    lines.append(
        f"月亮：{moon_nak['name_en']} {moon_nak['name_cn']} "
        f"第{moon_nak['pada']} Pada（主：{moon_nak['lord_cn']}）"
    )
    lines.append("")
    lines.append(
        "▍Vimshottari Dasha（截至 "
        f"{target_utc.astimezone(bd.dt_local.tzinfo).strftime('%Y-%m-%d')}）"
    )
    dasha = vimshottari_dasha(moon["lon"], bd.dt_utc, target_utc)
    lines.append(
        f"出生时大运主：{dasha['nakshatra_lord_cn']}"
        f"，余额 {dasha['balance_years']:.2f} 年"
    )
    if dasha["maha"]:
        m = dasha["maha"]
        lines.append(
            f"当前大运 Mahadasha：{m['lord_cn']}（{m['lord']}）"
            f" {_local_date(m['start'], bd)} ～ {_local_date(m['end'], bd)}"
        )
    if dasha["antar"]:
        a = dasha["antar"]
        lines.append(
            f"当前小运 Antardasha：{a['lord_cn']}（{a['lord']}）"
            f" {_local_date(a['start'], bd)} ～ {_local_date(a['end'], bd)}"
        )
    lines.append("")
    return "\n".join(lines), {"asc_sign": asc_sign, "planets": planets}


def format_vedic(
    bd: BirthData,
    target_dt: datetime | None = None,
    ayanamsa: str = "lahiri",
    node: str = "true",
) -> str:
    return format_vedic_ex(bd, target_dt=target_dt, ayanamsa=ayanamsa, node=node)[0]
