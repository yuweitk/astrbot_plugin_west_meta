"""人类图 BodyGraph 示意图：9 中心、36 通道、64 闸门。"""

from __future__ import annotations

import math

from .human_design import CENTER_CN, CHANNELS, GATE_CENTER

# 画布
_W, _H = 760, 1050

# 中心：名称 -> (x, y, 半径, 形状)
_CENTERS = {
    "Head": (380, 90, 48, "down"),
    "Ajna": (380, 245, 52, "up"),
    "Throat": (380, 405, 58, "square"),
    "G": (380, 575, 56, "diamond"),
    "Heart": (530, 565, 42, "triangle"),
    "Spleen": (155, 720, 52, "triangle"),
    "SolarPlexus": (605, 720, 52, "triangle"),
    "Sacral": (380, 750, 58, "square"),
    "Root": (380, 910, 58, "square"),
}

_CN_SHORT = {
    "Head": "头顶", "Ajna": "逻辑", "Throat": "喉轮", "G": "G中心",
    "Heart": "意志", "Spleen": "直觉", "SolarPlexus": "情绪",
    "Sacral": "荐骨", "Root": "根部",
}


def _center_point(center: str) -> tuple[float, float]:
    x, y, _, _ = _CENTERS[center]
    return x, y


def _gate_positions() -> dict[int, tuple[float, float]]:
    partners: dict[int, list[int]] = {g: [] for g in GATE_CENTER}
    for a, b in CHANNELS:
        partners[a].append(b)
        partners[b].append(a)
    by_center: dict[str, list[int]] = {c: [] for c in _CENTERS}
    for g, c in GATE_CENTER.items():
        by_center[c].append(g)

    positions: dict[int, tuple[float, float]] = {}
    for c, gates in by_center.items():
        cx, cy, radius, _ = _CENTERS[c]
        gates.sort()
        # 先算每扇门朝向其通道伙伴中心的方向。
        angles = []
        for g in gates:
            dx = dy = 0.0
            for p in partners[g]:
                px, py = _center_point(GATE_CENTER[p])
                dx += px - cx
                dy += py - cy
            if abs(dx) + abs(dy) < 1e-6:
                dx, dy = 0.0, -1.0
            angles.append(math.atan2(dy, dx))
        # 按朝向排序后沿中心外围均匀分布，避免同中心闸门挤在一起。
        order = sorted(range(len(gates)), key=lambda i: angles[i])
        mean_angle = math.atan2(
            sum(math.sin(a) for a in angles), sum(math.cos(a) for a in angles)
        )
        step = 2 * math.pi / len(gates)
        r = radius + 30
        for rank, idx in enumerate(order):
            g = gates[idx]
            a = mean_angle + (rank - (len(order) - 1) / 2) * step
            positions[g] = (cx + math.cos(a) * r, cy + math.sin(a) * r)
    return positions


def _center_path(shape: str, x: float, y: float, r: float) -> str:
    if shape == "square":
        return f"M{x-r:.1f} {y-r*0.82:.1f}H{x+r:.1f}V{y+r*0.82:.1f}H{x-r:.1f}Z"
    if shape == "diamond":
        return f"M{x:.1f} {y-r:.1f}L{x+r*0.86:.1f} {y:.1f}L{x:.1f} {y+r:.1f}L{x-r*0.86:.1f} {y:.1f}Z"
    if shape == "down":
        return f"M{x-r:.1f} {y-r*0.55:.1f}H{x+r:.1f}L{x:.1f} {y+r*0.72:.1f}Z"
    return f"M{x:.1f} {y-r:.1f}L{x+r:.1f} {y+r*0.78:.1f}H{x-r:.1f}Z"


def bodygraph_svg(hd: dict) -> str:
    """根据 compute_human_design 的结果绘制 BodyGraph。"""
    positions = _gate_positions()
    defined_channels = {tuple(sorted(c)) for c in hd.get("channels", [])}
    defined_centers = set(hd.get("defined_centers", []))
    activated: dict[int, str] = {}
    for phase, color in (("personality", "#ffd67e"), ("design", "#7fd4ff")):
        for gate, _line in hd.get(phase, {}).values():
            activated.setdefault(int(gate), color)

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="760" height="1050" '
        'viewBox="0 0 760 1050" style="display:block;max-width:100%;height:auto" '
        'role="img" aria-label="人类图 BodyGraph" '
        'font-family="Arial, PingFang SC, Microsoft YaHei, Noto Sans CJK SC, sans-serif" '
        'text-anchor="middle">',
        '<rect width="760" height="1050" fill="#071528"/>',
    ]

    # 通道
    for a, b in CHANNELS:
        x1, y1 = positions[a]
        x2, y2 = positions[b]
        is_def = tuple(sorted((a, b))) in defined_channels
        color = "#ffd67e" if is_def else "#2c4766"
        width = 4 if is_def else 1.6
        dash = "" if is_def else ' stroke-dasharray="5 5"'
        parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{color}" stroke-width="{width}"{dash}/>'
        )

    # 中心
    for c, (x, y, r, shape) in _CENTERS.items():
        is_def = c in defined_centers
        fill = "#1f4f79" if is_def else "#0c2038"
        stroke = "#ffd67e" if is_def else "#3c5a7a"
        parts.append(
            f'<path d="{_center_path(shape, x, y, r)}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{2.4 if is_def else 1.6}"/>'
        )
        parts.append(
            f'<text x="{x:.1f}" y="{y + 4:.1f}" fill="{"#eaf4ff" if is_def else "#7f9ab5"}" '
            f'font-size="15" font-weight="600">{_CN_SHORT[c]}</text>'
        )

    # 闸门
    for g, (x, y) in positions.items():
        color = activated.get(g, "#5b7695")
        r = 11
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#071528" '
            f'stroke="{color}" stroke-width="{"2" if g in activated else "1.2"}"/>'
        )
        parts.append(
            f'<text x="{x:.1f}" y="{y + 4:.1f}" fill="{color}" '
            f'font-size="10" font-weight="600">{g}</text>'
        )

    # 图例
    parts.extend([
        '<text x="36" y="1026" fill="#ffd67e" font-size="13" text-anchor="start">● 已定义通道</text>',
        '<text x="196" y="1026" fill="#7fd4ff" font-size="13" text-anchor="start">● 已激活闸门</text>',
        '<text x="356" y="1026" fill="#5b7695" font-size="13" text-anchor="start">● 未激活</text>',
        "</svg>",
    ])
    return "".join(parts)
