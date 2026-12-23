"""西玄工具：确定性西洋占星/人类图/数字命理/雷诺曼/玛雅历/印度占星计算。

本插件不调用任何 LLM，不做 AI 解读，仅输出历算与抽牌结果。
"""

from __future__ import annotations

import asyncio
import re
from datetime import date
from typing import Iterable

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register
from astrbot.api.message_components import Image, Plain

from .buttons import resolve_wake_prefix, send_with_buttons, supports_keyboard
from .card_render import render_chart_card
from .image_hosting import CosImageHosting, from_plugin_config
from .qq_media import delete_qq_image, image_markdown, upload_image

from .args import (
    ParseError,
    parse_birth,
    parse_date_only,
    parse_when,
    split_pair_text,
)
from .astro import format_natal_ex, format_synastry_ex, format_transit_ex
from .human_design import format_human_design_ex
from .bodygraph import bodygraph_svg
from .lenormand import SPREADS, draw_spread, format_lenormand, normalize_spread
from .maya import format_maya
from .numerology import format_numerology
from .vedic import format_vedic_ex
from .vedic_chart import rasi_svg
from .wheel import natal_svg, pair_svg

PRIVACY_NOTICE = (
    "⚠️ 出生日期/时间/姓名属于隐私信息，建议在私聊中使用西玄工具，避免在群聊泄露。"
)

MAX_MESSAGE_CHARS = 3400
CALLBACK_PREFIX = "westmeta"
WEST_BUTTONS = [
    {"id":"natal","label":"星盘","action":"input","value":"西玄星盘 ","style":"primary","row":0},
    {"id":"transit","label":"行运","action":"input","value":"西玄行运 ","style":"primary","row":0},
    {"id":"synastry","label":"合盘","action":"input","value":"西玄合盘 ","style":"default","row":0},
    {"id":"hd","label":"人类图","action":"input","value":"西玄人类图 ","style":"default","row":1},
    {"id":"vedic","label":"印度盘","action":"input","value":"西玄印度占星 ","style":"default","row":1},
    {"id":"numerology","label":"数字命理","action":"input","value":"西玄数字命理 ","style":"default","row":2},
    {"id":"lenormand","label":"雷诺曼","action":"input","value":"西玄雷诺曼 ","style":"default","row":2},
    {"id":"maya","label":"玛雅历","action":"input","value":"西玄玛雅历 ","style":"default","row":2},
    {"id":"help","label":"帮助","action":"command","value":"西玄帮助","style":"success","row":2},
    {"id":"chart_options","label":"选项帮助","action":"command","value":"西玄选项","style":"default","row":3},
]


HELP_TEXT = """【西玄工具】

直接发命令和资料就行，例如：
西玄星盘 1990年1月1日 中午12点 江西吉安
西玄行运 1990年1月1日 12点 吉安 2025年1月1日

▍命令
星盘　西玄星盘 出生日期 时间 城市
行运　西玄行运 出生资料 行运日期
合盘　西玄合盘 甲资料 乙资料
人类图　西玄人类图 出生资料
印度盘　西玄印度占星 出生资料 参考日期
数字命理　西玄数字命理 出生日期 姓名
雷诺曼　西玄雷诺曼 3
玛雅历　西玄玛雅历 出生日期
帮助　西玄帮助

▍怎么写都行
日期：1990年1月1日、1990-1-1、1990.1.1、19900101、1990 1 1
时间：中午12点、下午3点半、12点30分、12:00、1200
地点：吉安、江西吉安、吉安市、江西省吉安市
经纬度：27.1 114.9、北纬27.1 东经114.9、27.1N 114.9E
省事写法：不写时间默认中午12点；不写地点默认北京；结尾的男/女会自动忽略

▍进阶选项
宫制、黄道、数字命理算法、雷诺曼正逆、玛雅历系统等，发“西玄选项”查看。

▍提醒
出生日期、时间、姓名、经纬度属于个人隐私，建议私聊使用。"""

OPTIONS_TEXT = """【西玄工具 · 进阶选项】

写在命令末尾即可，大小写随意。
宫制：宫制=P 或 宫制=W
　P 普拉西度　K 科氏　O 波菲利　W 整宫　E 等宫　R 雷吉　C 坎帕
黄道：黄道=tropical、黄道=lahiri、黄道=fagan
数字命理：算法=sum、算法=parts、算法=chaldean
雷诺曼：牌面=gpt、牌面=lan-yu、牌面=claude、牌面=geometric；正逆=true 或 正逆=false
玛雅历：系统=dreamspell、系统=gmt283、系统=gmt285
人类图：交点=true 或 交点=mean
印度盘：岁差=lahiri、岁差=raman、岁差=kp

示例：
西玄星盘 1990年1月1日 12点 吉安 宫制=W 黄道=lahiri
西玄雷诺曼 5 正逆=false
"""


def split_text(text: str, limit: int = MAX_MESSAGE_CHARS) -> list[str]:
    """按行切分文本，保证每条消息不超过 limit 字符。"""
    text = (text or "").strip()
    if not text:
        return []
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current = ""
    for line in text.split("\n"):
        while len(line) > limit:
            if current:
                chunks.append(current.rstrip())
                current = ""
            chunks.append(line[:limit])
            line = line[limit:]
        if not current:
            current = line
        elif len(current) + 1 + len(line) <= limit:
            current += "\n" + line
        else:
            chunks.append(current.rstrip())
            current = line
    if current:
        chunks.append(current.rstrip())
    return [c for c in chunks if c]


def _md(text: str) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "\\|")

_OPTION_CN = {
    "宫制": "hsys", "宫位制": "hsys", "黄道": "zodiac", "算法": "method",
    "正逆": "reversals", "系统": "system", "交点": "node", "岁差": "ayanamsa",
    "牌面": "theme", "画风": "theme", "牌组": "theme",
}


def _extract_options(text: str, specs: dict[str, tuple[str, ...]]) -> tuple[str, dict[str, str]]:
    # 优先支持中文选项名，避免用户输入 -- 或英文字段。
    for cn, en in _OPTION_CN.items():
        text = re.sub(cn + r"\s*[=：]\s*", f"--{en}=", text)
        text = re.sub(cn + r"\s+([A-Za-z][A-Za-z0-9_]*)", rf"--{en}=\1", text)
    found = {}
    def repl(m):
        key, value = m.group(1).lower(), m.group(2).lower()
        if key not in specs:
            raise ParseError(f"未知选项 --{key}")
        canonical = next((item for item in specs[key] if item.lower() == value), None)
        if canonical is None:
            raise ParseError(f"--{key} 可选：{'/'.join(specs[key])}")
        found[key] = canonical
        return " "
    clean = re.sub(r"--([a-zA-Z_-]+)=([^\s]+)", repl, text)
    return clean.strip(), found

def is_group_event(event: AstrMessageEvent) -> bool:
    try:
        gid = event.get_group_id()
    except Exception:
        gid = None
    return bool(gid)


@register(
    "astrbot_plugin_west_meta",
    "AstrBot",
    "西玄工具：西洋占星/行运/合盘、人类图、数字命理、雷诺曼、玛雅历、印度占星（确定性计算）",
    "v1.0.0",
)
class WestMetaPlugin(Star):
    """西玄工具：仅做确定性计算与抽牌展示，不做 AI 解读。"""

    def __init__(self, context: Context, config=None):
        super().__init__(context)
        self.config = config or {}
        self._hosting = CosImageHosting(from_plugin_config(self.config), tag="west")

    # ---------- 辅助 ----------

    @staticmethod
    def _args(event: AstrMessageEvent, cmd: str) -> str:
        msg = (event.message_str or "").strip()
        idx = msg.find(cmd)
        if idx >= 0:
            return msg[idx + len(cmd) :].strip()
        return msg

    def _chunks(
        self, event: AstrMessageEvent, text: str, sensitive: bool
    ) -> Iterable[str]:
        if sensitive and is_group_event(event):
            text = PRIVACY_NOTICE + "\n\n" + text
        return split_text(text, MAX_MESSAGE_CHARS)

    async def _send_chunks(
        self, event: AstrMessageEvent, text: str, sensitive: bool, *, buttons=None, image_path=None
    ) -> None:
        """QQ 图片卡片/键盘优先，其他平台文本回退；超长文本直接逐条发送。"""
        chunks = list(self._chunks(event, text, sensitive))
        fallback_chunks = chunks
        native = supports_keyboard(event)
        if image_path:
            # 图片本身包含出生资料；群聊里仍要先单独提示隐私。
            if sensitive and is_group_event(event):
                await event.send(event.plain_result(PRIVACY_NOTICE))
                fallback_chunks = list(self._chunks(event, text, False))
            await event.send(event.chain_result([Image.fromFileSystem(image_path)]))
            self._schedule_image_cleanup(image_path)
            if native:
                text = "西玄排盘卡片已发送。可继续点按钮输入其他排盘资料。"
                chunks = [text]
            else:
                return
        if native:
            try:
                # 发送卡片后，辅助文字提示放在新消息中，不再重复附加或重新发送卡片文本。
                sent = await send_with_buttons(
                    event, _md(text), buttons if buttons is not None else WEST_BUTTONS,
                    callback_prefix=CALLBACK_PREFIX, fallback=WEST_BUTTONS,
                    log=logger.warning, wake_prefix=resolve_wake_prefix(self.context, event),
                )
                if sent:
                    return
            except Exception as exc:
                logger.warning(f"[西玄工具] QQ 按钮发送失败，改发文本：{exc}")
        for chunk in fallback_chunks:
            await event.send(event.plain_result(chunk))

    @staticmethod
    def _schedule_image_cleanup(path: str):
        async def cleanup():
            import asyncio, os
            await asyncio.sleep(300)
            try: os.remove(path)
            except OSError: pass
        import asyncio
        asyncio.create_task(cleanup())

    async def _send_card(
        self, event, text: str, title: str, sensitive: bool = True, wheel_svg: str | None = None
    ):
        image_path = None
        try:
            sections = []
            current_title, current_lines = "盘面", []
            for raw in text.splitlines():
                line = raw.strip()
                if not line or set(line) <= {"─", "━", "="}:
                    continue
                if line.startswith("【") and line.endswith("】"):
                    current_title = line.strip("【】")
                elif line.startswith("▍"):
                    if current_lines:
                        sections.append((current_title, current_lines)); current_lines = []
                    current_title = line.lstrip("▍ ")
                else:
                    current_lines.append(line)
            if current_lines:
                sections.append((current_title, current_lines))
            image_path = await render_chart_card(
                self, title, "确定性计算结果 · 仅排盘不解读", sections, wheel_svg=wheel_svg
            )
        except Exception as exc:
            logger.warning(f"[西玄工具] 卡片渲染失败，回退文本：{exc}")
        if image_path and supports_keyboard(event):
            image_id = ""
            try:
                url, image_id = await upload_image(
                    event, getattr(self, "_hosting", None), image_path, "西玄"
                )
                # 图片里已包含全部排盘内容，markdown 只放图片和按钮，
                # 完整文字仅在图片渲染/发送失败时作为回退。
                body = " "
                if sensitive and is_group_event(event):
                    body = _md(PRIVACY_NOTICE)
                sent = await send_with_buttons(
                    event, body, WEST_BUTTONS, callback_prefix=CALLBACK_PREFIX,
                    fallback=WEST_BUTTONS, log=logger.warning,
                    wake_prefix=resolve_wake_prefix(self.context, event),
                    image_url=image_markdown(url, image_path),
                )
                if sent:
                    if image_id:
                        asyncio.create_task(delete_qq_image(event, image_id, "西玄"))
                    self._schedule_image_cleanup(image_path)
                    return
            except Exception as exc:
                logger.warning(f"[西玄工具] 图片合并发送失败，回退：{exc}")
            if image_id:
                asyncio.create_task(delete_qq_image(event, image_id, "西玄"))
        await self._send_chunks(event, text, sensitive, buttons=WEST_BUTTONS, image_path=image_path)

    async def _reply(
        self, event: AstrMessageEvent, text: str, sensitive: bool
    ):
        await self._send_chunks(event, text, sensitive)

    @staticmethod
    def _error_text(exc: Exception, usage: str) -> str:
        if isinstance(exc, ParseError):
            return f"参数有误：{exc}\n用法：{usage}"
        logger.error(f"[西玄工具] 计算失败：{exc}")
        return f"计算失败：{exc}\n用法：{usage}"

    # ---------- 命令 ----------

    @filter.command("西玄帮助")
    async def cmd_help(self, event: AstrMessageEvent):
        """西玄工具帮助。"""
        event.stop_event()
        await self._send_chunks(event, HELP_TEXT, False, buttons=WEST_BUTTONS)

    @filter.command("西玄选项")
    async def cmd_options(self, event: AstrMessageEvent):
        """西玄工具支持的命令选项。"""
        event.stop_event()
        await self._send_chunks(event, OPTIONS_TEXT, False, buttons=WEST_BUTTONS)

    @filter.command("西玄星盘")
    async def cmd_natal(self, event: AstrMessageEvent):
        """西洋占星本命盘。用法：西玄星盘 1990-01-01 12:00 北京"""
        event.stop_event()
        usage = "西玄星盘 1990-01-01 12:00 北京（或 纬度 经度 / Asia/Shanghai / key=value）"
        try:
            args = self._args(event, "西玄星盘")
            args, opts = _extract_options(args, {"hsys": ("P","K","O","W","E","R","C"), "zodiac": ("tropical","lahiri","fagan")})
            bd = parse_birth(args)
            text, chart = format_natal_ex(
                bd, hsys=opts.get("hsys", "P"), zodiac=opts.get("zodiac", "tropical")
            )
        except Exception as exc:
            text = self._error_text(exc, usage)
            await self._send_chunks(event, text, False, buttons=WEST_BUTTONS)
            return
        svg = None
        try:
            svg = natal_svg(chart)
        except Exception as exc:
            # 轮盘只是附加展示，失败不影响文本排盘结果。
            logger.warning(f"[西玄工具] 本命轮盘生成失败，改发纯排盘卡片：{exc}")
        await self._send_card(event, text, "西洋本命星盘", True, wheel_svg=svg)

    @filter.command("西玄行运")
    async def cmd_transit(self, event: AstrMessageEvent):
        """西洋行运盘。用法：西玄行运 1990-01-01 12:00 北京 | 2025-01-01"""
        event.stop_event()
        usage = "西玄行运 1990-01-01 12:00 北京 | 2025-01-01（行运日期省略则取当前时间）"
        try:
            args, opts = _extract_options(self._args(event, "西玄行运"), {"hsys": ("P","K","O","W","E","R","C"), "zodiac": ("tropical","lahiri","fagan")})
            birth_text, when_text = split_pair_text(args)
            bd = parse_birth(birth_text)
            when = parse_when(when_text, default_tz=bd.tzinfo, default_now=True)
            text, chart = format_transit_ex(
                bd, when, hsys=opts.get("hsys", "P"), zodiac=opts.get("zodiac", "tropical")
            )
        except Exception as exc:
            text = self._error_text(exc, usage)
            await self._send_chunks(event, text, False, buttons=WEST_BUTTONS)
            return
        svg = None
        try:
            svg = natal_svg(chart)
        except Exception as exc:
            logger.warning(f"[西玄工具] 行运轮盘生成失败，改发纯排盘卡片：{exc}")
        await self._send_card(event, text, "西洋行运盘", True, wheel_svg=svg)

    @filter.command("西玄合盘")
    async def cmd_synastry(self, event: AstrMessageEvent):
        """西洋合盘（比较盘）。用法：西玄合盘 1990-01-01 12:00 北京 | 1992-05-05 08:30 上海"""
        event.stop_event()
        usage = (
            "西玄合盘 A出生资料 | B出生资料（也可连续写两段出生资料，支持 | ; ； 分隔）"
        )
        try:
            args, opts = _extract_options(self._args(event, "西玄合盘"), {"hsys": ("P","K","O","W","E","R","C"), "zodiac": ("tropical","lahiri","fagan")})
            a_text, b_text = split_pair_text(args, labels=True)
            if not b_text:
                raise ParseError("缺少第二人的出生资料")
            bd_a = parse_birth(a_text)
            bd_b = parse_birth(b_text)
            text, chart_a, chart_b = format_synastry_ex(
                bd_a, bd_b, hsys=opts.get("hsys", "P"), zodiac=opts.get("zodiac", "tropical")
            )
        except Exception as exc:
            text = self._error_text(exc, usage)
            await self._send_chunks(event, text, False, buttons=WEST_BUTTONS)
            return
        svg = None
        try:
            svg = pair_svg(chart_a, chart_b)
        except Exception as exc:
            logger.warning(f"[西玄工具] 合盘轮盘生成失败，改发纯排盘卡片：{exc}")
        await self._send_card(event, text, "西洋合盘比较盘", True, wheel_svg=svg)

    @filter.command("西玄人类图")
    async def cmd_human_design(self, event: AstrMessageEvent):
        """人类图基础计算。用法：西玄人类图 1990-01-01 12:00 北京"""
        event.stop_event()
        usage = "西玄人类图 1990-01-01 12:00 北京"
        try:
            args, opts = _extract_options(self._args(event, "西玄人类图"), {"node": ("true", "mean")})
            bd = parse_birth(args)
            text, hd = format_human_design_ex(bd, node=opts.get("node", "true"))
        except Exception as exc:
            text = self._error_text(exc, usage)
            await self._send_chunks(event, text, False, buttons=WEST_BUTTONS)
            return
        svg = None
        try:
            svg = bodygraph_svg(hd)
        except Exception as exc:
            logger.warning(f"[西玄工具] 人类图示意图生成失败，改发纯排盘卡片：{exc}")
        await self._send_card(event, text, "人类图排盘", True, wheel_svg=svg)

    @filter.command("西玄数字命理")
    async def cmd_numerology(self, event: AstrMessageEvent):
        """毕达哥拉斯数字命理。用法：西玄数字命理 1990-01-01 Zhang San"""
        event.stop_event()
        usage = "西玄数字命理 1990-01-01 姓名（英文/拼音姓名可算表达数等）"
        try:
            args = self._args(event, "西玄数字命理")
            args, opts = _extract_options(args, {"method": ("sum", "parts", "chaldean")})
            method = opts.get("method", "sum")
            birth_text, ref_text = split_pair_text(args)
            bd = parse_birth(birth_text, allow_name=True)
            ref_date = date.today()
            if ref_text:
                when = parse_when(ref_text, default_tz=bd.tzinfo, default_now=False)
                ref_date = when.dt_local.date()
            text = format_numerology(bd.dt_local.date(), bd.name, ref_date, method=method)
        except Exception as exc:
            text = self._error_text(exc, usage)
            await self._send_chunks(event, text, False, buttons=WEST_BUTTONS)
            return
        await self._send_card(event, text, "数字命理", True)

    @filter.command("西玄雷诺曼")
    async def cmd_lenormand(self, event: AstrMessageEvent):
        """雷诺曼抽牌。用法：西玄雷诺曼 3|5|9|十字"""
        event.stop_event()
        usage = "西玄雷诺曼 3 / 5 / 9 / 十字（省略牌阵默认 3 牌）"
        try:
            args = self._args(event, "西玄雷诺曼")
            args, opts = _extract_options(
                args,
                {"reversals": ("true", "false"),
                 "theme": ("gpt", "lan-yu", "claude", "geometric")},
            )
            spread = normalize_spread(args or "3")
            reversals = opts.get("reversals", "false") == "true"
            text = format_lenormand(spread, reversals=reversals)
            cards = draw_spread(spread, reversals=reversals)
        except Exception as exc:
            text = self._error_text(exc, usage)
            cards = None
        if text.startswith("参数有误：") or text.startswith("计算失败："):
            await self._send_chunks(event, text, False, buttons=WEST_BUTTONS)
            return
        if cards and supports_keyboard(event):
            image_ids = []
            try:
                from pathlib import Path
                from PIL import Image
                from .qq_media import image_markdown

                theme = opts.get("theme", "gpt")
                folder = "lenormand" if theme == "geometric" else f"lenormand_{theme}"
                suffix = ".png" if theme == "geometric" else ".webp"
                asset_dir = Path(__file__).with_name("assets") / folder
                blocks = []
                for i, card in enumerate(cards):
                    orig = asset_dir / f"{card['number']:02d}{suffix}"
                    img = orig
                    temp = None
                    if card["reversed"]:
                        temp = Path(f"/tmp/lenormand_{card['number']}_{i}.png")
                        with Image.open(img) as im:
                            im.rotate(180).save(temp)
                        img = temp
                    url, image_id = await upload_image(
                        event, getattr(self, "_hosting", None), str(img), "西玄雷诺曼"
                    )
                    if image_id:
                        image_ids.append(image_id)
                    if temp:
                        temp.unlink(missing_ok=True)
                    orient = "逆位" if card["reversed"] else "正位"
                    blocks.append(
                        f"{image_markdown(url, str(orig), 190)}\n\n"
                        f"**{card['position']}**　{card['number']}. {card['name_cn']}"
                        f"（{card['name_en']}）— {orient}"
                    )
                sent = await send_with_buttons(
                    event, "\n\n".join(blocks), WEST_BUTTONS,
                    callback_prefix=CALLBACK_PREFIX, fallback=WEST_BUTTONS,
                    log=logger.warning, wake_prefix=resolve_wake_prefix(self.context, event),
                )
                if sent:
                    for image_id in image_ids:
                        asyncio.create_task(delete_qq_image(event, image_id, "西玄雷诺曼"))
                    return
                for image_id in image_ids:
                    asyncio.create_task(delete_qq_image(event, image_id, "西玄雷诺曼"))
            except Exception as exc:
                logger.warning(f"[西玄工具] 雷诺曼图片发送失败，回退卡片：{exc}")
                for image_id in image_ids:
                    asyncio.create_task(delete_qq_image(event, image_id, "西玄雷诺曼"))
        if cards:
            await self._send_card(event, text, "雷诺曼抽牌", False)
        else:
            await self._send_chunks(event, text, False, buttons=WEST_BUTTONS)

    @filter.command("西玄玛雅历")
    async def cmd_maya(self, event: AstrMessageEvent):
        """玛雅卓金历 / Dreamspell 计算。用法：西玄玛雅历 1990-01-01"""
        event.stop_event()
        usage = "西玄玛雅历 1990-01-01（省略日期默认今天）"
        try:
            args, opts = _extract_options(self._args(event, "西玄玛雅历"), {"system": ("dreamspell", "gmt283", "gmt285")})
            if "|" in args:
                args = args.split("|", 1)[0]
            d = parse_date_only(args, default_today=True)
            text = format_maya(d, system=opts.get("system", "dreamspell"))
        except Exception as exc:
            text = self._error_text(exc, usage)
            await self._send_chunks(event, text, False, buttons=WEST_BUTTONS)
            return
        await self._send_card(event, text, "玛雅历", True)

    @filter.command("西玄印度占星")
    async def cmd_vedic(self, event: AstrMessageEvent):
        """印度占星基础（Lahiri 恒星黄道）。用法：西玄印度占星 1990-01-01 12:00 北京 | 2025-01-01"""
        event.stop_event()
        usage = "西玄印度占星 1990-01-01 12:00 北京 | 2025-01-01（末尾日期可省略）"
        try:
            args, opts = _extract_options(self._args(event, "西玄印度占星"), {"ayanamsa": ("lahiri", "raman", "kp"), "node": ("true", "mean")})
            birth_text, target_text = split_pair_text(args)
            bd = parse_birth(birth_text)
            target_dt = None
            if target_text:
                when = parse_when(
                    target_text, default_tz=bd.tzinfo, default_now=False
                )
                target_dt = when.dt_utc
            text, chart = format_vedic_ex(bd, target_dt=target_dt, ayanamsa=opts.get("ayanamsa", "lahiri"), node=opts.get("node", "true"))
        except Exception as exc:
            text = self._error_text(exc, usage)
            await self._send_chunks(event, text, False, buttons=WEST_BUTTONS)
            return
        svg = None
        try:
            svg = rasi_svg(chart)
        except Exception as exc:
            logger.warning(f"[西玄工具] 印度占星盘生成失败，改发纯排盘卡片：{exc}")
        await self._send_card(event, text, "印度占星", True, wheel_svg=svg)
