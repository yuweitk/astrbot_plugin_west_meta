"""雷诺曼 36 张抽牌（仅展示牌名、位置、正逆，不做解读）。"""

from __future__ import annotations

import random

CARDS = [
    (1, "骑士", "Rider"),
    (2, "三叶草", "Clover"),
    (3, "船", "Ship"),
    (4, "房子", "House"),
    (5, "树", "Tree"),
    (6, "云", "Clouds"),
    (7, "蛇", "Snake"),
    (8, "棺材", "Coffin"),
    (9, "花束", "Bouquet"),
    (10, "镰刀", "Scythe"),
    (11, "鞭子", "Whip"),
    (12, "鸟", "Birds"),
    (13, "孩子", "Child"),
    (14, "狐狸", "Fox"),
    (15, "熊", "Bear"),
    (16, "星星", "Stars"),
    (17, "鹳", "Stork"),
    (18, "狗", "Dog"),
    (19, "塔", "Tower"),
    (20, "花园", "Garden"),
    (21, "山", "Mountain"),
    (22, "十字路口", "Crossroads"),
    (23, "老鼠", "Mice"),
    (24, "心", "Heart"),
    (25, "戒指", "Ring"),
    (26, "书", "Book"),
    (27, "信", "Letter"),
    (28, "男人", "Man"),
    (29, "女人", "Woman"),
    (30, "百合", "Lily"),
    (31, "太阳", "Sun"),
    (32, "月亮", "Moon"),
    (33, "钥匙", "Key"),
    (34, "鱼", "Fish"),
    (35, "锚", "Anchor"),
    (36, "十字架", "Cross"),
]

SPREADS = {
    "3": {
        "name": "3牌阵",
        "positions": ["1 过去", "2 现在", "3 未来"],
    },
    "5": {
        "name": "5牌阵",
        "positions": ["1 现状", "2 阻碍", "3 助力", "4 建议", "5 结果"],
    },
    "9": {
        "name": "9牌阵（九宫格）",
        "positions": [
            "1 左上",
            "2 上方",
            "3 右上",
            "4 左方",
            "5 中心",
            "6 右方",
            "7 左下",
            "8 下方",
            "9 右下",
        ],
    },
    "cross": {
        "name": "十字牌阵",
        "positions": [
            "1 中心",
            "2 左方（过去）",
            "3 右方（未来）",
            "4 上方（挑战）",
            "5 下方（基础）",
        ],
    },
    "36": {
        "name": "36张大牌阵（Grand Tableau，4行9列）",
        "positions": [f"{i + 1} 第{i // 9 + 1}行第{i % 9 + 1}列" for i in range(36)],
    },
}


def normalize_spread(raw: str | int) -> str:
    s = str(raw).strip().lower()
    if s in ("3", "三", "3牌", "三牌", "3张", "三张"):
        return "3"
    if s in ("5", "五", "5牌", "五牌", "5张", "五张"):
        return "5"
    if s in ("9", "九", "9牌", "九牌", "9张", "九张", "九宫", "九宫格"):
        return "9"
    if s in ("十字", "cross", "c", "5十字", "十字牌阵"):
        return "cross"
    if s in (
        "36",
        "36张",
        "36牌",
        "三十六",
        "三十六张",
        "大牌阵",
        "36张大牌阵",
        "grand",
        "grand tableau",
        "grand_tableau",
        "gt",
    ):
        return "36"
    raise ValueError("雷诺曼牌阵须为 3、5、9、十字或 36 张大牌阵")


def draw_spread(
    spread: str | int = "3", rng=None, reversals: bool = False
) -> list[dict[str, object]]:
    key = normalize_spread(spread)
    spec = SPREADS[key]
    positions = spec["positions"]
    if not isinstance(reversals, bool):
        raise ValueError("reversals 必须是布尔值")
    if rng is None:
        rng = random.SystemRandom()
    picked = rng.sample(CARDS, len(positions))
    result = []
    for pos, (num, cn, en) in zip(positions, picked):
        reversed_flag = reversals and rng.random() < 0.5
        result.append(
            {
                "position": pos,
                "number": num,
                "name_cn": cn,
                "name_en": en,
                "reversed": reversed_flag,
            }
        )
    return result


def format_lenormand(spread: str | int = "3", reversals: bool = False, rng=None) -> str:
    # 兼容旧调用 format_lenormand(spread, rng)，包括显式传入 None。
    if rng is None and (reversals is None or hasattr(reversals, "sample")):
        rng, reversals = reversals, False
    key = normalize_spread(spread)
    spec = SPREADS[key]
    cards = draw_spread(key, rng=rng, reversals=reversals)
    lines = [f"【雷诺曼抽牌 · {spec['name']}】", "（仅展示牌面与正逆，不作解读）", ""]
    for card in cards:
        orient = "逆位" if card["reversed"] else "正位"
        lines.append(
            f"{card['position']}：{card['number']}. {card['name_cn']}"
            f"（{card['name_en']}）— {orient}"
        )
    lines.append("")
    return "\n".join(lines)
