"""Paths, configuration and date helpers."""

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"
SQL_DIR = ROOT / "sql"
WEB_DIR = Path(__file__).resolve().parent / "web"
DEFAULT_DB = ROOT / "var" / "platform.db"
DEFAULT_SCORES = ROOT / "var" / "scores.jsonl"
# Logos and artwork you are allowed to use. Ignored by Git, so never published from here.
ASSETS_DIR = ROOT / "brand_assets"


def _read(name):
    return json.loads((CONFIG_DIR / name).read_text(encoding="utf-8"))


def load():
    config = _read("churn.json")
    config["plans"] = _read("plans.json")["plans"]
    config["ontology"] = _read("ontology.json")
    config["scale"] = _read("scale.json")
    config["market"] = _read("market.json")
    return config


def day(iso):
    """ISO date string to integer day number."""
    return date.fromisoformat(iso).toordinal()


def iso(day_number):
    return date.fromordinal(day_number).isoformat()
