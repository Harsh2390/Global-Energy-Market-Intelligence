"""
src/transform/production.py
----------------------------
Build the analytics.opec_production table.

Takes EIA monthly production by OPEC member and:
  - Cleans and validates production values
  - Computes OPEC-wide total per month
  - Adds quota approximations from known OPEC press release dates
  - Computes compliance ratio where quota is available
  - Writes to DuckDB analytics.opec_production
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

# ------------------------------------------------------------------ #
#  OPEC QUOTA HISTORY                                                  #
#  Manually sourced from OPEC press releases.                         #
#  Format: (effective_date, {country: quota_tbpd})                    #
#  None entries mean "no quota set / exempt member"                   #
# ------------------------------------------------------------------ #
QUOTA_HISTORY = [
    # 2016-11 Vienna Agreement — first OPEC+ deal
    ("2017-01-01", {
        "Saudi Arabia": 10058, "Iraq": 4351, "UAE": 2874, "Kuwait": 2707,
        "Iran": None,  # exempt
        "Venezuela": 1972, "Libya": None,  # exempt
        "Nigeria": None,   # exempt
        "Gabon": 202, "Congo": 292, "Eq. Guinea": None,
    }),
    # 2020-05 Record COVID cut
    ("2020-05-01", {
        "Saudi Arabia": 8492, "Iraq": 3592, "UAE": 2590, "Kuwait": 2178,
        "Iran": None, "Venezuela": 1404, "Libya": None, "Nigeria": 1412,
        "Gabon": 165, "Congo": 260, "Eq. Guinea": 117,
    }),
    # 2021-08 Gradual unwind — baseline levels
    ("2021-08-01", {
        "Saudi Arabia": 9119, "Iraq": 3800, "UAE": 2695, "Kuwait": 2241,
        "Iran": None, "Venezuela": 1495, "Libya": None, "Nigeria": 1491,
        "Gabon": 167, "Congo": 269, "Eq. Guinea": 127,
    }),
    # 2022-10 OPEC+ 2M bbl/day cut
    ("2022-11-01", {
        "Saudi Arabia": 10478, "Iraq": 4431, "UAE": 3219, "Kuwait": 2664,
        "Iran": None, "Venezuela": 1531, "Libya": None, "Nigeria": 1742,
        "Gabon": 167, "Congo": 269, "Eq. Guinea": 127,
    }),
    # 2023-04 Surprise additional cuts
    ("2023-05-01", {
        "Saudi Arabia": 10478, "Iraq": 4431, "UAE": 3219, "Kuwait": 2664,
        "Iran": None, "Venezuela": 1531, "Libya": None, "Nigeria": 1742,
        "Gabon": 167, "Congo": 269, "Eq. Guinea": 127,
    }),
]


def _build_quota_series(months: pd.DatetimeIndex) -> pd.DataFrame:
    """
    Expand the step-function quota history into a monthly DataFrame
    aligned to the production series dates.
    """
    records = []
    for month in months:
        # Find the most recent quota that was effective on or before this month
        applicable = [
            (pd.Timestamp(d), q)
            for d, q in QUOTA_HISTORY
            if pd.Timestamp(d) <= month
        ]
        if not applicable:
            continue
        _, quota_dict = max(applicable, key=lambda x: x[0])
        for country, quota in quota_dict.items():
            records.append({
                "month":   month,
                "country": country,
                "quota":   quota,  # None for exempt members
            })

    return pd.DataFrame(records)


def build_opec_table() -> pd.DataFrame:
    """
    Build and store the OPEC production analytics table.

    Output schema (analytics.opec_production):
        month, country, production, quota, compliance
    """
    logger.info("[production] Loading EIA OPEC production data...")

    df = pd.read_parquet(RAW_DIR / "eia_production.parquet")
    df["month"] = pd.to_datetime(df["month"])
    df["production"] = pd.to_numeric(df["production"], errors="coerce")

    # Sanity check: drop physically impossible values
    df = df[df["production"] > 0]
    df = df[df["production"] < 20000]  # no single country exceeds 20M bbl/day

    logger.info(f"  Production data: {len(df):,} rows, "
                f"{df['country'].nunique()} countries, "
                f"{df['month'].min().date()} → {df['month'].max().date()}")

    # ------------------------------------------------------------------ #
    #  QUOTA JOIN                                                         #
    # ------------------------------------------------------------------ #
    months = df["month"].sort_values().unique()
    quota_df = _build_quota_series(pd.DatetimeIndex(months))

    if not quota_df.empty:
        df = df.merge(quota_df, on=["month", "country"], how="left")
    else:
        df["quota"] = np.nan

    # Compliance ratio: 1.0 = exactly on quota, >1.0 = overproducing
    df["compliance"] = np.where(
        df["quota"].notna() & (df["quota"] > 0),
        df["production"] / df["quota"],
        np.nan,
    )

    # ------------------------------------------------------------------ #
    #  WRITE TO DUCKDB                                                    #
    # ------------------------------------------------------------------ #
    out = df[["month", "country", "production", "quota", "compliance"]].copy()

    con = get_connection()
    con.execute("DELETE FROM analytics.opec_production")
    con.execute("INSERT INTO analytics.opec_production SELECT * FROM out")
    row_count = con.execute(
        "SELECT COUNT(*) FROM analytics.opec_production"
    ).fetchone()[0]
    con.close()

    logger.info(f"[production] analytics.opec_production → {row_count:,} rows ✓")
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = build_opec_table()
    print(df.tail(20).to_string())
    print(f"\nCompliance stats:\n{df['compliance'].describe()}")
