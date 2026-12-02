"""Seeded synthetic warehouse. Every subscriber, event and result is made up.

Titles marked featured were listed on the Sony LIV public home page on
2026-12-01. Their genres, languages and run dates here are assumptions made for
simulation, not a real schedule. All other titles are invented.

Loss depends on engagement, content ending, price, playback quality, support and
payment reliability. A randomized "content_bridge" test has a planted effect:
it helps sports-led users and harms long-tenure light viewers.
"""

import math
import random
import sqlite3

from . import config as cfg
from . import policy

LANGUAGES = {"Hindi": 50, "Tamil": 15, "Telugu": 13, "Marathi": 12, "Malayalam": 10}
SPORTS = {"cricket": 60, "football": 20, "tennis": 10, "combat": 10}

ALWAYS = [("2024-01-01", "2027-12-31")]  # runs throughout the simulation

# content_id: (title, sport, featured, windows). All dates are assumptions.
TOURNAMENTS = {
    "t_nz_tour": ("India Tour of New Zealand 2026", "cricket", True, [("2026-11-19", "2026-12-14")]),
    "t_ucl": ("UEFA Champions League", "football", True, [("2024-09-17", "2025-05-31"), ("2025-09-16", "2026-05-30"), ("2026-09-15", "2027-05-29")]),
    "t_isl": ("Indian Super League", "football", True, [("2025-02-01", "2025-04-12"), ("2026-02-14", "2026-05-17"), ("2026-10-10", "2027-04-25")]),
    "t_ufc": ("UFC", "combat", True, [("2025-02-01", "2025-04-30"), ("2025-10-01", "2025-12-15"), ("2026-02-01", "2026-04-30"), ("2026-10-01", "2026-12-15")]),
    "t_monsoon": ("Monsoon Cricket Cup", "cricket", False, [("2025-06-05", "2025-07-20"), ("2026-06-04", "2026-07-19"), ("2027-06-03", "2027-07-18")]),
    "t_winter": ("Winter Cricket Series", "cricket", False, [("2025-01-08", "2025-02-12"), ("2025-11-18", "2025-12-20")]),
    "t_continental": ("Continental Cricket Trophy", "cricket", False, [("2025-09-08", "2025-09-28"), ("2026-03-02", "2026-03-30"), ("2026-09-07", "2026-09-27"), ("2027-02-01", "2027-02-28")]),
    "t_clay": ("Clay Court Open", "tennis", False, [("2025-05-25", "2025-06-08"), ("2026-05-24", "2026-06-07"), ("2027-05-23", "2027-06-06")]),
}

# content_id: (title, genre, language, collection, featured, windows)
SERIES = {
    "s_gullak": ("Gullak", "comedy", "Hindi", "Originals", True, [("2025-08-01", "2025-09-19"), ("2026-12-11", "2027-01-29")]),
    "s_undekhi": ("Undekhi", "thriller", "Hindi", "Originals", True, [("2025-05-09", "2025-06-27"), ("2026-10-30", "2026-12-18")]),
    "s_maharani": ("Maharani", "drama", "Hindi", "Originals", True, [("2025-03-07", "2025-04-25"), ("2026-05-01", "2026-06-19"), ("2027-04-02", "2027-05-21")]),
    "s_scam": ("Scam 1992: The Harshad Mehta Story", "drama", "Hindi", "Originals", True, ALWAYS),
    "s_hunt": ("The Hunt", "thriller", "Hindi", "Originals", True, [("2025-07-04", "2025-08-15"), ("2026-07-03", "2026-08-14")]),
    "s_kbc": ("Kaun Banega Crorepati", "game show", "Hindi", "TV shows", True, [("2025-08-11", "2025-12-26"), ("2026-08-10", "2026-12-25")]),
    "s_tmkoc": ("Taarak Mehta Ka Ooltah Chashmah", "comedy", "Hindi", "TV shows", True, ALWAYS),
    "s_gameshow": ("Indian Game Show", "game show", "Hindi", "TV shows", True, [("2025-10-04", "2026-01-31"), ("2026-10-03", "2027-01-30")]),
    "s_hastinapur": ("Hastinapur Ke Veer", "drama", "Hindi", "TV shows", True, ALWAYS),
    "s_pushpa": ("Pushpa Impossible", "drama", "Hindi", "TV shows", True, ALWAYS),
    "s_harbour": ("Harbour Files", "thriller", "Tamil", "Regional", False, [("2025-04-11", "2025-05-30"), ("2026-10-23", "2026-12-18")]),
    "s_startup": ("Startup Street", "drama", "Tamil", "Regional", False, [("2026-01-09", "2026-02-27"), ("2027-01-08", "2027-02-26")]),
    "s_deccan": ("Deccan Heist", "action", "Telugu", "Regional", False, [("2025-06-13", "2025-08-01"), ("2026-09-04", "2026-10-23"), ("2027-03-05", "2027-04-23")]),
    "s_chawl": ("Chawl Diaries", "comedy", "Marathi", "Regional", False, [("2025-02-14", "2025-04-04"), ("2026-04-10", "2026-05-29"), ("2027-01-15", "2027-03-05")]),
    "s_coast": ("Coastline Murders", "thriller", "Malayalam", "Regional", False, [("2025-07-04", "2025-08-22"), ("2026-12-04", "2027-01-22")]),
}

# New film releases. A film's window is how long it counts as new; it never "ends".
FILMS = {
    "f_hanuman": ("Hanuman Ansh", "drama", "Hindi", [("2026-11-13", "2027-01-31")]),
    "f_anbil": ("Anbil Avan", "drama", "Tamil", [("2026-11-06", "2027-01-15")]),
    "f_meesaya": ("Meesaya Murukku 2", "comedy", "Tamil", [("2026-10-30", "2027-01-10")]),
    "f_immortal": ("Immortal", "thriller", "Tamil", [("2026-11-20", "2027-01-31")]),
    "f_dc": ("DC", "action", "Tamil", [("2026-11-27", "2027-02-07")]),
}

LIBRARY_GENRES = ["movies", "kids", "documentary"]

# Acquisition channels and devices from the ontology research. Weights are assumptions.
DIRECT_CHANNELS = {"paid_search": 20, "social": 22, "affiliate": 8, "oem": 6, "app_store": 14, "organic": 26, "coupon": 4}
PARTNER_CHANNELS = {"telco": "telco", "aggregator": "aggregator", "prime_video": "partner_bundle"}
DEVICES = {"mobile": 55, "smart_tv": 22, "connected_tv": 13, "web": 10}
# Earlier touches skew towards awareness channels. Cost per acquired account in rupees
# (media cost, or partner commission for the partner channels), and the funnel from
# install to registration to paid. All assumptions.
TOUCH_CHANNELS = {"social": 40, "paid_search": 30, "affiliate": 10, "oem": 5, "app_store": 5, "organic": 5, "coupon": 5}
EXTRA_TOUCHES = {0: 50, 1: 35, 2: 15}
UNIT_COST = {"paid_search": 420, "social": 380, "affiliate": 300, "oem": 250, "app_store": 350, "organic": 0,
             "coupon": 150, "telco": 180, "aggregator": 160, "partner_bundle": 140}
INSTALL_TO_REGISTRATION, REGISTRATION_TO_PAID = 0.55, 0.30
CHANNEL_NAMES = {"paid_search": "Paid search", "social": "Social", "affiliate": "Affiliate", "oem": "OEM",
                 "app_store": "App store", "organic": "Organic", "coupon": "Coupon", "telco": "Telco bundle",
                 "aggregator": "Aggregator", "partner_bundle": "Partner bundle"}


def sigmoid(value):
    return 1 / (1 + math.exp(-value))


def pick(rng, weights):
    return rng.choices(list(weights), weights=list(weights.values()), k=1)[0]


def content_catalogue():
    """Rows for dim_content and content_calendar."""
    content, calendar = [], []

    def add(cid, kind, title, genre, language, sport, collection, featured, windows):
        content.append((cid, kind, title, genre, language, sport, collection, int(featured)))
        calendar.extend((f"{cid}_{i}", cid, cfg.day(a), cfg.day(b), 1) for i, (a, b) in enumerate(windows))

    for cid, (title, sport, featured, windows) in TOURNAMENTS.items():
        add(cid, "tournament", title, "sport", None, sport, "Sports", featured, windows)
    for cid, (title, genre, language, collection, featured, windows) in SERIES.items():
        add(cid, "series", title, genre, language, None, collection, featured, windows)
    for cid, (title, genre, language, windows) in FILMS.items():
        add(cid, "film", title, genre, language, None, "New releases", True, windows)
    for language in LANGUAGES:
        for genre in LIBRARY_GENRES:
            add(f"l_{language.lower()}_{genre}", "library", f"{language} {genre} library",
                genre, language, None, "Library", False, [])
    add("l_crunchyroll", "library", "Crunchyroll", "anime", None, None, "Library", True, [])
    return content, calendar


class Simulator:
    def __init__(self, config, rng, seed=None):
        self.config = config
        self.rng = rng
        self.seed = config["dataset"]["seed"] if seed is None else seed
        self.start = cfg.day(config["dataset"]["start"])
        self.end = cfg.day(config["dataset"]["data_through"])
        self.plans = {p["plan_id"]: p for p in config["plans"]}
        self.windows = {}
        for _, cid, a, b, _ in content_catalogue()[1]:
            self.windows.setdefault(cid, []).append((a, b))
        self.rows = {name: [] for name in (
            "dim_account", "subscription_period", "subscription_event", "payment_attempt",
            "play_session", "support_ticket", "treatment_log", "account_context", "touchpoint", "marketing_spend")}
        # Sign-ups rise in the week around a tournament start.
        days = list(range(self.start - 180, self.end + 1))
        starts = [a for cid in TOURNAMENTS for a, _ in self.windows[cid]]
        self.signup_days = days
        self.signup_weights = [4 if any(-2 <= d - s <= 6 for s in starts) else 1 for d in days]

    def live(self, content_id, day_number):
        return any(a <= day_number <= b for a, b in self.windows.get(content_id, ()))

    def account(self, index):
        rng = self.rng
        signup = rng.choices(self.signup_days, weights=self.signup_weights, k=1)[0]
        language = pick(rng, LANGUAGES)
        sport = pick(rng, SPORTS)
        local = [c for c, s in SERIES.items() if s[2] in (language, "Hindi")]
        films = [c for c, f in FILMS.items() if f[2] in (language, "Hindi")]
        person = {
            "user_id": f"u{index:06d}",
            "language": language,
            "sports": rng.betavariate(1.6, 2.4),
            "price": rng.random(),
            "reliability": rng.betavariate(12, 1.2),
            "engagement": rng.lognormvariate(math.log(210), 0.8),
            "network": rng.betavariate(1.2, 40),
            "tournaments": [c for c, t in TOURNAMENTS.items() if t[1] == sport],
            "series": rng.sample(local, 2) + [rng.choice(films)],
        }
        owner = pick(rng, {"direct": 75, "prime_video": 8, "telco": 12, "aggregator": 5})
        live_now = [c for c in person["tournaments"] if self.live(c, signup)]
        if live_now and rng.random() < person["sports"] + 0.2:
            acquired = rng.choice(live_now)
        else:
            acquired = rng.choice(person["series"][:2])  # series, not the film
        adult = 1 if rng.random() > 0.02 else 0
        consent = 1 if rng.random() < 0.82 else 0
        person["targetable"] = bool(adult and consent)
        self.rows["dim_account"].append((
            person["user_id"], signup, rng.choice(["North", "South", "East", "West"]),
            language, acquired, owner, adult, consent))
        self.context(person["user_id"], owner, acquired)
        self.lifecycle(person, signup, owner)

    def context(self, user_id, owner, hook):
        """Channel, campaign and device. Drawn from a per-account stream so that
        adding them leaves every other simulated figure unchanged. They are
        assigned independently of behaviour: any difference between channels in
        this data is chance, not a finding."""
        own = random.Random(f"context:{self.seed}:{user_id}")
        channel = pick(own, DIRECT_CHANNELS) if owner == "direct" else PARTNER_CHANNELS[owner]
        self.rows["account_context"].append((user_id, channel, f"{channel}:{hook}", pick(own, DEVICES)))
        signup = self.rows["dim_account"][-1][1]
        for number in range(pick(own, EXTRA_TOUCHES)):
            self.rows["touchpoint"].append((user_id, signup - own.randint(1, 28), pick(own, TOUCH_CHANNELS), number + 1))

    def spend(self):
        """Monthly spend per channel: unit cost times accounts acquired, with noise, plus funnel counts."""
        own = random.Random(f"spend:{self.seed}")
        signup = {row[0]: row[1] for row in self.rows["dim_account"]}
        counts = {}
        for user_id, channel, _, _ in self.rows["account_context"]:
            key = (cfg.iso(signup[user_id])[:7], channel)
            counts[key] = counts.get(key, 0) + 1
        for (month, channel), accounts in sorted(counts.items()):
            spend = round(accounts * UNIT_COST[channel] * own.lognormvariate(0, 0.15), 2)
            registrations = round(accounts / (REGISTRATION_TO_PAID * own.lognormvariate(0, 0.1)))
            installs = round(registrations / (INSTALL_TO_REGISTRATION * own.lognormvariate(0, 0.1)))
            self.rows["marketing_spend"].append((month, channel, spend, installs, registrations))

    def lifecycle(self, person, signup, owner):
        rng = self.rng
        uid = person["user_id"]
        direct = owner == "direct"
        plan_id = pick(rng, {"premium_monthly": 62, "premium_annual": 24, "mobile_annual": 14})
        plan = self.plans[plan_id]
        mandate = pick(rng, {"upi_autopay": 40, "card": 30, "app_store": 15, "prepaid": 15}) if direct else "partner"
        auto = 0 if mandate == "prepaid" else 1
        start, number, mood = signup, 0, 1.0
        history = []  # sessions as (day, content_id, minutes)

        while start <= self.end:
            number += 1
            end = start + plan["period_days"]
            period_id = f"{uid}-{start}"
            discount = 0.0
            if number == 1 and direct and rng.random() < 0.18:
                discount = round(plan["price"] * 0.2, 2)
            amount = plan["price"] - discount
            self.rows["subscription_period"].append(
                (period_id, uid, plan_id, start, end, amount, discount, owner, mandate, auto))
            if direct:
                self.rows["payment_attempt"].append(
                    (f"{period_id}-paid", uid, period_id, start, "success", amount, 0))

            mood = min(1.6, max(0.15, mood * rng.lognormvariate(0, 0.25)))
            if rng.random() < 0.10:
                mood *= 0.25  # interest fades sharply
            period_sessions, rebuffer, minutes_total = self.watch(person, start, end, mood)
            history += period_sessions

            ticket = rng.random() < 0.03 + min(0.25, 2 * person["network"])
            if ticket:
                opened = rng.randint(start, end)  # kept only if already past
                if opened <= self.end:
                    resolved = opened + rng.randint(1, 20)
                    self.rows["support_ticket"].append((
                        uid, opened, rng.choice(["playback", "billing", "account"]),
                        resolved if resolved <= self.end else None))

            logit = self.loss_logit(person, history, end, number, plan, discount, auto, rebuffer, ticket)
            logit += self.randomized_test(person, history, period_id, start, end, number, direct)
            leaves = rng.random() < sigmoid(logit)

            if leaves:
                if direct and rng.random() < 0.55:
                    when = end - rng.randint(0, 25)
                    if start <= when <= self.end:
                        kind = "mandate_revoked" if mandate in ("upi_autopay", "card") and rng.random() < 0.4 else "cancel_request"
                        self.rows["subscription_event"].append((uid, when, kind, when))
                next_start = None
            else:
                next_start = end
                fail_rate = {"upi_autopay": 1.3, "card": 1.0, "app_store": 0.6}.get(mandate, 0)
                if end <= self.end and rng.random() < (1 - person["reliability"]) * fail_rate:
                    next_start = self.recover(uid, period_id, end, amount)

            if end > self.end:
                return
            if next_start is None:
                if rng.random() > 0.28:
                    return
                next_start = end + rng.randint(35, 150)  # comes back later
                number, mood = 0, 1.0
            start = next_start

    def watch(self, person, start, end, mood):
        rng = self.rng
        sessions, rebuffer_total, minutes_total = [], 0.0, 0.0
        uid = person["user_id"]
        week = start
        while week < end and week <= self.end:
            live_sport = [c for c in person["tournaments"] if self.live(c, week)]
            live_series = [c for c in person["series"] if self.live(c, week)]
            boost = 1.0 + (1.6 * person["sports"] if live_sport else -0.5 * person["sports"]) + (0.35 if live_series else 0)
            minutes = person["engagement"] * mood * boost * rng.lognormvariate(0, 0.55)
            if minutes > 25:
                for _ in range(1 if minutes < 120 else 2):
                    played = week + rng.randint(0, 6)
                    if played >= end or played > self.end:
                        continue
                    if live_sport and rng.random() < person["sports"] + 0.15:
                        content, is_live = rng.choice(live_sport), 1
                    elif live_series and rng.random() < 0.7:
                        content, is_live = rng.choice(live_series), 0
                    elif rng.random() < 0.05:
                        content, is_live = "l_crunchyroll", 0
                    else:
                        genre = rng.choice(LIBRARY_GENRES)
                        content, is_live = f"l_{person['language'].lower()}_{genre}", 0
                    watched = round(minutes / (1 if minutes < 120 else 2), 1)
                    stall = round(watched * min(0.2, person["network"] * rng.lognormvariate(0, 0.6)), 2)
                    error = 1 if rng.random() < person["network"] * 0.8 else 0
                    ingested = played + rng.choices([0, 1, 2], weights=[93, 5, 2])[0]
                    self.rows["play_session"].append(
                        (uid, played, content, watched, is_live, stall, error, min(ingested, self.end)))
                    sessions.append((played, content, watched))
                    rebuffer_total += stall
                    minutes_total += watched
            week += 7
        ratio = rebuffer_total / minutes_total if minutes_total else 0.0
        return sessions, ratio, minutes_total

    def loss_logit(self, person, history, end, number, plan, discount, auto, rebuffer, ticket):
        recent = sum(m for d, _, m in history if end - 14 < d <= end)
        prior = sum(m for d, _, m in history if end - 56 < d <= end - 14) / 3
        month = sum(m for d, _, m in history if end - 30 < d <= end)
        followed = [c for d, c, _ in history if end - 60 < d <= end and c[0] == "t"]
        ending = bool(followed) and not any(
            self.live(c, end + 21) for c in person["tournaments"])
        annual = plan["period_days"] > 100
        logit = -2.35
        logit += 1.3 if recent < 30 else 0
        logit += 0.8 if prior > 0 and recent < 0.8 * prior else 0
        logit -= 0.35 * math.log1p(month / 300)
        logit += 2.2 * person["sports"] if ending else 0
        logit += 0.9 * person["price"] * (0.6 if annual else 1.0)
        logit += 0.7 if discount else 0
        logit += min(1.5, 14 * rebuffer)
        logit += 0.5 if ticket else 0
        logit += 0.5 if number == 1 else -0.04 * min(number, 12)
        logit += -0.35 if annual else 0
        logit += 0.8 if not auto else 0
        return logit

    def randomized_test(self, person, history, period_id, start, end, number, direct):
        """Assign the historical content-bridge test and return its effect on the log-odds."""
        decided = end - 14
        uid = person["user_id"]
        if not direct or not (self.end - 300 <= decided and end + 30 <= self.end) or decided < start:
            return 0.0
        if not person["targetable"] or policy.in_global_holdout(self.config, uid):
            return 0.0
        window = [(c, m) for d, c, m in history if decided - 90 < d <= decided]
        total = sum(m for _, m in window)
        sport = sum(m for c, m in window if c[0] == "t")
        if total and sport / total >= 0.5:
            segment, effect = "sports_led", -0.8
        elif number >= 3 and total < 1500:
            segment, effect = "long_tenure_light", 0.8
        else:
            segment, effect = "other", -0.05
        treated = self.rng.random() < 0.5
        self.rows["treatment_log"].append((
            f"exp-{period_id}", uid, period_id, decided, "exp-bridge-0",
            "treatment" if treated else "control", "content_bridge", segment, 0.5,
            1 if treated else 0, 0.2 if treated else 0.0))
        return effect if treated else 0.0

    def recover(self, uid, period_id, end, amount):
        """Failed renewal: first attempt plus retries. Returns next start or None."""
        rng = self.rng
        self.rows["subscription_event"].append((uid, end, "payment_failed", end))
        recovers = rng.random() < 0.55
        success_on = rng.randint(1, 3)
        for retry in range(self.config["payment"]["max_attempts"]):
            when = end + retry * 3
            if when > self.end:
                return None
            ok = recovers and retry == success_on
            self.rows["payment_attempt"].append((
                f"{period_id}-r{retry}", uid, period_id, when,
                "recovered" if ok else "failed", amount, retry))
            if ok:
                return when
        return None


def generate(db_path, config, accounts=None, seed=None):
    """Create a fresh warehouse at db_path and return row counts."""
    dataset = config["dataset"]
    rng = random.Random(dataset["seed"] if seed is None else seed)
    simulator = Simulator(config, rng, seed=dataset["seed"] if seed is None else seed)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    with sqlite3.connect(str(db_path)) as db:
        db.executescript((cfg.SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        content, calendar = content_catalogue()
        insert(db, "dim_plan", [(p["plan_id"], p["name"], p["price"], p["period_days"]) for p in config["plans"]])
        insert(db, "dim_content", content)
        insert(db, "content_calendar", calendar)
        for index in range(1, (accounts or dataset["accounts"]) + 1):
            simulator.account(index)
        simulator.spend()
        for table, rows in simulator.rows.items():
            insert(db, table, rows)
        counts = {table: len(rows) for table, rows in simulator.rows.items()}
    db.close()
    return counts


def insert(db, table, rows):
    if rows:
        marks = ",".join("?" * len(rows[0]))
        db.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
