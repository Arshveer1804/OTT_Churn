"""Seeded synthetic panel of free, ad-supported viewers. Every viewer is made up.

Each viewer signs up, watches free titles and sports highlights with ads, meets
the paywall when they reach for premium titles or live sport, and may upgrade.
Rows are monthly aggregates. The panel draws from its own random stream, so it
changes nothing in the paid simulation.

Planted assumptions, stated so nobody mistakes them for findings: upgrades rise
when the viewer's sport is live, with paywall encounters, with viewing, on
connected TVs and when a premium title in their language is new, and fall with
a hidden price sensitivity that the model cannot see.
"""

import math
import random
from datetime import date

from . import config as cfg
from . import synthetic as syn

DEVICES = {"mobile": 70, "smart_tv": 12, "connected_tv": 8, "web": 10}
TV = ("smart_tv", "connected_tv")


def months(first, last):
    """[(label, first day, last day)] covering first..last."""
    out, d = [], date.fromordinal(first).replace(day=1)
    while d.toordinal() <= last:
        following = date(d.year + d.month // 12, d.month % 12 + 1, 1)
        out.append((d.strftime("%Y-%m"), d.toordinal(), min(last, following.toordinal() - 1)))
        d = following
    return out


def _overlaps(windows, first, last):
    return any(a <= last and b >= first for a, b in windows)


class FreePanel:
    def __init__(self, config, seed):
        self.config = config
        self.rng = random.Random(f"free:{seed}")
        self.start = cfg.day(config["dataset"]["start"])
        self.end = cfg.day(config["dataset"]["data_through"])
        self.months = months(self.start, self.end)
        ads = config["scale"]["ads"]
        self.cpm, self.per_hour, self.fill = ads["cpm_inr"], ads["ads_per_hour"]["free"], ads["fill_rate"]
        _, calendar = syn.content_catalogue()
        self.windows = {}
        for _, cid, a, b, _ in calendar:
            self.windows.setdefault(cid, []).append((a, b))
        self.genre = {row[0]: (row[3], row[5]) for row in syn.content_catalogue()[0]}
        self.users, self.rows, self.titles = [], [], {}

    def cpm_for(self, content_id):
        genre, sport = self.genre[content_id]
        key = "sport" if sport else genre
        return self.cpm.get(key, self.cpm["default"])

    def live(self, content_id, first, last):
        return _overlaps(self.windows.get(content_id, ()), first, last)

    def viewer(self, index):
        rng = self.rng
        uid = f"f{index:06d}"
        language = syn.pick(rng, syn.LANGUAGES)
        sport = syn.pick(rng, syn.SPORTS)
        device = syn.pick(rng, DEVICES)
        person = {"sports": rng.betavariate(1.4, 2.6), "price": rng.random(),
                  "engagement": rng.lognormvariate(math.log(150), 0.9)}
        signup = rng.randint(self.start - 120, self.end)
        self.users.append((uid, signup, language, device, sport))
        tournaments = [c for c, t in syn.TOURNAMENTS.items() if t[1] == sport]
        free = [c for c, s in syn.SERIES.items() if c in syn.FREE_TIER and s[2] in (language, "Hindi")]
        premium_new = [c for c, s in syn.SERIES.items() if c not in syn.FREE_TIER and s[2] == language and s[5] != syn.ALWAYS]
        premium_new += [c for c, f in syn.FILMS.items() if f[2] == language]
        library = f"l_{language.lower()}_movies"
        since = 0
        for label, first, last in self.months:
            if last < signup:
                continue
            if since and rng.random() < 0.05:
                return  # drifts away for good
            live_sport = [c for c in tournaments if self.live(c, first, last)]
            new_premium = [c for c in premium_new if self.live(c, first, last)]
            live = 1 if live_sport else 0
            active_logit = 1.3 + math.log(person["engagement"] / 150) + 1.2 * live * person["sports"] - 0.04 * since
            if since and rng.random() > 1 / (1 + math.exp(-active_logit)):
                since += 1
                continue
            minutes = person["engagement"] * rng.lognormvariate(0, 0.5) * (1 + 1.2 * person["sports"] * live)
            sport_share = (0.3 + 0.6 * person["sports"]) if live else 0.1 * person["sports"]
            sport_minutes = minutes * sport_share
            paywall = sum(rng.random() < p for p in (
                0.35, 0.25 + 0.6 * person["sports"] * live, 0.4 * bool(new_premium), min(0.8, minutes / 900), 0.15))
            impressions = minutes / 60 * self.per_hour * self.fill

            # Where the minutes went: highlights of the live (or most recent) tournament,
            # free shows in their language, and a free library.
            split = []
            if sport_minutes and tournaments:
                split.append((live_sport[0] if live_sport else tournaments[0], sport_minutes))
            shows = [c for c in free if self.live(c, first, last)] or [library]
            rest = minutes - sport_minutes
            split.append((rng.choice(shows), rest * 0.85))
            split.append((library, rest * 0.15))
            revenue = 0.0
            for content_id, spent in split:
                shown = spent / 60 * self.per_hour * self.fill
                earned = shown * self.cpm_for(content_id) / 1000
                revenue += earned
                cell = self.titles.setdefault((label, content_id), [0.0, 0.0, 0.0, set()])
                cell[0] += spent
                cell[1] += shown
                cell[2] += earned
                cell[3].add(uid)

            logit = (-5.0 + 2.0 * person["sports"] * live + 0.45 * math.log1p(paywall)
                     + 0.35 * math.log1p(minutes / 150) + (0.5 if device in TV else 0.0)
                     - 1.0 * person["price"] + (0.4 if new_premium else 0.0))
            upgraded = since > 0 and rng.random() < 1 / (1 + math.exp(-logit))
            plan = hook = None
            if upgraded:
                if device == "mobile" and person["price"] > 0.55:
                    plan = "mobile_annual"
                elif person["price"] < 0.3:
                    plan = "premium_annual"
                else:
                    plan = "premium_monthly"
                if live_sport and rng.random() < 0.5 + 0.5 * person["sports"]:
                    hook = live_sport[0]
                elif new_premium:
                    hook = rng.choice(new_premium)
                else:
                    hook = "s_scam" if language == "Hindi" else (premium_new or ["s_scam"])[0]
            self.rows.append((uid, label, round(minutes, 1), round(sport_minutes, 1), paywall,
                              round(impressions, 1), round(revenue, 3), live, 1 if new_premium else 0,
                              int(upgraded), plan, hook))
            since += 1
            if upgraded:
                return

    def run(self, count):
        for index in range(1, count + 1):
            self.viewer(index)
        title_rows = [(label, cid, round(v[0], 1), round(v[1], 1), round(v[2], 3), len(v[3]))
                      for (label, cid), v in sorted(self.titles.items())]
        return {"free_user": self.users, "free_month": self.rows, "free_title_month": title_rows}


def generate(db, config, seed, count=None):
    panel = FreePanel(config, seed)
    tables = panel.run(count or config["scale"]["free_sample"])
    for table, rows in tables.items():
        syn.insert(db, table, rows)
    return {table: len(rows) for table, rows in tables.items()}
