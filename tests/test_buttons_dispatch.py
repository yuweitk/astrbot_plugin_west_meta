"""End-to-end dispatch regression checks for the West Meta inline menu."""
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
    """Load only this plugin with lightweight AstrBot registration mocks."""
    for name in (
        "astrbot", "astrbot.api", "astrbot.api.event", "astrbot.api.star",
        "astrbot.api.message_components",
    ):
        sys.modules[name] = MagicMock()
    sys.modules["astrbot.api.event"].filter.command = lambda *args, **kwargs: lambda fn: fn
    sys.modules["astrbot.api.star"].Star = object
    sys.modules["astrbot.api.star"].register = lambda *args, **kwargs: lambda cls: cls
    main = importlib.import_module("astrbot_plugin_west_meta.main")
    buttons = importlib.import_module("astrbot_plugin_west_meta.buttons")
    return main, buttons


main, buttons = load_plugin()


class Event:
    def __init__(self, platform="qq_official", group_id="group-1", *, raw=None):
        self.message_str = ""
        self.platform = platform
        self.group_id = group_id
        self.message_obj = SimpleNamespace(
            message_id="source-message",
            raw_message=raw or SimpleNamespace(
                group_openid=group_id if group_id else None,
                user_openid="user-1",
            ),
        )
        self.bot = SimpleNamespace(api=SimpleNamespace(
            post_group_message=AsyncMock(return_value={"id": "sent"}),
            post_c2c_message=AsyncMock(return_value={"id": "sent"}),
            post_dms=AsyncMock(return_value={"id": "sent"}),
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


class ButtonDispatchTests(unittest.TestCase):
    def test_menu_payload_covers_every_command_once(self):
        payload = buttons.build_keyboard(
            main.WEST_BUTTONS, callback_prefix=main.CALLBACK_PREFIX, wake_prefix="#"
        )
        rows = payload["content"]["rows"]
        flat = [button for row in rows for button in row["buttons"]]
        expected = {
            "西玄帮助", "西玄星盘", "西玄行运", "西玄合盘", "西玄人类图",
            "西玄数字命理", "西玄雷诺曼", "西玄玛雅历", "西玄印度占星", "西玄选项",
        }
        self.assertEqual(len(flat), len(expected))
        self.assertEqual({button["action"]["data"].strip() for button in flat}, expected)
        self.assertTrue(all(button["action"]["type"] == 2 for button in flat))
        self.assertEqual(len(rows), 4)
        for button in flat:
            self.assertEqual(
                button["action"]["enter"],
                button["action"]["data"] in {"西玄帮助", "西玄选项"},
            )
        self.assertEqual({button["id"] for button in flat}, {
            "westmeta_" + name for name in (
                "help", "natal", "transit", "synastry", "hd", "numerology",
                "lenormand", "maya", "vedic", "chart_options",
            )
        })

    def test_group_keyboard_uses_group_api_without_private_reply(self):
        event = Event(group_id="group-1")
        self.assertTrue(asyncio.run(buttons.send_with_buttons(
            event, "结果", main.WEST_BUTTONS, callback_prefix=main.CALLBACK_PREFIX
        )))
        event.bot.api.post_group_message.assert_awaited_once()
        event.bot.api.post_c2c_message.assert_not_awaited()
        self.assertEqual(
            event.bot.api.post_group_message.await_args.kwargs["group_openid"], "group-1"
        )

    def test_card_success_sends_image_then_one_keyboard_without_duplicate_card_text(self):
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        plugin.context = MagicMock()
        plugin._schedule_image_cleanup = MagicMock()
        event = Event()
        with patch.object(main, "render_chart_card", new=AsyncMock(return_value="/tmp/chart.png")):
            asyncio.run(plugin._send_card(event, "calc", "card", sensitive=True))
        self.assertEqual(event.send.await_count, 2)
        event.bot.api.post_group_message.assert_awaited_once()
        self.assertEqual(event.send.await_args_list[0].args[0], main.PRIVACY_NOTICE)
        body = event.bot.api.post_group_message.await_args.kwargs["markdown"]["content"]
        self.assertIn("卡片已发送", body)
        self.assertNotIn("calc", body)

    def test_card_and_keyboard_failure_falls_back_to_text_once(self):
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        plugin.context = MagicMock()
        plugin._schedule_image_cleanup = MagicMock()
        event = Event()
        event.bot.api.post_group_message.side_effect = RuntimeError("offline")
        with patch.object(main, "render_chart_card", new=AsyncMock(return_value="/tmp/chart.png")):
            asyncio.run(plugin._send_card(event, "calc result", "card", sensitive=True))
        self.assertEqual(event.send.await_count, 3)
        self.assertEqual(event.bot.api.post_group_message.await_count, 1)
        self.assertEqual(event.send.await_args_list[0].args[0], main.PRIVACY_NOTICE)
        text_replies = [call.args[0] for call in event.send.await_args_list[2:]]
        self.assertEqual(len(text_replies), 1)
        self.assertIn("calc result", text_replies[0])
        self.assertNotIn(main.PRIVACY_NOTICE, text_replies[0])

    def test_non_qq_falls_back_to_plain_text(self):
        event = Event(platform="aiocqhttp")
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        asyncio.run(plugin._send_chunks(event, "纯文本结果", False, buttons=main.WEST_BUTTONS))
        event.send.assert_awaited_once_with("纯文本结果")
        event.bot.api.post_group_message.assert_not_awaited()

    def test_existing_option_values_are_preserved_and_case_insensitive(self):
        cleaned, options = main._extract_options(
            "1990-01-01 12:00 北京 --HSYS=w --ZODIAC=LAHIRI",
            {"hsys": ("P", "K", "O", "W", "E", "R", "C"),
             "zodiac": ("tropical", "lahiri", "fagan")},
        )
        self.assertEqual(cleaned, "1990-01-01 12:00 北京")
        self.assertEqual(options, {"hsys": "W", "zodiac": "lahiri"})
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        plugin.context = MagicMock()
        plugin._send_card = AsyncMock()
        event = Event(platform="aiocqhttp")
        event.message_str = "西玄数字命理 1990-01-01 Zhang San --METHOD=Chaldean"
        with patch.object(main, "format_numerology", return_value="【迦勒底数字命理】") as formatter:
            asyncio.run(plugin.cmd_numerology(event))
        formatter.assert_called_once()
        self.assertEqual(formatter.call_args.kwargs["method"], "chaldean")
        plugin._send_card.assert_awaited_once()

    def test_button_input_reaches_real_command_handler(self):
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        plugin.context = MagicMock()
        plugin._send_card = AsyncMock()
        event = Event(platform="aiocqhttp")
        event.message_str = "西玄玛雅历 1990-01-01"
        asyncio.run(plugin.cmd_maya(event))
        event.stop_event.assert_called_once_with()
        plugin._send_card.assert_awaited_once()
        self.assertEqual(plugin._send_card.await_args.args[2], "玛雅历")
        self.assertTrue(plugin._send_card.await_args.args[1].startswith("【玛雅卓金历"))

    def test_each_chart_success_uses_card_and_errors_keep_buttons(self):
        plugin = main.WestMetaPlugin.__new__(main.WestMetaPlugin)
        plugin.context = MagicMock()
        plugin._send_card = AsyncMock()
        plugin._send_chunks = AsyncMock()
        plugin._schedule_image_cleanup = MagicMock()
        cases = (
            ("natal", "1990-01-01 12:00 北京"),
            ("transit", "1990-01-01 12:00 北京 | 2025-01-01"),
            ("synastry", "1990-01-01 12:00 北京 | 1992-05-05 08:30 上海"),
            ("human_design", "1990-01-01 12:00 北京"),
            ("numerology", "1990-01-01 Zhang San"),
            ("lenormand", "3"),
            ("maya", "1990-01-01"),
            ("vedic", "1990-01-01 12:00 北京 | 2025-01-01"),
        )
        for name, args in cases:
            with self.subTest(command=name):
                event = Event(platform="aiocqhttp")
                event.message_str = f"西玄{name} {args}"
                # Use actual commands to match AstrBot's registered handler behavior.
                command = {
                    "natal": "cmd_natal", "transit": "cmd_transit",
                    "synastry": "cmd_synastry", "human_design": "cmd_human_design",
                    "numerology": "cmd_numerology", "lenormand": "cmd_lenormand",
                    "maya": "cmd_maya", "vedic": "cmd_vedic",
                }[name]
                # Command text is independent from the Python handler's English method name.
                event.message_str = {
                    "natal": "西玄星盘", "transit": "西玄行运", "synastry": "西玄合盘",
                    "human_design": "西玄人类图", "numerology": "西玄数字命理",
                    "lenormand": "西玄雷诺曼", "maya": "西玄玛雅历", "vedic": "西玄印度占星",
                }[name] + " " + args
                asyncio.run(getattr(plugin, command)(event))
                self.assertEqual(plugin._send_card.await_count, 1)
                self.assertEqual(plugin._send_card.await_args.args[1][:1], "【")
                plugin._send_card.reset_mock()
                plugin._send_card.reset_mock()
                bad = Event(platform="aiocqhttp")
                bad.message_str = event.message_str.split(" ", 1)[0] + " bad"
                asyncio.run(getattr(plugin, command)(bad))
                if name == "lenormand":
                    self.assertEqual(plugin._send_chunks.await_count, 1)
                    self.assertIs(plugin._send_chunks.await_args.kwargs["buttons"], main.WEST_BUTTONS)
                else:
                    self.assertGreaterEqual(plugin._send_chunks.await_count, 1)
                    self.assertIs(plugin._send_chunks.await_args.kwargs["buttons"], main.WEST_BUTTONS)
                plugin._send_chunks.reset_mock()


if __name__ == "__main__":
    unittest.main()
