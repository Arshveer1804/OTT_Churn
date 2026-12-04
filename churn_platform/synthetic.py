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

LANGUAGES = {"Hindi": 46, "Tamil": 14, "Telugu": 12, "Malayalam": 10, "Marathi": 9, "Bengali": 9}
SPORTS = {"cricket": 55, "football": 22, "combat": 17, "golf": 6}

ALWAYS = [("2024-01-01", "2027-12-31")]  # runs throughout the simulation

# "Featured" titles are real: seen on sonyliv.com on 3 December 2026 or in public
# announcements. Their run dates, genres where not shown, and every cost below are
# assumptions for simulation, not Sony LIV's schedule or spend. Other titles are invented.

# content_id: (title, sport, featured, windows)
TOURNAMENTS = {
    "t_nz_tour": ("India Tour of New Zealand 2026", "cricket", True, [("2026-11-19", "2026-12-14")]),
    "t_monsoon": ("India Tour of Ireland 2026", "cricket", True, [("2026-06-26", "2026-07-05")]),
    "t_winter": ("Winter Cricket Series", "cricket", False, [("2025-01-08", "2025-02-12"), ("2025-11-18", "2025-12-20")]),
    "t_continental": ("Continental Cricket Trophy", "cricket", False, [("2025-09-08", "2025-09-28"), ("2026-03-02", "2026-03-30"), ("2026-09-07", "2026-09-27")]),
    "t_asia_cup": ("Asia Cup 2027", "cricket", True, [("2027-06-15", "2027-07-20")]),
    "t_asian_games": ("Asian Games 2026", "cricket", True, [("2026-09-19", "2026-10-04")]),
    "t_ucl": ("UEFA Champions League", "football", True, [("2024-09-17", "2025-05-31"), ("2025-09-16", "2026-05-30"), ("2026-09-15", "2027-05-29")]),
    "t_uel": ("UEFA Europa & Conference League", "football", True, [("2024-09-25", "2025-05-28"), ("2025-09-24", "2026-05-27"), ("2026-09-24", "2027-05-26")]),
    "t_isl": ("Indian Super League", "football", True, [("2025-02-01", "2025-04-12"), ("2026-02-14", "2026-05-17"), ("2026-10-10", "2027-04-25")]),
    "t_ufc": ("UFC", "combat", True, ALWAYS),
    "t_wwe": ("WWE", "combat", True, ALWAYS),
    "t_liv_golf": ("LIV Golf 2026", "golf", True, [("2025-02-06", "2025-08-24"), ("2026-03-19", "2026-08-23")]),
}

# content_id: (title, genre, language, collection, featured, windows)
SERIES = {
    # Hindi originals
    "s_scam": ("Scam 1992: The Harshad Mehta Story", "drama", "Hindi", "Originals", True, ALWAYS),
    "s_rocket": ("Rocket Boys", "drama", "Hindi", "Originals", True, ALWAYS),
    "s_undekhi": ("Undekhi: The Final Battle", "thriller", "Hindi", "Originals", True, [("2025-05-09", "2025-06-27"), ("2026-05-01", "2026-06-19")]),
    "s_maharani": ("Maharani", "drama", "Hindi", "Originals", True, [("2025-03-07", "2025-04-25"), ("2026-05-01", "2026-06-19"), ("2027-02-05", "2027-03-26")]),
    "s_gullak": ("Gullak", "comedy", "Hindi", "Originals", True, [("2025-08-01", "2025-09-19"), ("2026-12-11", "2027-01-29")]),
    "s_hunt": ("The Hunt: The Rajiv Gandhi Assassination Case", "thriller", "Hindi", "Originals", True, [("2025-07-04", "2025-08-15"), ("2026-07-03", "2026-08-14")]),
    "s_eyes": ("Eyes", "thriller", "Hindi", "Originals", True, [("2026-11-27", "2027-01-15")]),
    "s_freedom": ("Freedom at Midnight", "drama", "Hindi", "Originals", True, [("2026-01-09", "2026-02-27")]),
    "s_jl50": ("JL50", "thriller", "Hindi", "Originals", True, ALWAYS),
    "s_your_honor": ("Your Honor", "drama", "Hindi", "Originals", True, ALWAYS),
    "s_shantit": ("Shantit Kranti", "comedy", "Hindi", "Originals", True, [("2025-10-10", "2025-11-28")]),
    "s_college": ("College Romance", "comedy", "Hindi", "Originals", True, ALWAYS),
    # Regional originals and shows
    "s_kuttram": ("Kuttram Purindhavan", "thriller", "Tamil", "Regional", True, [("2025-12-05", "2026-01-23")]),
    "s_iru": ("Iru Dhuruvam 2", "thriller", "Tamil", "Regional", True, ALWAYS),
    "s_notebook": ("Notebook 90s", "drama", "Tamil", "Regional", True, [("2026-11-23", "2027-05-31")]),
    "s_masterchef": ("Celebrity MasterChef Tamil", "reality", "Tamil", "Regional", True, [("2026-11-15", "2027-02-28")]),
    "s_mayasabha": ("Mayasabha", "drama", "Telugu", "Regional", True, [("2025-08-07", "2025-09-25")]),
    "s_jazz": ("Jazz City", "drama", "Bengali", "Regional", True, [("2026-02-06", "2026-03-27")]),
    "s_bhoot": ("Bhoot Ginni Jilipilata", "drama", "Bengali", "Regional", True, [("2026-11-20", "2027-06-30")]),
    "s_konhonaar": ("Kon Honaar Crorepati", "game show", "Marathi", "Regional", True, [("2026-11-02", "2027-02-26")]),
    # Hindi TV, free with ads
    "s_kbc": ("Kaun Banega Crorepati", "game show", "Hindi", "TV shows", True, [("2025-08-11", "2025-12-26"), ("2026-08-10", "2026-12-25")]),
    "s_tmkoc": ("Taarak Mehta Ka Ooltah Chashmah", "comedy", "Hindi", "TV shows", True, ALWAYS),
    "s_idol": ("Indian Idol", "reality", "Hindi", "TV shows", True, [("2025-10-18", "2026-03-29"), ("2026-10-17", "2027-03-28")]),
    "s_pushpa": ("Pushpa Impossible", "drama", "Hindi", "TV shows", True, ALWAYS),
    "s_maddam": ("Maddam Sir", "comedy", "Hindi", "TV shows", True, ALWAYS),
}

# New film releases. A film's window is how long it counts as new; it never "ends".
FILMS = {
    "f_hanuman": ("Hanuman Ansh", "drama", "Hindi", [("2026-11-13", "2027-01-31")]),
    "f_anbil": ("Anbil Avan", "thriller", "Tamil", [("2026-11-06", "2027-01-15")]),
    "f_meesaya": ("Meesaya Murukku 2", "comedy", "Tamil", [("2026-10-30", "2027-01-10")]),
    "f_immortal": ("Immortal", "thriller", "Tamil", [("2026-11-20", "2027-01-31")]),
    "f_summer": ("Summer Holidays", "drama", "Telugu", [("2026-12-04", "2027-02-14")]),
    "f_desu": ("DeSu 7", "action", "Bengali", [("2026-12-04", "2027-02-14")]),
    "f_aaram": ("Aaram", "thriller", "Malayalam", [("2026-12-11", "2027-02-21")]),
    "f_gymkhana": ("Alappuzha Gymkhana", "comedy", "Malayalam", [("2025-06-05", "2025-08-31")]),
    "f_narivetta": ("Narivetta", "thriller", "Malayalam", [("2025-07-11", "2025-09-30")]),
    "f_maranamass": ("Maranamass", "comedy", "Malayalam", [("2025-05-15", "2025-07-31")]),
    "f_kalamkaval": ("Kalamkaval", "thriller", "Malayalam", [("2026-01-16", "2026-03-31")]),
    "f_athiradi": ("Athiradi", "action", "Malayalam", [("2026-06-12", "2026-08-31")]),
    "f_karakkam": ("Karakkam", "comedy", "Malayalam", [("2026-09-18", "2026-11-30")]),
}

# Free (ad-supported) titles; everything else is premium. Seen as uncrowned on the
# site on 3 December 2026 where visible, otherwise assumed. Live sport is premium.
FREE_TIER = {"s_kbc", "s_tmkoc", "s_idol", "s_pushpa", "s_maddam", "s_notebook", "s_bhoot", "s_konhonaar",
             "s_masterchef", "s_kuttram"}

# Assumed annual cost to Sony LIV in rupees crore: rights allocated to digital, a
# season's production or licence, or the digital cost of a broadcast show. Reported
# deal values are used where they exist (UEFA about US$40 million over three seasons,
# split between the two UEFA lines here); the digital share of sports rights is 40%.
DIGITAL_SHARE = 0.4
COSTS = {
    "t_nz_tour": (60 * DIGITAL_SHARE, "rights, assumed"), "t_monsoon": (15 * DIGITAL_SHARE, "rights, assumed"),
    "t_winter": (40 * DIGITAL_SHARE, "rights, assumed"), "t_continental": (35 * DIGITAL_SHARE, "rights, assumed"),
    "t_asia_cup": (0, "2027 event, not yet expensed"), "t_asian_games": (40 * DIGITAL_SHARE, "rights, assumed"),
    "t_ucl": (85 * DIGITAL_SHARE, "reported UEFA deal, split assumed"), "t_uel": (28 * DIGITAL_SHARE, "reported UEFA deal, split assumed"),
    "t_isl": (12.5 * DIGITAL_SHARE, "reported two-season value, assumed"), "t_ufc": (25 * DIGITAL_SHARE, "rights, assumed"),
    "t_wwe": (60 * DIGITAL_SHARE, "rights, assumed"), "t_liv_golf": (8 * DIGITAL_SHARE, "rights, assumed"),
    "s_scam": (4, "library amortisation"), "s_rocket": (4, "library amortisation"), "s_undekhi": (28, "season production"),
    "s_maharani": (30, "season production"), "s_gullak": (14, "season production"), "s_hunt": (26, "season production"),
    "s_eyes": (24, "season production"), "s_freedom": (40, "season production"), "s_jl50": (2, "library amortisation"),
    "s_your_honor": (3, "library amortisation"), "s_shantit": (12, "season production"), "s_college": (2, "library amortisation"),
    "s_kuttram": (8, "season production"), "s_iru": (3, "library amortisation"), "s_notebook": (5, "digital cost of TV show"),
    "s_masterchef": (6, "digital cost of TV show"), "s_mayasabha": (10, "season production"), "s_jazz": (6, "season production"),
    "s_bhoot": (3, "digital cost of TV show"), "s_konhonaar": (4, "digital cost of TV show"), "s_kbc": (12, "digital cost of TV show"),
    "s_tmkoc": (6, "digital cost of TV show"), "s_idol": (8, "digital cost of TV show"), "s_pushpa": (2, "digital cost of TV show"),
    "s_maddam": (1, "digital cost of TV show"), "f_hanuman": (18, "film licence"), "f_anbil": (6, "film licence"),
    "f_meesaya": (5, "film licence"), "f_immortal": (6, "film licence"), "f_summer": (3, "film licence"), "f_desu": (4, "film licence"),
    "f_aaram": (4, "film licence"), "f_gymkhana": (7, "film licence"), "f_narivetta": (6, "film licence"),
    "f_maranamass": (4, "film licence"), "f_kalamkaval": (9, "film licence"), "f_athiradi": (5, "film licence"),
    "f_karakkam": (4, "film licence"), "l_crunchyroll": (6, "anime licence"),
}
LIBRARY_COST = (2, "library, assumed")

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
    add("l_crunchyroll", "library", "Crunchyroll anime", "anime", None, None, "Library", True, [])
    return content, calendar


def content_economics():
    """Rows for content_economics: (content_id, tier, origin, annual_cost_crore, cost_basis)."""
    rows = []
    for row in content_catalogue()[0]:
        cid, kind, collection = row[0], row[1], row[6]
        origin = {"tournament": "sports rights", "film": "licensed film", "library": "library"}.get(kind)
        if kind == "series":
            origin = "original" if collection in ("Originals", "Regional") and cid not in FREE_TIER else "tv show"
        tier = "free" if cid in FREE_TIER or (kind == "library" and cid != "l_crunchyroll") else "premium"
        cost, basis = COSTS.get(cid, LIBRARY_COST)
        rows.append((cid, tier, origin, round(cost, 2), basis))
    return rows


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
        owner = pick(rng, self.config["scale"]["billing_mix"])
        live_now = [c for c in person["tournaments"] if self.live(c, signup)]
        if live_now and rng.random() < person["sports"] + 0.2:
            acquired = rng.choice(live_now)
        else:
            # A title the person likes that is new or on air when they join, else one of their series.
            fresh = [c for c in person["series"] if self.live(c, signup) and self.windows[c] != [(cfg.day(a), cfg.day(b)) for a, b in ALWAYS]]
            on_air = [c for c in person["series"][:2] if self.live(c, signup)]
            acquired = rng.choice(fresh or on_air or [f"l_{language.lower()}_movies"])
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
        pay = random.Random(f"pay:{self.seed}:{uid}")  # own stream: payment warnings change nothing else

        while start <= self.end:
            number += 1
            end = start + plan["period_days"]
            period_id = f"{uid}-{start}"
            discount = 0.0
            if number == 1 and direct and rng.random() < 0.18:
                discount = round(plan["price"] * 0.2, 2)
            amount = round((plan["price"] - discount) * self.config["scale"]["partner_realisation"][owner], 2)
            self.rows["subscription_period"].append(
                (period_id, uid, plan_id, start, end, amount, discount, owner, mandate, auto))
            if direct:
                self.rows["payment_attempt"].append(
                    (f"{period_id}-paid", uid, period_id, start, "success", amount, 0))

            warned = self.payment_warning(pay, uid, mandate, start, end, plan["period_days"])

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
                elif end <= self.end and warned and pay.random() < 0.55:  # warning not acted on
                    next_start = self.recover(uid, period_id, end, amount, rng=pay, chance=0.35)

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

    def payment_warning(self, pay, uid, mandate, start, end, days):
        """Observable warning before renewal: a card that expires in the period, or a UPI
        mandate paused or capped below the price. Planted: unresolved warnings make the
        renewal fail more often. Returns True when a warning was raised."""
        if mandate == "card":
            warned, kind, lead = pay.random() < days / 1460, "card_expiring", 30  # cards last about four years
        elif mandate == "upi_autopay":
            warned, kind, lead = pay.random() < (0.10 if days > 100 else 0.03), "mandate_paused", pay.randint(5, 40)
        else:
            return False
        when = max(start, end - lead)
        if warned and when <= self.end:
            self.rows["subscription_event"].append((uid, when, kind, when))
        return warned

    def recover(self, uid, period_id, end, amount, rng=None, chance=0.55):
        """Failed renewal: first attempt plus retries. Returns next start or None."""
        rng = rng or self.rng
        self.rows["subscription_event"].append((uid, end, "payment_failed", end))
        recovers = rng.random() < chance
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
        insert(db, "content_economics", content_economics())
        for index in range(1, (accounts or dataset["accounts"]) + 1):
            simulator.account(index)
        simulator.spend()
        for table, rows in simulator.rows.items():
            insert(db, table, rows)
        counts = {table: len(rows) for table, rows in simulator.rows.items()}
        from . import avod  # imported here: avod imports this module
        counts.update(avod.generate(db, config, dataset["seed"] if seed is None else seed,
                                    count=None if accounts is None else max(500, accounts)))
    db.close()
    return counts


def insert(db, table, rows):
    if rows:
        marks = ",".join("?" * len(rows[0]))
        db.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
