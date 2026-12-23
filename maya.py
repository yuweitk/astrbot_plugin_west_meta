"""传统玛雅历与 Dreamspell 13 月亮历计算（仅计算，不做解读）。

默认采用 Dreamspell 计数（公历 2012-12-21 = Kin 207），与 13 月亮历一致，
不计入闰年 2 月 29 日（2 月 29 日为 0.0 Hunab Ku，无 Kin）。
"""

from __future__ import annotations

import calendar
from datetime import date

SEALS = [
    ("红龙", "Red Dragon", "Imix"),
    ("白风", "White Wind", "Ik'"),
    ("蓝夜", "Blue Night", "Ak'bal"),
    ("黄种子", "Yellow Seed", "K'an"),
    ("红蛇", "Red Serpent", "Chikchan"),
    ("白世界桥", "White World-Bridger", "Kimi"),
    ("蓝手", "Blue Hand", "Manik'"),
    ("黄星星", "Yellow Star", "Lamat"),
    ("红月", "Red Moon", "Muluk"),
    ("白狗", "White Dog", "Ok"),
    ("蓝猴", "Blue Monkey", "Chuwen"),
    ("黄人", "Yellow Human", "Eb"),
    ("红天行者", "Red Skywalker", "Ben"),
    ("白巫师", "White Wizard", "Ix"),
    ("蓝鹰", "Blue Eagle", "Men"),
    ("黄战士", "Yellow Warrior", "Kib"),
    ("红地球", "Red Earth", "Kaban"),
    ("白镜子", "White Mirror", "Etznab"),
    ("蓝风暴", "Blue Storm", "Kawak"),
    ("黄太阳", "Yellow Sun", "Ajaw"),
]

TONES = [
    ("磁性", "Magnetic"),
    ("月亮", "Lunar"),
    ("电力", "Electric"),
    ("自我存在", "Self-Existing"),
    ("超频", "Overtone"),
    ("韵律", "Rhythmic"),
    ("共振", "Resonant"),
    ("银河", "Galactic"),
    ("太阳", "Solar"),
    ("行星", "Planetary"),
    ("光谱", "Spectral"),
    ("水晶", "Crystal"),
    ("宇宙", "Cosmic"),
]

CASTLES = [
    "红东方转折城堡（Kins 1-52）",
    "白北方跨越城堡（Kins 53-104）",
    "蓝西方燃烧城堡（Kins 105-156）",
    "黄南方给予城堡（Kins 157-208）",
    "绿中央魔法城堡（Kins 209-260）",
]

GUIDE_OFFSETS = {
    1: 0,
    2: 12,
    3: 4,
    4: 16,
    5: 8,
    6: 0,
    7: 12,
    8: 4,
    9: 16,
    10: 8,
    11: 0,
    12: 12,
    13: 4,
}

ANCHOR = date(2012, 12, 21)
ANCHOR_KIN = 207


def _is_leap(year: int) -> bool:
    return calendar.isleap(year)


def _days_between_excluding_feb29(start: date, end: date) -> int:
    """计算 start -> end 的天数差（end 晚于 start 为正），不计入 2 月 29 日。"""
    if end >= start:
        total = (end - start).days
        for y in range(start.year, end.year + 1):
            if _is_leap(y):
                feb29 = date(y, 2, 29)
                if start < feb29 <= end:
                    total -= 1
        return total
    total = (start - end).days
    for y in range(end.year, start.year + 1):
        if _is_leap(y):
            feb29 = date(y, 2, 29)
            if end < feb29 <= start:
                total -= 1
    return -total


def kin_from_date(d: date) -> int:
    days = _days_between_excluding_feb29(ANCHOR, d)
    return ((ANCHOR_KIN - 1 + days) % 260) + 1


def kin_from_seal_tone(seal_i: int, tone: int) -> int:
    """由 0-based 印记序号与 1-based 音调求 Kin。"""
    seal_i %= 20
    tone = ((tone - 1) % 13) + 1
    # k = seal_i + 1 + 20*m，且 k ≡ tone (mod 13)
    # 20 ≡ 7 (mod 13), inv(7)=2
    m = (2 * (tone - seal_i - 1)) % 13
    return seal_i + 1 + 20 * m


def decode_kin(kin: int) -> dict[str, object]:
    kin = ((kin - 1) % 260) + 1
    seal_i = (kin - 1) % 20
    tone = ((kin - 1) % 13) + 1
    seal_cn, seal_en, seal_maya = SEALS[seal_i]
    tone_cn, tone_en = TONES[tone - 1]

    analog_seal = (17 - seal_i) % 20
    antipode_seal = (seal_i + 10) % 20
    occult_kin = 261 - kin
    guide_seal = (seal_i + GUIDE_OFFSETS[tone]) % 20

    wave_num = (kin - 1) // 13 + 1
    wave_kin = (wave_num - 1) * 13 + 1
    wave_seal_i = (wave_kin - 1) % 20
    wave_day = (kin - 1) % 13 + 1
    castle_i = (kin - 1) // 52
    castle = CASTLES[min(castle_i, 4)]

    return {
        "kin": kin,
        "seal_i": seal_i,
        "seal_cn": seal_cn,
        "seal_en": seal_en,
        "seal_maya": seal_maya,
        "tone": tone,
        "tone_cn": tone_cn,
        "tone_en": tone_en,
        "analog_kin": kin_from_seal_tone(analog_seal, tone),
        "analog_seal": SEALS[analog_seal],
        "antipode_kin": kin_from_seal_tone(antipode_seal, tone),
        "antipode_seal": SEALS[antipode_seal],
        "occult_kin": occult_kin,
        "guide_kin": kin_from_seal_tone(guide_seal, tone),
        "wavespell_num": wave_num,
        "wavespell_seal": SEALS[wave_seal_i],
        "wavespell_day": wave_day,
        "castle": castle,
    }


def _kin_name(kin: int) -> str:
    d = decode_kin(kin)
    return (
        f"Kin {d['kin']} {d['seal_cn']}{d['tone_cn']}（{d['seal_en']} {d['tone_en']}）"
    )


def _format_one(d: date) -> list[str]:
    info = decode_kin(kin_from_date(d))
    lines: list[str] = []
    lines.append(f"公历：{d.strftime('%Y-%m-%d')}")
    lines.append(f"Kin：{info['kin']}")
    lines.append(
        f"主印记：{info['seal_cn']}（{info['seal_en']} / {info['seal_maya']}）"
    )
    lines.append(f"银河音调：{info['tone']} {info['tone_cn']}（{info['tone_en']}）")
    lines.append(
        f"波符：{info['wavespell_seal'][0]}波符 第{info['wavespell_day']}天/13"
        f"（共20个波符，第{info['wavespell_num']}个）"
    )
    lines.append(f"城堡：{info['castle']}")
    lines.append(f"支持印记（Analog）：{_kin_name(info['analog_kin'])}")
    lines.append(f"挑战印记（Antipode）：{_kin_name(info['antipode_kin'])}")
    lines.append(f"隐藏印记（Occult）：{_kin_name(info['occult_kin'])}")
    lines.append(f"引导印记（Guide）：{_kin_name(info['guide_kin'])}")
    return lines


GMT_CORRELATIONS = {"gmt283": 584283, "gmt285": 584285}
HAAB_MONTHS = (
    "Pop",
    "Wo'",
    "Sip",
    "Sotz'",
    "Sek",
    "Xul",
    "Yaxk'in",
    "Mol",
    "Ch'en",
    "Yax",
    "Sak'",
    "Keh",
    "Mak",
    "K'ank'in",
    "Muwan'",
    "Pax",
    "K'ayab",
    "Kumk'u",
    "Wayeb'",
)


def _format_traditional(d: date, correlation: int) -> str:
    # 公历 0001-01-01（ordinal 1）对应 JDN 1721426，传统历连续计日，含闰日。
    days = d.toordinal() + 1721425 - correlation
    baktun, remainder = divmod(days, 144000)
    katun, remainder = divmod(remainder, 7200)
    tun, remainder = divmod(remainder, 360)
    uinal, kin = divmod(remainder, 20)

    # 长纪历零日为 4 Ajaw、8 Kumk'u（Haab 第 17 个月，月份从 0 数）。
    number = (days + 3) % 13 + 1
    sign = SEALS[(days + 19) % 20][2]
    month, day = divmod((days + 17 * 20 + 8) % 365, 20)
    return "\n".join(
        [
            f"【传统玛雅历（GMT {correlation}）】",
            "",
            f"公历：{d.isoformat()}",
            f"长纪历：{baktun}.{katun}.{tun}.{uinal}.{kin}",
            f"Tzolkin：{number} {sign}",
            f"Haab：{day} {HAAB_MONTHS[month]}",
        ]
    )


def format_maya(d: date, system: str = "dreamspell") -> str:
    if system != "dreamspell":
        if system not in GMT_CORRELATIONS:
            raise ValueError("玛雅历体系须为 dreamspell、gmt283 或 gmt285")
        return _format_traditional(d, GMT_CORRELATIONS[system])

    lines = ["【玛雅卓金历（Dreamspell 13月亮历）】", ""]
    if d.month == 2 and d.day == 29:
        lines.append(
            "提示：Dreamspell 不计入 2 月 29 日（0.0 Hunab Ku 无 Kin），"
            "以下给出前一日与后一日两种对应："
        )
        lines.append("")
        prev_day = date(d.year, 2, 28)
        next_day = date(d.year, 3, 1)
        lines.append("— 按 2 月 28 日 —")
        lines.extend(_format_one(prev_day))
        lines.append("")
        lines.append("— 按 3 月 1 日 —")
        lines.extend(_format_one(next_day))
    else:
        lines.extend(_format_one(d))
    lines.append("")
    lines.append(
        "注：采用 Dreamspell 计数（2012-12-21 = Kin 207，跳过 2 月 29 日），仅计算不解读。"
    )
    return "\n".join(lines)
