# Data Analysis Dashboard — Support Operations

A Python command-line tool that analyses support-ticket CSV data and reports
volume, resolution time, SLA-style breaches, customer satisfaction (CSAT),
reopen rate, and weekly trend — as a terminal report with text bar charts,
as JSON, or as a standalone HTML report with inline SVG charts.

Built with the **Python 3.10+ standard library only**: no packages to install,
no database, no network access.

> **Data note:** the bundled dataset is **simulated**. It contains 120 fictional
> tickets (`SIM-0001` … `SIM-0120`, agents `agent_01` … `agent_08`) generated
> deterministically by [`scripts/generate_sample_data.py`](scripts/generate_sample_data.py)
> with a fixed seed. It is not exported from any real support system and
> contains no real customers, tickets, or people.

## Problem

Support teams generate ticket data every day, but the raw export rarely
answers the operational questions directly:

- Which categories drive the most volume, and which take longest to resolve?
- Are high-priority tickets actually being resolved inside their targets?
- Is demand trending up or down week over week?
- How satisfied are customers, and how often do tickets reopen?

This project turns a plain CSV export into those answers in one command, in
formats that suit different audiences: a quick terminal summary for the
analyst, JSON for downstream tooling, and a single self-contained HTML file
that can be shared with non-technical readers.

## Features

- **Volume breakdowns** by category, priority, channel, and team, with
  terminal text bar charts.
- **Resolution time**: overall average and median (the median matters —
  resolution times are right-skewed, so a few long tickets pull the average
  up), plus average/median per category.
- **SLA-style breach rate by priority** against illustrative targets
  (Critical 4h, High 8h, Medium 24h, Low 48h; a ticket breaches only when
  resolution time is strictly over target).
- **CSAT** average, response count, and response rate — blank CSAT values are
  treated as "no response" and excluded from the average rather than counted
  as zero.
- **Reopen rate** overall and per week.
- **Weekly trend** (Monday-start weeks): volume, average resolution, CSAT,
  and reopen rate per week, plus a trend-direction summary comparing average
  weekly volume in the first half of the period with the second half.
- **Insights section**: top category, slowest category, highest breach rate,
  trend direction, and a CSAT/reopen summary — each derived directly from the
  computed numbers.
- **`--json` output** of the full summary for scripting or further analysis.
- **`--html PATH` report**: one standalone HTML file with inline CSS and
  inline SVG bar charts. No external assets, fonts, scripts, or CDN links, so
  it works offline and can be emailed as a single attachment.
- **Input validation**: required-column checks and row-level error messages
  that name the offending CSV line.
- **Deterministic sample data**: re-running the generator reproduces the
  bundled CSV exactly.

## Tech stack

| Area | Choice |
| --- | --- |
| Language | Python 3.10+ |
| Dependencies | None — standard library only (`csv`, `statistics`, `argparse`, `dataclasses`, `json`, `html`, `collections`, `datetime`) |
| Interface | CLI (`python3 -m data_analysis_dashboard`) |
| Charts | Hand-rendered text bars and inline SVG (no charting library) |
| Tests | `unittest` (26 tests) |

## Setup

```bash
git clone https://github.com/jaydoshi2510/data-analysis-dashboard.git
cd data-analysis-dashboard
```

That is all — there is nothing to install. You only need Python 3.10 or newer
(`python3 --version`).

## Usage

### Terminal report (bundled sample data)

```bash
python3 -m data_analysis_dashboard
```

Real output from running that command on the bundled sample data:

```text
Support Operations Analysis (simulated sample data)
====================================================
Tickets: 120  (2026-01-05 to 2026-02-27)
Resolution: avg 12.14h, median 7.52h
CSAT: 4.55/5 (92 responses, 76.7% response rate)
Reopened: 7 tickets (5.8%)

Volume by category
------------------
Software              | ################################ 34
Network               | ######################           23
Account Access        | ###################              20
Hardware              | ##################               19
Billing               | #############                    14
Email & Collaboration | #########                        10

Volume by priority
------------------
Critical | ###                              5
High     | ############                     24
Medium   | ################################ 62
Low      | ###############                  29

Volume by channel
-----------------
Portal | ################################ 47
Email  | ##########################       38
Chat   | ################                 24
Phone  | #######                          11

Volume by team
--------------
Technical Support    | ################################ 44
Service Desk         | ##############################   41
Applications Support | #########################        35

Resolution time by category
---------------------------
Hardware                 n=19  avg  21.24h  median  13.58h
Network                  n=23  avg  14.56h  median  11.75h
Email & Collaboration    n=10  avg  12.22h  median   8.63h
Billing                  n=14  avg  11.37h  median   8.53h
Software                 n=34  avg  11.02h  median   6.79h
Account Access           n=20  avg   3.09h  median   2.05h

SLA-style breaches by priority
------------------------------
Critical  n=5   target 4h  breaches 1 (20.0%)
High      n=24  target 8h  breaches 8 (33.3%)
Medium    n=62  target 24h  breaches 7 (11.3%)
Low       n=29  target 48h  breaches 3 (10.3%)
Critical | ###################              20.0%
High     | ################################ 33.3%
Medium   | ###########                      11.3%
Low      | ##########                       10.3%

Weekly trend (week starting Monday)
-----------------------------------
2026-01-05 | ##########################       18
2026-01-12 | ###################              13
2026-01-19 | ######################           15
2026-01-26 | ###############                  10
2026-02-02 | #################                12
2026-02-09 | ####################             14
2026-02-16 | #######################          16
2026-02-23 | ################################ 22
2026-01-05  tickets 18  avg resolution  16.10h  CSAT 4.33  reopen 0.0%
2026-01-12  tickets 13  avg resolution   5.96h  CSAT 4.86  reopen 7.7%
2026-01-19  tickets 15  avg resolution   9.12h  CSAT 4.73  reopen 0.0%
2026-01-26  tickets 10  avg resolution  11.28h  CSAT 4.67  reopen 20.0%
2026-02-02  tickets 12  avg resolution  14.76h  CSAT 4.45  reopen 25.0%
2026-02-09  tickets 14  avg resolution   9.85h  CSAT 4.46  reopen 7.1%
2026-02-16  tickets 16  avg resolution  20.62h  CSAT 4.40  reopen 0.0%
2026-02-23  tickets 22  avg resolution   8.85h  CSAT 4.68  reopen 0.0%

Insights
--------
- Top category: Software with 34 tickets (28.3% of volume).
- Slowest category by average resolution: Hardware at 21.24h average (19 tickets, median 13.58h).
- Highest SLA-style breach rate: High at 33.3% (8 of 24 tickets over the 8h target).
- Weekly volume is increasing: 14.0 tickets/week in the first half vs 16.0 in the second half (+14.3%).
- CSAT averages 4.55/5 from 92 responses (76.7% response rate); reopen rate is 5.8%.
```

### Your own CSV

```bash
python3 -m data_analysis_dashboard path/to/tickets.csv
```

The CSV must have this header (see [Data format](#data-format) below).
`data/sample_tickets.csv` is used when no path is given.

### JSON output

```bash
python3 -m data_analysis_dashboard --json
```

```json
{
  "total_tickets": 120,
  "date_range": {
    "start": "2026-01-05",
    "end": "2026-02-27"
  },
  "volume_by_category": {
    "Software": 34,
    "Network": 23,
    "Account Access": 20,
    "Hardware": 19,
    "Billing": 14,
    "Email & Collaboration": 10
  },
  "volume_by_priority": {
    "Critical": 5,
    "High": 24,
    "Medium": 62,
    "Low": 29
  },
  "avg_resolution_hours": 12.14,
  "median_resolution_hours": 7.52
}
```

(Excerpt of the real output; the full document also includes channel/team
volume, per-category resolution, SLA breaches, CSAT, reopen rate, the weekly
trend, and insights.)

### HTML report

```bash
python3 -m data_analysis_dashboard --html report.html
# Wrote HTML report to report.html   (printed to stderr)
```

Open `report.html` in any browser. It is a single standalone file — inline
CSS and inline SVG bar charts for category volume, channel volume, weekly
volume, and breach rate, plus summary cards, tables, and insights. `--html`
can be combined with `--json`; the confirmation message goes to stderr so
stdout stays machine-readable.

### Regenerate the sample data

```bash
python3 scripts/generate_sample_data.py
# Wrote 120 simulated tickets to .../data/sample_tickets.csv
```

The generator uses a fixed seed (`42`), so this reproduces the committed CSV
exactly.

### Run the tests

```bash
python3 -m unittest discover -s tests -v
# Ran 26 tests in 0.013s
# OK
```

## Data format

| Column | Example | Notes |
| --- | --- | --- |
| `ticket_id` | `SIM-0001` | Unique ticket identifier |
| `date` | `2026-01-05` | ISO date the ticket was opened |
| `category` | `Software` | Issue category |
| `priority` | `High` | `Critical`, `High`, `Medium`, or `Low` |
| `channel` | `Portal` | How the ticket arrived (Email, Portal, Chat, Phone) |
| `resolution_hours` | `7.52` | Hours to resolve |
| `csat` | `5` | 1–5, or blank when the customer did not respond |
| `agent` | `agent_01` | Handling agent (alias in the sample data) |
| `team` | `Service Desk` | Handling team |
| `reopened` | `false` | `true`/`false` (also accepts `yes`/`no`, `1`/`0`) |

Method notes:

- **Weeks** start on Monday; a ticket belongs to the week of its `date`.
- **Trend direction** compares mean weekly volume in the first half of the
  period with the second half; a change under 5% is reported as broadly flat.
- **SLA-style targets** (Critical 4h, High 8h, Medium 24h, Low 48h) are
  illustrative values defined in `analysis.py`, not any real organisation's
  SLA. Priorities outside that set are still counted in volume and reported
  as having no target.
- **CSAT** averages only over responses; the response rate is reported
  alongside so a high average from few responses is not over-read.

## Project structure

```text
data-analysis-dashboard/
├── data/
│   └── sample_tickets.csv          # 120 simulated tickets (seeded, fictional)
├── data_analysis_dashboard/
│   ├── __init__.py
│   ├── __main__.py                 # python3 -m data_analysis_dashboard
│   ├── analysis.py                 # loading, validation, statistics, insights
│   ├── charts.py                   # text bar charts + inline SVG bar charts
│   ├── cli.py                      # argparse CLI and terminal report
│   └── report.py                   # standalone HTML report (inline CSS/SVG)
├── scripts/
│   └── generate_sample_data.py     # deterministic sample-data generator
├── tests/
│   ├── test_analysis.py            # loading, summary, SLA, weekly trend
│   └── test_cli_and_report.py      # CLI, JSON, HTML, charts
├── .gitignore
├── LICENSE
└── README.md
```

## What this demonstrates

This is a **portfolio project**, built to practise data-analysis skills on a
support-operations problem I understand from IT support / application support
work, as I expand toward data-focused roles. To be clear about what it is and
is not:

- The data is **simulated** and the SLA targets are illustrative — this does
  not use, and does not claim, any employer's real ticket data.
- It does **not** claim professional data-analyst experience. What it shows is
  the work itself:
  - cleaning and validating tabular data (typed parsing, missing-value
    handling for CSAT, row-level error reporting);
  - choosing appropriate summary statistics (median alongside mean for skewed
    resolution times, response rate alongside CSAT);
  - segmenting by category/priority/channel/team and analysing change over
    time with weekly aggregation;
  - turning numbers into plain-English insights that trace back to the data;
  - presenting the same analysis for different audiences (terminal, JSON,
    standalone HTML with hand-built SVG charts);
  - writing the analysis as small, tested, dependency-free Python modules
    (26 `unittest` tests covering calculations, edge cases, CLI behaviour,
    and HTML escaping/standalone-ness).

## Future improvements

- Filters: `--from`/`--to` date range and `--category`/`--team` slicing.
- Percentiles (p90 resolution time) and breach analysis by category as well
  as priority.
- Configurable SLA targets via a small JSON/TOML config file instead of
  constants.
- Agent/team workload views, with appropriate caveats about comparing people
  on ticket counts alone.
- A pandas-based version of the same analysis, to compare approaches and
  practise the library on identical inputs/outputs.
- CSV export of the summary tables for spreadsheet follow-up.

## License

MIT — see [LICENSE](LICENSE). Copyright © 2026 Jay Doshi.
