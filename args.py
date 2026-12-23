"""宽容参数解析模块。

支持：
- 公历日期：1990-01-01、1990/1/1、1990.1.1、1990年1月1日、19900101
  以及 D/M/YYYY、M/D/YYYY（如 31/1/1990、01/31/1990）
- 时间：12:00、12:00:00、12点、12点30分、1200、上午8点半、下午3:20、3:20 PM
- 时区：Asia/Shanghai、UTC+8、GMT-5、+5:30、+0800、UTC/GMT/Z
- 城市名或经纬度：39.9 116.4、39.9N 116.4E、lat=39.9 lon=116.4
- key=value 形式：date=... time=... tz=... city=... lat=... lon=... name=...
"""

from __future__ import annotations

import gzip
import json
import os
import re
import unicodedata
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import swisseph as swe

DEFAULT_TZ_NAME = "Asia/Shanghai"
DEFAULT_CITY = "北京"
DEFAULT_LAT = 39.9042
DEFAULT_LON = 116.4074

# (中文名, 英文别名, 纬度, 经度, IANA 时区)
_CITIES: list[tuple[str, list[str], float, float, str]] = [
    ("北京", ["beijing", "peking"], 39.9042, 116.4074, "Asia/Shanghai"),
    ("上海", ["shanghai"], 31.2304, 121.4737, "Asia/Shanghai"),
    ("广州", ["guangzhou", "canton"], 23.1291, 113.2644, "Asia/Shanghai"),
    ("深圳", ["shenzhen"], 22.5431, 114.0579, "Asia/Shanghai"),
    ("成都", ["chengdu"], 30.5728, 104.0668, "Asia/Shanghai"),
    ("杭州", ["hangzhou"], 30.2741, 120.1551, "Asia/Shanghai"),
    ("南京", ["nanjing"], 32.0603, 118.7969, "Asia/Shanghai"),
    ("武汉", ["wuhan"], 30.5928, 114.3055, "Asia/Shanghai"),
    ("西安", ["xian", "xi'an"], 34.3416, 108.9398, "Asia/Shanghai"),
    ("重庆", ["chongqing"], 29.5630, 106.5516, "Asia/Shanghai"),
    ("天津", ["tianjin"], 39.0842, 117.2009, "Asia/Shanghai"),
    ("苏州", ["suzhou"], 31.2989, 120.5853, "Asia/Shanghai"),
    ("长沙", ["changsha"], 28.2282, 112.9388, "Asia/Shanghai"),
    ("郑州", ["zhengzhou"], 34.7466, 113.6254, "Asia/Shanghai"),
    ("青岛", ["qingdao"], 36.0671, 120.3826, "Asia/Shanghai"),
    ("厦门", ["xiamen"], 24.4798, 118.0894, "Asia/Shanghai"),
    ("昆明", ["kunming"], 25.0389, 102.7183, "Asia/Shanghai"),
    ("沈阳", ["shenyang"], 41.8057, 123.4315, "Asia/Shanghai"),
    ("哈尔滨", ["harbin"], 45.8038, 126.5350, "Asia/Shanghai"),
    ("大连", ["dalian"], 38.9140, 121.6147, "Asia/Shanghai"),
    ("福州", ["fuzhou"], 26.0745, 119.2965, "Asia/Shanghai"),
    ("台北", ["taipei"], 25.0330, 121.5654, "Asia/Taipei"),
    ("香港", ["hongkong", "hong kong"], 22.3193, 114.1694, "Asia/Hong_Kong"),
    ("澳门", ["macau", "macao"], 22.1987, 113.5439, "Asia/Macau"),
    ("东京", ["tokyo"], 35.6762, 139.6503, "Asia/Tokyo"),
    ("大阪", ["osaka"], 34.6937, 135.5023, "Asia/Tokyo"),
    ("首尔", ["seoul"], 37.5665, 126.9780, "Asia/Seoul"),
    ("新加坡", ["singapore"], 1.3521, 103.8198, "Asia/Singapore"),
    ("曼谷", ["bangkok"], 13.7563, 100.5018, "Asia/Bangkok"),
    ("吉隆坡", ["kualalumpur", "kuala lumpur"], 3.1390, 101.6869, "Asia/Kuala_Lumpur"),
    ("悉尼", ["sydney"], -33.8688, 151.2093, "Australia/Sydney"),
    ("墨尔本", ["melbourne"], -37.8136, 144.9631, "Australia/Melbourne"),
    ("伦敦", ["london"], 51.5074, -0.1278, "Europe/London"),
    ("巴黎", ["paris"], 48.8566, 2.3522, "Europe/Paris"),
    ("柏林", ["berlin"], 52.5200, 13.4050, "Europe/Berlin"),
    ("罗马", ["rome"], 41.9028, 12.4964, "Europe/Rome"),
    ("马德里", ["madrid"], 40.4168, -3.7038, "Europe/Madrid"),
    ("莫斯科", ["moscow"], 55.7558, 37.6173, "Europe/Moscow"),
    ("纽约", ["newyork", "new york"], 40.7128, -74.0060, "America/New_York"),
    (
        "洛杉矶",
        ["losangeles", "los angeles"],
        34.0522,
        -118.2437,
        "America/Los_Angeles",
    ),
    (
        "旧金山",
        ["sanfrancisco", "san francisco"],
        37.7749,
        -122.4194,
        "America/Los_Angeles",
    ),
    ("芝加哥", ["chicago"], 41.8781, -87.6298, "America/Chicago"),
    ("多伦多", ["toronto"], 43.6532, -79.3832, "America/Toronto"),
    ("温哥华", ["vancouver"], 49.2827, -123.1207, "America/Vancouver"),
    ("迪拜", ["dubai"], 25.2048, 55.2708, "Asia/Dubai"),
    ("新德里", ["newdelhi", "new delhi", "delhi"], 28.6139, 77.2090, "Asia/Kolkata"),
    ("孟买", ["mumbai"], 19.0760, 72.8777, "Asia/Kolkata"),
]

CITY_INDEX: dict[str, tuple[float, float, str, str]] = {}
_CITY_PROVINCE: dict[str, str] = {}
_CITY_FILE = Path(__file__).with_name("cities.tsv.gz")
_CITY_LOADED = False
_CITY_SUFFIXES = ("特别行政区", "自治区", "自治州", "自治县", "地区", "林区", "市", "县", "区", "州", "盟", "旗", "镇", "乡")
_CITY_ALIASES_SORTED: list[str] = []


def _load_cities() -> None:
    """载入离线城市库（GeoNames 精简，约 3.6 万条）。失败时保留内置城市。"""
    global _CITY_LOADED, _CITY_ALIASES_SORTED
    if _CITY_LOADED:
        return
    _CITY_LOADED = True
    entries: list[tuple[str, list[str], float, float, str, str]] = []
    try:
        with gzip.open(_CITY_FILE, "rt", encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 8:
                    continue
                name, lat, lon, tz, prov, level, pop, aliases = parts[:8]
                try:
                    lat_f, lon_f = float(lat), float(lon)
                    level_i = int(level)
                except ValueError:
                    continue
                alias_list = [name, *[a for a in aliases.split("|") if a]]
                entries.append((name, alias_list, lat_f, lon_f, tz, prov, level_i))
    except (OSError, EOFError):
        entries = []
    for name, aliases, lat, lon, tz, prov, level in entries:
        for alias in aliases:
            key = alias.strip().lower()
            if key and key not in CITY_INDEX:
                CITY_INDEX[key] = (lat, lon, tz, name)
                if prov:
                    _CITY_PROVINCE[key] = prov
        # 只补该级别合理的行政后缀，避免“吉安县”被地级市“吉安”抢走。
        suffixes = ("市",) if level <= 2 else ("县", "区", "市", "旗") if level == 3 else ()
        for suffix in suffixes:
            key = (name + suffix).lower()
            if key not in CITY_INDEX:
                CITY_INDEX[key] = (lat, lon, tz, name)
        if prov and prov.lower() not in CITY_INDEX:
            CITY_INDEX[prov.lower()] = (lat, lon, tz, name)
    # 内置城市兜底（文件缺失或个别别名未收录时）。
    for name, aliases, lat, lon, tz in _CITIES:
        for alias in (name, *aliases):
            key = alias.strip().lower()
            if key not in CITY_INDEX:
                CITY_INDEX[key] = (lat, lon, tz, name)
    _CITY_ALIASES_SORTED = sorted(CITY_INDEX.keys(), key=len, reverse=True)


_load_cities()


def _lookup_city(raw: str):
    """按名称查找城市；支持“江西省吉安市”“吉安市”“江西吉安”等写法。"""
    _load_cities()
    text = unicodedata.normalize("NFKC", raw or "").strip()
    if not text:
        return None
    candidates = [text]
    # 去省份前缀（“江西省吉安市”“江西吉安”“广西南宁”等）。
    for prov in set(_CITY_PROVINCE.values()):
        for prefix in (
            prov,
            prov + "省",
            prov + "市",
            prov + "自治区",
            prov + "壮族自治区",
            prov + "回族自治区",
            prov + "维吾尔自治区",
            prov + "特别行政区",
        ):
            if text.startswith(prefix) and len(text) > len(prefix):
                candidates.append(text[len(prefix) :])
    # 去行政后缀
    expanded = list(candidates)
    for item in candidates:
        for suffix in _CITY_SUFFIXES:
            if item.endswith(suffix) and len(item) > len(suffix):
                expanded.append(item[: -len(suffix)])
    for item in expanded:
        key = item.strip().lower()
        if key in CITY_INDEX:
            lat, lon, tz, name = CITY_INDEX[key]
            return name, lat, lon, tz
    return None


_GEOCODE_CACHE: dict[str, tuple | None] = {}
_GEOCODE_CACHE_FILE = Path.home() / ".cache" / "astrbot_west_meta_geocode.json"


def _load_geocode_cache() -> None:
    if _GEOCODE_CACHE or not _GEOCODE_CACHE_FILE.exists():
        return
    try:
        data = json.loads(_GEOCODE_CACHE_FILE.read_text(encoding="utf-8"))
        for k, v in data.items():
            if isinstance(v, list) and len(v) == 4:
                q = k.replace(" ", "").lower()
                r = str(v[0]).replace(" ", "").lower()
                if q == r or q in r or r in q:
                    _GEOCODE_CACHE[k] = tuple(v)
    except (OSError, ValueError):
        pass


def _online_geocode(raw: str):
    """离线库找不到时的兜底：Open-Meteo 地理编码（无需密钥）。"""
    _load_geocode_cache()
    name = unicodedata.normalize("NFKC", raw or "").strip()
    if not name or len(name) > 40:
        return None
    if name in _GEOCODE_CACHE:
        return _GEOCODE_CACHE[name]
    url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
        {"name": name, "count": 1, "language": "zh", "format": "json"}
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "astrbot-west-meta/1.0"})
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        results = payload.get("results") or []
        if not results:
            _GEOCODE_CACHE[name] = None
            return None
        item = results[0]
        lat, lon = float(item["latitude"]), float(item["longitude"])
        city = str(item.get("name") or name)
        # 只接受与输入明显对应的结果，避免“Zhang San”被模糊匹配成“张三坡”。
        q_norm = name.replace(" ", "").lower()
        r_norm = city.replace(" ", "").lower()
        if not (q_norm == r_norm or q_norm in r_norm or r_norm in q_norm):
            _GEOCODE_CACHE[name] = None
            return None
        tz = str(item.get("timezone") or "UTC")
        info = (city, lat, lon, tz)
        _GEOCODE_CACHE[name] = info
        try:
            _GEOCODE_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            existing = {}
            if _GEOCODE_CACHE_FILE.exists():
                existing = json.loads(_GEOCODE_CACHE_FILE.read_text(encoding="utf-8"))
            existing[name] = list(info)
            _GEOCODE_CACHE_FILE.write_text(
                json.dumps(existing, ensure_ascii=False), encoding="utf-8"
            )
        except (OSError, ValueError):
            pass
        return info
    except Exception:
        _GEOCODE_CACHE[name] = None
        return None


def _resolve_city(raw: str):
    return _lookup_city(raw) or _online_geocode(raw)


class ParseError(ValueError):
    """参数解析错误。"""


@dataclass
class BirthData:
    dt_local: datetime
    dt_utc: datetime
    jd_ut: float
    lat: float
    lon: float
    city: str
    tz_label: str
    name: str = ""
    time_defaulted: bool = False
    coord_defaulted: bool = False
    tz_defaulted: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def tzinfo(self):
        return self.dt_local.tzinfo


@dataclass
class WhenData:
    dt_local: datetime
    dt_utc: datetime
    jd_ut: float
    tz_label: str
    time_defaulted: bool = False
    notes: list[str] = field(default_factory=list)


_ALIASES = {
    "date": ("birth", "birthday", "生日", "日期", "出生日期"),
    "datetime": ("出生时间", "birth_datetime"),
    "time": ("birthtime", "时间", "出生时刻"),
    "tz": ("timezone", "时区"),
    "city": ("城市", "地点"),
    "lat": ("latitude", "纬度"),
    "lon": ("lng", "longitude", "经度"),
    "name": ("姓名", "名字"),
}
_KEYS = {alias: key for key, aliases in _ALIASES.items() for alias in (key, *aliases)}
_KV_RE = re.compile(
    r"(?<!\S)(\w+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|(.+?))(?=\s+[\w]+\s*=|$)"
)
# 同一套非重叠匹配用于单人校验与双人拆分，避免按格式分组而打乱输入顺序。
_RE_DATE = re.compile(
    r"(?<!\d)(?:"
    r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})(?:\s*日|(?!\d))|"
    r"(\d{4})(\d{2})(\d{2})(?!\d)|"
    r"(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{4})(?!\d)"
    r")"
)
_AMPM_AM = ("上午", "早上", "凌晨", "am")
_AMPM_PATTERN = r"上午|早上|凌晨|下午|晚上|中午|(?<![a-z])[ap]m(?![a-z])"
_RE_TIME = re.compile(
    rf"(?:(?P<prefix>{_AMPM_PATTERN})\s*)?"
    r"(?<![\d.+-])(?P<h>\d{1,2})\s*"
    r"(?:[:点时]\s*(?P<mi>\d{1,2}|半)(?!\.)(?:\s*[:分]\s*(?P<s>\d{1,2})秒?)?分?"
    r"|[点时]|(?(prefix)|(?=\s*[ap]m)))"
    r"(?:\s*(?P<suffix>[ap]m)(?![a-z]))?(?!\d)",
    re.IGNORECASE,
)
_RE_TIME_COMPACT = re.compile(r"(?<![\d.+-])(\d{2})([0-5]\d)(?![\d.°a-zA-Z])")
_RE_TZ = re.compile(
    r"(?<![a-z_/])[a-z][a-z0-9_+-]*(?:/[a-z0-9_+-]+)+"
    r"|(?<![a-z_/])(?:utc|gmt)(?:\s*[+-]\s*(?:\d{1,2}(?::\d{1,2})?|\d{4}))?(?![a-z0-9_])"
    r"|(?<![a-z_/])z(?![a-z0-9_])"
    r"|(?<![\d.])[+-]\d{1,2}(?::\d{2})?(?!\d)"
    r"|[+-](?:\d+:\d+|\d{4})(?![\d.])",
    re.IGNORECASE,
)
_RE_DIRECTION = re.compile(
    r"(?<![\d.+-])(\d+(?:\.\d+)?)\s*°?\s*([NSEW])(?![a-z])", re.I
)
_RE_NUMBER = re.compile(r"(?<![\w.+-])[+-]?\d+(?:\.\d+)?(?![\w.])")


def _normalize(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "").translate(
        str.maketrans(",、()", "    ")
    )
    # 允许“1990 1 1 12点”这类纯空格分隔日期，不用打横线或斜杠。
    s = re.sub(r"(?<!\d)(\d{4})\s+(\d{1,2})\s+(\d{1,2})(?!\d)", r"\1-\2-\3", s)
    return s


def _extract_kv(text: str) -> tuple[dict[str, str], str]:
    if re.search(r"农历|農曆|阴历|陰曆|夏历|lunar", text, re.I):
        raise ParseError("不支持农历/阴历日期，请先转换为公历")
    values: dict[str, str] = {}

    def repl(m: re.Match) -> str:
        key = _KEYS.get(m[1].lower())
        if not key:
            raise ParseError(f"未知参数：{m[1]}")
        if key in values:
            raise ParseError(f"重复参数：{key}（{m[1]}）")
        val = next(v for v in m.groups()[1:] if v is not None).strip()
        if not val:
            raise ParseError(f"参数不能为空：{key}")
        values[key] = val
        return " "

    rest = _KV_RE.sub(repl, text)
    return values, rest


def _check_year(y: int, raw: str) -> None:
    if not (1800 <= y <= 2200):
        raise ParseError(f"年份超出支持范围（1800-2200）：{raw}")


def _try_date(y: int, mo: int, d: int) -> date | None:
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def _append_note(notes: list[str] | None, message: str) -> None:
    if notes is not None:
        notes.append(message)


def _resolve_year_first(
    y: int, mo: int, d: int, raw: str, notes: list[str] | None
) -> date:
    _check_year(y, raw)
    result = _try_date(y, mo, d)
    if result is not None:
        return result
    # 明显的月/日错序（如 1990-31-01）尝试纠正，并明确记录
    swapped = _try_date(y, d, mo)
    if swapped is not None:
        _append_note(
            notes,
            f"日期 {raw} 月/日顺序疑似写反，已纠正为 {swapped.isoformat()}",
        )
        return swapped
    raise ParseError(
        f"日期无效或数值越界：{raw}（年={y}，月={mo}，日={d}；"
        "月应为 1-12，日应为 1-31）"
    )


def _resolve_year_last(
    a: int, b: int, y: int, raw: str, notes: list[str] | None
) -> date:
    _check_year(y, raw)
    day_first = _try_date(y, b, a)  # D/M/YYYY
    month_first = _try_date(y, a, b)  # M/D/YYYY
    if day_first is not None and month_first is not None:
        if day_first == month_first:
            _append_note(
                notes, f"日期 {raw} 已按日/月/年解释为 {day_first.isoformat()}"
            )
        else:
            _append_note(
                notes,
                f"日期 {raw} 存在日/月歧义，已按中国习惯按日/月/年解释为 "
                f"{day_first.isoformat()}",
            )
        return day_first
    if day_first is not None:
        _append_note(
            notes,
            f"日期 {raw} 已按日/月/年解释并纠正为 {day_first.isoformat()}",
        )
        return day_first
    if month_first is not None:
        _append_note(
            notes,
            f"日期 {raw} 仅符合月/日/年格式，已按 M/D/YYYY 解释为 "
            f"{month_first.isoformat()}",
        )
        return month_first
    raise ParseError(
        f"日期无效或数值越界：{raw}（年={y}，第一数={a}，第二数={b}；"
        "月应为 1-12，日应为 1-31）"
    )


def _extract_date(
    text: str, kv: dict[str, str], notes: list[str] | None
) -> tuple[date, str]:
    if "date" in kv and "datetime" in kv:
        raise ParseError("日期重复或冲突：date 与 datetime 不能同时提供")
    key = "datetime" if "datetime" in kv else "date" if "date" in kv else None
    source = kv.get(key, text) if key else text
    m = _RE_DATE.search(source)
    if not m:
        raise ParseError("未找到有效日期，例如：1990-01-01 或 1990/1/1")
    if _RE_DATE.search(source, m.end()) or (key and _RE_DATE.search(text)):
        raise ParseError("日期重复或冲突，请只提供一个日期")
    groups = m.groups()
    if groups[0] is not None:
        a, b, c = map(int, groups[:3])
        d = _resolve_year_first(a, b, c, m[0], notes)
    elif groups[3] is not None:
        a, b, c = map(int, groups[3:6])
        d = _resolve_year_first(a, b, c, m[0], notes)
    else:
        a, b, c = map(int, groups[6:9])
        d = _resolve_year_last(a, b, c, m[0], notes)
    tail = re.sub(r"^[Tt](?=\d)", "", source[m.end() :])
    rest = source[: m.start()] + " " + tail
    if key in kv:
        if key == "date" and rest.strip():
            raise ParseError(f"日期参数无效：{source}")
        kv[key] = rest
        if key == "datetime":
            kv["datetime"] = m[0] + " " + rest
        return d, text
    return d, rest


def _resolve_time(
    h: int, mi: int, s: int, ampm: str | None, raw: str
) -> tuple[int, int, int]:
    if mi > 59 or s > 59:
        raise ParseError(f"时间无效：{raw}")
    if ampm:
        if not (1 <= h <= 12):
            raise ParseError(f"12 小时制时间无效：{raw}")
        if ampm.lower() in _AMPM_AM:
            if h == 12:
                h = 0
        else:
            if h != 12 and not (ampm == "中午" and h == 11):
                h += 12
    elif h > 23:
        raise ParseError(f"时间无效：{raw}")
    return h, mi, s


def _extract_time(text: str) -> tuple[tuple[int, int, int] | None, str]:
    m = _RE_TIME.search(text)
    if m:
        if m["prefix"] and m["suffix"]:
            raise ParseError(f"时间标记重复：{m[0]}")
        mi = 30 if m["mi"] == "半" else int(m["mi"] or 0)
        t = _resolve_time(
            int(m["h"]), mi, int(m["s"] or 0), m["prefix"] or m["suffix"], m[0]
        )
    else:
        # 三位数也可能是整数经度；有一对数字时优先作为坐标处理。
        m = _RE_TIME_COMPACT.search(text)
        if m and not (len(m[0]) == 3 and len(_RE_NUMBER.findall(text)) == 2):
            t = _resolve_time(int(m[1]), int(m[2]), 0, None, m[0])
        else:
            # 只写一个 0-23 的整数也当小时（“1990年1月1日 12 吉安”）。
            nums = _RE_NUMBER.findall(text)
            if (
                len(nums) != 1
                or not re.fullmatch(r"\d{1,2}", nums[0])
                or int(nums[0]) > 23
            ):
                return None, text
            m = re.search(r"(?<![\d.+-])" + re.escape(nums[0]) + r"(?!\d)", text)
            if not m:
                return None, text
            t = _resolve_time(int(nums[0]), 0, 0, None, nums[0])
    return t, text[: m.start()] + " " + text[m.end() :]


def _offset_tz(sign: str, hours: int, minutes: int) -> tuple[timezone, str]:
    if hours > 14 or minutes > 59 or (hours == 14 and minutes):
        raise ParseError("时区偏移超出范围")
    delta = timedelta(hours=hours, minutes=minutes)
    if sign == "-":
        delta = -delta
    label = f"UTC{sign}{hours:02d}:{minutes:02d}"
    return timezone(delta, label), label


def _parse_tz_string(raw: str):
    """解析单个时区字符串，返回 (tzinfo, label)。"""
    s = unicodedata.normalize("NFKC", raw).strip()
    if s.upper() in {"UTC", "GMT", "Z", "UTC/GMT/Z"}:
        return UTC, "UTC"
    m = re.fullmatch(r"(?:UTC|GMT)?\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?", s, re.I)
    if m:
        return _offset_tz(m[1], int(m[2]), int(m[3] or 0))
    if s.count("/") > 1 and s.startswith("Asia/"):
        s = s[5:]
    try:
        return ZoneInfo(s), s
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        raise ParseError(
            f"时区无法识别：{raw}（示例：Asia/Shanghai、UTC+8、+08:00）"
        ) from exc


def _extract_timezone(text: str):
    if re.search(r"\b(?:utc|gmt|z)\s*/\s*(?:gmt\s*/\s*z)?\b", text, re.I):
        return (
            UTC,
            "UTC",
            re.sub(
                r"\b(?:utc|gmt|z)\s*/\s*(?:gmt\s*/\s*z)?\b",
                " ",
                text,
                count=1,
                flags=re.I,
            ),
        )
    m = _RE_TZ.search(text)
    if not m:
        return None, None, text
    if _RE_TZ.search(text, m.end()):
        raise ParseError("时区重复或冲突，请只提供一个时区")
    tz, label = _parse_tz_string(m[0])
    return tz, label, text[: m.start()] + " " + text[m.end() :]


def _city_info(info):
    name, lat, lon, tz_name = info
    return (name, lat, lon, tz_name)


def _extract_city(text: str):
    """从文本中识别城市，支持无分隔符的中文写法。"""
    _load_cities()
    stripped = text.strip()
    if not stripped:
        return None, text
    info = _lookup_city(stripped)
    if info:
        return _city_info(info), ""
    # 先按空白/常见分隔符切词，避免把整段话当城市。
    for m in re.finditer(r"[^\s,，;；|/]+", stripped):
        token = m.group(0)
        # 过短的英文词（如 San、Ufa）容易误伤姓名，只接受整段完全匹配。
        if token.isascii() and len(token) < 4 and token.lower() != stripped.lower():
            continue
        info = _lookup_city(token)
        if info:
            return (
                _city_info(info),
                stripped[: m.start()] + " " + stripped[m.end() :],
            )
    # 在整段中文里找最长可识别城市名（如“出生在江西吉安”）。
    lower = stripped.lower()
    best = None
    for length in range(min(10, len(lower)), 1, -1):
        for i in range(0, len(lower) - length + 1):
            frag = lower[i : i + length]
            if frag.isascii() and length < 4:
                continue
            if frag in CITY_INDEX:
                best = (i, i + length)
                break
        if best:
            break
    if best:
        i, j = best
        info = _lookup_city(lower[i:j])
        if info:
            return _city_info(info), stripped[:i] + " " + stripped[j:]
    # 英文城市名按单词边界匹配。
    for m in re.finditer(r"[a-zA-Z][a-zA-Z .'-]{1,30}", stripped):
        info = _lookup_city(m.group(0).strip())
        if info:
            return (
                _city_info(info),
                stripped[: m.start()] + " " + stripped[m.end() :],
            )
    return None, text


def parse_tz_value(raw: str):
    return _parse_tz_string(raw)


def _parse_temporal(text: str, kv: dict[str, str], notes: list[str]):
    """先移除日期中的横线，再移除所有时区，最后才识别钟点。"""
    d, text = _extract_date(text, kv, notes)
    if "datetime" in kv and "time" in kv:
        raise ParseError("时间重复或冲突：datetime 与 time 不能同时提供")
    tz, label = _parse_tz_string(kv["tz"]) if "tz" in kv else (None, None)
    t = None
    # 单独校验带键的值，不允许坏值溢出到城市或姓名字段。
    for key in ("datetime", "time", None):
        if key is not None and key not in kv:
            continue
        part = kv[key] if key else text
        if key == "datetime":
            part = part[len(_RE_DATE.search(part)[0]) :]
        zone, zone_label, part = _extract_timezone(part)
        if zone is not None:
            if tz is not None:
                raise ParseError("时区重复或冲突")
            tz, label = zone, zone_label
        clock, part = _extract_time(part)
        if clock is not None:
            if t is not None:
                raise ParseError("时间重复或冲突")
            t = clock
        if key:
            if clock is None or part.strip():
                raise ParseError(f"时间参数无效：{key}")
        else:
            text = part.strip()
    return d, t, tz, label, text


def _coordinates(text: str, kv: dict[str, str], notes: list[str]):
    # 兼容“北纬/东经/N39.9/E116.4/经度 纬度/坐标”等自然写法，不要求用户输入符号。
    text = (
        text.replace("北纬", "N")
        .replace("南纬", "S")
        .replace("东经", "E")
        .replace("西经", "W")
    )
    text = re.sub(r"(?:经纬度|经度|纬度|坐标|位置)\s*[:：]?\s*", " ", text)
    text = re.sub(
        r"(?<![\d.A-Za-z])([NSEW])\s*(\d+(?:\.\d+)?)\s*°?",
        r"\2\1",
        text,
        flags=re.I,
    )
    directions = list(_RE_DIRECTION.finditer(text))
    if "lat" in kv or "lon" in kv:
        if not ("lat" in kv and "lon" in kv):
            raise ParseError("经纬度需要同时提供 lat 与 lon")
        try:
            lat, lon = float(kv["lat"]), float(kv["lon"])
        except ValueError as exc:
            raise ParseError("经纬度必须是数字") from exc
    elif directions:
        coords = {}
        for m in directions:
            direction = m[2].upper()
            axis = "lat" if direction in "NS" else "lon"
            if axis in coords:
                raise ParseError("经纬度方向重复")
            coords[axis] = float(m[1]) * (-1 if direction in "SW" else 1)
        if len(coords) != 2:
            raise ParseError("经纬度需要同时提供 N/S 和 E/W")
        lat, lon = coords["lat"], coords["lon"]
        text = _RE_DIRECTION.sub(" ", text)
    else:
        nums = _RE_NUMBER.findall(text)
        if not nums:
            return None, text
        if len(nums) != 2:
            raise ParseError("经纬度需要提供且仅提供两个数值：纬度 经度")
        lat, lon = map(float, nums)
        if 90 < abs(lat) <= 180 and abs(lon) <= 90:
            lat, lon = lon, lat
            notes.append(
                f"经纬度顺序疑似写反（{nums[0]} {nums[1]}），已自动按 纬度/经度 调整为 {lat}, {lon}"
            )
        text = _RE_NUMBER.sub(" ", text)
    if not -90 <= lat <= 90:
        raise ParseError("纬度必须在 -90 到 90 之间，请确认经纬度是否写反")
    if not -180 <= lon <= 180:
        raise ParseError("经度必须在 -180 到 180 之间")
    return (lat, lon), text


def _localize(d: date, t: tuple[int, int, int] | None, tz) -> tuple[datetime, datetime]:
    # 两个 fold 都通过 UTC 往返校验，按真实时刻去重。普通时间只有一个解。
    wall = datetime(d.year, d.month, d.day, *(t or (12, 0, 0)))
    candidates = {}
    for fold in (0, 1):
        utc = wall.replace(tzinfo=tz, fold=fold).astimezone(UTC)
        local = utc.astimezone(tz)
        if local.replace(tzinfo=None) == wall:
            candidates[utc] = local
    if len(candidates) != 1:
        reason = "不存在" if not candidates else "有歧义"
        raise ParseError(
            f"该本地时间在 {tz} {reason}（夏令时切换），请改用明确的 UTC 偏移（如 UTC-04:00）"
        )
    utc, local = candidates.popitem()
    return local, utc


def _julday(utc: datetime) -> float:
    hours = utc.hour + utc.minute / 60 + (utc.second + utc.microsecond / 1e6) / 3600
    return swe.julday(utc.year, utc.month, utc.day, hours, swe.GREG_CAL)


def parse_birth(raw: str, *, allow_name: bool = False) -> BirthData:
    """默认仅接受显式姓名；数字命理可用 allow_name=True 接受自由姓名。"""
    text = _normalize(raw).strip()
    if not text:
        raise ParseError("缺少出生日期，例如：1990-01-01 12:00 北京")
    kv, text = _extract_kv(text)
    notes: list[str] = []
    d, t, tz, tz_label, text = _parse_temporal(text, kv, notes)
    # 自然语句前缀/性别后缀先去掉，免得影响城市识别。
    text = re.sub(r"^(?:出生在|出生于|生于|出生|位于|在)\s*", " ", text.strip())
    text = re.sub(r"\s*(?:男性|女性|男命|女命|男|女)\s*$", " ", text)

    if "city" in kv:
        info = _resolve_city(kv["city"])
        if not info:
            raise ParseError(
                f"未找到城市：{kv['city']}（可写“江西吉安”这类省市名，或直接写经纬度 27.1 114.9）"
            )
        city_info = info
    else:
        city_info, text = _extract_city(text)
    coords, text = _coordinates(text, kv, notes)
    name = kv.get("name", "")
    rest = " ".join(text.split())
    # 兼容常见随手写法：开头“出生于/在”，结尾“男/女”。
    rest = re.sub(r"^(?:出生在|出生于|生于|出生|位于|在)\s*", "", rest)
    rest = re.sub(r"\s*(?:男性|女性|男命|女命|男|女)\s*$", "", rest)
    place_suffix = re.search(r"(?:镇|乡|村|街道|社区|县|区|市|旗|盟|州)$", rest)
    if rest and coords is None and not re.search(r"\d", rest):
        info = None
        if (city_info is None or place_suffix) and (not allow_name or place_suffix):
            query = ((city_info[0] if city_info else "") + rest).replace(" ", "")
            info = _online_geocode(query) or (
                _online_geocode(rest) if city_info is None else None
            )
            if info:
                city_info, rest = info, ""
        if not info and city_info is not None and place_suffix:
            notes.append(f"未找到“{rest}”的精确坐标，按{city_info[0]}坐标计算")
            rest = ""
    # 带秒的钟点冒号已消费，其余残余时间符号应显式报错。
    if re.search(r"(?<!\d):(?!\d)", rest):
        raise ParseError(f"无法识别的时间：{rest}")
    if rest:
        if (
            not allow_name
            or name
            or not re.fullmatch(r"[^\W\d_]+(?:[ .·'’-]+[^\W\d_]+)*\.?", rest)
        ):
            raise ParseError(
                f"未收录城市或无法识别的参数：{rest}。请提供经纬度，姓名请用 name= 指定"
            )
        name = rest

    coord_defaulted = coords is None and city_info is None
    if coord_defaulted:
        city_info = (DEFAULT_CITY, DEFAULT_LAT, DEFAULT_LON, DEFAULT_TZ_NAME)
        notes.append("未提供城市或经纬度，默认使用北京坐标（39.90N, 116.41E）")
    lat, lon = coords if coords is not None else city_info[1:3]
    tz_defaulted = tz is None
    if tz_defaulted:
        tz, tz_label = _parse_tz_string(city_info[3] if city_info else DEFAULT_TZ_NAME)
        notes.append(f"未提供时区，默认使用 {tz_label}")
    if t is None:
        notes.append("未提供出生时间，默认按 12:00 计算（上升/宫位仅供参考）")
    local, utc = _localize(d, t, tz)
    return BirthData(
        dt_local=local,
        dt_utc=utc,
        jd_ut=_julday(utc),
        lat=lat,
        lon=lon,
        city=city_info[0] if city_info else "",
        tz_label=tz_label,
        name=name,
        time_defaulted=t is None,
        coord_defaulted=coord_defaulted,
        tz_defaulted=tz_defaulted,
        notes=notes,
    )


def parse_when(raw: str, default_tz=None, default_now: bool = False) -> WhenData:
    """解析行运/参考时间；为空且 default_now=True 时使用当前时间。"""
    text = _normalize(raw).strip()
    if default_tz is None:
        default_tz = ZoneInfo(DEFAULT_TZ_NAME)
    default_label = getattr(default_tz, "key", None) or str(default_tz)
    if not text:
        if not default_now:
            raise ParseError("缺少日期，例如：2025-01-01 或 2025-01-01 12:00")
        utc = datetime.now(UTC)
        return WhenData(utc.astimezone(default_tz), utc, _julday(utc), default_label)

    kv, text = _extract_kv(text)
    if kv.keys() - {"date", "datetime", "time", "tz"}:
        raise ParseError("参考时间只支持日期、时间和时区参数")
    notes: list[str] = []
    d, t, tz, label, text = _parse_temporal(text, kv, notes)
    if text:
        raise ParseError(f"无法识别的时间或时区参数：{text}")
    local, utc = _localize(d, t, tz or default_tz)
    return WhenData(local, utc, _julday(utc), label or default_label, t is None, notes)


def parse_date_only(
    raw: str, default_today: bool = True, notes: list[str] | None = None
) -> date | None:
    text = _normalize(raw).strip()
    if not text:
        return date.today() if default_today else None
    kv, text = _extract_kv(text)
    if kv.keys() - {"date"}:
        raise ParseError("只支持日期参数")
    d, text = _extract_date(text, kv, notes)
    if text.strip():
        raise ParseError(f"无法识别的日期参数：{text.strip()}")
    return d


def _strip_person_label(text: str) -> str:
    text = text.strip()
    text = re.sub(
        r"^\s*(?:A|甲|第一人|第1人|1)\s*[:=]\s*", "", text, flags=re.IGNORECASE
    )
    text = re.sub(
        r"^\s*(?:B|乙|第二人|第2人|2)\s*[:=]\s*", "", text, flags=re.IGNORECASE
    )
    return text.strip()


def split_pair_text(text: str, labels: bool = False) -> tuple[str, str]:
    """把含两人/两段时间的文本拆成两段。

    优先使用 | ; ； 作为分隔符；否则检测第二个日期并从该处拆分。
    """
    t = _normalize(text).strip()
    for sep in ("|", "；", ";"):
        if sep in t:
            a, b = t.split(sep, 1)
            return _strip_person_label(a), _strip_person_label(b)
    if labels:
        m = re.search(r"\s+(?:B|乙|第二人|第2人)\s*[:=]\s*", t, flags=re.IGNORECASE)
        if m:
            return _strip_person_label(t[: m.start()]), _strip_person_label(
                t[m.end() :]
            )
    dates = _RE_DATE.finditer(t)
    next(dates, None)
    second = next(dates, None)
    if second:
        pos = second.start()
        # 若第二段从 date= 或 datetime= 开始，键也应跟随第二段。
        prefix = re.search(r"(?<!\S)(\w+)\s*=\s*[\"\']?$", t[:pos])
        if prefix and _KEYS.get(prefix[1].lower()) in {"date", "datetime"}:
            pos = prefix.start()
        return _strip_person_label(t[:pos]), _strip_person_label(t[pos:])
    return _strip_person_label(t), ""
