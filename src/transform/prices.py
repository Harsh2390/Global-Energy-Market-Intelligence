"""
src/transform/prices.py
-----------------------
Build the analytics.price_series table.

Pipeline for this module (think of it as an assembly line):
  1. Load EIA prices (WTI, Brent) + FRED (Henry Hub, CPI, WTI gap-fill)
  2. Merge into one daily time series
  3. Deflate WTI by CPI → real price (base = last observation)
  4. Compute derived columns: spread, rolling MAs, YoY change
  5. Tag geopolitical events via nearest-date join (±3 day window)
  6. Write to DuckDB analytics.price_series
"""

import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.db import get_connection

logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent.parent / "data" / "raw"


def build_price_series() -> pd.DataFrame:
    """
    Merge, clean, enrich, and store the master price time series.

    Output schema (analytics.price_series):
        date, wti_spot, brent_spot, henry_hub,
        wti_real, spread_wb, wti_30d_ma, wti_90d_ma,
        wti_yoy_chg, event_name, event_type
    """
    # ------------------------------------------------------------------ #
    #  1. LOAD RAW DATA                                                    #
    # ------------------------------------------------------------------ #
    logger.info("[prices] Loading raw parquet files...")

    eia     = pd.read_parquet(RAW_DIR / "eia_prices.parquet")
    fred    = pd.read_parquet(RAW_DIR / "fred_indicators.parquet")
    events  = pd.read_csv(RAW_DIR / "geopolitical_events.csv",
                          parse_dates=["event_date"])

    eia["date"]  = pd.to_datetime(eia["date"])
    fred["date"] = pd.to_datetime(fred["date"])

    # ------------------------------------------------------------------ #
    #  2. MERGE EIA + FRED ON DATE                                        #
    # ------------------------------------------------------------------ #
    df = eia.merge(fred, on="date", how="outer")
    df = df.sort_values("date").reset_index(drop=True)

    # Henry Hub: prefer EIA column, fall back to FRED
    if "henry_hub" not in df.columns and "henry_hub_fred" in df.columns:
        df["henry_hub"] = df["henry_hub_fred"]
    elif "henry_hub" in df.columns and "henry_hub_fred" in df.columns:
        # Use FRED to fill any EIA gaps
        df["henry_hub"] = df["henry_hub"].fillna(df["henry_hub_fred"])

    # WTI: use EIA primary, FRED for gap-fill
    if "wti_spot" in df.columns and "wti_fred" in df.columns:
        df["wti_spot"] = df["wti_spot"].fillna(df["wti_fred"])

    # Keep only the columns we care about
    core_cols = ["date", "wti_spot", "brent_spot", "henry_hub", "cpi"]
    df = df[[c for c in core_cols if c in df.columns]].copy()

    # Restrict to 2003-01-01 onward (EIA data start)
    df = df[df["date"] >= "2003-01-01"]

    # Forward-fill CPI (monthly series → daily)
    if "cpi" in df.columns:
        df["cpi"] = df["cpi"].ffill().bfill()

    # Drop rows where both WTI and Brent are missing
    df = df.dropna(subset=["wti_spot", "brent_spot"], how="all")
    df = df.reset_index(drop=True)

    logger.info(f"  Merged series: {len(df):,} rows, "
                f"{df['date'].min().date()} → {df['date'].max().date()}")

    # ------------------------------------------------------------------ #
    #  3. REAL PRICE DEFLATION                                            #
    # ------------------------------------------------------------------ #
    # Real price = nominal × (CPI_last / CPI_today)
    # Analogy: adjusting a 2003 salary to today's dollars
    if "cpi" in df.columns and df["cpi"].notna().any():
        cpi_base = df["cpi"].dropna().iloc[-1]
        df["wti_real"] = df["wti_spot"] * (cpi_base / df["cpi"])
    else:
        logger.warning("CPI not available — wti_real will equal wti_spot")
        df["wti_real"] = df["wti_spot"]

    # ------------------------------------------------------------------ #
    #  4. DERIVED COLUMNS                                                 #
    # ------------------------------------------------------------------ #
    df["spread_wb"]   = df["brent_spot"] - df["wti_spot"]
    df["wti_30d_ma"]  = df["wti_spot"].rolling(30,  min_periods=15).mean()
    df["wti_90d_ma"]  = df["wti_spot"].rolling(90,  min_periods=45).mean()
    # YoY: % change vs same day ~1 year ago (252 trading days)
    df["wti_yoy_chg"] = df["wti_spot"].ffill().pct_change(252) * 100

    # ------------------------------------------------------------------ #
    #  5. GEOPOLITICAL EVENT TAGGING                                      #
    # ------------------------------------------------------------------ #
    # Strategy: for each event date, find the nearest trading day
    # within a ±3 calendar day window and stamp that row.
    df["event_name"] = None
    df["event_type"] = None

    date_index = pd.DatetimeIndex(df["date"])

    for _, evt in events.iterrows():
        evt_date = pd.Timestamp(evt["event_date"])
        # Find closest date within ±3 days
        delta = (date_index - evt_date).days
        mask  = np.abs(delta) <= 3
        if mask.any():
            closest_idx = np.argmin(np.abs(delta))
            df.at[closest_idx, "event_name"] = evt["event_name"]
            df.at[closest_idx, "event_type"] = evt["event_type"]

    tagged = df["event_name"].notna().sum()
    logger.info(f"  Tagged {tagged} geopolitical events on price series")

    # ------------------------------------------------------------------ #
    #  6. WRITE TO DUCKDB                                                 #
    # ------------------------------------------------------------------ #
    final_cols = [
        "date", "wti_spot", "brent_spot", "henry_hub",
        "wti_real", "spread_wb", "wti_30d_ma", "wti_90d_ma",
        "wti_yoy_chg", "event_name", "event_type",
    ]
    out = df[[c for c in final_cols if c in df.columns]].copy()

    con = get_connection()
    con.execute("DELETE FROM analytics.price_series")
    con.execute("INSERT INTO analytics.price_series SELECT * FROM out")
    row_count = con.execute("SELECT COUNT(*) FROM analytics.price_series").fetchone()[0]
    con.close()

    logger.info(f"[prices] analytics.price_series → {row_count:,} rows ✓")
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = build_price_series()
    print(df.tail(5).to_string())
    print(f"\nEvent-tagged rows:\n{df[df['event_name'].notna()][['date','event_name','event_type']].to_string()}")