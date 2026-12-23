"""本命轮盘 SVG 接入星盘卡片输出的回归测试。"""
from __future__ import annotations

import asyncio
import importlib
import pathlib
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

PLUGIN_DIR = pathlib.Path(__file__).resolve().parents[1]
PLUGIN_PARENT = str(PLUGIN_DIR.parent)
if PLUGIN_PARENT not in sys.path:
    sys.path.insert(0, PLUGIN_PARENT)


def load_plugin():
    for name in (
        "astrbot", "astrbot.api", "astrbot.api.event", "astrbot.api.star",
        "astrbot.api.message_components",
    ):
        sys.modules[name] = MagicMock()
    sys.modules["astrbot.api.event"].filter.command = lambda *args, **kwargs: lambda fn: fn
    sys.modules["astrbot.api.star"].Star = object
    sys.modules["astrbot.api.star"].register = lambda *args, **kwargs: lambda cls: cls
    main = importlib.import_module("astrbot_plugin_west_meta.main")
    card_render = importlib.import_module("astrbot_plugin_west_meta.card_render")
    return main, card_render


main, card_render = load_plugin()


class Event:
    def __init__(self, platform="aiocqhttp", group_id=None):
        self.message_str = ""
        self.platform = platform
        self.group_id = group_id
        self.message_obj = SimpleNamespace(message_id="m", raw_message=None)
        self.bot = SimpleNamespace(api=SimpleNamespace(
            post_group_message=AsyncMock(return_value={"id": "sent"}),
            post_c2c_message=AsyncMock(return_value={"id": "sent"}),
        ))
        self.send = AsyncMock()
        self.stop_event = MagicMock()

    def get_platform_name(self):
        return self.platform

    def get_group_id(self):
        return self.group_id

    def get_sender_id(self):
        return "user-1"

    def plain_result(self, text):
        return text

    def chain_result(self, chain):
        return chain


class WheelCardTests(unittest.TestCase):
    def test_natal_command_passes_svg_to_card(self):
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        plugin.context = MagicMock()
        plugin._send_card = AsyncMock()
        event = Event()
        event.message_str = "西玄星盘 1990-01-01 12:00 北京"
        asyncio.run(plugin.cmd_natal(event))
        plugin._send_card.assert_awaited_once()
        svg = plugin._send_card.await_args.kwargs.get("wheel_svg")
        self.assertTrue(svg and svg.startswith("<svg"))
        self.assertIn("西洋本命星盘", svg)
        self.assertIn("上升 ASC", svg)

    def test_natal_svg_failure_still_sends_text_card(self):
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        plugin.context = MagicMock()
        plugin._send_card = AsyncMock()
        event = Event()
        event.message_str = "西玄星盘 1990-01-01 12:00 北京"
        with patch.object(main, "natal_svg", side_effect=RuntimeError("boom")):
            asyncio.run(plugin.cmd_natal(event))
        plugin._send_card.assert_awaited_once()
        self.assertIsNone(plugin._send_card.await_args.kwargs.get("wheel_svg"))
        self.assertTrue(plugin._send_card.await_args.args[1].startswith("【"))

    def test_send_card_forwards_svg_to_renderer(self):
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        plugin.context = MagicMock()
        plugin._schedule_image_cleanup = MagicMock()
        event = Event()
        fake = AsyncMock(return_value="/tmp/chart.png")
        with patch.object(main, "render_chart_card", new=fake):
            asyncio.run(plugin._send_card(event, "文本", "标题", True, wheel_svg="<svg></svg>"))
        self.assertEqual(fake.await_args.kwargs["wheel_svg"], "<svg></svg>")

    def test_qq_image_and_buttons_sent_together_then_media_deleted(self):
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        plugin.context = MagicMock()
        plugin._schedule_image_cleanup = MagicMock()
        event = Event(platform="qq_official", group_id=None)
        with (
            patch.object(main, "render_chart_card", new=AsyncMock(return_value="/tmp/c.png")),
            patch.object(main, "upload_image", new=AsyncMock(return_value=("https://img", "mid-1"))),
            patch.object(main, "send_with_buttons", new=AsyncMock(return_value=True)) as send,
            patch.object(main, "delete_qq_image", new=AsyncMock()) as delete,
        ):
            asyncio.run(plugin._send_card(event, "正文", "标题", True))
        self.assertIn("https://img", send.await_args.kwargs["image_url"])
        self.assertIn("![", send.await_args.kwargs["image_url"])
        asyncio.run(asyncio.sleep(0))
        delete.assert_awaited_once()

    def test_render_template_embeds_svg_and_drops_unsafe_input(self):
        captured = {}

        async def html_render(tmpl, data, **kwargs):
            captured["tmpl"] = tmpl
            captured["data"] = data
            return "/tmp/out.png"

        plugin = SimpleNamespace(html_render=html_render)
        asyncio.run(card_render.render_chart_card(
            plugin, "西洋本命星盘", "副标题", [("分区", ["行"])],
            wheel_svg='<svg viewBox="0 0 10 10"><circle r="4"/></svg>',
        ))
        self.assertIn("{{ wheel_svg|safe }}", captured["tmpl"])
        self.assertIn("<circle", captured["data"]["wheel_svg"])

        asyncio.run(card_render.render_chart_card(
            plugin, "标题", "", [], wheel_svg="<svg><script>alert(1)</script></svg>",
        ))
        self.assertEqual(captured["data"]["wheel_svg"], "")
        asyncio.run(card_render.render_chart_card(
            plugin, "标题", "", [], wheel_svg="<img src=x onerror=alert(1)>",
        ))
        self.assertEqual(captured["data"]["wheel_svg"], "")


if __name__ == "__main__":
    unittest.main()
