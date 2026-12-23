"""用 calc_chart 的黄经绘制自含 SVG。不读出生资料，也不调用星历。"""

from __future__ import annotations

from math import ceil, cos, isfinite, radians, sin

from .astro import MAJOR_ASPECTS, PLANET_DEFS, SIGNS, find_aspects, fmt_deg

_C = 380
_GOLD = "#ffda91"
_BLUE = "#87d4ff"
_WHITE = "#edf5ff"
_NAMES = {key: name for key, name, _, _ in PLANET_DEFS}
_ASPECTS = {
    "合": (_GOLD, ""),
    "六合": ("#67decc", "4 4"),
    "刑": ("#ffac79", "8 4"),
    "拱": ("#64afff", ""),
    "冲": ("#ff829c", ""),
}

# 从白羊到双鱼。直接画符号，避免手机字体缺字或把黄道符号转成彩色 emoji。
_GLYPHS = (
    "M0 12V-1C0-17-17-14-10-2M0-1C0-17 17-14 10-2",
    "M-12-11Q-9-4 0-4T12-11M0-4a8 8 0 1 0 .01 0",
    "M-10-11Q0-7 10-11M-10 11Q0 7 10 11M-6-9V9M6-9V9",
    "M11-8Q-8-15-11-4a4.5 4.5 0 1 0 1-3M-11 8Q8 15 11 4a4.5 4.5 0 1 0-1 3",
    "M-7 1a5 5 0 1 0 .01 0M-3 3C-13-15 12-17 7-2Q1 16 12 8",
    "M-12-9Q-9-12-9-6V6M-9-6Q-3-15-3-5V6M-3-6Q3-15 3-5V3Q3 10 11 11M3-2C14-12 15 6-1 11",
    "M-12 9H12M-12 4H-5a7 7 0 1 1 10 0H12",
    "M-12-9Q-9-12-9-6V7M-9-6Q-3-15-3-5V7M-3-6Q3-15 3-5V3Q3 13 12 6M7 5L12 6 11 11",
    "M-10 10L10-10H0M10-10V0M-10-2L2 10",
    "M-12-8Q-8-13-6-6L-3 6L2-8Q5-14 5-4V4Q5 11 0 12M5 3a4 4 0 1 1 0 .1",
    "M-12-2l5-5 3 5 5-5 3 5 6-5M-12 7l5-5 3 5 5-5 3 5 6-5",
    "M-8-11Q1 0-8 11M8-11Q-1 0 8 11M-11 0H11",
)


def _degree(value: float) -> float:
    value = float(value)
    if not isfinite(value):
        raise ValueError("黄经必须是有限数值")
    return (value % 360.0) % 360.0  # 极小负数取模可能舍入到 360


def _xy(angle, radius):
    # 相对上升点的角度；SVG 的 y 向下，黄经从左端逆时针增加。
    a = radians(angle)
    return _C - radius * cos(a), _C + radius * sin(a)


def _point(angle, radius):
    x, y = _xy(angle, radius)
    return f"{x:.2f},{y:.2f}"


def _circle(x, y, r, fill, stroke="none", width=1):
    return (
        f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{width}"/>'
    )


def _text(x, y, label, size, color):
    return (
        f'<text x="{x:.2f}" y="{y + 0.35 * size:.2f}" fill="{color}" '
        f'font-size="{size}" font-weight="600">{label}</text>'
    )


def _line(d, color, width=1, dash=""):
    pattern = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{pattern}/>'
    )


def _glyph(x, y, index, scale, color):
    return (
        f'<path transform="translate({x:.2f} {y:.2f}) scale({scale})" '
        f'd="{_GLYPHS[index]}" fill="none" stroke="{color}" stroke-width="2.2"/>'
    )


def _spread(angles: list[float], gap: float) -> list[float]:
    """圆周等距约束下最小化标签的位移平方和，按输入顺序返回。"""
    n = len(angles)
    if n < 2:
        return angles[:]
    order = sorted(range(n), key=angles.__getitem__)
    # 从最大空隙切开。若首尾仍相撞，换切口；最优解至少有一个非紧约束。
    gaps = [(angles[i] - angles[order[j - 1]]) % 360 for j, i in enumerate(order)]
    for cut in sorted(range(n), key=gaps.__getitem__, reverse=True):
        indices = order[cut:] + order[:cut]
        # 减去 i*gap 后只需非递减。合并相邻逆序块，整块用均值还原。
        blocks = []
        for i, idx in enumerate(indices):
            total = angles[idx] + (360 if i >= n - cut else 0) - i * gap
            count = 1
            while blocks and blocks[-1][0] > total / count:
                mean, size = blocks.pop()
                total += mean * size
                count += size
            blocks.append((total / count, count))
        if blocks[-1][0] - blocks[0][0] <= 360 - n * gap:
            result = [0.0] * n
            values = (mean for mean, size in blocks for _ in range(size))
            for i, (idx, value) in enumerate(zip(indices, values)):
                result[idx] = (value + i * gap) % 360
            return result
    raise ValueError("标签间距超出圆周容量")


def _zodiac(asc):
    yield _circle(_C, _C, 371, "#0b182d", "#926f40", 1.5)
    yield _circle(_C, _C, 365, "#102643", _GOLD, 1.5)
    yield '<g stroke-linecap="butt">'
    for i in range(0, 12, 2):
        start = 30 * i - asc
        yield _line(
            f"M{_point(start, 335)}A335 335 0 0 0 {_point(start + 30, 335)}",
            "#172f4d",
            58,
        )
    yield "</g>"
    for i, name in enumerate(SIGNS):
        start = 30 * i - asc
        yield _line(f"M{_point(start, 290)}L{_point(start, 365)}", "#b19767", 1.5)
        # 沿切线排成一对，但符号和中文自身始终正立。
        mid = start + 15
        dx, dy = sin(radians(mid)), cos(radians(mid))
        direction = 1 if (dx if abs(dx) > abs(dy) else dy) >= 0 else -1
        yield _glyph(*_xy(mid - direction * 4.6, 335), i, 1.12, _GOLD)
        yield _text(*_xy(mid + direction * 3.3, 335), name, 22, _WHITE)
    yield _circle(_C, _C, 305, "#09172a", "#c5a469", 1.5)
    # 三种刻度各合并为一条路径。
    for step, length, color in ((1, 4, "#55708f"), (5, 8, "#9bb6cd"), (10, 13, _GOLD)):
        ticks = "".join(
            f"M{_point(a - asc, 304)}L{_point(a - asc, 304 - length)}"
            for a in range(0, 360, step)
        )
        yield _line(ticks, color, 1 if step == 1 else 1.6)


def _houses(cusps, mc):
    yield _circle(_C, _C, 289, "#142742", "#425e80")
    yield _circle(_C, _C, 257, "#0c1c33", "#425e80")
    mids = []
    for i, a in enumerate(cusps):
        b = cusps[(i + 1) % 12]
        mids.append((a + (b - a) % 360 / 2) % 360)
        yield _line(f"M{_point(a, 151)}L{_point(a, 289)}", "#557393", 1.3)
    # 整宫制等宫制下，轴线不一定与宫头重合。
    for a, color in ((0, _GOLD), (mc, _BLUE)):
        yield _line(
            f"M{_point(a + 180, 289)}L{_point(a + 180, 151)}", color, 1.5, "5 4"
        )
        yield _line(f"M{_point(a, 151)}L{_point(a, 296)}", color, 2.4)
        yield (
            f'<path d="M{_point(a, 306)}L{_point(a - 1.4, 291)}'
            f'L{_point(a + 1.4, 291)}Z" fill="{color}"/>'
        )
    for i, a in enumerate(_spread(mids, 7)):
        x, y = _xy(a, 273)
        yield _circle(x, y, 14, "#142742")
        yield _text(x, y, i + 1, 19, _GOLD)


def _aspects(planets, asc, mc):
    yield _circle(_C, _C, 151, "#071427", "#829ab3", 1.6)
    for r in (48, 96, 144):
        yield _circle(_C, _C, r, "none", "#1b3049")
    yield '<path d="M380 357L384 376 403 380 384 384 380 403 376 384 357 380 376 376Z" fill="#526078"/>'
    axes = [{"key": "asc", "lon": asc}, {"key": "mc", "lon": mc}]
    for aspect in reversed(find_aspects(planets + axes)):
        p, q = aspect["a"], aspect["b"]
        if (
            p["key"] not in _NAMES and q["key"] not in _NAMES
        ):  # 两轴之间不连线，与 format_natal 一致
            continue
        a, b = p["lon"] - asc, q["lon"] - asc
        kind = aspect["aspect"]
        color, dash = _ASPECTS[kind]
        if kind == "合":
            # 合相的弦可能短至零，向内收并在短弧中点加环。
            mid = a + ((b - a + 180) % 360 - 180) / 2
            yield _line(
                f"M{_point(a, 151)}L{_point(a, 137)}L{_point(b, 137)}L{_point(b, 151)}",
                color,
                2,
            )
            yield _circle(*_xy(mid, 137), 4, "#071427", color, 2)
        else:
            yield _line(
                f"M{_point(a, 151)}L{_point(b, 151)}",
                color,
                2.4 if aspect["orb"] < 2 else 1.6,
                dash,
            )
    for a, color in ((0, _GOLD), (mc - asc, _BLUE)):
        yield _circle(*_xy(a, 151), 6, "#071427", color, 2)


def _planets(planets, asc):
    angles = [(p["lon"] - asc) % 360 for p in planets]
    # 半径 218、间隔 20° 的弦长约 76px，足以容纳直径 70px 的标牌。
    labels = _spread(angles, 20)
    for a, b in zip(angles, labels):
        # 在标牌以内扇形展开，避免直线穿过相位盘或相邻标牌。
        delta = (b - a + 180) % 360 - 180
        steps = max(1, ceil(abs(delta) / 5))
        path = f"M{_point(a, 151)}"
        for i in range(1, steps + 1):
            path += f"L{_point(a + delta * i / steps, 151 + 31 * i / steps)}"
        yield _line(path + f"L{_point(b, 218)}", "#a3c6e3", 1.6)
    for p, a, b in zip(planets, angles, labels):
        key = p["key"]
        color = _GOLD if key in ("sun", "moon") else _BLUE
        yield _circle(*_xy(a, 151), 4.5, color, "#061021", 1.5)
        x, y = _xy(b, 218)
        yield _circle(x, y, 35, "#102844", color, 1.6)
        name = _NAMES[key]
        yield _text(x, y - 10, name, 20 if len(name) == 2 else 17, _WHITE)
        yield _glyph(x - 16, y + 12, int(p["lon"] // 30), 0.64, color)
        yield _text(x + 10, y + 12, f"{int(p['lon'] % 30):02d}°", 17, color)


def _caption(asc, mc):
    yield _text(78, 36, "本命星盘", 26, _GOLD)
    yield _line("M26 59H130", "#9d8050")
    yield _text(78, 78, "NATAL CHART", 14, "#a1bfd9")
    yield '<path d="M687 25a29 29 0 1 0 36 36 32 32 0 0 1-36-36Z" fill="#dcb671"/>'
    yield '<path d="M715 14l3 13 13 3-13 3-3 13-3-13-13-3 13-3Z" fill="#ffe6aa"/>'
    for x, label, lon, color in (
        (88, "上升 ASC", asc, _GOLD),
        (672, "中天 MC", mc, _BLUE),
    ):
        yield _text(x, 693, label, 18, color)
        yield _text(x, 725, fmt_deg(lon).replace("'", "′"), 21, _WHITE)
    yield _line("M24 763H736", "#344e6c")
    for i, (kind, angle, _) in enumerate(MAJOR_ASPECTS):
        x = 25 + i * 144
        color, dash = _ASPECTS[kind]
        yield _line(f"M{x} 790h30", color, 3, dash)
        yield _text(x + 80, 790, f"{kind} {angle:g}°", 18, _WHITE)


def natal_svg(chart: dict) -> str:
    """生成 760px 宽的内联本命盘，仅接受固定星体标识及有限黄经。"""
    asc, mc = _degree(chart["asc"]), _degree(chart["mc"])
    cusps = [(_degree(c) - asc) % 360 for c in chart["cusps"]]
    if len(cusps) != 12:
        raise ValueError("本命盘需要 12 个宫头")
    # 不插入 chart 的名称、符号、宫制等字符串，也不修改调用方数据。
    positions = {p["key"]: p["lon"] for p in chart["planets"]}
    planets = [
        {"key": k, "lon": _degree(positions[k])} for k in _NAMES if k in positions
    ]
    return "".join(
        [
            '<svg xmlns="http://www.w3.org/2000/svg" width="760" height="816" viewBox="0 0 760 816" '
            'style="display:block;max-width:100%;height:auto" role="img" aria-label="西洋本命星盘" '
            'font-family="Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" '
            'text-anchor="middle" stroke-linejoin="round" stroke-linecap="round">',
            '<rect width="760" height="816" rx="20" fill="#060e1d"/>',
            *_zodiac(asc),
            *_houses(cusps, mc - asc),
            *_aspects(planets, asc, mc),
            *_planets(planets, asc),
            *_caption(asc, mc),
            "</svg>",
        ]
    )


def pair_svg(chart_a: dict, chart_b: dict) -> str:
    """把两张本命轮盘上下叠放成一张 760x1632 的 SVG，避免文字挤压。"""

    def inner(chart: dict) -> str:
        text = natal_svg(chart)
        return text[text.find(">") + 1 : text.rfind("</svg>")]

    return "".join(
        [
            '<svg xmlns="http://www.w3.org/2000/svg" width="760" height="1632" '
            'viewBox="0 0 760 1632" style="display:block;max-width:100%;height:auto" '
            'role="img" aria-label="西洋合盘双人星盘" '
            'font-family="Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" '
            'text-anchor="middle">',
            '<rect width="760" height="1632" fill="#060e1d"/>',
            f'<g transform="translate(0 0)">{inner(chart_a)}</g>',
            f'<g transform="translate(0 816)">{inner(chart_b)}</g>',
            '<line x1="20" y1="816" x2="740" y2="816" stroke="#344e6c" stroke-width="1.5"/>',
            '<text x="12" y="44" text-anchor="start" fill="#ffda91" font-size="26" font-weight="700">A</text>',
            '<text x="12" y="860" text-anchor="start" fill="#ffda91" font-size="26" font-weight="700">B</text>',
            "</svg>",
        ]
    )
