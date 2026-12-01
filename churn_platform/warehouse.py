"""Warehouse access: data quality gates and renewal-outcome labels."""

import sqlite3

from . import config as cfg


def connect(db_path, read_only=False):
    if read_only:
        db = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    else:
        db = sqlite3.connect(str(db_path))
    db.row_factory = sqlite3.Row
    return db


def scalar(db, sql, params=()):
    return db.execute(sql, params).fetchone()[0]


def labels(db, snapshot_days, data_through):
    """Run sql/labels.sql for the given snapshot dates."""
    db.execute("DROP TABLE IF EXISTS temp.snapshots")
    db.execute("CREATE TEMP TABLE snapshots (snapshot_date INTEGER, data_through INTEGER)")
    db.executemany("INSERT INTO snapshots VALUES (?, ?)", [(s, data_through) for s in snapshot_days])
    sql = (cfg.SQL_DIR / "labels.sql").read_text(encoding="utf-8")
    return db.execute(sql).fetchall()


def quality_gates(db, data_through):
    """Section 6 gates. Scoring must stop if any gate fails."""
    gates = []

    def gate(name, passed, detail):
        gates.append({"name": name, "passed": bool(passed), "detail": detail})

    latest = scalar(db, "SELECT MAX(ingested_at) FROM play_session")
    lag = None if latest is None else data_through - latest
    gate("Freshness under 24 hours", lag is not None and lag <= 0,
         "no play data" if lag is None else f"latest play data is {lag} day(s) behind")

    count_sql = "SELECT COUNT(*) FROM play_session WHERE play_date = ?"
    day = data_through - 2  # last day with late arrivals complete
    today = scalar(db, count_sql, (day,))
    baseline = sum(scalar(db, count_sql, (day - 7 * w,)) for w in range(1, 5)) / 4
    change = (today - baseline) / baseline if baseline else None
    gate("Daily rows within 30% of weekday baseline",
         change is not None and abs(change) <= 0.30,
         "no baseline" if change is None else f"{today} rows, {change:+.1%} vs baseline")

    total = scalar(db, "SELECT COUNT(*) FROM subscription_period")
    nulls = scalar(db, """SELECT COUNT(*) FROM subscription_period
        WHERE user_id IS NULL OR plan_id IS NULL OR start_date IS NULL OR end_date IS NULL
           OR billing_owner IS NULL OR mandate_type IS NULL OR auto_renew IS NULL""")
    rate = nulls / total if total else 1.0
    gate("Null rate on P0 billing fields under 2%", rate < 0.02, f"{rate:.2%} of periods")

    overlaps = scalar(db, """SELECT COUNT(*) FROM (
        SELECT user_id FROM subscription_period
        WHERE billing_owner = 'direct' AND start_date <= ? AND end_date > ?
        GROUP BY user_id HAVING COUNT(*) > 1)""", (data_through, data_through))
    gate("One active direct period per user", overlaps == 0, f"{overlaps} user(s) with overlaps")

    billed = scalar(db, """SELECT COALESCE(SUM(amount), 0) FROM subscription_period
        WHERE billing_owner = 'direct' AND start_date <= ?""", (data_through,))
    # A recovered retry pays for the following period, which also logs a success row.
    paid = scalar(db, "SELECT COALESCE(SUM(amount), 0) FROM payment_attempt WHERE status = 'success'")
    gap = abs(billed - paid) / billed if billed else 1.0
    gate("Billing totals reconcile within 0.5%", gap <= 0.005, f"gap {gap:.3%}")
    return gates
