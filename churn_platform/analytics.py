"""Operational figures for the cockpit: subscribers, activity, content, complaints
and payments, as of the data cut-off.

Viewing, content and quality figures leave out child profiles.
"""

from datetime import date
from statistics import median

MONTHS = 12
WEEKS = 26
GRACE_DAYS = 30
TENURE_BANDS = [("Under 3 months", 91), ("3–12 months", 366), ("1–2 years", 731), ("Over 2 years", None)]
RECENCY_BANDS = [("Last 7 days", 6), ("8–14 days ago", 13), ("15–30 days ago", 29), ("Over 30 days or never", None)]
SOURCES = {"tournament": "Sports", "series": "Series and TV", "film": "New films", "library": "Library"}


def month_windows(as_of, count=MONTHS):
    """[(label, first day, last day)] for the months ending with the cut-off month."""
    end = date.fromordinal(as_of)
    windows = []
    year, month = end.year, end.month
    for _ in range(count):
        first = date(year, month, 1).toordinal()
        following = date(year + month // 12, month % 12 + 1, 1).toordinal()
        windows.append((f"{year}-{month:02d}", first, min(as_of, following - 1)))
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return windows[::-1]


def _band(value, bands):
    return next(name for name, upper in bands if upper is None or value <= upper)


def _tally(values):
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return sorted(counts.items(), key=lambda kv: -kv[1])


def users(db, accounts, as_of):
    periods = db.execute("SELECT user_id, plan_id, start_date, end_date FROM subscription_period").fetchall()
    by_user = {}
    for row in periods:
        by_user.setdefault(row["user_id"], []).append(row)

    def lapsed(row):
        return not any(n["end_date"] > row["end_date"] and n["start_date"] <= row["end_date"] + GRACE_DAYS
                       for n in by_user[row["user_id"]])

    monthly = []
    for label, first, last in month_windows(as_of):
        paying = {r["user_id"] for r in periods if r["start_date"] <= last < r["end_date"]}
        ended = [r for r in periods if first <= r["end_date"] <= last]
        # A lapse is only known once the grace period has passed for the whole month.
        known = last + GRACE_DAYS <= as_of
        monthly.append({
            "month": label, "paying": len(paying),
            "joined": sum(first <= a["signup_date"] <= last for a in accounts.values()),
            "lapsed": sum(lapsed(r) for r in ended) if known else None})

    current = {}
    for row in periods:
        if row["start_date"] <= as_of < row["end_date"]:
            current[row["user_id"]] = row["plan_id"]
    people = [accounts[u] for u in current]
    return {
        "current": len(current), "monthly": monthly,
        "by_plan": _tally(current.values()),
        "by_billing": _tally(a["billing_owner"] for a in people),
        "by_region": _tally(a["region"] for a in people),
        "by_language": _tally(a["language_pref"] for a in people),
        "by_tenure": [(name, sum(_band(as_of - a["signup_date"], TENURE_BANDS) == name for a in people))
                      for name, _ in TENURE_BANDS],
        "consented": sum(bool(a["consent_marketing"]) for a in people),
        "child_profiles": sum(not a["adult_flag"] for a in people),
    }, current


def activity(db, accounts, current, as_of):
    start = as_of - 7 * WEEKS
    weeks = [{"from": date.fromordinal(as_of - 7 * k - 6).isoformat(), "viewers": 0, "hours": 0.0,
              "live_hours": 0.0, "sports_hours": 0.0, "rebuffer_pct": 0.0, "error_rate": 0.0}
             for k in range(WEEKS)]
    seen = [set() for _ in range(WEEKS)]
    stall, errors, sessions = [0.0] * WEEKS, [0] * WEEKS, [0] * WEEKS
    last_play = {}
    for row in db.execute("""SELECT p.user_id, p.play_date, p.minutes, p.live_flag, p.rebuffer_min,
            p.error_flag, c.type FROM play_session p JOIN dim_content c USING (content_id)
            JOIN dim_account a ON a.user_id = p.user_id WHERE a.adult_flag = 1 AND p.play_date <= ?""", (as_of,)):
        user, day = row[0], row[1]
        last_play[user] = max(day, last_play.get(user, 0))
        if day <= start:
            continue
        k = (as_of - day) // 7
        seen[k].add(user)
        weeks[k]["hours"] += row[2] / 60
        weeks[k]["live_hours"] += row[2] / 60 if row[3] else 0
        weeks[k]["sports_hours"] += row[2] / 60 if row[6] == "tournament" else 0
        stall[k] += row[4]
        errors[k] += row[5]
        sessions[k] += 1
    for k, week in enumerate(weeks):
        week["viewers"] = len(seen[k])
        week["rebuffer_pct"] = round(100 * stall[k] / (60 * week["hours"]), 2) if week["hours"] else 0.0
        week["error_rate"] = round(errors[k] / sessions[k], 4) if sessions[k] else 0.0
        for key in ("hours", "live_hours", "sports_hours"):
            week[key] = round(week[key])
    adults = [u for u in current if accounts[u]["adult_flag"]]
    recency = [_band(as_of - last_play[u] if u in last_play else 10 ** 6, RECENCY_BANDS) for u in adults]
    return {"weeks": weeks[::-1], "adult_subscribers": len(adults),
            "recency": [(name, recency.count(name)) for name, _ in RECENCY_BANDS]}


def content(db, as_of):
    base = """FROM play_session p JOIN dim_content c USING (content_id)
        JOIN dim_account a ON a.user_id = p.user_id
        WHERE a.adult_flag = 1 AND p.play_date > ? AND p.play_date <= ?"""
    window = (as_of - 30, as_of)
    titles = [dict(r) for r in db.execute(f"""SELECT c.content_id AS id, c.title, c.type, c.featured,
        ROUND(SUM(p.minutes) / 60) AS hours, COUNT(DISTINCT p.user_id) AS viewers {base}
        AND c.type != 'library' GROUP BY c.content_id ORDER BY hours DESC LIMIT 12""", window)]
    kinds = [(SOURCES[r[0]], r[1]) for r in db.execute(
        f"SELECT c.type, ROUND(SUM(p.minutes) / 60) {base} GROUP BY c.type ORDER BY 2 DESC", window)]
    languages = [tuple(r) for r in db.execute(
        f"SELECT a.language_pref, ROUND(SUM(p.minutes) / 60) {base} GROUP BY 1 ORDER BY 2 DESC", window)]
    return {"top_titles": titles, "by_type": kinds, "by_language": languages}


def complaints(db, current, accounts, as_of):
    tickets = db.execute("SELECT * FROM support_ticket WHERE opened_date <= ?", (as_of,)).fetchall()
    categories = ["playback", "billing", "account"]
    monthly = [{"month": label, **{c: sum(first <= t["opened_date"] <= last and t["category"] == c for t in tickets)
                                   for c in categories}}
               for label, first, last in month_windows(as_of)]
    open_now = [t for t in tickets if t["resolved_date"] is None or t["resolved_date"] > as_of]
    resolution = []
    for category in categories:
        days = [t["resolved_date"] - t["opened_date"] for t in tickets
                if t["category"] == category and t["opened_date"] > as_of - 180
                and t["resolved_date"] is not None and t["resolved_date"] <= as_of]
        resolution.append((category, median(days) if days else None))
    recent = [t["user_id"] for t in tickets if t["opened_date"] > as_of - 90]
    regions = []
    for region, size in _tally(accounts[u]["region"] for u in current):
        count = sum(u in current and accounts[u]["region"] == region for u in recent)
        regions.append((region, round(1000 * count / size, 1)))
    return {
        "categories": categories, "monthly": monthly, "open": len(open_now),
        "open_by_category": [(c, sum(t["category"] == c for t in open_now)) for c in categories],
        "oldest_open_days": max((as_of - t["opened_date"] for t in open_now), default=0),
        "median_days_to_resolve": resolution,
        "per_thousand_by_region": sorted(regions, key=lambda kv: -kv[1]),
        "open_users": sorted({t["user_id"] for t in open_now}),
    }


def payments(db, as_of):
    failures = db.execute("""SELECT e.user_id, e.event_date, EXISTS (
            SELECT 1 FROM payment_attempt a WHERE a.user_id = e.user_id AND a.status = 'recovered'
            AND a.attempt_date BETWEEN e.event_date AND e.event_date + ?) AS recovered
        FROM subscription_event e WHERE e.event_type = 'payment_failed' AND e.event_date <= ?""",
        (GRACE_DAYS, as_of)).fetchall()
    monthly = []
    for label, first, last in month_windows(as_of):
        group = [f for f in failures if first <= f["event_date"] <= last]
        recovered = sum(f["recovered"] for f in group)
        monthly.append({"month": label, "recovered": recovered, "not_recovered": len(group) - recovered})
    mandates = []
    for mandate, renewals, failed in db.execute("""SELECT p.mandate_type, COUNT(*), SUM(EXISTS (
                SELECT 1 FROM subscription_event e WHERE e.user_id = p.user_id
                AND e.event_type = 'payment_failed' AND e.event_date = p.end_date))
            FROM subscription_period p WHERE p.billing_owner = 'direct' AND p.end_date > ? AND p.end_date <= ?
            GROUP BY 1""", (as_of - 180, as_of)):
        mandates.append((mandate, failed / renewals if renewals else 0.0, renewals))
    return {"monthly": monthly, "failure_rate_by_mandate": sorted(mandates, key=lambda m: -m[1])}


def cockpit(db, as_of):
    accounts = {r["user_id"]: dict(r) for r in db.execute("SELECT * FROM dim_account")}
    subscribers, current = users(db, accounts, as_of)
    return {"users": subscribers, "activity": activity(db, accounts, current, as_of),
            "content": content(db, as_of), "complaints": complaints(db, current, accounts, as_of),
            "payments": payments(db, as_of)}
