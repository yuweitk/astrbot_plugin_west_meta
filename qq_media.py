"""QQ 官方机器人的临时素材上传/删除 + COS 兜底。

QQ 素材库每个机器人只有 100 张，发送后必须删除；上传失败或满额时
自动回退到腾讯云 COS 签名链接。
"""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import Any

import aiohttp
from astrbot.api import logger

MAX_IMAGE_BYTES = 10 * 1024 * 1024
IMAGE_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
}


def media_route(method: str, path: str, **params: Any) -> Any:
    from botpy.http import Route

    class MediaRoute(Route):
        DOMAIN = "api.bot.qq.com"

    return MediaRoute(method, path, **params)


def bot_api(event: Any) -> Any:
    api = getattr(getattr(event, "bot", None), "api", None)
    if api is None:
        raise RuntimeError("QQ 官方 Bot API 未就绪")
    return api


async def upload_qq_image(event: Any, img_path: str) -> tuple[str, str]:
    """上传到 QQ 临时素材库，返回 (markdown 链接, image_id)。"""
    data = Path(img_path).read_bytes()
    if len(data) > MAX_IMAGE_BYTES:
        raise RuntimeError("图片超过 10MB")
    suffix = Path(img_path).suffix.lower()
    content_type = IMAGE_TYPES.get(suffix)
    if content_type is None:
        raise RuntimeError(f"不支持的图片格式：{suffix}")

    api = bot_api(event)
    http = api._http
    md5 = hashlib.md5(data).hexdigest()
    prepare = await http.request(
        media_route("POST", "/v2/media-images/prepare"),
        json={
            "file_name": Path(img_path).name,
            "file_size": len(data),
            "content_type": content_type,
            "md5": md5,
            "sha1": hashlib.sha1(data).hexdigest(),
        },
    )
    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.put(
            prepare["presigned_url"],
            data=data,
            headers={"Content-Type": content_type},
        ) as response:
            if response.status >= 300:
                raise RuntimeError(f"图片上传失败：HTTP {response.status}")
            etag = str(response.headers.get("ETag") or "").strip('"') or md5
    done = await http.request(
        media_route("POST", "/v2/media-images/complete"),
        json={"upload_id": prepare["upload_id"], "md5": etag},
    )
    return done["url"], str(done.get("image_id") or "")


async def delete_qq_image(event: Any, image_id: str, tag: str = "图片") -> None:
    if not image_id:
        return
    try:
        await bot_api(event)._http.request(
            media_route(
                "DELETE",
                "/v2/media-images/{image_id}/delete",
                image_id=image_id,
            )
        )
    except Exception as exc:
        logger.warning(f"[{tag}] 临时素材 {image_id} 清理失败：{exc}")


def image_markdown(url: str, img_path: str, max_width: int = 440) -> str:
    """生成 QQ markdown 图片标签，带尺寸提示，否则 QQ 可能不渲染图片。"""
    try:
        from PIL import Image

        with Image.open(img_path) as im:
            w, h = im.size
        if w > max_width:
            h = int(h * max_width / w)
            w = max_width
        return f"![排盘 #{w}px #{h}px]({url})"
    except Exception:
        return f"![排盘]({url})"


async def upload_image(event: Any, hosting: Any, img_path: str, tag: str = "图片"):
    """QQ 素材优先，失败回退 COS。返回 (url, image_id)。"""
    from .image_hosting import upload_with_fallback

    data = Path(img_path).read_bytes()
    suffix = Path(img_path).suffix.lower() or ".jpg"

    async def _qq():
        return await upload_qq_image(event, img_path)

    return await upload_with_fallback(hosting, _qq, data, suffix, tag=tag)
