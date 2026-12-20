"""Tests for loading, summary statistics, SLA breaches, and weekly trend."""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from data_analysis_dashboard.analysis import (
    Ticket,
    load_tickets,
    sla_breach_by_priority,
    summarise,
    volume_by,
    week_start,
    weekly_trend,
)


def make_ticket(**overrides) -> Ticket:
    defaults = dict(
        ticket_id="SIM-0001",
        date=date(2026, 1, 5),  # Monday
        category="Software",
        priority="Medium",
        channel="Email",
        resolution_hours=10.0,
        csat=5,
        agent="agent_01",
        team="Service Desk",
        reopened=False,
    )
    defaults.update(overrides)
    return Ticket(**defaults)


class LoadTicketsTests(unittest.TestCase):
    def _write_csv(self, text: str) -> Path:
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, encoding="utf-8"
        )
        handle.write(text)
        handle.close()
        self.addCleanup(Path(handle.name).unlink, missing_ok=True)
        return Path(handle.name)

    def test_loads_and_converts_types(self):
        path = self._write_csv(
            "ticket_id,date,category,priority,channel,resolution_hours,"
            "csat,agent,team,reopened\n"
            "SIM-0001,2026-01-05,Software,High,Chat,3.5,4,agent_01,"
            "Service Desk,true\n"
            "SIM-0002,2026-01-06,Network,Low,Email,50,,agent_02,"
            "Technical Support,false\n"
        )
        tickets = load_tickets(path)
        self.assertEqual(len(tickets), 2)
        self.assertEqual(tickets[0].date, date(2026, 1, 5))
        self.assertEqual(tickets[0].resolution_hours, 3.5)
        self.assertEqual(tickets[0].csat, 4)
        self.assertTrue(tickets[0].reopened)
        self.assertIsNone(tickets[1].csat)  # blank CSAT means no response
        self.assertFalse(tickets[1].reopened)

    def test_missing_column_is_rejected(self):
        path = self._write_csv("ticket_id,date\nSIM-0001,2026-01-05\n")
        with self.assertRaises(ValueError):
            load_tickets(path)

    def test_invalid_row_reports_line_number(self):
        path = self._write_csv(
            "ticket_id,date,category,priority,channel,resolution_hours,"
            "csat,agent,team,reopened\n"
            "SIM-0001,not-a-date,Software,High,Chat,3.5,4,agent_01,"
            "Service Desk,true\n"
        )
        with self.assertRaisesRegex(ValueError, "row 2"):
            load_tickets(path)

    def test_sample_data_loads(self):
        sample = Path(__file__).resolve().parents[1] / "data" / "sample_tickets.csv"
        tickets = load_tickets(sample)
        self.assertEqual(len(tickets), 120)
        self.assertTrue(all(t.ticket_id.startswith("SIM-") for t in tickets))


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.tickets = [
            make_ticket(ticket_id="1", category="Software", priority="High",
                        channel="Email", resolution_hours=4.0, csat=5),
            make_ticket(ticket_id="2", category="Software", priority="High",
                        channel="Chat", resolution_hours=12.0, csat=3,
                        reopened=True),
            make_ticket(ticket_id="3", category="Hardware", priority="Low",
                        channel="Email", resolution_hours=60.0, csat=None),
            make_ticket(ticket_id="4", category="Hardware", priority="Medium",
                        channel="Portal", resolution_hours=24.0, csat=4,
                        date=date(2026, 1, 12)),
        ]
        self.summary = summarise(self.tickets)

    def test_volume_counts(self):
        self.assertEqual(self.summary["total_tickets"], 4)
        self.assertEqual(self.summary["volume_by_category"],
                         {"Hardware": 2, "Software": 2})
        self.assertEqual(self.summary["volume_by_channel"]["Email"], 2)
        # Priority volume follows severity order, not alphabetical order.
        self.assertEqual(list(self.summary["volume_by_priority"]),
                         ["High", "Medium", "Low"])

    def test_average_and_median_resolution(self):
        self.assertEqual(self.summary["avg_resolution_hours"], 25.0)
        self.assertEqual(self.summary["median_resolution_hours"], 18.0)

    def test_csat_ignores_missing_responses(self):
        self.assertEqual(self.summary["csat_avg"], 4.0)
        self.assertEqual(self.summary["csat_responses"], 3)
        self.assertEqual(self.summary["csat_response_rate_pct"], 75.0)

    def test_reopen_rate(self):
        self.assertEqual(self.summary["reopened_tickets"], 1)
        self.assertEqual(self.summary["reopen_rate_pct"], 25.0)

    def test_date_range(self):
        self.assertEqual(self.summary["date_range"],
                         {"start": "2026-01-05", "end": "2026-01-12"})

    def test_insights_name_top_and_slowest_category(self):
        joined = " ".join(self.summary["insights"])
        self.assertIn("Top category:", joined)
        self.assertIn("Slowest category", joined)
        self.assertIn("Hardware", joined)

    def test_empty_list_is_rejected(self):
        with self.assertRaises(ValueError):
            summarise([])


class SlaTests(unittest.TestCase):
    def test_breach_is_strictly_over_target(self):
        at_target = make_ticket(priority="High", resolution_hours=8.0)
        over_target = make_ticket(priority="High", resolution_hours=8.01)
        self.assertFalse(at_target.breached_sla)
        self.assertTrue(over_target.breached_sla)

    def test_breach_percentage_by_priority(self):
        tickets = [
            make_ticket(priority="Critical", resolution_hours=2.0),
            make_ticket(priority="Critical", resolution_hours=6.0),
            make_ticket(priority="Low", resolution_hours=10.0),
        ]
        result = sla_breach_by_priority(tickets)
        self.assertEqual(result["Critical"]["breaches"], 1)
        self.assertEqual(result["Critical"]["breach_pct"], 50.0)
        self.assertEqual(result["Low"]["breach_pct"], 0.0)


class WeeklyTrendTests(unittest.TestCase):
    def test_week_start_is_monday(self):
        self.assertEqual(week_start(date(2026, 1, 11)), date(2026, 1, 5))  # Sunday
        self.assertEqual(week_start(date(2026, 1, 5)), date(2026, 1, 5))  # Monday

    def test_weekly_grouping(self):
        tickets = [
            make_ticket(date=date(2026, 1, 5), resolution_hours=10.0),
            make_ticket(date=date(2026, 1, 7), resolution_hours=20.0, csat=None),
            make_ticket(date=date(2026, 1, 12), resolution_hours=30.0, reopened=True),
        ]
        trend = weekly_trend(tickets)
        self.assertEqual([week["week_start"] for week in trend],
                         ["2026-01-05", "2026-01-12"])
        self.assertEqual(trend[0]["tickets"], 2)
        self.assertEqual(trend[0]["avg_resolution_hours"], 15.0)
        self.assertEqual(trend[1]["reopen_rate_pct"], 100.0)

    def test_volume_by_sorts_by_count_then_name(self):
        tickets = [
            make_ticket(category="Network"),
            make_ticket(category="Billing"),
            make_ticket(category="Network"),
        ]
        self.assertEqual(list(volume_by(tickets, "category")), ["Network", "Billing"])


if __name__ == "__main__":
    unittest.main()
