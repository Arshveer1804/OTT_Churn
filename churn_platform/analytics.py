"""Operational figures for the cockpit: subscribers, activity, content, complaints
and payments, as of the data cut-off.

Viewing, content and quality figures leave out child profiles.
"""

from datetime import date

from . import synthetic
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


def economics(db, by_channel, by_user, paid):
    """Add spend, funnel costs, CAC, payback and revenue-to-date per CAC to each channel row.

    Spend and funnel counts are simulated from assumed unit costs. CAC divides by every
    account acquired, child profiles included, because the spend bought them too.
    Revenue to date is what the cohort has paid so far, not a predicted lifetime value.
    Incremental CAC needs a holdout test and is not computed.
    """
    spend = {r[0]: r[1:] for r in db.execute(
        "SELECT channel, SUM(spend), SUM(installs), SUM(registrations) FROM marketing_spend GROUP BY channel")}
    acquired = {r[0]: r[1] for r in db.execute("SELECT channel, COUNT(*) FROM account_context GROUP BY channel")}
    members = {}
    for r in db.execute("SELECT user_id, channel FROM account_context"):
        members.setdefault(r[1], []).append(r[0])
    for row in by_channel:
        name = row["name"]
        total, installs, registrations = spend.get(name, (0.0, 0, 0))
        users = members.get(name, [])
        months = sum((p["end_date"] - p["start_date"]) / 30 for u in users for p in by_user.get(u, []))
        revenue = sum(paid.get(u, 0.0) for u in users)
        cac = total / acquired[name] if acquired.get(name) and total else None
        monthly = revenue / months if months else None
        row.update({
            "acquired": acquired.get(name, 0), "spend": total, "cost_per_install": total / installs if installs and total else None,
            "cost_per_registration": total / registrations if registrations and total else None, "cac": cac,
            "payback_months": cac / monthly if cac and monthly else None,
            "revenue_to_date_per_cac": revenue / total if total else None})


def funnel_total(by_channel):
    spend = sum(r["spend"] for r in by_channel)
    acquired = sum(r["acquired"] for r in by_channel)
    return {"spend": spend, "acquired": acquired, "blended_cac": spend / acquired if acquired else None}


def attribution(db):
    """Credit for acquired accounts under first, last and linear touch. The last touch is the
    channel that acquired the account; earlier touches are simulated and skew to awareness channels."""
    touches = {}
    for r in db.execute("SELECT user_id, channel FROM touchpoint ORDER BY touch_no"):
        touches.setdefault(r[0], []).append(r[1])
    credit = {}
    for r in db.execute("SELECT user_id, channel FROM account_context"):
        path = touches.get(r[0], []) + [r[1]]
        for model, shares in (("first", {path[0]: 1.0}), ("last", {path[-1]: 1.0}),
                              ("linear", {c: path.count(c) / len(path) for c in set(path)})):
            for channel, share in shares.items():
                entry = credit.setdefault(channel, {"first": 0.0, "last": 0.0, "linear": 0.0})
                entry[model] += share
    return sorted(({"name": c, "label": synthetic.CHANNEL_NAMES[c], **v} for c, v in credit.items()),
                  key=lambda r: -r["last"])


def acquisition(db, as_of):
    """Accounts, first-renewal rate and revenue by acquisition channel and campaign.

    Among direct subscribers the channel is assigned at random in the simulation, so
    differences between those channels are chance. Partner channels (telco,
    aggregator, partner bundle) follow the billing owner, and partner-billed users
    behave differently by construction. Child profiles are left out, as elsewhere.
    """
    first = {}
    paid = {}
    by_user = {}
    for row in db.execute("SELECT user_id, start_date, end_date, amount FROM subscription_period ORDER BY start_date"):
        by_user.setdefault(row["user_id"], []).append(row)
        paid[row["user_id"]] = paid.get(row["user_id"], 0.0) + row["amount"]
    for user, rows in by_user.items():
        head = rows[0]
        if head["end_date"] + GRACE_DAYS <= as_of:  # only judged once the grace period has passed
            first[user] = any(n["start_date"] <= head["end_date"] + GRACE_DAYS and n["end_date"] > head["end_date"]
                              for n in rows[1:])
    current = {u for u, rows in by_user.items() if any(r["start_date"] <= as_of < r["end_date"] for r in rows)}

    def summarise(key):
        groups = {}
        for row in db.execute("""SELECT x.user_id, x.channel, x.campaign FROM account_context x
                JOIN dim_account a USING (user_id) WHERE a.adult_flag = 1"""):
            groups.setdefault(row[key], []).append(row["user_id"])
        out = []
        for name, users in groups.items():
            judged = [first[u] for u in users if u in first]
            out.append({"name": name, "label": synthetic.CHANNEL_NAMES.get(name, name), "accounts": len(users), "active": sum(u in current for u in users),
                        "first_renewal": sum(judged) / len(judged) if judged else None,
                        "revenue_per_account": sum(paid.get(u, 0.0) for u in users) / len(users)})
        return sorted(out, key=lambda r: -r["accounts"])

    titles = {r[0]: r[1] for r in db.execute("SELECT content_id, title FROM dim_content")}
    by_channel = summarise("channel")
    economics(db, by_channel, by_user, paid)
    campaigns = [c for c in summarise("campaign") if c["accounts"] >= 25]
    for item in campaigns:
        channel, hook = item["name"].split(":", 1)
        item["label"] = f"{synthetic.CHANNEL_NAMES[channel]} · {titles[hook]}"
    return {"by_channel": by_channel, "top_campaigns": campaigns[:8], "attribution": attribution(db),
            "funnel_total": funnel_total(by_channel),
            "devices": [tuple(r) for r in db.execute(
                """SELECT x.device, COUNT(*) FROM account_context x JOIN dim_account a USING (user_id)
                   WHERE a.adult_flag = 1 GROUP BY 1 ORDER BY 2 DESC""")]}


WIN_BACK_MIN_GAP, WIN_BACK_WINDOW = GRACE_DAYS, 180


def win_back(db, as_of):
    """Share of lapses followed by a return within 180 days. Only lapses old enough to judge count."""
    lapses = returned = 0
    by_user = {}
    for row in db.execute("SELECT user_id, start_date, end_date FROM subscription_period ORDER BY start_date"):
        by_user.setdefault(row["user_id"], []).append(row)
    for rows in by_user.values():
        for row in rows:
            later = [n for n in rows if n["start_date"] > row["start_date"]]
            if any(n["start_date"] <= row["end_date"] + WIN_BACK_MIN_GAP for n in later):
                continue  # renewed, so not a lapse
            if row["end_date"] + WIN_BACK_WINDOW > as_of:
                continue  # too recent to know
            lapses += 1
            returned += any(n["start_date"] <= row["end_date"] + WIN_BACK_WINDOW for n in later)
    return {"lapses": lapses, "returned": returned, "rate": returned / lapses if lapses else None}


def retention_kpis(db, as_of, scores, experiments):
    """The retention KPIs from the ontology that this simulation can measure."""
    scored = [s for s in scores if s["status"] == "scored"]
    overall = next((e for e in experiments if e["segment"] == "all"), None)
    spend = db.execute("""SELECT SUM(cost) FROM treatment_log WHERE policy_version = ? AND arm = 'treatment'""",
                       ("exp-bridge-0",)).fetchone()[0] or 0.0
    kpis = {"win_back": win_back(db, as_of),
            "mean_p_voluntary": sum(s["p_voluntary"] for s in scored) / len(scored) if scored else None,
            "mean_renewal_probability": (sum(1 - s["p_voluntary"] - s["p_involuntary"] for s in scored) / len(scored)
                                         if scored else None),
            "flagged_share": sum(bool(s["reason_groups"]) for s in scored) / len(scored) if scored else None,
            "scored": len(scored), "experiment": None}
    spend_by_segment = dict(db.execute("""SELECT segment, SUM(cost) FROM treatment_log
        WHERE policy_version = ? AND arm = 'treatment' GROUP BY segment""", ("exp-bridge-0",)).fetchall())
    kpis["segments"] = []
    for item in experiments:
        if item["segment"] == "all":
            continue
        retained_here = (item["control_loss"] - item["treatment_loss"]) * item["treatment_n"]
        cost = spend_by_segment.get(item["segment"], 0.0)
        kpis["segments"].append({
            "segment": item["segment"], "treatment_n": item["treatment_n"],
            "treatment_retention": 1 - item["treatment_loss"], "control_retention": 1 - item["control_loss"],
            "lift": -item["difference"], "low": -item["high"], "high": -item["low"], "verdict": item["verdict"],
            "spend": cost, "cost_per_retained": cost / retained_here if retained_here > 0 and item["verdict"] == "reduces loss" else None})
    if overall:
        retained = (overall["control_loss"] - overall["treatment_loss"]) * overall["treatment_n"]
        kpis["experiment"] = {
            "treatment_retention": 1 - overall["treatment_loss"], "control_retention": 1 - overall["control_loss"],
            "lift": -overall["difference"], "low": -overall["high"], "high": -overall["low"],
            "verdict": overall["verdict"], "treatment_n": overall["treatment_n"], "spend": spend,
            "incremental_retained": retained,
            "cost_per_retained": spend / retained if retained > 0 else None}
    return kpis
