"""The four business questions, answered from the simulated panels and weighted up
to a reference size: content economics, lifetime value, monetisation and the
acquisition value of each channel.

Every figure rests on synthetic data and on the assumptions in config/scale.json
and synthetic.py. The methods are real; the numbers are illustrations of them.
"""

import math
from datetime import date

from . import config as cfg
from . import models
from . import synthetic as syn

CRORE = 1e7
WINDOW_DAYS = 365
FOLLOW_SHARE = 0.2
MIN_FOLLOWER_ROWS = 40


def _months_back(as_of, count):
    d = date.fromordinal(as_of).replace(day=1)
    labels = []
    for _ in range(count):
        labels.append(d.strftime("%Y-%m"))
        d = date(d.year - (d.month == 1), (d.month - 2) % 12 + 1, 1)
    return labels[::-1]


# ---------- scale ----------

def scale(db, config, outputs, as_of):
    """Panel weights and a calibration check against public figures."""
    reference = config["scale"]
    paid_now = len(outputs)
    last_month = _months_back(as_of, 1)[0]
    free_now = db.execute("SELECT COUNT(*) FROM free_month WHERE month = ?", (last_month,)).fetchone()[0]
    paid_weight = reference["paid_subscribers"]["value"] / paid_now
    free_weight = reference["free_monthly_active"]["value"] / free_now if free_now else 0.0
    revenue = db.execute("SELECT COALESCE(SUM(amount), 0) FROM subscription_period WHERE start_date > ? AND start_date <= ?",
                         (as_of - WINDOW_DAYS, as_of)).fetchone()[0]
    months = _months_back(as_of, 12)
    ads = db.execute(f"SELECT COALESCE(SUM(ad_revenue), 0) FROM free_month WHERE month IN ({','.join('?' * 12)})",
                     months).fetchone()[0]
    return {
        "paid_sample": paid_now, "free_sample": free_now,
        "paid_reference": reference["paid_subscribers"], "free_reference": reference["free_monthly_active"],
        "paid_weight": paid_weight, "free_weight": free_weight,
        "paid_revenue_12m_cr": revenue * paid_weight / CRORE,
        "free_ad_revenue_12m_cr": ads * free_weight / CRORE,
        "spni_subscription_income_cr": reference["spni_subscription_income_cr"],
        "billing_mix": reference["billing_mix"], "partner_realisation": reference["partner_realisation"],
    }


# ---------- lifetime value ----------

def renewal_rates(rows):
    """Historical renewal rate by (plan, billing owner) and by plan, from matured labels."""
    cells = {}
    for row in rows:
        for key in ((row["plan_id"], row["billing_owner"]), (row["plan_id"], None)):
            cell = cells.setdefault(key, [0, 0])
            cell[0] += 1
            cell[1] += row["outcome"] == "retained"
    return {key: kept / n for key, (n, kept) in cells.items() if n}


def _value(price, retention, renewals):
    retention = min(0.99, max(0.0, retention))
    return price * sum(retention ** k for k in range(1, renewals + 1))


def paid_ltv(outputs, rows, plans, config, context):
    """Expected revenue from renewals over 12 and 36 months for each active paid account.

    Retention per renewal comes from the churn models where the account is scored,
    otherwise from the historical rate for its plan and billing owner. Partner-billed
    revenue is the assumed share that reaches the business. Undiscounted.
    """
    rates = renewal_rates(rows)
    realise = config["scale"]["partner_realisation"]
    per_account = {}
    for item in outputs:
        plan = plans[item["plan_id"]]
        if item["status"] == "scored":
            retention = 1 - item["p_voluntary"] - item["p_involuntary"]
        else:
            retention = rates.get((item["plan_id"], item["billing_owner"]), rates.get((item["plan_id"], None), 0.7))
        price = plan["price"] * realise[item["billing_owner"]]
        monthly = plan["period_days"] < 100
        per_account[item["user_id"]] = {
            "plan": item["plan_id"], "owner": item["billing_owner"], "retention": retention,
            "ltv12": _value(price, retention, 12 if monthly else 1),
            "ltv36": _value(price, retention, 36 if monthly else 3),
            "channel": (context.get(item["user_id"]) or {}).get("channel")}

    def group(key):
        out = {}
        for value in per_account.values():
            cell = out.setdefault(value[key], [0, 0.0, 0.0, 0.0])
            cell[0] += 1
            cell[1] += value["ltv12"]
            cell[2] += value["ltv36"]
            cell[3] += value["retention"]
        return [{"name": k, "accounts": n, "ltv12": a / n, "ltv36": b / n, "retention": r / n}
                for k, (n, a, b, r) in sorted(out.items(), key=lambda kv: -kv[1][0]) if k]

    return per_account, {"by_plan": group("plan"), "by_owner": group("owner"), "by_channel": group("channel"),
                         "rates": [{"plan": p, "owner": o, "retention": r} for (p, o), r in sorted(rates.items(), key=str) if o]}


# ---------- content economics ----------

def content_economics(db, history, rows, config, weights, as_of):
    paid_w, free_w = weights
    ads = config["scale"]["ads"]
    first = as_of - WINDOW_DAYS
    catalogue = {r[0]: {"title": r[2], "kind": r[1], "genre": r[3], "language": r[4], "sport": r[5],
                        "collection": r[6], "featured": bool(r[7])} for r in db.execute("SELECT * FROM dim_content")}
    for cid, tier, origin, cost, basis in db.execute("SELECT * FROM content_economics"):
        catalogue[cid].update(tier=tier, origin=origin, cost_cr=cost, cost_basis=basis)
    windows = {}
    for cid, a, b in db.execute("SELECT content_id, start_date, end_date FROM content_calendar"):
        windows.setdefault(cid, []).append((a, b))

    # Subscription revenue in the window, split by each subscriber's viewing.
    revenue = {}
    for user, amount in db.execute("SELECT user_id, SUM(amount) FROM subscription_period WHERE start_date > ? AND start_date <= ? GROUP BY user_id",
                                   (first, as_of)):
        revenue[user] = amount
    minutes, viewers30, paid_ads = {}, {}, {}
    by_user = {}
    for user, day, cid, spent in db.execute("SELECT user_id, play_date, content_id, minutes FROM play_session WHERE play_date > ? AND play_date <= ?",
                                            (first, as_of)):
        by_user.setdefault(user, {}).setdefault(cid, 0.0)
        by_user[user][cid] += spent
        minutes[cid] = minutes.get(cid, 0.0) + spent
        if day > as_of - 30:
            viewers30.setdefault(cid, set()).add(user)
        info = catalogue[cid]
        if info["kind"] == "tournament" or info["genre"] in ("reality", "game show"):
            rate = ads["ads_per_hour"]["premium_sport" if info["kind"] == "tournament" else "premium_reality"]
            cpm = ads["cpm_inr"]["sport" if info["kind"] == "tournament" else info["genre"]]
            paid_ads[cid] = paid_ads.get(cid, 0.0) + spent / 60 * rate * ads["fill_rate"] * cpm / 1000
    attributed = {}
    for user, spent in by_user.items():
        total = sum(spent.values())
        if total and revenue.get(user):
            for cid, m in spent.items():
                attributed[cid] = attributed.get(cid, 0.0) + revenue[user] * m / total

    # Sign-ups and upgrades a title brought in.
    signups, hook_revenue = {}, {}
    for user, cid in db.execute("SELECT user_id, acquisition_content FROM dim_account WHERE signup_date > ? AND signup_date <= ?", (first, as_of)):
        signups[cid] = signups.get(cid, 0) + 1
        hook_revenue[cid] = hook_revenue.get(cid, 0.0) + revenue.get(user, 0.0)
    months = _months_back(as_of, 12)
    marks = ",".join("?" * len(months))
    upgrades = dict(db.execute(f"SELECT upgrade_hook, COUNT(*) FROM free_month WHERE upgraded = 1 AND month IN ({marks}) GROUP BY 1", months).fetchall())
    free_ads, free_reach = {}, {}
    for month, cid, _, _, earned, seen in db.execute(f"SELECT * FROM free_title_month WHERE month IN ({marks})", months):
        free_ads[cid] = free_ads.get(cid, 0.0) + earned
        if month == months[-1]:
            free_reach[cid] = seen

    # Renewal of each title's followers against everyone due in the same period (correlational).
    followers, base = {}, [0, 0]
    for row in rows:
        if "features" not in row or row["snapshot"] < as_of - 330:
            continue
        plays = history.plays(row["user_id"], row["snapshot"] - 60, row["snapshot"])
        total = sum(p[2] for p in plays)
        kept = row["outcome"] == "retained"
        base[0] += 1
        base[1] += kept
        if not total:
            continue
        share = {}
        for p in plays:
            share[p[1]] = share.get(p[1], 0.0) + p[2] / total
        for cid, s in share.items():
            if s >= FOLLOW_SHARE:
                cell = followers.setdefault(cid, [0, 0])
                cell[0] += 1
                cell[1] += kept
    base_rate = base[1] / base[0] if base[0] else None

    total_signups = sum(signups.values()) or 1
    items = []
    for cid, info in catalogue.items():
        sub = attributed.get(cid, 0.0) * paid_w / CRORE
        pulled = hook_revenue.get(cid, 0.0) * paid_w / CRORE
        ad = (free_ads.get(cid, 0.0) * free_w + paid_ads.get(cid, 0.0) * paid_w) / CRORE
        n, kept = followers.get(cid, (0, 0))
        lift = (kept / n - base_rate) if n >= MIN_FOLLOWER_ROWS and base_rate is not None else None
        live = [(a, b) for a, b in windows.get(cid, []) if b >= as_of]
        launched = max((a for a, _ in windows.get(cid, []) if a <= as_of), default=None)
        new = launched is not None and launched > as_of - 60 and windows[cid] != [(cfg.day(a), cfg.day(b)) for a, b in syn.ALWAYS]
        upcoming = bool(live) and min(a for a, _ in live) > as_of
        # A season's cost belongs to the year it aired: titles off air all window are not charged.
        aired = any(a <= as_of and b >= first for a, b in windows.get(cid, []))
        charged = info.get("cost_cr", 0.0) if aired else 0.0
        hook_share = signups.get(cid, 0) / total_signups
        item = dict(info, id=cid,
                    hours_12m=minutes.get(cid, 0.0) / 60 * paid_w,
                    paid_viewers_30d=len(viewers30.get(cid, ())) * paid_w,
                    free_viewers_month=free_reach.get(cid, 0) * free_w,
                    subscription_revenue_cr=sub, acquisition_revenue_cr=pulled, ad_revenue_cr=ad,
                    hold_contribution_cr=sub + ad - charged,
                    pull_contribution_cr=pulled + ad - charged,
                    launched=cfg.iso(launched) if launched else None, too_early=new,
                    signups=signups.get(cid, 0) * paid_w, signup_share=hook_share,
                    upgrades=upgrades.get(cid, 0) * free_w,
                    follower_rows=n, follower_renewal=kept / n if n else None, retention_lift=lift,
                    contribution_cr=max(sub, pulled) + ad - charged,
                    justified_by="pull" if pulled > sub else "hold",
                    ends=cfg.iso(max(b for _, b in live)) if live else None, upcoming=upcoming,
                    aired_in_window=aired, charged_cost_cr=charged,
                    next_start=cfg.iso(min(a for a, _ in live)) if upcoming else None,
                    last_aired=cfg.iso(max((b for _, b in windows.get(cid, []) if b < as_of), default=0)) if not aired and not live and windows.get(cid) else None)
        item["recommendation"], item["why"] = recommend(item)
        items.append(item)
    items.sort(key=lambda i: -(i["subscription_revenue_cr"] + i["ad_revenue_cr"]))
    return {"titles": items, "base_renewal": base_rate, "window_days": WINDOW_DAYS,
            "totals": {"subscription_revenue_cr": sum(i["subscription_revenue_cr"] for i in items),
                       "ad_revenue_cr": sum(i["ad_revenue_cr"] for i in items),
                       "cost_cr": sum(i["charged_cost_cr"] for i in items)}}


def recommend(item):
    """Transparent rules, in the order they are checked. Returns (label, reason)."""
    lift, contribution, pull = item["retention_lift"], item["contribution_cr"], item["signup_share"]
    origin = item.get("origin")
    if item["too_early"]:
        return "Too early to judge", f"Launched {item['launched']}; judge after 60 days of viewing."
    if item["upcoming"] and item["kind"] == "tournament":
        return "Plan the spike", "Not yet on air: prepare acquisition, capacity and a bridge for when it ends."
    if item["upcoming"] and not item["launched"]:
        return "Plan the launch", "Not released yet: line up promotion to the viewers most likely to want it."
    if item["upcoming"]:
        last = "covered" if contribution >= 0 else "did not cover"
        return "Plan the launch", (f"New season starts {item['next_start']}: promote it to last season's viewers. "
                                   f"In the last 12 months the title {last} its cost.")
    if not item["aired_in_window"] and item["kind"] != "library":
        return "Off air: decide on a season", (f"Last aired {item['last_aired']}, outside the 12-month window: "
                                               "decide on a new season from that season's own numbers.")
    if origin == "sports rights":
        if pull >= 0.04 and lift is not None and lift < -0.03:
            return "Renew and bridge", "Brings people in, but its followers renew worse than average: line up what they watch next."
        if contribution >= 0 or pull >= 0.04:
            return "Renew", "Covers its digital rights cost or is a main reason people join."
        return "Renegotiate", "Neither pays for itself nor brings many people in."
    if origin == "original":
        if lift is not None and lift >= 0.02 and contribution >= 0:
            return "Commission next season", "Followers renew better than average and the title covers its cost."
        if pull >= 0.03 and contribution >= 0:
            return "Commission next season", "Brings in enough new subscribers to cover its cost, even if it is watched for a short season."
        if lift is not None and lift >= 0.02:
            return "Promote harder", "Followers renew better than average, but too few people watch it to cover its cost."
        if contribution < 0 and (lift is None or lift <= 0):
            return "Rethink", "Does not cover its cost and does not lift renewal."
        return "Keep", "Covers its cost; no clear effect on renewal."
    if origin == "licensed film":
        if contribution >= 0:
            return "Acquire more like this", "Viewing-share revenue covered the licence."
        return "Pay less for this type", "Viewing-share revenue did not cover the licence."
    if origin == "tv show":
        if item["ad_revenue_cr"] >= item.get("cost_cr", 0.0):
            return "Sell sponsorship", "Free-tier reach pays for its digital cost through ads; package it for sponsors."
        return "Keep as free funnel", "Free reach that feeds the paywall; ad income alone does not cover its cost."
    return ("Keep" if contribution >= 0 else "Review cost"), "Library title judged on cost against viewing-share revenue."


# ---------- monetisation (AVOD versus SVOD) ----------

UPGRADE_FEATURES = ["log_minutes", "sport_share", "paywall_views", "tenure_months", "tv", "mobile",
                    "live_sport_next", "premium_release_next", "sport_share_x_live_next"]


def _calendar_flags(db, users):
    """Whether each viewer's sport is live, and a premium title in their language is new, by month."""
    windows = {}
    for cid, a, b in db.execute("SELECT content_id, start_date, end_date FROM content_calendar"):
        windows.setdefault(cid, []).append((a, b))
    sport_of = {c: t[1] for c, t in syn.TOURNAMENTS.items()}
    premium = {}
    for c, s in syn.SERIES.items():
        if c not in syn.FREE_TIER and s[5] != syn.ALWAYS:
            premium.setdefault(s[2], []).append(c)
    for c, f in syn.FILMS.items():
        premium.setdefault(f[2], []).append(c)

    def live(cid, first, last):
        return any(a <= last and b >= first for a, b in windows.get(cid, ()))

    def flags(user, label):
        year, month = map(int, label.split("-"))
        first = date(year, month, 1).toordinal()
        last = date(year + month // 12, month % 12 + 1, 1).toordinal() - 1
        sport = users[user]["sport"]
        language = users[user]["language"]
        return (int(any(live(c, first, last) for c, s in sport_of.items() if s == sport)),
                int(any(live(c, first, last) for c in premium.get(language, ()))))
    return flags


def _next_label(label):
    year, month = map(int, label.split("-"))
    return f"{year + month // 12}-{month % 12 + 1:02d}"


def monetisation(db, config, paid_values, weights, as_of):
    free_w = weights[1]
    users = {r[0]: {"signup": r[1], "language": r[2], "device": r[3], "sport": r[4]}
             for r in db.execute("SELECT * FROM free_user")}
    history = {}
    for row in db.execute("SELECT * FROM free_month ORDER BY user_id, month"):
        history.setdefault(row[0], []).append(row)
    flags = _calendar_flags(db, users)
    last = _months_back(as_of, 1)[0]
    cutoff = "2026-05"

    def features(user, row, index):
        label = row[1]
        year, month = map(int, label.split("-"))
        signup = date.fromordinal(users[user]["signup"])
        tenure = (year - signup.year) * 12 + month - signup.month
        live_next, premium_next = flags(user, _next_label(label))
        device = users[user]["device"]
        return {"log_minutes": math.log1p(row[2]), "sport_share": row[3] / row[2] if row[2] else 0.0,
                "paywall_views": row[4], "tenure_months": max(0, tenure), "tv": int(device in ("smart_tv", "connected_tv")),
                "mobile": int(device == "mobile"), "live_sport_next": live_next, "premium_release_next": premium_next,
                "sport_share_x_live_next": live_next * (row[3] / row[2] if row[2] else 0.0)}

    train, test, current = [], [], []
    stay = {}  # activity persistence by minutes band, for the ad-value horizon
    for user, rows in history.items():
        for i, row in enumerate(rows):
            if row[9]:
                break  # upgraded this month; no longer on the free tier
            following = rows[i + 1] if i + 1 < len(rows) else None
            nxt = _next_label(row[1])
            band = 0 if row[2] < 120 else 1 if row[2] < 400 else 2
            if row[1] == last:
                current.append((user, row, features(user, row, i), band))
                continue
            active_next = following is not None and following[1] == nxt
            cell = stay.setdefault(band, [0, 0])
            cell[0] += 1
            cell[1] += active_next and not following[9]
            label = int(active_next and bool(following[9]))
            target = train if row[1] <= cutoff else test
            target.append((features(user, row, i), label))
    model = models.Logistic(features=UPGRADE_FEATURES, epochs=10).fit([f for f, _ in train], [y for _, y in train])
    evaluation = models.evaluate([y for _, y in test], [model.predict(f) for f, _ in test])
    evaluation.pop("calibration", None)
    drivers = sorted(zip(UPGRADE_FEATURES, model.weights), key=lambda kv: -abs(kv[1]))

    persistence = {band: kept / n for band, (n, kept) in stay.items() if n}
    ad_history = {}
    for user, rows in history.items():
        recent = [r[6] for r in rows if r[1] >= _months_back(as_of, 3)[0]]
        ad_history[user] = sum(recent) / len(recent) if recent else 0.0

    # What an upgrade is worth: 12-month renewal value of direct subscribers on each plan,
    # weighted by the plans upgraders chose on each kind of device.
    plan_value = {}
    for value in paid_values.values():
        if value["owner"] == "direct":
            cell = plan_value.setdefault(value["plan"], [0, 0.0])
            cell[0] += 1
            cell[1] += value["ltv12"]
    plans = {p["plan_id"]: p for p in config["plans"]}
    plan_value = {p: plans[p]["price"] + total / n for p, (n, total) in plan_value.items()}  # first payment + renewals
    mix = {}
    for user, plan in db.execute("SELECT user_id, upgrade_plan FROM free_month WHERE upgraded = 1"):
        cell = mix.setdefault(users[user]["device"] == "mobile", {})
        cell[plan] = cell.get(plan, 0) + 1
    svod_by_device = {mobile: sum(plan_value[p] * n for p, n in counts.items()) / sum(counts.values())
                      for mobile, counts in mix.items()}

    values = sorted(ad_history[u] * sum(persistence.get(b, 0.7) ** k for k in range(1, 13)) for u, _, _, b in current)
    sponsor_line = values[int(0.75 * (len(values) - 1))] if values else 0.0
    segments = {}
    scored = []
    for user, row, f, band in current:
        p = model.predict(f)
        q = persistence.get(band, 0.7)
        avod12 = ad_history[user] * sum(q ** k for k in range(1, 13))
        mobile = users[user]["device"] == "mobile"
        svod = svod_by_device.get(mobile, 0.0)
        if p >= 0.05 and not mobile:
            name = "Ask to pay: premium"
        elif p >= 0.03 and mobile:
            name = "Offer the mobile plan"
        elif p >= 0.025:
            name = "Preview a premium title"
        elif avod12 >= sponsor_line:
            name = "Keep on ads, sell sponsorship"
        else:
            name = "Low value: re-engage cheaply"
        cell = segments.setdefault(name, {"name": name, "viewers": 0, "p_sum": 0.0, "avod12": 0.0, "svod_gain": 0.0})
        cell["viewers"] += 1
        cell["p_sum"] += p
        cell["avod12"] += avod12
        cell["svod_gain"] += p * (svod - avod12)
        scored.append((p, avod12, svod))
    order = ["Ask to pay: premium", "Offer the mobile plan", "Preview a premium title",
             "Keep on ads, sell sponsorship", "Low value: re-engage cheaply"]
    table = []
    for name in order:
        if name in segments:
            c = segments[name]
            table.append({"name": name, "viewers": c["viewers"] * free_w, "share": c["viewers"] / len(current),
                          "mean_p": c["p_sum"] / c["viewers"], "expected_upgrades": c["p_sum"] * free_w,
                          "avod12_per_viewer": c["avod12"] / c["viewers"],
                          "net_value_cr": c["svod_gain"] * free_w / CRORE})
    deciles = sorted(scored, key=lambda s: -s[0])
    tenth = max(1, len(deciles) // 10)
    ladder = []
    for i in range(10):
        part = deciles[i * tenth:(i + 1) * tenth] if i < 9 else deciles[9 * tenth:]
        if part:
            ladder.append({"decile": i + 1, "mean_p": sum(s[0] for s in part) / len(part),
                           "avod12": sum(s[1] for s in part) / len(part)})
    return {
        "model": {"train_rows": len(train), "test": evaluation, "drivers": [{"feature": f, "weight": w} for f, w in drivers],
                  "trained_through": cutoff},
        "persistence": {str(k): v for k, v in sorted(persistence.items())},
        "avod_monthly_per_active": sum(ad_history[u] for u, *_ in current) / len(current) if current else 0.0,
        "svod_value_by_device": {"mobile" if k else "other": v for k, v in svod_by_device.items()},
        "plan_value": plan_value, "segments": table, "sponsor_line": sponsor_line, "deciles": ladder,
        "active_free_now": len(current) * free_w,
        "upgrades_last_month": db.execute("SELECT COUNT(*) FROM free_month WHERE month = ? AND upgraded = 1", (last,)).fetchone()[0] * free_w,
    }


# ---------- acquisition value ----------

def acquisition_value(db, paid_values, acquisition, weights, as_of):
    """Realised plus expected revenue per account acquired in the last 12 months, by channel, against CAC."""
    first = as_of - WINDOW_DAYS
    joined = {}
    for user, channel in db.execute("""SELECT a.user_id, x.channel FROM dim_account a JOIN account_context x USING (user_id)
                                       WHERE a.signup_date > ? AND a.signup_date <= ?""", (first, as_of)):
        joined[user] = channel
    paid = dict(db.execute("SELECT user_id, SUM(amount) FROM subscription_period WHERE start_date <= ? GROUP BY user_id", (as_of,)).fetchall())
    cells = {}
    for user, channel in joined.items():
        cell = cells.setdefault(channel, [0, 0.0, 0.0])
        cell[0] += 1
        cell[1] += paid.get(user, 0.0)
        cell[2] += paid_values[user]["ltv36"] if user in paid_values else 0.0
    cac = {c["name"]: c.get("cac") for c in acquisition["by_channel"]}
    labels = {c["name"]: c["label"] for c in acquisition["by_channel"]}
    rows = []
    for channel, (n, realised, future) in sorted(cells.items(), key=lambda kv: -kv[1][0]):
        value = (realised + future) / n
        rows.append({"name": channel, "label": labels.get(channel, channel), "acquired": n * weights[0],
                     "realised": realised / n, "expected": future / n, "value": value, "cac": cac.get(channel),
                     "ltv_cac": value / cac[channel] if cac.get(channel) else None})
    return rows


def run(db, config, history, rows, outputs, acquisition, as_of):
    plans = {p["plan_id"]: p for p in config["plans"]}
    context = {r["user_id"]: dict(r) for r in db.execute("SELECT * FROM account_context")}
    sizes = scale(db, config, outputs, as_of)
    weights = (sizes["paid_weight"], sizes["free_weight"])
    values, ltv = paid_ltv(outputs, rows, plans, config, context)
    sizes["expected_renewal_revenue_12m_cr"] = sum(v["ltv12"] for v in values.values()) * weights[0] / CRORE
    return {
        "scale": sizes,
        "ltv": ltv,
        "content": content_economics(db, history, rows, config, weights, as_of),
        "monetisation": monetisation(db, config, values, weights, as_of),
        "acquisition_value": acquisition_value(db, values, acquisition, weights, as_of),
        "market": config["market"],
    }
