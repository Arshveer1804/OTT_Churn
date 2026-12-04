"""Point-in-time features: only rows dated and ingested by the snapshot are used."""

from bisect import bisect_left, bisect_right

from . import graph as kg

FEATURES = [
    "annual", "mandate_upi", "mandate_card", "mandate_app_store", "auto_renew", "days_to_renewal",
    "renewal_number", "prior_lapses", "first_period", "annual_renewed", "discounted", "pay_failures_90d", "payment_warning",
    "hours_7", "hours_30", "active_days_30", "days_since_play", "dormant", "trend_7_vs_28",
    "first_week_hours", "top_title_share_30", "live_share_30", "rebuffer_pct_30", "error_rate_30",
    "tickets_30d", "open_ticket", "followed_ending", "followed_ended", "no_bridge",
]

# Features that exist only because the content graph is walked.
GRAPH_FEATURES = ["followed_ending", "followed_ended", "no_bridge"]


class History:
    """Per-user rows held in memory, sorted by date."""

    def __init__(self, db):
        self.accounts = {r["user_id"]: dict(r) for r in db.execute("SELECT * FROM dim_account")}
        self.periods = self._group(db, "SELECT * FROM subscription_period ORDER BY start_date")
        self.events = self._group(db, "SELECT * FROM subscription_event ORDER BY event_date")
        self.tickets = self._group(db, "SELECT * FROM support_ticket ORDER BY opened_date")
        self.sessions, self.session_days = {}, {}
        for row in db.execute("""SELECT user_id, play_date, content_id, minutes, live_flag,
                rebuffer_min, error_flag, ingested_at FROM play_session ORDER BY user_id, play_date"""):
            self.sessions.setdefault(row[0], []).append(tuple(row)[1:])
            self.session_days.setdefault(row[0], []).append(row[1])

    @staticmethod
    def _group(db, sql):
        groups = {}
        for row in db.execute(sql):
            groups.setdefault(row["user_id"], []).append(dict(row))
        return groups

    def plays(self, user_id, after, snapshot):
        """Sessions with after < play_date <= snapshot, already ingested."""
        days = self.session_days.get(user_id, [])
        low, high = bisect_right(days, after), bisect_right(days, snapshot)
        return [s for s in self.sessions.get(user_id, [])[low:high] if s[6] <= snapshot]


def build(history, catalogue, user_id, period, snapshot):
    """Return (features, watch shares over 60 days) for one period at a snapshot."""
    plays = history.plays(user_id, snapshot - 90, snapshot)

    def window(days):
        return [p for p in plays if p[0] > snapshot - days]

    last7, last30, last35, last60 = window(7), window(30), window(35), window(60)
    minutes = lambda rows: sum(r[2] for r in rows)
    total30 = minutes(last30)

    # Runs of back-to-back periods; a gap over 30 days counts as a lapse.
    number, lapses, previous_end = 0, 0, None
    for row in history.periods.get(user_id, []):
        if row["start_date"] > snapshot:
            break
        if previous_end is not None and row["start_date"] > previous_end + 30:
            lapses += 1
            number = 0
        number += 1
        previous_end = row["end_date"]

    first_days = history.session_days.get(user_id, [])
    start = period["start_date"]
    low = bisect_left(first_days, start)
    high = bisect_right(first_days, min(start + 6, snapshot))
    first_week = sum(s[2] for s in history.sessions.get(user_id, [])[low:high] if s[6] <= snapshot)

    by_title = {}
    for play in last30:
        by_title[play[1]] = by_title.get(play[1], 0) + play[2]
    shares = {}
    total60 = minutes(last60)
    for play in last60:
        key = f"content:{play[1]}"
        shares[key] = shares.get(key, 0) + play[2] / total60

    prior_weekly = (minutes(last35) - minutes(last7)) / 4
    if prior_weekly > 0:
        trend = min(3.0, minutes(last7) / prior_weekly)
    else:
        trend = 1.0 if number == 1 else 0.0

    events = [e for e in history.events.get(user_id, [])
              if snapshot - 90 < e["event_date"] <= snapshot and e["ingested_at"] <= snapshot]
    tickets = [t for t in history.tickets.get(user_id, []) if t["opened_date"] <= snapshot]
    ending = kg.followed_ending(catalogue, shares, snapshot)
    language = history.accounts[user_id]["language_pref"]
    bridge = kg.content_bridge(catalogue, shares, language, snapshot) if ending else None
    mandate = period["mandate_type"]
    since = snapshot - plays[-1][0] if plays else 90

    values = {
        "annual": int(period["end_date"] - start > 100),
        "mandate_upi": int(mandate == "upi_autopay"),
        "mandate_card": int(mandate == "card"),
        "mandate_app_store": int(mandate == "app_store"),
        "auto_renew": period["auto_renew"],
        "days_to_renewal": period["end_date"] - snapshot,
        "renewal_number": min(number, 24),
        "prior_lapses": lapses,
        "first_period": int(number == 1),
        # A renewed annual subscriber has passed a year-long decision, not a monthly one.
        "annual_renewed": int(period["end_date"] - start > 100 and number > 1),
        "discounted": int(period["discount"] > 0),
        "pay_failures_90d": sum(e["event_type"] == "payment_failed" for e in events),
        "payment_warning": int(any(e["event_type"] in ("card_expiring", "mandate_paused")
                                   and e["event_date"] >= start for e in events)),
        "hours_7": minutes(last7) / 60,
        "hours_30": total30 / 60,
        "active_days_30": len({p[0] for p in last30}),
        "days_since_play": min(since, 90),
        "dormant": int(since >= (30 if period["end_date"] - start > 100 else 14)),
        "trend_7_vs_28": trend,
        "first_week_hours": first_week / 60,
        "top_title_share_30": max(by_title.values()) / total30 if total30 else 0.0,
        "live_share_30": sum(p[2] for p in last30 if p[3]) / total30 if total30 else 0.0,
        "rebuffer_pct_30": 100 * sum(p[4] for p in last30) / total30 if total30 else 0.0,
        "error_rate_30": sum(p[5] for p in last30) / len(last30) if last30 else 0.0,
        "tickets_30d": sum(t["opened_date"] > snapshot - 30 for t in tickets),
        "open_ticket": int(any(t["resolved_date"] is None or t["resolved_date"] > snapshot for t in tickets)),
        "followed_ending": int(any(days >= 0 for _, days in ending)),
        "followed_ended": int(any(days < 0 for _, days in ending)),
        "no_bridge": int(bool(ending) and bridge is None),
    }
    return values, shares


def active_signals(f):
    """Observable facts that become EXHIBITS edges, with the value behind each."""
    checks = [
        ("recent_payment_failure", f["pay_failures_90d"] > 0, f"{f['pay_failures_90d']} failure(s)"),
        ("payment_warning", f["payment_warning"], "card expiring or UPI mandate paused before renewal"),
        ("new_low_start", f["first_period"] and f["first_week_hours"] < 1, f"{f['first_week_hours']:.1f} h in week 1"),
        ("dormant", f["dormant"], f"{f['days_since_play']} days since play"),
        ("viewing_drop", f["trend_7_vs_28"] < 0.5, f"last week at {f['trend_7_vs_28']:.0%} of prior average"),
        ("event_ending", f["followed_ending"] or f["followed_ended"],
         "ends within 30 days" if f["followed_ending"] else "ended recently"),
        ("discounted", f["discounted"], "discounted period"),
        ("poor_playback", f["rebuffer_pct_30"] > 6 or f["error_rate_30"] >= 0.34,
         f"{f['rebuffer_pct_30']:.1f}% rebuffering"),
        ("open_ticket", f["open_ticket"], "ticket still open"),
    ]
    return [(key, detail) for key, active, detail in checks if active]
