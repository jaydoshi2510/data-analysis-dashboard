"""Standalone HTML report generation (inline CSS + inline SVG only)."""

from __future__ import annotations

import html
from typing import Mapping

from .charts import svg_bar_chart

_CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
       background: #f1f5f9; color: #0f172a; line-height: 1.5; }
main { max-width: 880px; margin: 0 auto; padding: 32px 20px 48px; }
h1 { margin: 0 0 4px; font-size: 28px; }
h2 { margin: 28px 0 10px; font-size: 19px; }
.subtitle { color: #475569; margin: 0 0 20px; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
.card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; }
.card .label { font-size: 12px; text-transform: uppercase; letter-spacing: .05em; color: #64748b; }
.card .value { font-size: 24px; font-weight: 650; margin-top: 2px; }
section { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px;
          padding: 6px 20px 18px; margin-top: 16px; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid #e2e8f0; }
th { color: #475569; font-weight: 600; }
td.num, th.num { text-align: right; }
ul.insights { margin: 8px 0; padding-left: 20px; }
footer { color: #64748b; font-size: 13px; margin-top: 24px; }
""".strip()


def _esc(value: object) -> str:
    return html.escape(str(value))


def _fmt(value: object, suffix: str = "") -> str:
    if value is None:
        return "—"
    return f"{value}{suffix}"


def _table(headers: list[str], rows: list[list[object]], numeric_from: int = 1) -> str:
    head = "".join(
        f'<th class="num">{_esc(header)}</th>' if i >= numeric_from else f"<th>{_esc(header)}</th>"
        for i, header in enumerate(headers)
    )
    body_rows = []
    for row in rows:
        cells = "".join(
            f'<td class="num">{_esc(cell)}</td>' if i >= numeric_from else f"<td>{_esc(cell)}</td>"
            for i, cell in enumerate(row)
        )
        body_rows.append(f"<tr>{cells}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def render_html_report(summary: Mapping) -> str:
    """Render the summary dict as one self-contained HTML document.

    No external assets are referenced: styling is an inline ``<style>`` block
    and charts are inline SVG, so the file works offline and can be emailed
    as a single attachment.
    """
    date_range = summary["date_range"]
    csat = summary["csat_avg"]
    cards = [
        ("Total tickets", summary["total_tickets"]),
        ("Avg resolution", _fmt(summary["avg_resolution_hours"], "h")),
        ("Median resolution", _fmt(summary["median_resolution_hours"], "h")),
        ("CSAT average", f"{csat:.2f} / 5" if csat is not None else "—"),
        ("Reopen rate", _fmt(summary["reopen_rate_pct"], "%")),
        ("CSAT response rate", _fmt(summary["csat_response_rate_pct"], "%")),
    ]
    cards_html = "".join(
        f'<div class="card"><div class="label">{_esc(label)}</div>'
        f'<div class="value">{_esc(value)}</div></div>'
        for label, value in cards
    )

    insights_html = "".join(
        f"<li>{_esc(insight)}</li>" for insight in summary["insights"]
    )

    category_chart = svg_bar_chart(
        summary["volume_by_category"], title="Tickets by category", colour="#2563eb"
    )
    channel_chart = svg_bar_chart(
        summary["volume_by_channel"], title="Tickets by channel", colour="#0f766e"
    )
    weekly_chart = svg_bar_chart(
        [(week["week_start"], week["tickets"]) for week in summary["weekly_trend"]],
        title="Tickets per week",
        colour="#7c3aed",
    )
    breach_chart = svg_bar_chart(
        {
            priority: stats["breach_pct"]
            for priority, stats in summary["sla_breach_by_priority"].items()
            if stats["breach_pct"] is not None
        },
        title="SLA-style breach percentage by priority",
        colour="#dc2626",
        value_suffix="%",
    )

    priority_rows = [
        [priority, count] for priority, count in summary["volume_by_priority"].items()
    ]
    resolution_rows = [
        [
            category,
            stats["tickets"],
            _fmt(stats["avg_resolution_hours"], "h"),
            _fmt(stats["median_resolution_hours"], "h"),
        ]
        for category, stats in summary["resolution_by_category"].items()
    ]
    breach_rows = [
        [
            priority,
            stats["tickets"],
            _fmt(stats["target_hours"], "h"),
            _fmt(stats["breaches"]),
            _fmt(stats["breach_pct"], "%"),
        ]
        for priority, stats in summary["sla_breach_by_priority"].items()
    ]
    weekly_rows = [
        [
            week["week_start"],
            week["tickets"],
            _fmt(week["avg_resolution_hours"], "h"),
            f"{week['csat_avg']:.2f}" if week["csat_avg"] is not None else "—",
            _fmt(week["reopen_rate_pct"], "%"),
        ]
        for week in summary["weekly_trend"]
    ]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Support Operations Analysis</title>
<style>
{_CSS}
</style>
</head>
<body>
<main>
<h1>Support Operations Analysis</h1>
<p class="subtitle">{_esc(summary["total_tickets"])} tickets &middot;
{_esc(date_range["start"])} to {_esc(date_range["end"])} &middot;
simulated sample data</p>

<div class="cards">{cards_html}</div>

<section>
<h2>Insights</h2>
<ul class="insights">{insights_html}</ul>
</section>

<section>
<h2>Volume by category</h2>
{category_chart}
</section>

<section>
<h2>Volume by channel</h2>
{channel_chart}
</section>

<section>
<h2>Volume by priority</h2>
{_table(["Priority", "Tickets"], priority_rows)}
</section>

<section>
<h2>Resolution time by category</h2>
{_table(["Category", "Tickets", "Average", "Median"], resolution_rows)}
</section>

<section>
<h2>SLA-style breaches by priority</h2>
{breach_chart}
{_table(["Priority", "Tickets", "Target", "Breaches", "Breach rate"], breach_rows)}
</section>

<section>
<h2>Weekly trend</h2>
{weekly_chart}
{_table(["Week starting", "Tickets", "Avg resolution", "CSAT", "Reopen rate"], weekly_rows)}
</section>

<footer>Generated by data-analysis-dashboard from simulated sample data.
SLA-style targets are illustrative. This report is a single standalone file:
inline CSS and inline SVG, no external assets.</footer>
</main>
</body>
</html>
"""
