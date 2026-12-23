"""毕达哥拉斯与迦勒底数字命理（确定性计算，不做解读）。"""

from __future__ import annotations

from datetime import date

LETTER_VALUES = {
    **{c: i + 1 for i, c in enumerate("ABCDEFGHI")},
    **{c: i + 1 for i, c in enumerate("JKLMNOPQR")},
    **{c: i + 1 for i, c in enumerate("STUVWXYZ")},
}
CHALDEAN_VALUES = {
    ch: value
    for value, group in enumerate(
        ("AIJQY", "BKR", "CGLS", "DMT", "EHNX", "UVW", "OZ", "FP"), start=1
    )
    for ch in group
}
VOWELS = set("AEIOU")


def reduce_number(n: int, keep_master: bool = True) -> int:
    n = abs(int(n))
    while n > 9 and not (keep_master and n in (11, 22, 33)):
        n = sum(int(ch) for ch in str(n))
    return n


def _digit_sum(raw: str) -> int:
    return sum(int(ch) for ch in raw if ch.isdigit())


def _date_number(year: int, month: int, day: int, method: str) -> int:
    if method == "parts":
        return reduce_number(sum(reduce_number(n) for n in (year, month, day)))
    return reduce_number(_digit_sum(f"{year:04d}{month:02d}{day:02d}"))


def name_numbers(name: str, method: str = "sum") -> dict[str, int | None]:
    if method not in ("sum", "parts", "chaldean"):
        raise ValueError("数字命理算法须为 sum、parts 或 chaldean")
    values = CHALDEAN_VALUES if method == "chaldean" else LETTER_VALUES
    letters = [ch for ch in name.upper() if ch in values]
    if not letters:
        return {}
    expression_raw = sum(values[ch] for ch in letters)
    soul_raw = sum(values[ch] for ch in letters if ch in VOWELS)
    personality_raw = expression_raw - soul_raw
    return {
        "expression": reduce_number(expression_raw),
        "soul": reduce_number(soul_raw) if soul_raw else None,
        "personality": reduce_number(personality_raw) if personality_raw else None,
    }


def compute_numerology(
    birth_date: date,
    name: str = "",
    ref_date: date | None = None,
    method: str = "sum",
) -> dict[str, object]:
    numbers = name_numbers(name, method)
    if ref_date is None:
        ref_date = date.today()

    life_path = _date_number(birth_date.year, birth_date.month, birth_date.day, method)
    birthday = reduce_number(birth_date.day)
    personal_year = _date_number(
        ref_date.year, birth_date.month, birth_date.day, method
    )
    personal_month = reduce_number(personal_year + ref_date.month)
    personal_day = reduce_number(personal_month + ref_date.day)

    result: dict[str, object] = {
        "life_path": life_path,
        "birthday": birthday,
        "personal_year": personal_year,
        "personal_month": personal_month,
        "personal_day": personal_day,
        "ref_date": ref_date,
        "name_numbers": numbers,
        "name_raw": name,
        "name_has_latin": any("A" <= ch.upper() <= "Z" for ch in name),
        "name_has_non_latin": any(
            ch.isalpha() and not ("A" <= ch.upper() <= "Z") for ch in name
        ),
    }
    return result


def _master_tag(n: int) -> str:
    return "（主数）" if n in (11, 22, 33) else ""


def format_numerology(
    birth_date: date,
    name: str = "",
    ref_date: date | None = None,
    method: str = "sum",
) -> str:
    result = compute_numerology(birth_date, name, ref_date, method)
    system = "迦勒底" if method == "chaldean" else "毕达哥拉斯"
    lines = [f"【{system}数字命理】"]
    if method == "parts":
        lines.append(
            "生命路径与个人年：年、月、日分段归约后相加再归约，各步保留主数 11、22、33。"
        )
    elif method == "chaldean":
        lines.append(
            "姓名采用迦勒底 1–8 字母表；生日及个人周期沿用毕达哥拉斯逐位求和法（sum），保留主数 11、22、33。"
        )
    lines.append(f"生日：{birth_date.strftime('%Y-%m-%d')}")
    if name:
        lines.append(f"姓名：{name}")
    lines.append(f"参考日期：{result['ref_date'].strftime('%Y-%m-%d')}")
    lines.append("")
    lines.append(
        f"生命路径 Life Path：{result['life_path']}{_master_tag(result['life_path'])}"
    )
    nn = result["name_numbers"]
    if nn:
        lines.append(
            f"表达数 Expression：{nn['expression']}{_master_tag(nn['expression'])}"
        )
        for label, key, missing in (
            ("灵魂数 Soul Urge", "soul", "无元音"),
            ("人格数 Personality", "personality", "无辅音"),
        ):
            value = nn[key]
            text = (
                f"未计算（{missing}）"
                if value is None
                else f"{value}{_master_tag(value)}"
            )
            lines.append(f"{label}：{text}")
    else:
        if name:
            if result["name_has_non_latin"]:
                lines.append(
                    f"表达数/灵魂数/人格数：未计算（{system}字母表仅支持 A-Z，"
                    "请使用英文或拼音姓名）"
                )
            else:
                lines.append("表达数/灵魂数/人格数：未计算（姓名中无有效字母）")
        else:
            lines.append("表达数/灵魂数/人格数：未提供姓名")
    lines.append(
        f"生日数 Birthday（按公历出生日的日号归约）：{result['birthday']}"
        f"{_master_tag(result['birthday'])}"
    )
    lines.append("")
    lines.append(
        f"个人年 Personal Year：{result['personal_year']}{_master_tag(result['personal_year'])}"
    )
    lines.append(
        f"个人月 Personal Month：{result['personal_month']}{_master_tag(result['personal_month'])}"
    )
    lines.append(
        f"个人日 Personal Day：{result['personal_day']}{_master_tag(result['personal_day'])}"
    )
    if name and result["name_has_non_latin"] and nn:
        lines.append("提示：姓名中的非拉丁字符已忽略。")
    lines.append("")
    return "\n".join(lines)
