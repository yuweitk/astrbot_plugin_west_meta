"""卡片渲染模块：把标题、副标题、分区文本与可选网格渲染成适合 QQ 手机宽度查看的图片卡片。

只负责渲染，不包含任何算法或业务逻辑；异常直接抛出，由调用方捕获处理。
所有文本在写入模板数据前已做 HTML 转义，模板中使用 |safe 输出，
因此无论渲染服务是否开启 Jinja autoescape 都不会出现双重转义或注入。
"""

from __future__ import annotations

import html
from typing import Any, Sequence

# 卡片页面宽度（CSS px），与模板中的 body / 卡片宽度保持一致
CARD_WIDTH = 780

# 传给 AstrBot 文转图服务的截图参数：
# viewport_height 取小值，配合 full_page 让高度随内容自然增长，矮卡片下方不留大片空白。
_RENDER_OPTIONS = {
    "full_page": True,
    "type": "jpeg",
    "quality": 92,
    "viewport_width": CARD_WIDTH,
    "viewport_height": 100,
    "device_scale_factor_level": "high",
}

_CARD_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width={{ card_width }}">
<style>
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: #eef2f9; }
  body {
    width: {{ card_width }}px;
    padding: 10px;
    font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei",
      "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif;
    font-size: 15px;
    color: #1f2937;
    -webkit-font-smoothing: antialiased;
  }
  .card {
    width: 100%;
    padding: 16px 18px 18px;
    background: #ffffff;
    border: 1px solid #dfe7f3;
    border-radius: 16px;
  }
  .head {
    padding-bottom: 10px;
    margin-bottom: 12px;
    border-bottom: 2px solid #e8eef8;
  }
  .title {
    margin: 0;
    font-size: 26px;
    font-weight: 800;
    line-height: 1.3;
    letter-spacing: 0.5px;
    color: #16213a;
    word-break: break-word;
  }
  .subtitle {
    margin-top: 4px;
    font-size: 14px;
    line-height: 1.5;
    color: #5b6b82;
    white-space: pre-wrap;
    word-break: break-word;
  }
  .grid-wrap {
    margin-bottom: 12px;
    border: 1px solid #dbe4f1;
    border-radius: 12px;
    overflow: hidden;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat({{ grid_cols }}, minmax(0, 1fr));
    background: #e6edf7;
    gap: 1px;
  }
  .cell {
    padding: 6px 8px;
    background: #ffffff;
    font-size: 13.5px;
    line-height: 1.45;
    color: #263244;
    white-space: pre-wrap;
    word-break: break-word;
    overflow-wrap: anywhere;
  }
  .cell.alt { background: #f7faff; }
  .wheel {
    margin-bottom: 12px;
    border: 1px solid #dbe4f1;
    border-radius: 14px;
    overflow: hidden;
    background: #060e1d;
  }
  .wheel svg { display: block; width: 100%; height: auto; }
  .section {
    padding: 9px 13px 10px;
    margin-bottom: 10px;
    background: #f8fafd;
    border: 1px solid #e4ecf7;
    border-radius: 12px;
  }
  .section:last-child { margin-bottom: 0; }
  .section-title {
    display: flex;
    align-items: center;
    gap: 7px;
    margin-bottom: 5px;
    font-size: 16px;
    font-weight: 700;
    line-height: 1.4;
    color: #1e4f9c;
    word-break: break-word;
  }
  .section-title::before {
    content: "";
    flex: 0 0 auto;
    width: 4px;
    height: 15px;
    border-radius: 2px;
    background: #3b82f6;
  }
  .line {
    font-size: 15px;
    line-height: 1.62;
    color: #263244;
    white-space: pre-wrap;
    word-break: break-word;
    overflow-wrap: anywhere;
  }
  .line + .line { margin-top: 2px; }
</style>
</head>
<body>
  <div class="card">
    <div class="head">
      <h1 class="title">{{ title|safe }}</h1>
      {% if subtitle %}<div class="subtitle">{{ subtitle|safe }}</div>{% endif %}
    </div>
    {% if grid_rows %}
    <div class="grid-wrap">
      <div class="grid">
        {% for row in grid_rows %}
          {% set row_loop = loop %}
          {% for cell in row %}
            <div class="cell{% if row_loop.index is even %} alt{% endif %}">{{ cell|safe }}</div>
          {% endfor %}
        {% endfor %}
      </div>
    </div>
    {% endif %}
    {% if wheel_svg %}
    <div class="wheel">{{ wheel_svg|safe }}</div>
    {% endif %}
    {% for section in sections %}
    <div class="section">
      {% if section.title %}
      <div class="section-title">{{ section.title|safe }}</div>
      {% endif %}
      {% for line in section.lines %}
      <div class="line">{% if line %}{{ line|safe }}{% else %}&nbsp;{% endif %}</div>
      {% endfor %}
    </div>
    {% endfor %}
  </div>
</body>
</html>
"""


def _esc(value: Any) -> str:
    """转义为可安全嵌入 HTML 的文本。"""
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def _normalize_sections(
    sections: Sequence[tuple[str, Sequence[str]]] | None,
) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for section in sections or []:
        if isinstance(section, (tuple, list)) and len(section) >= 2:
            sec_title, lines = section[0], section[1]
        else:
            sec_title, lines = "", section
        if isinstance(lines, str):
            lines = lines.splitlines() or [lines]
        elif lines is None:
            lines = []
        else:
            lines = [str(line) for line in lines]
        normalized.append(
            {
                "title": _esc(sec_title),
                "lines": [_esc(line) for line in lines],
            }
        )
    return normalized


def _normalize_grid(
    grid: Sequence[Sequence[Any]] | None,
) -> tuple[list[list[str]], int]:
    if not grid:
        return [], 0
    rows: list[list[str]] = []
    cols = 0
    for row in grid:
        if row is None:
            cells: list[str] = []
        elif isinstance(row, str):
            cells = [row]
        else:
            cells = ["" if cell is None else str(cell) for cell in row]
        cols = max(cols, len(cells))
        rows.append(cells)
    if cols == 0:
        return [], 0
    padded = [
        [_esc(cell) for cell in row] + [""] * (cols - len(row)) for row in rows
    ]
    return padded, cols


async def render_chart_card(
    plugin: Any,
    title: str,
    subtitle: str,
    sections: Sequence[tuple[str, Sequence[str]]] | None,
    grid: Sequence[Sequence[Any]] | None = None,
    wheel_svg: str | None = None,
) -> str:
    """渲染一张卡片图片，返回本地图片文件路径（return_url=False）。

    参数：
        plugin: 插件实例，需提供 async html_render(tmpl, data, return_url=..., options=...)。
        title: 卡片主标题。
        subtitle: 卡片副标题，可为空字符串。
        sections: [(分区标题, [文本行, ...]), ...]。
        grid: 可选二维字符串数组，用于渲染表格/九宫格类内容。
        wheel_svg: 可选内联 SVG（由 wheel.natal_svg 生成的自含内容），放在分区上方。

    异常（参数错误、渲染服务不可用、返回结果异常等）不在此捕获，直接抛给调用方。
    """
    svg = (wheel_svg or "").strip()
    if svg and (not svg.startswith("<svg") or any(
        token in svg.lower() for token in ("<script", "<foreignobject", "javascript:")
    )):
        svg = ""
    data = {
        "card_width": CARD_WIDTH,
        "title": _esc(title),
        "subtitle": _esc(subtitle),
        "sections": _normalize_sections(sections),
        "grid_rows": [],
        "grid_cols": 0,
        "wheel_svg": svg,
    }
    grid_rows, grid_cols = _normalize_grid(grid)
    data["grid_rows"] = grid_rows
    data["grid_cols"] = grid_cols

    result = await plugin.html_render(
        _CARD_TEMPLATE,
        data,
        return_url=False,
        options=dict(_RENDER_OPTIONS),
    )
    try:
        _trim_bottom(result)
    except Exception:
        pass
    return result


def _trim_bottom(path: str) -> None:
    """裁掉图片底部大片空白，只保留内容下方一小段留白。"""
    from PIL import Image

    with Image.open(path) as raw:
        image = raw.convert("RGB")
    width, height = image.size
    last = 0
    for y in range(height - 1, -1, -1):
        row = [image.getpixel((x, y)) for x in range(0, width, 8)]
        if any(r < 190 or g < 190 or b < 190 for r, g, b in row):
            last = y
            break
    target = min(height, last + 28)
    if target < height - 40:
        image.crop((0, 0, width, target)).save(path)
