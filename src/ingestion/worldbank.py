"""
src/ingestion/worldbank.py
--------------------------
World Bank API client using wbgapi.

wbgapi returns a WIDE DataFrame shaped like this:
    economy | series | Country | Series | YR2000 | YR2001 | ... | YR2023

Where each row is one (country, indicator) pair and years are columns.
We melt this into a long format: [country, iso_code, year, gdp_usd, ...]
"""

import logging
from pathlib import Path
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent.parent / "data" / "raw"

WB_INDICATORS = {
    "NY.GDP.MKTP.CD":     "gdp_usd",
    "EG.USE.PCAP.KG.OE":  "energy_per_capita",
    "EN.ATM.CO2E.PC":     "co2_per_capita_wb",
}


def fetch_indicators(
    indicator_codes: Optional[list] = None,
    start_year: int = 2000,
    end_year: int = 2023,
) -> pd.DataFrame:
    """
    Fetch World Bank indicators for all countries and save to Parquet.

    Saves to: data/raw/worldbank_gdp.parquet
    Returns:  Wide DataFrame with columns [country, iso_code, year, gdp_usd, ...]
    """
    try:
        import wbgapi as wb
    except ImportError:
        raise ImportError("wbgapi not installed. Run: pip install wbgapi")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / "worldbank_gdp.parquet"

    if indicator_codes is None:
        targets = WB_INDICATORS
    else:
        targets = {k: v for k, v in WB_INDICATORS.items() if k in indicator_codes}

    logger.info(f"Fetching World Bank indicators: {list(targets.keys())}")

    try:
        df_raw = wb.data.DataFrame(
            list(targets.keys()),
            economy="all",
            time=range(start_year, end_year + 1),
            skipBlanks=True,
            labels=True,
        )
    except Exception as e:
        raise RuntimeError(f"World Bank API fetch failed: {e}") from e

    df_raw = df_raw.reset_index()
    logger.info(f"wbgapi raw columns: {list(df_raw.columns)}")

    # ------------------------------------------------------------------ #
    #  MELT: wide (YR2000..YR2023 columns) → long (year column)          #
    # ------------------------------------------------------------------ #
    # Identify year columns — they look like 'YR2000', 'YR2001', ...
    year_cols = [c for c in df_raw.columns if str(c).startswith("YR")]

    # Identify the indicator code column (wbgapi names it 'series')
    series_col = next((c for c in df_raw.columns if str(c).lower() == "series"), None)
    country_col = next((c for c in df_raw.columns if str(c) == "Country"), None)
    iso_col     = next((c for c in df_raw.columns if str(c).lower() == "economy"), None)

    if not year_cols:
        raise RuntimeError(
            f"Could not find year columns in wbgapi output. "
            f"Actual columns: {list(df_raw.columns)}"
        )

    # Melt year columns into rows
    id_vars = [c for c in [iso_col, series_col, country_col] if c is not None]
    df_long = df_raw.melt(
        id_vars=id_vars,
        value_vars=year_cols,
        var_name="year_str",
        value_name="value",
    )

    # 'YR2005' → 2005
    df_long["year"] = (
        df_long["year_str"]
        .str.replace("YR", "", regex=False)
        .pipe(pd.to_numeric, errors="coerce")
        .astype("Int64")
    )
    df_long["value"] = pd.to_numeric(df_long["value"], errors="coerce")

    # Rename structural columns
    rename = {}
    if iso_col:    rename[iso_col]    = "iso_code"
    if series_col: rename[series_col] = "indicator_code"
    if country_col: rename[country_col] = "country"
    df_long = df_long.rename(columns=rename)

    # ------------------------------------------------------------------ #
    #  PIVOT: one row per (country, year), one column per indicator       #
    # ------------------------------------------------------------------ #
    df_long = df_long.dropna(subset=["year", "value"])

    # Map WB indicator codes to our friendly column names
    df_long["indicator_code"] = df_long["indicator_code"].map(targets)
    df_long = df_long.dropna(subset=["indicator_code"])

    df_wide = df_long.pivot_table(
        index=["country", "iso_code", "year"],
        columns="indicator_code",
        values="value",
        aggfunc="first",
    ).reset_index()
    df_wide.columns.name = None

    df_wide = df_wide.sort_values(["country", "year"]).reset_index(drop=True)

    df_wide.to_parquet(out_path, index=False)
    logger.info(f"[worldbank] Saved -> {out_path}  ({len(df_wide):,} rows)")
    logger.info(f"  Columns: {list(df_wide.columns)}")
    return df_wide


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = fetch_indicators(start_year=2018, end_year=2022)
    print(df.head(10).to_string())
    print(f"\nShape: {df.shape}")