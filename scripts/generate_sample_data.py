"""Generate a synthetic OTT subscriber dataset for churn analysis.

All records are made up. Churn is drawn from a logistic model with the
effects in `churn_score`, so the patterns found in this data reflect those
assumptions and say nothing about real subscribers.

Uses only the Python standard library.
"""

import argparse
import csv
import math
import random
from pathlib import Path

DEFAULT_ROWS = 5000
DEFAULT_SEED = 42
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "data" / "sample" / "ott_churn_sample.csv"

PLAN_FEES = {"Basic": 6.99, "Standard": 11.99, "Premium": 16.99}

COLUMNS = [
    "customer_id",
    "age",
    "region",
    "plan",
    "monthly_fee",
    "billing_cycle",
    "payment_method",
    "auto_renew",
    "tenure_months",
    "primary_device",
    "favorite_genre",
    "profiles",
    "avg_weekly_watch_hours",
    "days_since_last_login",
    "support_tickets_90d",
    "payment_failures_90d",
    "churned",
]


def weighted(rng, options):
    """Pick one key from a {value: weight} mapping."""
    return rng.choices(list(options), weights=list(options.values()), k=1)[0]


def make_features(rng, index):
    plan = weighted(rng, {"Basic": 40, "Standard": 40, "Premium": 20})
    billing_cycle = weighted(rng, {"Monthly": 75, "Annual": 25})
    # Many subscribers are recent, a few have stayed for years.
    tenure = min(72, 1 + int(rng.expovariate(1 / 16)))
    watch_hours = round(min(60.0, rng.gammavariate(2.0, 4.0)), 1)
    # Light viewers tend to have been away longer.
    idle_scale = 3 + 40 / (1 + watch_hours)
    days_idle = min(90, int(rng.expovariate(1 / idle_scale)))

    return {
        "customer_id": f"CUST{index:06d}",
        "age": int(min(75, max(18, rng.gauss(35, 12)))),
        "region": weighted(rng, {"North": 28, "South": 30, "East": 20, "West": 22}),
        "plan": plan,
        "monthly_fee": PLAN_FEES[plan],
        "billing_cycle": billing_cycle,
        "payment_method": weighted(
            rng, {"Credit Card": 40, "Debit Card": 25, "Digital Wallet": 25, "Bank Transfer": 10}
        ),
        "auto_renew": "Yes" if rng.random() < 0.78 else "No",
        "tenure_months": tenure,
        "primary_device": weighted(rng, {"Smart TV": 38, "Mobile": 36, "Laptop": 18, "Tablet": 8}),
        "favorite_genre": weighted(
            rng, {"Drama": 28, "Comedy": 22, "Action": 20, "Sports": 14, "Kids": 8, "Documentary": 8}
        ),
        "profiles": weighted(rng, {1: 35, 2: 30, 3: 20, 4: 15}),
        "avg_weekly_watch_hours": watch_hours,
        "days_since_last_login": days_idle,
        "support_tickets_90d": weighted(rng, {0: 72, 1: 18, 2: 7, 3: 3}),
        "payment_failures_90d": weighted(rng, {0: 86, 1: 10, 2: 3, 3: 1}),
    }


def churn_score(row):
    """Log-odds of cancelling in the 30 days after the snapshot."""
    score = -1.55
    score += 0.045 * row["days_since_last_login"]
    score -= 0.07 * row["avg_weekly_watch_hours"]
    score -= 0.025 * row["tenure_months"]
    score += 0.45 * row["support_tickets_90d"]
    score += 0.70 * row["payment_failures_90d"]
    score -= 0.15 * (row["profiles"] - 1)
    if row["billing_cycle"] == "Annual":
        score -= 0.90
    if row["auto_renew"] == "No":
        score += 1.10
    if row["plan"] == "Premium":
        score += 0.20
    return score


def generate(rows=DEFAULT_ROWS, seed=DEFAULT_SEED):
    rng = random.Random(seed)
    records = []
    for index in range(1, rows + 1):
        row = make_features(rng, index)
        probability = 1 / (1 + math.exp(-churn_score(row)))
        row["churned"] = 1 if rng.random() < probability else 0
        records.append(row)
    return records


def write_csv(records, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rows", type=int, default=DEFAULT_ROWS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.rows < 1:
        parser.error("--rows must be at least 1")

    records = generate(args.rows, args.seed)
    write_csv(records, args.output)
    churn_rate = sum(r["churned"] for r in records) / len(records)
    print(f"Wrote {len(records)} rows to {args.output} (churn rate {churn_rate:.1%})")


if __name__ == "__main__":
    main()
