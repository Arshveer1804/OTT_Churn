"""Print churn rates by subscriber segment.

Uses only the Python standard library.
"""

import argparse
import csv
from pathlib import Path

DEFAULT_INPUT = Path(__file__).resolve().parents[1] / "data" / "sample" / "ott_churn_sample.csv"

CATEGORICAL = [
    "plan",
    "billing_cycle",
    "auto_renew",
    "payment_method",
    "primary_device",
    "region",
]

# column -> list of (label, inclusive upper bound); None means no upper bound.
BANDS = {
    "tenure_months": [("1-3", 3), ("4-12", 12), ("13-24", 24), ("25+", None)],
    "avg_weekly_watch_hours": [("0-2", 2), ("2-5", 5), ("5-10", 10), ("10+", None)],
    "days_since_last_login": [("0-7", 7), ("8-14", 14), ("15-30", 30), ("31+", None)],
    "support_tickets_90d": [("0", 0), ("1", 1), ("2+", None)],
    "payment_failures_90d": [("0", 0), ("1", 1), ("2+", None)],
}


def load(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def band_label(value, bands):
    for label, upper in bands:
        if upper is None or value <= upper:
            return label
    raise ValueError(f"No band for {value}")


def churn_by(rows, key):
    """Return {group: (customers, churn_rate)} where key maps a row to a group."""
    totals = {}
    for row in rows:
        group = key(row)
        count, churned = totals.get(group, (0, 0))
        totals[group] = (count + 1, churned + int(row["churned"]))
    return {group: (count, churned / count) for group, (count, churned) in totals.items()}


def print_table(title, stats, order):
    print(f"\n{title}")
    for group in order:
        if group not in stats:
            continue
        count, rate = stats[group]
        print(f"  {group:<16} {count:>6} customers   churn {rate:6.1%}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()

    rows = load(args.input)
    if not rows:
        parser.error(f"{args.input} has no data rows")

    overall = sum(int(r["churned"]) for r in rows) / len(rows)
    print(f"Customers: {len(rows)}   Overall churn: {overall:.1%}")

    for column in CATEGORICAL:
        stats = churn_by(rows, lambda r: r[column])
        order = sorted(stats, key=lambda g: stats[g][1], reverse=True)
        print_table(column, stats, order)

    for column, bands in BANDS.items():
        stats = churn_by(rows, lambda r: band_label(float(r[column]), bands))
        print_table(column, stats, [label for label, _ in bands])


if __name__ == "__main__":
    main()
