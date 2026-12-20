"""Command-line interface for the support-operations analysis.

Examples (from the repository root):
    python3 -m data_analysis_dashboard
    python3 -m data_analysis_dashboard data/sample_tickets.csv --json
    python3 -m data_analysis_dashboard --html report.html
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from .analysis import load_tickets, summarise
from .charts import text_bar_chart
from .report import render_html_report

DEFAULT_CSV = Path("data/sample_tickets.csv")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="data-analysis-dashboard",
        description=(
            "Analyse support-ticket CSV data: volume, resolution time, "
            "SLA-style breaches, CSAT, reopen rate, and weekly trend. "
            "Standard library only."
        ),
    )
    parser.add_argument(
        "csv_path",
        nargs="?",
        default=str(DEFAULT_CSV),
        help=f"path to the ticket CSV (default: {DEFAULT_CSV})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the full summary as JSON instead of the text report",
    )
    parser.add_argument(
        "--html",
        metavar="PATH",
        help="also write a standalone HTML report to PATH",
    )
    return parser


def format_text_report(summary: dict) -> str:
    """Render the summary dict as a readable terminal report."""
    date_range = summary["date_range"]
    lines: list[str] = [
        "Support Operations Analysis (simulated sample data)",
        "=" * 52,
        f"Tickets: {summary['total_tickets']}  "
        f"({date_range['start']} to {date_range['end']})",
        f"Resolution: avg {summary['avg_resolution_hours']:.2f}h, "
        f"median {summary['median_resolution_hours']:.2f}h",
    ]
    if summary["csat_avg"] is not None:
        lines.append(
            f"CSAT: {summary['csat_avg']:.2f}/5 "
            f"({summary['csat_responses']} responses, "
            f"{summary['csat_response_rate_pct']:.1f}% response rate)"
        )
    else:
        lines.append("CSAT: no responses")
    lines.append(
        f"Reopened: {summary['reopened_tickets']} tickets "
        f"({summary['reopen_rate_pct']:.1f}%)"
    )

    sections = [
        ("Volume by category", summary["volume_by_category"]),
        ("Volume by priority", summary["volume_by_priority"]),
        ("Volume by channel", summary["volume_by_channel"]),
        ("Volume by team", summary["volume_by_team"]),
    ]
    for title, data in sections:
        lines.extend(["", title, "-" * len(title)])
        lines.extend(text_bar_chart(data))

    lines.extend(["", "Resolution time by category", "-" * 27])
    for category, stats in summary["resolution_by_category"].items():
        lines.append(
            f"{category:<24} n={stats['tickets']:<3} "
            f"avg {stats['avg_resolution_hours']:>6.2f}h  "
            f"median {stats['median_resolution_hours']:>6.2f}h"
        )

    lines.extend(["", "SLA-style breaches by priority", "-" * 30])
    for priority, stats in summary["sla_breach_by_priority"].items():
        if stats["breach_pct"] is None:
            lines.append(f"{priority:<9} n={stats['tickets']:<3} no target defined")
        else:
            lines.append(
                f"{priority:<9} n={stats['tickets']:<3} "
                f"target {stats['target_hours']:g}h  "
                f"breaches {stats['breaches']} ({stats['breach_pct']:.1f}%)"
            )
    breach_chart_data = {
        priority: stats["breach_pct"]
        for priority, stats in summary["sla_breach_by_priority"].items()
        if stats["breach_pct"] is not None
    }
    if breach_chart_data:
        lines.extend(
            text_bar_chart(breach_chart_data, value_format="{value:.1f}%")
        )

    lines.extend(["", "Weekly trend (week starting Monday)", "-" * 35])
    lines.extend(
        text_bar_chart(
            {week["week_start"]: week["tickets"] for week in summary["weekly_trend"]}
        )
    )
    for week in summary["weekly_trend"]:
        csat = f"{week['csat_avg']:.2f}" if week["csat_avg"] is not None else "  - "
        lines.append(
            f"{week['week_start']}  tickets {week['tickets']:<3} "
            f"avg resolution {week['avg_resolution_hours']:>6.2f}h  "
            f"CSAT {csat}  reopen {week['reopen_rate_pct']:.1f}%"
        )

    lines.extend(["", "Insights", "-" * 8])
    lines.extend(f"- {insight}" for insight in summary["insights"])
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        tickets = load_tickets(args.csv_path)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    summary = summarise(tickets)

    if args.html:
        html_path = Path(args.html)
        try:
            html_path.parent.mkdir(parents=True, exist_ok=True)
            html_path.write_text(render_html_report(summary), encoding="utf-8")
        except OSError as exc:
            print(f"error: could not write HTML report: {exc}", file=sys.stderr)
            return 2
        print(f"Wrote HTML report to {html_path}", file=sys.stderr)

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(format_text_report(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
