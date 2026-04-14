"""
dashboard_dash/data_loader.py
------------------------------
Cached data access layer for the Dash app.

All loaders use @lru_cache so data is read from DuckDB once per
process lifetime — subsequent calls are instant memory lookups.
Think of it as a warm cache in front of the database.
"""

import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))
from src.db import get_connection


def _query(sql: str) -> pd.DataFrame:
    con = get_connection(read_only=True)
    df  = con.execute(sql).df()
    con.close()
    return df


@lru_cache(maxsize=None)
def load_price_series() -> pd.DataFrame:
    df = _query("SELECT * FROM analytics.price_series ORDER BY date")
    df["date"] = pd.to_datetime(df["date"])
    return df


@lru_cache(maxsize=None)
def load_opec_production() -> pd.DataFrame:
    df = _query("SELECT * FROM analytics.opec_production ORDER BY month, country")
    df["month"] = pd.to_datetime(df["month"])
    return df


@lru_cache(maxsize=None)
def load_renewables() -> pd.DataFrame:
    return _query("SELECT * FROM analytics.renewables ORDER BY year, country")


@lru_cache(maxsize=None)
def load_co2() -> pd.DataFrame:
    return _query("SELECT * FROM analytics.co2_intensity ORDER BY year, country")


@lru_cache(maxsize=None)
def load_forecast() -> pd.DataFrame:
    df = _query("SELECT * FROM forecast.price_forecast ORDER BY ds, series")
    df["ds"] = pd.to_datetime(df["ds"])
    return df
