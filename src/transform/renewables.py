"""
src/transform/renewables.py
----------------------------
Build the analytics.renewables table.

Sources: OWID energy dataset (solar, wind, hydro capacity + share metrics)
Enriches with year-over-year capacity growth rates per country.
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

# Focus on these countries — top economies + major OPEC producers
FOCUS_COUNTRIES = {
    # G20 economies
    "United States", "China", "Germany", "India", "Japan",
    "United Kingdom", "France", "Italy", "Canada", "South Korea",
    "Australia", "Brazil", "Mexico", "Argentina", "South Africa",
    "Turkey", "Indonesia", "Russia", "Spain", "Netherlands",
    # OPEC members
    "Saudi Arabia", "Iraq", "Iran", "United Arab Emirates",
    "Venezuela", "Libya", "Nigeria", "Kuwait",
    # Notable energy transition leaders
    "Denmark", "Norway", "Sweden", "Portugal", "Chile",
}


def build_renewables_table() -> pd.DataFrame:
    """
    Build and store the renewables capacity analytics table.

    Output schema (analytics.renewables):
        year, country, solar_gw, wind_gw, hydro_gw,
        total_re_gw, re_share_elec, fossil_share
    """
    logger.info("[renewables] Loading OWID energy dataset...")

    owid = pd.read_parquet(RAW_DIR / "owid_energy.parquet")

    # Filter to focus countries
    df = owid[owid["country"].isin(FOCUS_COUNTRIES)].copy()
    logger.info(f"  Filtered to {df['country'].nunique()} focus countries")

    # ------------------------------------------------------------------ #
    #  CAPACITY COLUMNS                                                   #
    # ------------------------------------------------------------------ #
    # OWID's capacity columns may be in TWh of generation rather than GW
    # installed capacity depending on the release. We keep whatever is
    # available and label accordingly.
    cap_cols = {
        "solar_gw":  "solar_gw",
        "wind_gw":   "wind_gw",
        "hydro_gw":  "hydro_gw",
    }

    for col in cap_cols:
        if col not in df.columns:
            df[col] = np.nan

    df["total_re_gw"] = df[["solar_gw", "wind_gw", "hydro_gw"]].sum(
        axis=1, min_count=1
    )

    # ------------------------------------------------------------------ #
    #  SHARE COLUMNS                                                      #
    # ------------------------------------------------------------------ #
    for col in ["re_share_elec", "fossil_share", "solar_share_elec",
                "wind_share_elec"]:
        if col not in df.columns:
            df[col] = np.nan

    # ------------------------------------------------------------------ #
    #  YoY CAPACITY GROWTH (useful for dashboard annotations)            #
    # ------------------------------------------------------------------ #
    df = df.sort_values(["country", "year"])
    df["solar_yoy_gw"] = df.groupby("country")["solar_gw"].diff()
    df["wind_yoy_gw"]  = df.groupby("country")["wind_gw"].diff()

    # ------------------------------------------------------------------ #
    #  WRITE TO DUCKDB                                                    #
    # ------------------------------------------------------------------ #
    final_cols = [
        "year", "country",
        "solar_gw", "wind_gw", "hydro_gw", "total_re_gw",
        "re_share_elec", "fossil_share",
    ]
    out = df[[c for c in final_cols if c in df.columns]].copy()
    out = out.dropna(subset=["year", "country"])

    con = get_connection()
    con.execute("DELETE FROM analytics.renewables")
    con.execute("INSERT INTO analytics.renewables SELECT * FROM out")
    row_count = con.execute(
        "SELECT COUNT(*) FROM analytics.renewables"
    ).fetchone()[0]
    con.close()

    logger.info(f"[renewables] analytics.renewables → {row_count:,} rows ✓")
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = build_renewables_table()
    print(df.tail(10).to_string())
