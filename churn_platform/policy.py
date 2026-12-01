"""Holdout assignment, eligibility, action choice and payment retry limits."""

import hashlib


def bucket(salt, *parts):
    """Stable pseudo-random number in [0, 1) for the given identifiers."""
    digest = hashlib.sha256("|".join((salt,) + parts).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") / 2 ** 64


def in_global_holdout(config, user_id):
    holdout = config["holdout"]
    return bucket(holdout["salt"], "global", user_id) < holdout["global_fraction"]


def campaign_arm(config, user_id, action):
    holdout = config["holdout"]
    is_control = bucket(holdout["salt"], action, user_id) < holdout["campaign_control_fraction"]
    return "control" if is_control else "treatment"


def can_retry(config, attempts_made, mandate_revoked):
    """UPI AutoPay style limit: one attempt plus retries; never override a revoke."""
    return not mandate_revoked and attempts_made < config["payment"]["max_attempts"]


def blockers(config, account, action_id):
    """Constraint ids that stop this action for this account.

    `account` needs: user_id, adult_flag, consent_marketing, billing_complaint_open,
    messages_last_7_days.
    """
    kind = config["ontology"]["actions"][action_id]["kind"]
    found = []
    if in_global_holdout(config, account["user_id"]):
        found.append("global_holdout")
    if not account["adult_flag"]:
        found.append("adults_only")
    # Service fixes and the user-initiated cancel flow are not marketing.
    if kind in ("message", "offer"):
        if not account["consent_marketing"]:
            found.append("consent")
        if account["messages_last_7_days"] >= config["contact_policy"]["max_messages_per_7_days"]:
            found.append("contact_limit")
        if account["billing_complaint_open"]:
            found.append("no_open_complaint")
    if kind == "offer" and not config["contact_policy"]["discounts_enabled"]:
        found.append("no_discounts")
    return found


def decide(config, account, reasons, cancel_pending=False, has_bridge=False):
    """Choose at most one action.

    `reasons` are the reason ids that apply, strongest first. Returns a dict with
    arm, action (what the policy would do), execute (whether to act) and blocked_by.
    """
    actions = config["ontology"]["actions"]
    if cancel_pending:
        candidates = ["save_flow"]
    else:
        candidates = sorted(
            (a for a, spec in actions.items() if spec["reason"] in reasons),
            key=lambda a: actions[a]["priority"],
        )
        if not has_bridge:
            candidates = [a for a in candidates if a != "content_bridge"]

    holdout = in_global_holdout(config, account["user_id"])
    first_blocked = []
    for action_id in candidates:
        blocked = blockers(config, account, action_id)
        if blocked:
            first_blocked = first_blocked or blocked
            continue
        arm = campaign_arm(config, account["user_id"], action_id)
        return {"arm": arm, "action": action_id, "execute": arm == "treatment", "blocked_by": []}
    arm = "global_holdout" if holdout else "not_targeted"
    return {"arm": arm, "action": None, "execute": False, "blocked_by": first_blocked}
