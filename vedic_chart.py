"""印度占星南印度式 Rasi（D1）方盘示意图。"""

from __future__ import annotations

from .astro import SIGNS, sign_index

_CELL = 182
_PAD = 18
_SIZE = _CELL * 4 + _PAD * 2

# 南印度固定宫位布局：4x4，中间 2x2 留空。
_GRID = [
    [11, 0, 1, 2],
    [10, None, None, 3],
    [9, None, None, 4],
    [8, 7, 6, 5],
]

_SHORT = {
    "sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星",
    "jupiter": "木星", "venus": "金星", "saturn": "土星",
    "rahu": "罗睺", "ketu": "计都",
}


def rasi_svg(data: dict) -> str:
    """data: {"asc_sign": int, "planets": [{"key","lon","retro"}]}"""
    asc = int(data.get("asc_sign", 0)) % 12
    planets = data.get("planets", [])
    cells: dict[int, list[str]] = {i: [] for i in range(12)}
    for p in planets:
        sign = sign_index(p["lon"])
        deg = int(p["lon"] % 30)
        name = _SHORT.get(p.get("key", ""), p.get("name", ""))
        retro = "逆" if p.get("retro") else ""
        cells[sign].append(f"{name} {deg}°{retro}")

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_SIZE}" height="{_SIZE}" '
        f'viewBox="0 0 {_SIZE} {_SIZE}" style="display:block;max-width:100%;height:auto" '
        'role="img" aria-label="印度占星 Rasi 盘" '
        'font-family="Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif">',
        f'<rect width="{_SIZE}" height="{_SIZE}" rx="18" fill="#071528"/>',
    ]

    for r, row in enumerate(_GRID):
        for c, sign in enumerate(row):
            if sign is None:
                continue
            x = _PAD + c * _CELL
            y = _PAD + r * _CELL
            is_asc = sign == asc
            parts.append(
                f'<rect x="{x}" y="{y}" width="{_CELL}" height="{_CELL}" '
                f'fill="{"#153a5c" if is_asc else "#0c2038"}" '
                f'stroke="{"#ffd67e" if is_asc else "#3c5a7a"}" '
                f'stroke-width="{"2.2" if is_asc else "1.2"}"/>'
            )
            parts.append(
                f'<text x="{x + 12}" y="{y + 26}" fill="#ffd67e" font-size="16" '
                f'font-weight="700">{SIGNS[sign]}</text>'
            )
            if is_asc:
                parts.append(
                    f'<text x="{x + _CELL - 12}" y="{y + 26}" fill="#ffd67e" '
                    f'font-size="14" text-anchor="end" font-weight="700">ASC</text>'
                )
            lines = cells[sign]
            for i, line in enumerate(lines[:5]):
                parts.append(
                    f'<text x="{x + 12}" y="{y + 56 + i * 26}" fill="#eaf4ff" '
                    f'font-size="17">{line}</text>'
                )

    # 中央标题区
    cx = _PAD + _CELL
    cy = _PAD + _CELL
    cw = _CELL * 2
    parts.extend([
        f'<rect x="{cx}" y="{cy}" width="{cw}" height="{cw}" fill="#0a1c33" '
        f'stroke="#3c5a7a" stroke-width="1.2"/>',
        f'<text x="{cx + cw / 2}" y="{cy + 78}" fill="#ffd67e" font-size="28" '
        f'text-anchor="middle" font-weight="700">Rasi · D1</text>',
        f'<text x="{cx + cw / 2}" y="{cy + 118}" fill="#a9c4dd" font-size="16" '
        f'text-anchor="middle">南印度方盘</text>',
        f'<text x="{cx + cw / 2}" y="{cy + 164}" fill="#eaf4ff" font-size="18" '
        f'text-anchor="middle">Lagna：{SIGNS[asc]}</text>',
        "</svg>",
    ])
    return "".join(parts)
