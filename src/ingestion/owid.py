"""
src/ingestion/owid.py
---------------------
Our World in Data (OWID) energy dataset downloader.

Column names in OWID's dataset change between annual releases.
This module uses a CANONICAL_COLUMNS map: our internal name → list of
possible OWID names to try in order. First match wins.
"""

import logging
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent.parent / "data" / "raw"

OWID_CSV_URL = (
    "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
)

# Internal name → candidate OWID column names (in priority order)
CANONICAL_COLUMNS = {
    "country":            ["country"],
    "year":               ["year"],
    "iso_code":           ["iso_code"],
    # Renewable capacity
    "solar_gw":           ["solar_capacity", "installed_solar_capacity_twh",
                           "solar_electricity"],
    "wind_gw":            ["wind_capacity", "installed_wind_capacity_twh",
                           "wind_electricity"],
    "hydro_gw":           ["hydro_capacity", "installed_hydro_capacity_twh",
                           "hydro_electricity"],
    # Share of electricity
    "solar_share_elec":   ["solar_share_elec", "solar_share_electricity"],
    "wind_share_elec":    ["wind_share_elec",  "wind_share_electricity"],
    "re_share_elec":      ["renewables_share_elec", "renewables_share_electricity",
                           "low_carbon_share_elec"],
    # Emissions & intensity
    "co2_per_kwh":        ["co2_per_unit_energy", "greenhouse_gas_emissions",
                           "carbon_intensity_elec"],
    "energy_per_gdp":     ["energy_per_gdp"],
    "fossil_share":       ["fossil_share_energy", "fossil_fuel_consumption"],
    # Per-capita
    "co2_per_capita":     ["co2_per_capita", "per_capita_co2"],
    "energy_per_capita":  ["energy_per_capita", "primary_energy_per_capita"],
    # Totals
    "primary_energy":     ["primary_energy_consumption"],
    "electricity_gen":    ["electricity_generation"],
}


def fetch_energy_dataset() -> pd.DataFrame:
    """
    Download OWID energy dataset and save to Parquet using canonical column names.

    Saves to: data/raw/owid_energy.parquet
    Returns:  DataFrame with canonical column names
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / "owid_energy.parquet"

    logger.info("Downloading OWID energy dataset from GitHub...")

    try:
        resp = requests.get(OWID_CSV_URL, timeout=60)
        resp.raise_for_status()
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Failed to download OWID data: {e}") from e

    df_full = pd.read_csv(StringIO(resp.text), low_memory=False)
    logger.info(f"Downloaded {len(df_full):,} rows x {len(df_full.columns)} columns")

    # Build rename map: find first matching candidate for each canonical name
    rename_map = {}
    missing = []
    for canonical, candidates in CANONICAL_COLUMNS.items():
        found = next((c for c in candidates if c in df_full.columns), None)
        if found:
            if found != canonical:
                rename_map[found] = canonical
        else:
            missing.append(canonical)

    if missing:
        logger.warning(f"OWID columns not mappable (will be absent): {missing}")

    df = df_full.rename(columns=rename_map)

    # Keep only canonical columns that we successfully mapped
    keep = [c for c in CANONICAL_COLUMNS.keys() if c in df.columns]
    df = df[keep].copy()

    # Filter out OWID aggregate regions (no iso_code = regional aggregate)
    if "iso_code" in df.columns:
        df = df[df["iso_code"].notna() & (df["iso_code"].str.strip() != "")]

    # Type coercion
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    numeric_cols = [c for c in keep if c not in ("country", "iso_code", "year")]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df[df["year"] >= 2000]
    df = df.sort_values(["country", "year"]).reset_index(drop=True)

    df.to_parquet(out_path, index=False)
    logger.info(f"[owid] Saved -> {out_path}  ({len(df):,} rows, {len(df.columns)} cols)")
    logger.info(f"  Columns: {list(df.columns)}")

    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = fetch_energy_dataset()
    print(df.head(5).to_string())
    print(f"\nCountries: {df['country'].nunique()}")
    print(f"Year range: {df['year'].min()} - {df['year'].max()}")