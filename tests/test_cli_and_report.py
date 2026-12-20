"""Tests for the CLI, text charts, JSON output, and HTML report."""

import contextlib
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from data_analysis_dashboard.analysis import Ticket, summarise
from data_analysis_dashboard.charts import svg_bar_chart, text_bar_chart
from data_analysis_dashboard.cli import format_text_report, main
from data_analysis_dashboard.report import render_html_report

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample_tickets.csv"


def sample_summary() -> dict:
    tickets = [
        Ticket("SIM-0001", date(2026, 1, 5), "Software", "High", "Email",
               4.0, 5, "agent_01", "Service Desk", False),
        Ticket("SIM-0002", date(2026, 1, 12), "Hardware <b>", "Low", "Chat",
               60.0, None, "agent_02", "Technical Support", True),
    ]
    return summarise(tickets)


class TextChartTests(unittest.TestCase):
    def test_bars_scale_to_maximum(self):
        lines = text_bar_chart({"Email": 10, "Chat": 5}, width=10)
        self.assertIn("##########", lines[0])
        self.assertIn("#####", lines[1])
        self.assertTrue(lines[0].endswith("10"))

    def test_empty_data(self):
        self.assertEqual(text_bar_chart({}), ["(no data)"])


class SvgChartTests(unittest.TestCase):
    def test_svg_escapes_labels_and_has_no_external_references(self):
        svg = svg_bar_chart({"A <script>": 3}, title="Test <chart>")
        self.assertIn("<svg", svg)
        self.assertIn("&lt;script&gt;", svg)
        self.assertNotIn("<script>", svg)


class HtmlReportTests(unittest.TestCase):
    def test_report_is_standalone(self):
        report = render_html_report(sample_summary())
        self.assertTrue(report.startswith("<!DOCTYPE html>"))
        self.assertIn("<style>", report)
        self.assertIn("<svg", report)
        # No external assets: nothing to fetch over the network.
        self.assertNotIn("http://", report.replace("http://www.w3.org/2000/svg", ""))
        self.assertNotIn("https://", report)
        self.assertNotIn("<link", report)
        self.assertNotIn("<script", report)

    def test_report_escapes_category_names(self):
        report = render_html_report(sample_summary())
        self.assertIn("Hardware &lt;b&gt;", report)
        self.assertNotIn("Hardware <b>", report)


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exit_code = main(argv)
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def test_text_report_on_sample_data(self):
        exit_code, stdout, _stderr = self.run_cli([str(SAMPLE)])
        self.assertEqual(exit_code, 0)
        self.assertIn("Tickets: 120", stdout)
        self.assertIn("Volume by category", stdout)
        self.assertIn("Weekly trend", stdout)
        self.assertIn("Insights", stdout)

    def test_json_output_is_valid_and_complete(self):
        exit_code, stdout, _stderr = self.run_cli([str(SAMPLE), "--json"])
        self.assertEqual(exit_code, 0)
        payload = json.loads(stdout)
        self.assertEqual(payload["total_tickets"], 120)
        for key in ("volume_by_category", "volume_by_priority",
                    "volume_by_channel", "avg_resolution_hours",
                    "median_resolution_hours", "sla_breach_by_priority",
                    "csat_avg", "reopen_rate_pct", "weekly_trend", "insights"):
            self.assertIn(key, payload)
        self.assertEqual(
            sum(payload["volume_by_category"].values()), payload["total_tickets"]
        )

    def test_html_flag_writes_report_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "report.html"
            exit_code, _stdout, stderr = self.run_cli(
                [str(SAMPLE), "--html", str(target)]
            )
            self.assertEqual(exit_code, 0)
            self.assertIn("Wrote HTML report", stderr)
            content = target.read_text(encoding="utf-8")
            self.assertIn("Support Operations Analysis", content)
            self.assertIn("<svg", content)

    def test_missing_file_returns_error_code(self):
        exit_code, _stdout, stderr = self.run_cli(["does-not-exist.csv"])
        self.assertEqual(exit_code, 2)
        self.assertIn("error:", stderr)

    def test_format_text_report_includes_insights(self):
        text = format_text_report(sample_summary())
        self.assertIn("Top category:", text)


if __name__ == "__main__":
    unittest.main()
