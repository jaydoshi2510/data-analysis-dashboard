"""Core analysis for support-ticket CSV data.

Everything here uses only the Python standard library. The functions are
deliberately small and pure where practical so they are easy to unit-test
without touching the filesystem or the terminal.
"""

from __future__ import annotations

import csv
import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Optional, Sequence

# SLA-style resolution targets, in hours, by priority. These are illustrative
# targets for the simulated sample data, not any real organisation's SLA.
SLA_TARGETS_HOURS: dict[str, float] = {
    "Critical": 4.0,
    "High": 8.0,
    "Medium": 24.0,
    "Low": 48.0,
}

PRIORITY_ORDER = ["Critical", "High", "Medium", "Low"]

REQUIRED_COLUMNS = {
    "ticket_id",
    "date",
    "category",
    "priority",
    "channel",
    "resolution_hours",
    "csat",
    "agent",
    "team",
    "reopened",
}


@dataclass(frozen=True)
class Ticket:
    """One support ticket, with fields already converted to useful types."""

    ticket_id: str
    date: date
    category: str
    priority: str
    channel: str
    resolution_hours: float
    csat: Optional[int]  # 1-5, or None when the customer did not respond
    agent: str
    team: str
    reopened: bool

    @property
    def sla_target_hours(self) -> Optional[float]:
        return SLA_TARGETS_HOURS.get(self.priority)

    @property
    def breached_sla(self) -> Optional[bool]:
        """True/False when a target exists for the priority, else None."""
        target = self.sla_target_hours
        if target is None:
            return None
        return self.resolution_hours > target


def _parse_bool(value: str) -> bool:
    normalised = value.strip().lower()
    if normalised in {"true", "yes", "y", "1"}:
        return True
    if normalised in {"false", "no", "n", "0", ""}:
        return False
    raise ValueError(f"Unrecognised boolean value: {value!r}")


def load_tickets(path: str | Path) -> list[Ticket]:
    """Load tickets from a CSV file, validating the header and values."""
    path = Path(path)
    tickets: list[Ticket] = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{path} has no header row")
        missing = REQUIRED_COLUMNS - {name.strip() for name in reader.fieldnames}
        if missing:
            raise ValueError(
                f"{path} is missing required column(s): {', '.join(sorted(missing))}"
            )
        for line_number, row in enumerate(reader, start=2):
            try:
                csat_raw = (row["csat"] or "").strip()
                tickets.append(
                    Ticket(
                        ticket_id=row["ticket_id"].strip(),
                        date=date.fromisoformat(row["date"].strip()),
                        category=row["category"].strip(),
                        priority=row["priority"].strip(),
                        channel=row["channel"].strip(),
                        resolution_hours=float(row["resolution_hours"]),
                        csat=int(csat_raw) if csat_raw else None,
                        agent=row["agent"].strip(),
                        team=row["team"].strip(),
                        reopened=_parse_bool(row["reopened"]),
                    )
                )
            except (ValueError, AttributeError) as exc:
                raise ValueError(f"Invalid row {line_number} in {path}: {exc}") from exc
    if not tickets:
        raise ValueError(f"{path} contains no ticket rows")
    return tickets


def _round(value: float, places: int = 2) -> float:
    return round(value, places)


def volume_by(tickets: Sequence[Ticket], field: str) -> dict[str, int]:
    """Count tickets by a field, sorted by count desc then name asc."""
    counts = Counter(getattr(ticket, field) for ticket in tickets)
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def _mean(values: Sequence[float]) -> Optional[float]:
    return _round(statistics.fmean(values)) if values else None


def _median(values: Sequence[float]) -> Optional[float]:
    return _round(statistics.median(values)) if values else None


def resolution_by_category(tickets: Sequence[Ticket]) -> dict[str, dict]:
    """Average/median resolution time and volume per category."""
    grouped: dict[str, list[float]] = defaultdict(list)
    for ticket in tickets:
        grouped[ticket.category].append(ticket.resolution_hours)
    result = {
        category: {
            "tickets": len(hours),
            "avg_resolution_hours": _mean(hours),
            "median_resolution_hours": _median(hours),
        }
        for category, hours in grouped.items()
    }
    return dict(
        sorted(
            result.items(),
            key=lambda item: (-(item[1]["avg_resolution_hours"] or 0), item[0]),
        )
    )


def sla_breach_by_priority(tickets: Sequence[Ticket]) -> dict[str, dict]:
    """Breach count and percentage for each priority with a known target."""
    result: dict[str, dict] = {}
    for priority in PRIORITY_ORDER:
        group = [t for t in tickets if t.priority == priority]
        if not group:
            continue
        breaches = sum(1 for t in group if t.breached_sla)
        result[priority] = {
            "tickets": len(group),
            "target_hours": SLA_TARGETS_HOURS[priority],
            "breaches": breaches,
            "breach_pct": _round(100 * breaches / len(group), 1),
        }
    # Keep any unexpected priorities visible rather than silently dropping them.
    for priority in sorted({t.priority for t in tickets} - set(PRIORITY_ORDER)):
        group = [t for t in tickets if t.priority == priority]
        result[priority] = {
            "tickets": len(group),
            "target_hours": None,
            "breaches": None,
            "breach_pct": None,
        }
    return result


def week_start(day: date) -> date:
    """Monday of the week containing ``day``."""
    return day - timedelta(days=day.weekday())


def weekly_trend(tickets: Sequence[Ticket]) -> list[dict]:
    """Per-week volume, resolution, CSAT, and reopen rate (Monday-start)."""
    grouped: dict[date, list[Ticket]] = defaultdict(list)
    for ticket in tickets:
        grouped[week_start(ticket.date)].append(ticket)

    trend: list[dict] = []
    for monday in sorted(grouped):
        group = grouped[monday]
        csat_values = [t.csat for t in group if t.csat is not None]
        trend.append(
            {
                "week_start": monday.isoformat(),
                "tickets": len(group),
                "avg_resolution_hours": _mean([t.resolution_hours for t in group]),
                "csat_avg": _mean([float(v) for v in csat_values]),
                "csat_responses": len(csat_values),
                "reopen_rate_pct": _round(
                    100 * sum(1 for t in group if t.reopened) / len(group), 1
                ),
            }
        )
    return trend


def _trend_direction(trend: Sequence[dict]) -> dict:
    """Compare mean weekly volume in the first half vs the second half."""
    if len(trend) < 2:
        return {
            "direction": "insufficient data",
            "first_half_avg_weekly_tickets": None,
            "second_half_avg_weekly_tickets": None,
            "change_pct": None,
        }
    midpoint = len(trend) // 2
    first = [week["tickets"] for week in trend[:midpoint]]
    second = [week["tickets"] for week in trend[midpoint:]]
    first_avg = statistics.fmean(first)
    second_avg = statistics.fmean(second)
    change_pct = _round(100 * (second_avg - first_avg) / first_avg, 1) if first_avg else None
    if change_pct is None or abs(change_pct) < 5:
        direction = "broadly flat"
    elif change_pct > 0:
        direction = "increasing"
    else:
        direction = "decreasing"
    return {
        "direction": direction,
        "first_half_avg_weekly_tickets": _round(first_avg, 1),
        "second_half_avg_weekly_tickets": _round(second_avg, 1),
        "change_pct": change_pct,
    }


def build_insights(tickets: Sequence[Ticket], summary: dict) -> list[str]:
    """Plain-English observations derived directly from the summary numbers."""
    insights: list[str] = []
    total = summary["total_tickets"]

    by_category = summary["volume_by_category"]
    if by_category:
        top_category, top_count = next(iter(by_category.items()))
        insights.append(
            f"Top category: {top_category} with {top_count} tickets "
            f"({100 * top_count / total:.1f}% of volume)."
        )

    by_resolution = summary["resolution_by_category"]
    if by_resolution:
        slowest, stats = next(iter(by_resolution.items()))
        insights.append(
            f"Slowest category by average resolution: {slowest} at "
            f"{stats['avg_resolution_hours']:.2f}h average "
            f"({stats['tickets']} tickets, median "
            f"{stats['median_resolution_hours']:.2f}h)."
        )

    breach = summary["sla_breach_by_priority"]
    known = {k: v for k, v in breach.items() if v["breach_pct"] is not None}
    if known:
        worst_priority, worst = max(known.items(), key=lambda item: item[1]["breach_pct"])
        insights.append(
            f"Highest SLA-style breach rate: {worst_priority} at "
            f"{worst['breach_pct']:.1f}% ({worst['breaches']} of {worst['tickets']} "
            f"tickets over the {worst['target_hours']:g}h target)."
        )

    trend = summary["trend"]
    if trend["change_pct"] is not None:
        insights.append(
            f"Weekly volume is {trend['direction']}: "
            f"{trend['first_half_avg_weekly_tickets']:.1f} tickets/week in the "
            f"first half vs {trend['second_half_avg_weekly_tickets']:.1f} in the "
            f"second half ({trend['change_pct']:+.1f}%)."
        )

    if summary["csat_avg"] is not None:
        insights.append(
            f"CSAT averages {summary['csat_avg']:.2f}/5 from "
            f"{summary['csat_responses']} responses "
            f"({summary['csat_response_rate_pct']:.1f}% response rate); "
            f"reopen rate is {summary['reopen_rate_pct']:.1f}%."
        )
    return insights


def summarise(tickets: Sequence[Ticket]) -> dict:
    """Build the full summary dictionary used by every output format."""
    if not tickets:
        raise ValueError("Cannot summarise an empty ticket list")

    resolution = [t.resolution_hours for t in tickets]
    csat_values = [float(t.csat) for t in tickets if t.csat is not None]
    reopened = sum(1 for t in tickets if t.reopened)
    trend = weekly_trend(tickets)

    summary: dict = {
        "total_tickets": len(tickets),
        "date_range": {
            "start": min(t.date for t in tickets).isoformat(),
            "end": max(t.date for t in tickets).isoformat(),
        },
        "volume_by_category": volume_by(tickets, "category"),
        "volume_by_priority": {
            priority: volume_by(tickets, "priority")[priority]
            for priority in PRIORITY_ORDER
            if priority in volume_by(tickets, "priority")
        },
        "volume_by_channel": volume_by(tickets, "channel"),
        "volume_by_team": volume_by(tickets, "team"),
        "avg_resolution_hours": _mean(resolution),
        "median_resolution_hours": _median(resolution),
        "resolution_by_category": resolution_by_category(tickets),
        "sla_targets_hours": dict(SLA_TARGETS_HOURS),
        "sla_breach_by_priority": sla_breach_by_priority(tickets),
        "csat_avg": _mean(csat_values),
        "csat_responses": len(csat_values),
        "csat_response_rate_pct": _round(100 * len(csat_values) / len(tickets), 1),
        "reopened_tickets": reopened,
        "reopen_rate_pct": _round(100 * reopened / len(tickets), 1),
        "weekly_trend": trend,
        "trend": _trend_direction(trend),
    }
    # Any priority outside the known order still belongs in the volume counts.
    for priority, count in volume_by(tickets, "priority").items():
        summary["volume_by_priority"].setdefault(priority, count)
    summary["insights"] = build_insights(tickets, summary)
    return summary
