"""Shared test fixtures."""

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from churn_platform import config as cfg  # noqa: E402


def empty_warehouse():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript((cfg.SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
    return db
