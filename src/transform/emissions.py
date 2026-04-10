"""
src/transform/emissions.py
---------------------------
Build the analytics.co2_intensity table.

Joins OWID emissions data with World Bank GDP to produce
a clean per-country CO2 intensity table for the dashboard.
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


def build_co2_table() -> pd.DataFrame:
    """
    Join OWID emissions with World Bank GDP and store CO2 intensity table.

    Output schema (analytics.co2_intensity):
        year, country, co2_per_kwh, co2_per_capita,
        energy_per_gdp, gdp_usd
    """
    logger.info("[emissions] Loading OWID + World Bank data...")

    owid = pd.read_parquet(RAW_DIR / "owid_energy.parquet")
    wb   = pd.read_parquet(RAW_DIR / "worldbank_gdp.parquet")

    owid["year"] = pd.to_numeric(owid["year"], errors="coerce").astype("Int64")
    wb["year"]   = pd.to_numeric(wb["year"],   errors="coerce").astype("Int64")

    # ------------------------------------------------------------------ #
    #  SELECT OWID EMISSIONS COLUMNS                                      #
    # ------------------------------------------------------------------ #
    owid_cols = ["country", "iso_code", "year"]
    for col in ["co2_per_kwh", "co2_per_capita", "energy_per_gdp",
                "energy_per_capita", "fossil_share"]:
        if col in owid.columns:
            owid_cols.append(col)

    owid_em = owid[owid_cols].copy()

    # ------------------------------------------------------------------ #
    #  JOIN WITH WORLD BANK GDP                                          #
    # ------------------------------------------------------------------ #
    wb_slim = wb[["country", "year", "gdp_usd"]].dropna(subset=["gdp_usd"])

    # Join on country name first; fall back to iso_code if needed
    df = owid_em.merge(wb_slim, on=["country", "year"], how="left")

    # For countries where name didn't match, try via iso_code
    missing_gdp = df["gdp_usd"].isna()
    if missing_gdp.any() and "iso_code" in wb.columns:
        wb_iso = wb[["iso_code", "year", "gdp_usd"]].dropna(subset=["gdp_usd"])
        df_fill = df[missing_gdp][["country", "iso_code", "year"]].merge(
            wb_iso, on=["iso_code", "year"], how="left"
        )
        df.loc[missing_gdp, "gdp_usd"] = df_fill["gdp_usd"].values

    logger.info(
        f"  GDP coverage: {df['gdp_usd'].notna().sum():,} / {len(df):,} rows "
        f"({df['gdp_usd'].notna().mean()*100:.1f}%)"
    )

    # ------------------------------------------------------------------ #
    #  DERIVED: energy intensity (kWh per $1000 GDP)                     #
    # ------------------------------------------------------------------ #
    if "energy_per_gdp" not in df.columns:
        # Approximate from OWID energy_per_capita and WB GDP per capita
        if "energy_per_capita" in df.columns and "gdp_usd" in df.columns:
            # World Bank population proxy via GDP/energy_per_cap
            # energy_per_gdp = energy_per_capita / (gdp_per_capita)
            # Since we don't have pop directly, leave null
            df["energy_per_gdp"] = np.nan

    # ------------------------------------------------------------------ #
    #  WRITE TO DUCKDB                                                    #
    # ------------------------------------------------------------------ #
    # These must match analytics.co2_intensity schema exactly — add missing cols as NaN
    final_cols = ["year", "country", "co2_per_kwh", "co2_per_capita",
                  "energy_per_gdp", "gdp_usd"]
    for col in final_cols:
        if col not in df.columns:
            logger.warning(f"  Column '{col}' missing — filling with NaN")
            df[col] = np.nan
    out = df[final_cols].copy()
    out = out.dropna(subset=["year", "country"])
    out = out.sort_values(["country", "year"]).reset_index(drop=True)

    con = get_connection()
    con.execute("DELETE FROM analytics.co2_intensity")
    con.execute("INSERT INTO analytics.co2_intensity SELECT * FROM out")
    row_count = con.execute(
        "SELECT COUNT(*) FROM analytics.co2_intensity"
    ).fetchone()[0]
    con.close()

    logger.info(f"[emissions] analytics.co2_intensity → {row_count:,} rows ✓")
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = build_co2_table()
    print(df.tail(10).to_string())