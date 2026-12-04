"""Batch run: quality gates, labels, features, backtest, scoring, graph, decisions."""

import json
import math

from . import config as cfg
from . import features as ft
from . import graph as kg
from . import analytics, models, policy, strategy, synthetic, warehouse

EXPERIMENT_VERSION = "exp-bridge-0"


def labelled_rows(db, history, catalogue, config):
    data_through = cfg.day(config["dataset"]["data_through"])
    first = cfg.day(config["backtest"]["first_snapshot"])
    snapshots = list(range(first, data_through - 59, 30))
    periods = {p["period_id"]: p for rows in history.periods.values() for p in rows}
    rows = []
    for label in warehouse.labels(db, snapshots, data_through):
        user_id, snapshot = label["user_id"], label["snapshot_date"]
        period = periods[label["period_id"]]
        row = {"user_id": user_id, "snapshot": snapshot, "outcome": label["outcome"],
               "billing_owner": period["billing_owner"], "plan_id": period["plan_id"]}
        # Partner-billed users have data gaps, and child profiles are not modelled.
        if period["billing_owner"] == "direct" and history.accounts[user_id]["adult_flag"]:
            row["features"], _ = ft.build(history, catalogue, user_id, period, snapshot)
        rows.append(row)
    return rows


def backtest(rows, config):
    """Train before train_end, test on two later windows, then check release gates."""
    settings = config["backtest"]
    train_end = cfg.day(settings["train_end"])
    windows = {name: (cfg.day(a), cfg.day(b)) for name, (a, b) in settings["windows"].items()}
    gap = config["definition"]["horizon_days"] + config["definition"]["grace_days"]
    if min(a for a, _ in windows.values()) - train_end < gap:
        raise ValueError(f"Test windows must start at least {gap} days after train_end")
    direct = [r for r in rows if "features" in r]
    train = [r for r in direct if r["snapshot"] <= train_end]

    report = {"train_rows": len(train), "graph_features": ft.GRAPH_FEATURES, "targets": {}}
    for target in models.TARGETS:
        model = models.Logistic().fit([r["features"] for r in train],
                                      [int(r["outcome"] == target) for r in train])
        plain = models.Logistic(features=[f for f in ft.FEATURES if f not in ft.GRAPH_FEATURES]).fit(
            [r["features"] for r in train], [int(r["outcome"] == target) for r in train])
        result = {"windows": {}, "graph_comparison": []}
        for name, (low, high) in windows.items():
            test = [r for r in direct if low <= r["snapshot"] <= high]
            if not test:
                raise ValueError(f"No labelled rows in test window {name}")
            y = [int(r["outcome"] == target) for r in test]
            predicted = [model.predict(r["features"]) for r in test]
            segments = []
            for segment, annual in (("monthly", 0), ("annual", 1)):
                members = [i for i, r in enumerate(test) if r["features"]["annual"] == annual]
                if members:
                    actual = sum(y[i] for i in members) / len(members)
                    mean = sum(predicted[i] for i in members) / len(members)
                    # Sampling error of the observed rate: small segments have few losses.
                    margin = 1.96 * math.sqrt(actual * (1 - actual) / len(members))
                    segments.append({"segment": segment, "rows": len(members), "actual": actual,
                                     "predicted": mean, "margin": margin,
                                     "relative_error": abs(mean - actual) / actual if actual else None})
            result["windows"][name] = {
                "M0": models.evaluate(y, [models.rules_score(target, r["features"]) for r in test], False),
                "M1": models.evaluate(y, predicted), "segments": segments}
            without = [plain.predict(r["features"]) for r in test]
            reduced = models.evaluate(y, without)
            result["graph_comparison"].append(dict(
                window=name, with_graph=result["windows"][name]["M1"]["pr_auc"],
                without_graph=reduced["pr_auc"],
                lift_with=result["windows"][name]["M1"]["top_decile_lift"],
                lift_without=reduced["top_decile_lift"],
                **models.compare_pr_auc(y, predicted, without, [r["user_id"] for r in test])))
        result["gates"] = release_gates(result["windows"])
        report["targets"][target] = result
    return report


def release_gates(windows):
    values = list(windows.values())
    beats = all(w["M1"]["pr_auc"] is not None and w["M1"]["pr_auc"] > w["M0"]["pr_auc"] for w in values)
    lift = all((w["M1"]["top_decile_lift"] or 0) >= 2.0 for w in values)
    calibrated = all(s["relative_error"] is not None
                     and (s["relative_error"] <= 0.10 or abs(s["predicted"] - s["actual"]) <= s["margin"])
                     for w in values for s in w["segments"])
    return [
        {"name": "M1 beats M0 on PR-AUC in both later windows", "passed": beats},
        {"name": "Top-decile lift of at least 2.0 in both windows", "passed": lift},
        {"name": "Predicted within 10% of actual, or within sampling error, in each billing segment",
         "passed": calibrated},
    ]


def loss_summary(rows):
    def rates(group):
        n = len(group)
        return {"due": n,
                "voluntary": sum(r["outcome"] == "voluntary" for r in group) / n,
                "involuntary": sum(r["outcome"] == "involuntary" for r in group) / n}

    def grouped(key):
        groups = {}
        for row in rows:
            groups.setdefault(key(row), []).append(row)
        return [dict(name=name, **rates(group)) for name, group in sorted(groups.items())]

    return {"by_month": grouped(lambda r: cfg.iso(r["snapshot"])[:7]),
            "by_billing_owner": grouped(lambda r: r["billing_owner"]),
            "by_plan": grouped(lambda r: r["plan_id"])}


def experiment_results(db):
    """Intention-to-treat difference in loss rate for the historical randomized test."""
    rows = db.execute("""
        SELECT t.segment, t.arm,
          NOT EXISTS (SELECT 1 FROM subscription_period n WHERE n.user_id = p.user_id
                      AND n.end_date > p.end_date AND n.start_date <= p.end_date + 30) AS lost
        FROM treatment_log t JOIN subscription_period p ON p.period_id = t.period_id
        WHERE t.policy_version = ?""", (EXPERIMENT_VERSION,)).fetchall()
    counts = {}
    for segment, arm, lost in (tuple(r) for r in rows):
        for key in (segment, "all"):
            cell = counts.setdefault(key, {"treatment": [0, 0], "control": [0, 0]})[arm]
            cell[0] += 1
            cell[1] += lost
    results = []
    for segment, cell in sorted(counts.items()):
        (nt, lt), (nc, lc) = cell["treatment"], cell["control"]
        if not nt or not nc:
            continue
        pt, pc = lt / nt, lc / nc
        margin = 1.96 * math.sqrt(pt * (1 - pt) / nt + pc * (1 - pc) / nc)
        difference = pt - pc
        verdict = ("reduces loss" if difference + margin < 0 else
                   "increases loss" if difference - margin > 0 else "inconclusive")
        results.append({"segment": segment, "treatment_n": nt, "control_n": nc,
                        "treatment_loss": pt, "control_loss": pc, "difference": difference,
                        "low": difference - margin, "high": difference + margin, "verdict": verdict})
    return results


def score(db, history, catalogue, scoring_models, config):
    """Score periods ending within the horizon, decide actions and build the graph."""
    as_of = cfg.day(config["dataset"]["data_through"])
    scored_on = as_of + 1
    horizon = config["definition"]["horizon_days"]
    thresholds = config["thresholds"]
    ontology = config["ontology"]
    graph = kg.build_catalogue(db)
    kg.add_ontology(graph, ontology)
    for plan in config["plans"]:
        graph.add_node(f"plan:{plan['plan_id']}", plan["name"], price=plan["price"])

    prices = {p["plan_id"]: p["price"] for p in config["plans"]}
    context = {r["user_id"]: dict(r, touches=[]) for r in db.execute("SELECT * FROM account_context")}
    for r in db.execute("SELECT user_id, channel, touch_no FROM touchpoint ORDER BY touch_no"):
        context[r["user_id"]]["touches"].append(r["channel"])
    outputs = []
    for user_id, periods in history.periods.items():
        current = [p for p in periods if p["start_date"] <= as_of < p["end_date"]]
        if not current:
            continue
        period = current[-1]
        account = history.accounts[user_id]
        values, shares = ft.build(history, catalogue, user_id, period, as_of)
        direct = period["billing_owner"] == "direct"
        adult = bool(account["adult_flag"])
        if not adult:
            values, shares = None, {}
        due = period["end_date"] <= as_of + horizon
        cancel_pending = any(
            e["event_type"] in ("cancel_request", "mandate_revoked")
            and period["start_date"] <= e["event_date"] <= as_of
            for e in history.events.get(user_id, []))
        modelled = adult and direct and due and not cancel_pending

        probabilities = {t: None for t in models.TARGETS}
        weights = {}
        if modelled:
            for target, model in scoring_models.items():
                probabilities[target] = model.predict(values)
            weights = scoring_models["voluntary"].contributions(values)
        signals = ft.active_signals(values) if adult else []
        strength = {key: sum(max(0.0, weights.get(f, 0.0)) for f in ontology["signals"][key]["features"])
                    for key, _ in signals}
        signals.sort(key=lambda item: -strength[item[0]])

        reasons = []
        high_voluntary = modelled and probabilities["voluntary"] >= thresholds["p_voluntary"]
        high_involuntary = modelled and probabilities["involuntary"] >= thresholds["p_involuntary"]
        if high_involuntary:
            reasons.append("payment")
        if high_voluntary:
            for key, _ in signals:
                if strength[key] <= 0:  # observed, but not raising this account's risk
                    continue
                reason = ontology["signals"][key]["reason"]
                if reason != "payment" and reason not in reasons:
                    reasons.append(reason)

        bridge = kg.content_bridge(catalogue, shares, account["language_pref"], as_of) if adult else None
        recent = [row for row in db.execute(
            "SELECT decided_on FROM treatment_log WHERE user_id = ? AND delivered = 1 AND decided_on > ?",
            (user_id, scored_on - 7))]
        subject = {
            "user_id": user_id, "adult_flag": account["adult_flag"],
            "consent_marketing": account["consent_marketing"], "messages_last_7_days": len(recent),
            "billing_complaint_open": any(
                t["category"] == "billing" and t["opened_date"] <= as_of
                and (t["resolved_date"] is None or t["resolved_date"] > as_of)
                for t in history.tickets.get(user_id, []))}
        if due and (reasons or cancel_pending):
            decision = policy.decide(config, subject, reasons, cancel_pending, bridge is not None)
        else:
            holdout = policy.in_global_holdout(config, user_id)
            decision = {"arm": "global_holdout" if holdout else "not_targeted",
                        "action": None, "execute": False, "blocked_by": []}

        # Weekly viewing hours, oldest first, for the last 12 weeks.
        activity = []
        if adult:
            activity = [0.0] * 12
            for play in history.plays(user_id, as_of - 84, as_of):
                activity[11 - (as_of - play[0]) // 7] += play[2] / 60
            activity = [round(hours, 1) for hours in activity]
        price = prices[period["plan_id"]]
        at_risk = (round(min(1.0, probabilities["voluntary"] + probabilities["involuntary"]) * price, 2)
                   if modelled else None)
        start = period["start_date"]
        cohort = ("winter_2026" if period["end_date"] - start < 100
                  and cfg.day("2026-11-17") <= account["signup_date"] <= cfg.day("2026-11-25") else None)
        output = {
            "user_id": user_id, "scored_on": cfg.iso(scored_on), "period_end": cfg.iso(period["end_date"]),
            "p_voluntary": _round(probabilities["voluntary"]),
            "p_involuntary": _round(probabilities["involuntary"]),
            "reason_groups": reasons, "experiment_arm": decision["arm"],
            "recommended_action": decision["action"], "execute": decision["execute"],
            "blocked_by": decision["blocked_by"],
            "expected_incremental_value_inr": None,  # stays null until uplift is validated
            "model_version": config["versions"]["model"], "policy_version": config["versions"]["policy"],
            "status": "child_profile" if not adult
                      else "cancel_pending" if cancel_pending else "scored" if modelled
                      else "partner_billed" if not direct else "not_due",
            "plan_id": period["plan_id"], "billing_owner": period["billing_owner"],
            "price": price, "value_at_risk": at_risk, "activity": activity,
            "member_since": cfg.iso(account["signup_date"]),
            "mandate_type": period["mandate_type"], "language": account["language_pref"],
            "cohort": cohort if adult else None, "adult": adult,
            "bridge": bridge,
            "signals": [{"id": key, "detail": detail, "weight": round(strength[key], 3)}
                        for key, detail in signals],
            "drivers": [{"feature": name, "value": round(values[name], 3), "log_odds": round(weight, 3)}
                        for name, weight in sorted(weights.items(), key=lambda kv: -abs(kv[1]))[:6]],
        }
        outputs.append(output)
        add_account(graph, output, shares, bool(high_voluntary or high_involuntary), context.get(user_id),
                    account["acquisition_content"])
    return graph, outputs


def add_account(graph, output, shares, high_risk, context=None, hook=None):
    user_id = output["user_id"]
    node = graph.add_node(
        f"account:{user_id}", user_id, language=output["language"], status=output["status"],
        p_voluntary=output["p_voluntary"], high_risk=int(high_risk), period_end=output["period_end"])
    graph.add_edge(node, "SUBSCRIBES_TO", f"plan:{output['plan_id']}")
    mandate = graph.add_node(f"mandate:{output['mandate_type']}", output["mandate_type"].replace("_", " "))
    graph.add_edge(node, "PAYS_WITH", mandate)
    owner = graph.add_node(f"billing:{output['billing_owner']}", output["billing_owner"].replace("_", " "))
    graph.add_edge(node, "BILLED_BY", owner)
    # Child profiles get no behavioural links.
    if not output["adult"]:
        return
    if context:
        add_context(graph, node, context, hook)
    for content_id, share in sorted(shares.items(), key=lambda kv: -kv[1])[:5]:
        graph.add_edge(node, "WATCHED", content_id, share=round(share, 3))
    for signal in output["signals"]:
        graph.add_edge(node, "EXHIBITS", f"signal:{signal['id']}", detail=signal["detail"])
    for reason in output["reason_groups"]:
        graph.add_edge(node, "AT_RISK_FOR", f"reason:{reason}")
    if output["recommended_action"]:
        graph.add_edge(node, "RECOMMENDED", f"action:{output['recommended_action']}",
                       arm=output["experiment_arm"], execute=output["execute"])
    if output["bridge"]:
        graph.add_edge(node, "BRIDGE_TO", output["bridge"]["content_id"], score=output["bridge"]["score"])
    if output["cohort"]:
        cohort = graph.add_node("cohort:winter_2026", "Joined around 19 Nov 2026 (monthly)")
        graph.add_edge(node, "IN_COHORT", cohort)


def add_context(graph, account, context, hook):
    """Channel, campaign and device. A campaign is a channel pushing one title, and
    it is added only for adult profiles, like every other behavioural link."""
    channel = graph.add_node(f"channel:{context['channel']}", synthetic.CHANNEL_NAMES[context["channel"]])
    campaign_id = f"campaign:{context['campaign'].replace(':', '_')}"
    if campaign_id not in graph.nodes:
        title = graph.nodes[f"content:{hook}"]["label"]
        graph.add_node(campaign_id, f"{graph.nodes[channel]['label']} · {title}")
        graph.add_edge(campaign_id, "RUNS_ON", channel)
        graph.add_edge(campaign_id, "FEATURES", f"content:{hook}")
    graph.add_edge(account, "ACQUIRED_THROUGH", campaign_id)
    for number, touched in enumerate(context.get("touches", ()), 1):
        node = graph.add_node(f"channel:{touched}", synthetic.CHANNEL_NAMES[touched])
        graph.add_edge(account, "EXPOSED_TO", node, touch=number)
    device = graph.add_node(f"device:{context['device']}", context["device"].replace("_", " "))
    graph.add_edge(account, "USES_DEVICE", device)


def _round(value):
    return None if value is None else round(value, 4)


def log_decisions(db, outputs, config):
    """Write today's decisions, control and holdout included. Nothing is sent."""
    version = config["versions"]["policy"]
    rows = []
    for item in outputs:
        if item["recommended_action"] is None and item["experiment_arm"] != "global_holdout":
            continue
        probability = {"treatment": 1 - config["holdout"]["campaign_control_fraction"],
                       "control": config["holdout"]["campaign_control_fraction"],
                       "global_holdout": config["holdout"]["global_fraction"]}.get(item["experiment_arm"], 1.0)
        rows.append((f"{version}-{item['scored_on']}-{item['user_id']}", item["user_id"], None,
                     cfg.day(item["scored_on"]), version, item["experiment_arm"],
                     item["recommended_action"], None, probability, 0, 0.0))
    db.executemany("INSERT OR REPLACE INTO treatment_log VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def run(db_path, config, scores_path=None, log=print):
    """Run the whole batch against an existing warehouse. Returns the summary."""
    data_through = cfg.day(config["dataset"]["data_through"])
    db = warehouse.connect(db_path)
    try:
        gates = warehouse.quality_gates(db, data_through)
        db.executescript("DROP TABLE IF EXISTS meta; DROP TABLE IF EXISTS score;"
                         "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);"
                         "CREATE TABLE score (user_id TEXT PRIMARY KEY, output TEXT);")

        def save(key, value):
            db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, json.dumps(value)))

        save("gates", gates)
        save("run", {"data_through": cfg.iso(data_through), "versions": config["versions"],
                     "synthetic": True})
        failed = [g["name"] for g in gates if not g["passed"]]
        if failed:
            db.commit()
            if scores_path and scores_path.exists():
                scores_path.unlink()
            raise RuntimeError("Scoring stopped; data quality gates failed: " + "; ".join(failed))

        tables = ("dim_account", "subscription_period", "subscription_event", "payment_attempt",
                  "play_session", "support_ticket", "dim_content", "account_context")
        save("volumes", {t: warehouse.scalar(db, f"SELECT COUNT(*) FROM {t}") for t in tables})
        save("cockpit", analytics.cockpit(db, data_through))
        save("acquisition", analytics.acquisition(db, data_through))
        log("Quality gates passed. Loading history...")
        history = ft.History(db)
        catalogue = kg.build_catalogue(db)
        log("Building labels and point-in-time features...")
        rows = labelled_rows(db, history, catalogue, config)
        save("losses", loss_summary(rows))
        log(f"Backtesting on {len(rows)} labelled periods...")
        save("models", backtest(rows, config))
        save("experiments", experiment_results(db))

        # The scoring model is refitted on every matured row after the backtest.
        direct = [r for r in rows if "features" in r]
        scoring_models = {
            t: models.Logistic().fit([r["features"] for r in direct], [int(r["outcome"] == t) for r in direct])
            for t in models.TARGETS}
        log("Scoring current subscribers and building the knowledge graph...")
        graph, outputs = score(db, history, catalogue, scoring_models, config)
        save("retention_kpis", analytics.retention_kpis(
            db, data_through, outputs, experiment_results(db)))
        log("Answering the four business questions at reference scale...")
        save("strategy", strategy.run(db, config, history, rows, outputs,
                                      json.loads(db.execute("SELECT value FROM meta WHERE key = 'acquisition'").fetchone()[0]),
                                      data_through))
        graph.save(db)
        db.executemany("INSERT INTO score VALUES (?, ?)",
                       [(o["user_id"], json.dumps(o)) for o in outputs])
        logged = log_decisions(db, outputs, config)
        db.commit()
    finally:
        db.close()

    if scores_path:
        keys = ("user_id", "scored_on", "period_end", "p_voluntary", "p_involuntary", "reason_groups",
                "experiment_arm", "recommended_action", "expected_incremental_value_inr",
                "model_version", "policy_version")
        scores_path.parent.mkdir(parents=True, exist_ok=True)
        with scores_path.open("w", encoding="utf-8") as handle:
            for item in outputs:
                if item["status"] == "scored":
                    handle.write(json.dumps({k: item[k] for k in keys}) + "\n")
    return {"accounts": len(outputs), "scored": sum(o["status"] == "scored" for o in outputs),
            "decisions_logged": logged, "graph_nodes": len(graph.nodes),
            "graph_edges": sum(1 for _ in graph.edges())}
