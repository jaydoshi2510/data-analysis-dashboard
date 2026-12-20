#!/usr/bin/env python3
"""Generate the simulated sample ticket data deterministically.

The output is fictional data for demonstration and testing only. It is not
exported from any real support system and contains no real people: agents are
``agent_01``-style aliases and every ticket is invented by this script.

Running the script again with the same seed reproduces
``data/sample_tickets.csv`` byte-for-byte:

    python3 scripts/generate_sample_data.py
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
TICKET_COUNT = 120
START_DATE = date(2026, 1, 5)  # a Monday
WEEKS = 8

# (category, relative weight, typical resolution hours)
CATEGORIES = [
    ("Account Access", 26, 3.0),
    ("Software", 24, 9.0),
    ("Network", 18, 12.0),
    ("Hardware", 14, 20.0),
    ("Email & Collaboration", 10, 6.0),
    ("Billing", 8, 14.0),
]
PRIORITIES = [("Critical", 6), ("High", 24), ("Medium", 48), ("Low", 22)]
CHANNELS = [("Email", 38), ("Portal", 30), ("Chat", 20), ("Phone", 12)]
TEAMS = ["Service Desk", "Technical Support", "Applications Support"]
AGENTS = [f"agent_{number:02d}" for number in range(1, 9)]

# Higher-priority tickets are worked faster in this simulation.
PRIORITY_SPEED = {"Critical": 0.35, "High": 0.6, "Medium": 1.0, "Low": 1.6}


def weighted_choice(rng: random.Random, options):
    return rng.choices(
        [option[0] for option in options],
        weights=[option[1] for option in options],
        k=1,
    )[0]


def generate_rows(seed: int = SEED, count: int = TICKET_COUNT) -> list[dict]:
    rng = random.Random(seed)
    typical_hours = {name: hours for name, _weight, hours in CATEGORIES}
    rows: list[dict] = []

    for index in range(1, count + 1):
        # Later weeks are slightly busier, so the weekly trend has a shape.
        week = rng.choices(range(WEEKS), weights=[10, 11, 12, 13, 14, 15, 16, 17])[0]
        day = START_DATE + timedelta(weeks=week, days=rng.randrange(5))  # Mon-Fri
        category = weighted_choice(rng, CATEGORIES)
        priority = weighted_choice(rng, PRIORITIES)
        channel = weighted_choice(rng, CHANNELS)

        base = typical_hours[category] * PRIORITY_SPEED[priority]
        # Log-normal-ish spread around the typical value, floored at 0.25h.
        resolution = max(0.25, rng.lognormvariate(mu=0.0, sigma=0.65) * base)
        resolution = round(resolution, 2)

        reopened = rng.random() < 0.07
        # About 70% of customers answer the CSAT survey. Slow or reopened
        # tickets score lower in this simulation.
        if rng.random() < 0.70:
            score = 5
            if resolution > 24:
                score -= 1
            if resolution > 48:
                score -= 1
            if reopened:
                score -= 1
            score += rng.choice([-1, 0, 0, 0])
            csat: int | str = max(1, min(5, score))
        else:
            csat = ""

        rows.append(
            {
                "ticket_id": f"SIM-{index:04d}",
                "date": day.isoformat(),
                "category": category,
                "priority": priority,
                "channel": channel,
                "resolution_hours": f"{resolution:.2f}",
                "csat": csat,
                "agent": rng.choice(AGENTS),
                "team": rng.choice(TEAMS),
                "reopened": str(reopened).lower(),
            }
        )

    rows.sort(key=lambda row: (row["date"], row["ticket_id"]))
    # Renumber after sorting so IDs run in date order.
    for index, row in enumerate(rows, start=1):
        row["ticket_id"] = f"SIM-{index:04d}"
    return rows


def main() -> None:
    output = Path(__file__).resolve().parents[1] / "data" / "sample_tickets.csv"
    rows = generate_rows()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} simulated tickets to {output}")


if __name__ == "__main__":
    main()
