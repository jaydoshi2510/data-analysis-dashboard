"""Text and inline-SVG bar charts (no external dependencies)."""

from __future__ import annotations

import html
from typing import Mapping, Sequence


def text_bar_chart(
    data: Mapping[str, float],
    *,
    width: int = 32,
    value_format: str = "{value:g}",
) -> list[str]:
    """Render a mapping as aligned terminal bar-chart lines.

    Example:
        Email  | ######################## 38
        Portal | ####################     30
    """
    if not data:
        return ["(no data)"]
    label_width = max(len(label) for label in data)
    maximum = max(data.values()) or 1
    lines: list[str] = []
    for label, value in data.items():
        bar_length = round(width * value / maximum) if value else 0
        bar = "#" * bar_length
        lines.append(
            f"{label:<{label_width}} | {bar:<{width}} "
            f"{value_format.format(value=value)}"
        )
    return lines


def svg_bar_chart(
    data: Mapping[str, float] | Sequence[tuple[str, float]],
    *,
    title: str,
    colour: str = "#2563eb",
    value_suffix: str = "",
    width: int = 640,
    row_height: int = 30,
) -> str:
    """Render a horizontal bar chart as a self-contained inline SVG string."""
    items = list(data.items()) if isinstance(data, Mapping) else list(data)
    if not items:
        return f"<p>No data for {html.escape(title)}.</p>"

    label_width = 170
    value_width = 70
    chart_width = width - label_width - value_width
    height = row_height * len(items) + 8
    maximum = max(value for _label, value in items) or 1

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" '
        f'role="img" aria-label="{html.escape(title, quote=True)}">'
    ]
    for index, (label, value) in enumerate(items):
        y = index * row_height + 4
        bar_width = chart_width * value / maximum if value else 0
        display = f"{value:g}{value_suffix}"
        parts.append(
            f'<text x="{label_width - 8}" y="{y + 16}" text-anchor="end" '
            f'font-size="13" fill="#334155">{html.escape(str(label))}</text>'
            f'<rect x="{label_width}" y="{y}" width="{bar_width:.1f}" '
            f'height="20" rx="3" fill="{colour}"></rect>'
            f'<text x="{label_width + bar_width + 8:.1f}" y="{y + 16}" '
            f'font-size="13" fill="#0f172a">{html.escape(display)}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)
