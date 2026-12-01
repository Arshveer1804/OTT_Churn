"""Dashboard summaries and plain-language insights, computed from the last batch run.

Nothing here is hand-written data: every figure comes from scores, the graph or
the backtest, and all of it describes synthetic subscribers.
"""

from . import config as cfg

RISK_BANDS = [("Under 10%", 0.10), ("10–20%", 0.20), ("20–30%", 0.30), ("30–45%", 0.45), ("45% and over", None)]


def loss_probability(score):
    """Chance of losing this renewal for either reason, or None if not modelled."""
    if score["status"] != "scored":
        return None
    return min(1.0, score["p_voluntary"] + score["p_involuntary"])


def summary(scores, as_of):
    scored = [s for s in scores if s["status"] == "scored"]
    flagged = [s for s in scored if s["reason_groups"]]
    ordered = sorted((s["value_at_risk"] for s in scored), reverse=True)
    total = sum(ordered)
    top = sum(ordered[:max(1, len(ordered) // 10)])

    bands = [{"band": name, "accounts": 0} for name, _ in RISK_BANDS]
    for s in scored:
        p = loss_probability(s)
        index = next(i for i, (_, upper) in enumerate(RISK_BANDS) if upper is None or p < upper)
        bands[index]["accounts"] += 1

    weeks = []
    for week in range(5):
        low, high = as_of + 1 + 7 * week, as_of + 7 * (week + 1)
        due = [s for s in scored if low <= cfg.day(s["period_end"]) <= high]
        if due:
            weeks.append({"from": cfg.iso(low), "due": len(due),
                          "flagged": sum(bool(s["reason_groups"]) for s in due)})

    plans = {}
    for s in scored:
        row = plans.setdefault(s["plan_id"], {"plan": s["plan_id"], "accounts": 0, "value_at_risk": 0.0})
        row["accounts"] += 1
        row["value_at_risk"] += s["value_at_risk"]

    return {
        "value_at_risk": round(total),
        "flagged_value_at_risk": round(sum(s["value_at_risk"] for s in flagged)),
        "expected_losses": round(sum(loss_probability(s) for s in scored)),
        "top_decile_share": top / total if total else 0.0,
        "actions_ready": sum(s["execute"] for s in scores),
        "risk_bands": bands, "renewal_weeks": weeks,
        "plans": sorted(plans.values(), key=lambda r: -r["value_at_risk"]),
    }


def insights(scores, meta, cliff, figures):
    """A list of {tone, title, evidence, step, link}. `cliff` may be None."""
    scored = [s for s in scores if s["status"] == "scored"]
    flagged = [s for s in scored if s["reason_groups"]]
    found = []

    def add(tone, title, evidence, step, link):
        found.append({"tone": tone, "title": title, "evidence": evidence, "step": step, "link": link})

    if cliff:
        add("urgent", f"{cliff['title']} ends soon",
            f"{cliff['accounts']} subscribers follow it, {cliff['high_risk']} are flagged at risk and "
            f"{cliff['no_alternative']} have no suitable next title. End date {cliff['ends']} is assumed.",
            "Line up the next title before the final, and keep a random control group.",
            f"#content/{cliff['id']}")
    if flagged:
        counts = {}
        for s in flagged:
            for reason in s["reason_groups"]:
                counts[reason] = counts.get(reason, 0) + 1
        reason, count = max(counts.items(), key=lambda kv: kv[1])
        add("focus", "The most common risk reason",
            f"{count} of {len(flagged)} flagged subscribers show it.",
            "Start the first playbook here, then compare it with doing nothing.",
            f"#customers?reason={reason}")
        found[-1]["reason"] = reason
    if scored:
        add("focus", "Risk value is concentrated",
            f"The 10% of renewals with the most value at risk hold {figures['top_decile_share']:.0%} of it.",
            "Work the priority queue from the top instead of contacting everyone.", "#customers")
    quality = sum("quality" in s["reason_groups"] for s in flagged)
    if quality:
        add("urgent", "Playback problems come before marketing",
            f"{quality} flagged subscribers have rebuffering or playback errors.",
            "Fix the experience and apologise first. Send no sales message during a failure.",
            "#customers?reason=quality")
    payment = sum("payment" in s["reason_groups"] for s in flagged)
    if payment:
        add("focus", "Some losses are failed payments, not decisions",
            f"{payment} subscribers carry elevated payment risk.",
            "Offer a one-step payment fix before the renewal date.", "#customers?reason=payment")
    tests = {r["segment"]: r for r in meta["experiments"]}
    helped = [r for r in tests.values() if r["verdict"] == "reduces loss" and r["segment"] != "all"]
    harmed = [r for r in tests.values() if r["verdict"] == "increases loss" and r["segment"] != "all"]
    if helped or harmed:
        parts = [f"{r['segment'].replace('_', ' ')}: loss {'down' if r['difference'] < 0 else 'up'} "
                 f"{abs(r['difference']) * 100:.1f} points" for r in helped + harmed]
        add("proof", "The same message helps some and harms others" if helped and harmed
            else "Response differs by segment",
            "Randomized content-recommendation test (effects planted in the simulation): " + "; ".join(parts) + ".",
            "Target by measured response, not by risk score alone.", "#proof")
    failing = sorted({target for target, result in meta["models"]["targets"].items()
                      for gate in result["gates"] if not gate["passed"]})
    if failing:
        add("watch", "Models are not yet ready for release",
            f"At least one release check is not met for: {', '.join(failing)} loss.",
            "Review the evidence page and recalibrate before acting at scale.", "#proof")
    return found
