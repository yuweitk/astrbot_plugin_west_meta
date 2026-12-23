"""人类图（Human Design）基础计算。

基于 pyswisseph 真实星历：
- Personality：出生时刻的行星位置
- Design：太阳相对出生太阳倒退 88° 的时刻
- 使用标准 Rave Mandala 闸门顺序（Gate 41 起于水瓶座 2°00'，每闸门 5.625°）
- 标准 36 通道 / 9 中心映射
仅输出类型、策略、权威、角色、定义、中心、通道、闸门/爻线，不做解读。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import swisseph as swe

from .args import BirthData, ParseError
from .astro import NODES, calc_position, option

GATE_SPAN = 360.0 / 64.0  # 5.625°
LINE_SPAN = GATE_SPAN / 6.0  # 0.9375°
WHEEL_START = 302.0  # 水瓶座 2°00' = 302°

# 从 Gate 41 开始、按黄道顺序排列的 64 闸门
GATE_ORDER = [
    41, 19, 13, 49, 30, 55, 37, 63, 22, 36, 25, 17, 21, 51, 42, 3,
    27, 24, 2, 23, 8, 20, 16, 35, 45, 12, 15, 52, 39, 53, 62, 56,
    31, 33, 7, 4, 29, 59, 40, 64, 47, 6, 46, 18, 48, 57, 32, 50,
    28, 44, 1, 43, 14, 34, 9, 5, 26, 11, 10, 58, 38, 54, 61, 60,
]

# 36 条标准通道
CHANNELS = [
    (1, 8), (2, 14), (3, 60), (4, 63), (5, 15), (6, 59), (7, 31),
    (9, 52), (10, 20), (10, 34), (10, 57), (11, 56), (12, 22),
    (13, 33), (16, 48), (17, 62), (18, 58), (19, 49), (20, 34),
    (20, 57), (21, 45), (23, 43), (24, 61), (25, 51), (26, 44),
    (27, 50), (28, 38), (29, 46), (30, 41), (32, 54), (34, 57),
    (35, 36), (37, 40), (39, 55), (42, 53), (47, 64),
]

# 每个闸门所属中心
GATE_CENTER: dict[int, str] = {}
_CENTER_GATES = {
    "Head": [64, 61, 63],
    "Ajna": [47, 24, 4, 17, 43, 11],
    "Throat": [62, 23, 56, 35, 12, 45, 33, 8, 31, 20, 16],
    "G": [1, 13, 25, 46, 2, 15, 10, 7],
    "Heart": [21, 40, 26, 51],
    "Spleen": [48, 57, 44, 50, 32, 28, 18],
    "Sacral": [5, 14, 29, 59, 9, 3, 42, 27, 34],
    "SolarPlexus": [36, 22, 37, 6, 49, 55, 30],
    "Root": [53, 60, 52, 19, 39, 41, 58, 38, 54],
}
for _center, _gates in _CENTER_GATES.items():
    for _g in _gates:
        GATE_CENTER[_g] = _center

CENTER_CN = {
    "Head": "头顶中心",
    "Ajna": "逻辑中心",
    "Throat": "喉轮",
    "G": "G中心",
    "Heart": "意志中心",
    "Spleen": "直觉中心",
    "Sacral": "荐骨中心",
    "SolarPlexus": "情绪中心",
    "Root": "根部中心",
}

# 人类图行星激活点（含地球、南北交点）
_HD_POINTS = [
    ("太阳", swe.SUN, 0.0),
    ("地球", None, 180.0),
    ("月亮", swe.MOON, 0.0),
    ("北交点", swe.TRUE_NODE, 0.0),
    ("南交点", None, 180.0),
    ("水星", swe.MERCURY, 0.0),
    ("金星", swe.VENUS, 0.0),
    ("火星", swe.MARS, 0.0),
    ("木星", swe.JUPITER, 0.0),
    ("土星", swe.SATURN, 0.0),
    ("天王星", swe.URANUS, 0.0),
    ("海王星", swe.NEPTUNE, 0.0),
    ("冥王星", swe.PLUTO, 0.0),
]


def _planet_lon(
    jd_ut: float, code: int, notes: set[str] | None = None
) -> float:
    return calc_position(jd_ut, code, notes=notes)[0]


def _all_positions(
    jd_ut: float,
    node_code: int = swe.TRUE_NODE,
    notes: set[str] | None = None,
) -> list[tuple[str, float]]:
    sun_lon = _planet_lon(jd_ut, swe.SUN, notes)
    node_lon = _planet_lon(jd_ut, node_code, notes)
    result: list[tuple[str, float]] = []
    for name, code, offset in _HD_POINTS:
        if name == "地球":
            lon = (sun_lon + 180.0) % 360.0
        elif name == "北交点":
            lon = node_lon
        elif name == "南交点":
            lon = (node_lon + 180.0) % 360.0
        elif code is None:
            lon = (sun_lon + offset) % 360.0
        else:
            lon = (_planet_lon(jd_ut, code, notes) + offset) % 360.0
        result.append((name, lon))
    return result


def gate_line(lon: float) -> tuple[int, int]:
    """把黄道经度转换为 (闸门, 爻线)。"""
    offset = (lon - WHEEL_START) % 360.0
    idx = int(offset / GATE_SPAN) % 64
    within = offset - idx * GATE_SPAN
    line = int(within / LINE_SPAN) + 1
    line = max(1, min(6, line))
    return GATE_ORDER[idx], line


def find_design_jd(birth_jd: float, notes: set[str] | None = None) -> float:
    """寻找出生前太阳相对出生太阳倒退 88° 的时刻（UT JD）。"""
    birth_sun = _planet_lon(birth_jd, swe.SUN, notes)
    target = (birth_sun - 88.0) % 360.0

    def f(jd: float) -> float:
        diff = (_planet_lon(jd, swe.SUN, notes) - target + 180.0) % 360.0 - 180.0
        return diff

    lo = birth_jd - 100.0
    hi = birth_jd - 78.0
    for _ in range(10):
        if f(lo) <= 0.0 <= f(hi):
            break
        lo -= 5.0
        hi += 5.0
    for _ in range(70):
        mid = (lo + hi) / 2.0
        if f(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def _jd_to_dt_utc(jd_ut: float) -> datetime:
    year, month, day, hour = swe.revjul(jd_ut)
    h = int(hour)
    minute_f = (hour - h) * 60.0
    minute = int(minute_f)
    second = int(round((minute_f - minute) * 60.0))
    if second >= 60:
        second = 0
        minute += 1
    if minute >= 60:
        minute = 0
        h += 1
    base = datetime(year, month, day, tzinfo=timezone.utc)
    return base + timedelta(hours=h, minutes=minute, seconds=second)


def _activations(
    jd_ut: float, node_code: int = swe.TRUE_NODE, notes: set[str] | None = None
) -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    for name, lon in _all_positions(jd_ut, node_code, notes):
        out[name] = gate_line(lon)
    return out


def _fmt_activation(name: str, gl: tuple[int, int]) -> str:
    return f"{name} {gl[0]}.{gl[1]}"


def compute_human_design(bd: BirthData, node: str = "true") -> dict[str, Any]:
    node = option(node, NODES, "node")
    node_code = NODES[node][1]
    notes: set[str] = set()
    design_jd = find_design_jd(bd.jd_ut, notes)
    personality = _activations(bd.jd_ut, node_code, notes)
    design = _activations(design_jd, node_code, notes)

    all_gates: set[int] = set()
    for gl in list(personality.values()) + list(design.values()):
        all_gates.add(gl[0])

    defined_channels: list[tuple[int, int]] = []
    for g1, g2 in CHANNELS:
        if g1 in all_gates and g2 in all_gates:
            defined_channels.append((g1, g2))

    defined_centers: set[str] = set()
    for g1, g2 in defined_channels:
        defined_centers.add(GATE_CENTER[g1])
        defined_centers.add(GATE_CENTER[g2])

    # 连通分量（定义中心分组）
    adj: dict[str, set[str]] = {c: set() for c in defined_centers}
    for g1, g2 in defined_channels:
        c1, c2 = GATE_CENTER[g1], GATE_CENTER[g2]
        if c1 != c2:
            adj[c1].add(c2)
            adj[c2].add(c1)
    components: list[set[str]] = []
    seen: set[str] = set()
    for c in defined_centers:
        if c in seen:
            continue
        stack = [c]
        comp: set[str] = set()
        while stack:
            x = stack.pop()
            if x in seen:
                continue
            seen.add(x)
            comp.add(x)
            stack.extend(adj[x] - seen)
        components.append(comp)

    # 类型
    motors = {"Sacral", "Root", "SolarPlexus", "Heart"}
    throat_comp = next((c for c in components if "Throat" in c), None)
    if not defined_centers:
        hd_type = "Reflector"
    elif "Sacral" in defined_centers:
        if throat_comp and (throat_comp & motors):
            hd_type = "Manifesting Generator"
        else:
            hd_type = "Generator"
    else:
        if throat_comp and (throat_comp & motors):
            hd_type = "Manifestor"
        else:
            hd_type = "Projector"

    strategy_map = {
        "Manifestor": "Inform（告知）",
        "Generator": "Wait to Respond（等待回应）",
        "Manifesting Generator": "Respond then Inform（回应后告知）",
        "Projector": "Wait for Invitation（等待邀请）",
        "Reflector": "Wait a Lunar Cycle（等待月周期）",
    }
    type_cn = {
        "Manifestor": "显示者",
        "Generator": "生产者",
        "Manifesting Generator": "显示生产者",
        "Projector": "投射者",
        "Reflector": "反映者",
    }

    # 权威
    if "SolarPlexus" in defined_centers:
        authority = "Emotional（情绪权威）"
    elif "Sacral" in defined_centers:
        authority = "Sacral（荐骨权威）"
    elif "Spleen" in defined_centers:
        authority = "Splenic（直觉权威）"
    elif "Heart" in defined_centers:
        authority = "Ego（意志权威）"
    elif "G" in defined_centers:
        authority = "Self-Projected（自我投射权威）"
    elif any(c in defined_centers for c in ("Head", "Ajna", "Throat")):
        authority = "Mental（心智权威）"
    else:
        authority = "Lunar（月周期权威）"

    profile = f"{personality['太阳'][1]}/{design['太阳'][1]}"

    comp_count = len(components)
    definition_map = {
        0: "None（无定义）",
        1: "Single（一分人）",
        2: "Split（二分人）",
        3: "Triple Split（三分人）",
        4: "Quadruple Split（四分人）",
    }
    definition = definition_map.get(comp_count, f"{comp_count} Split")

    design_dt_utc = _jd_to_dt_utc(design_jd)
    design_dt_local = design_dt_utc.astimezone(bd.dt_local.tzinfo)

    return {
        "type": hd_type,
        "type_cn": type_cn[hd_type],
        "strategy": strategy_map[hd_type],
        "authority": authority,
        "profile": profile,
        "definition": definition,
        "defined_centers": sorted(defined_centers),
        "undefined_centers": [
            c for c in CENTER_CN.keys() if c not in defined_centers
        ],
        "channels": sorted(defined_channels),
        "personality": personality,
        "design": design,
        "design_dt_local": design_dt_local,
        "design_jd": design_jd,
        "notes": sorted(notes),
    }


def format_human_design_ex(bd: BirthData, node: str = "true") -> tuple[str, dict]:
    node = option(node, NODES, "node")
    hd = compute_human_design(bd, node)
    lines: list[str] = [
        f"【人类图（Human Design）｜回归黄道｜{NODES[node][0]}】"
    ]
    lines.append(
        f"出生：{bd.dt_local.strftime('%Y-%m-%d %H:%M')}（{bd.tz_label}）"
        + (f"（{bd.city}）" if bd.city else "")
    )
    if bd.name:
        lines.append(f"姓名：{bd.name}")
    lines.append(
        "设计时刻："
        f"{hd['design_dt_local'].strftime('%Y-%m-%d %H:%M')}"
        f"（{bd.tz_label}，太阳弧 -88°）"
    )
    for note in bd.notes:
        lines.append(f"提示：{note}")
    lines.extend(hd["notes"])
    lines.append("")
    lines.append(f"类型 Type：{hd['type']}（{hd['type_cn']}）")
    lines.append(f"策略 Strategy：{hd['strategy']}")
    lines.append(f"内在权威 Authority：{hd['authority']}")
    lines.append(f"人生角色 Profile：{hd['profile']}")
    lines.append(f"定义 Definition：{hd['definition']}")

    if hd["defined_centers"]:
        centers_txt = "、".join(
            f"{CENTER_CN[c]}({c})" for c in hd["defined_centers"]
        )
    else:
        centers_txt = "无"
    lines.append(f"定义中心：{centers_txt}")
    undefined_txt = "、".join(
        f"{CENTER_CN[c]}({c})" for c in hd["undefined_centers"]
    )
    lines.append(f"未定义中心：{undefined_txt or '无'}")

    if hd["channels"]:
        ch_txt = "、".join(f"{a}-{b}" for a, b in hd["channels"])
    else:
        ch_txt = "无"
    lines.append(f"通道 Channels：{ch_txt}")

    lines.append("")
    lines.append("▍人格 Personality 闸门/爻线")
    p_items = [_fmt_activation(k, v) for k, v in hd["personality"].items()]
    for i in range(0, len(p_items), 2):
        lines.append("  ".join(p_items[i : i + 2]))

    lines.append("")
    lines.append("▍设计 Design 闸门/爻线")
    d_items = [_fmt_activation(k, v) for k, v in hd["design"].items()]
    for i in range(0, len(d_items), 2):
        lines.append("  ".join(d_items[i : i + 2]))

    lines.append("")
    return "\n".join(lines), hd


def format_human_design(bd: BirthData, node: str = "true") -> str:
    return format_human_design_ex(bd, node)[0]
