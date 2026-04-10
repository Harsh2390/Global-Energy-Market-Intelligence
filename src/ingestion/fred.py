"""
src/ingestion/fred.py
---------------------
FRED (Federal Reserve Economic Data) API client.

FRED is the macro backbone of this project — it provides:
  - CPI: needed to convert nominal oil prices to real (inflation-adjusted) prices
  - WTI cross-check: fills any gaps in EIA data
  - USD/EUR exchange rate: macro context overlay

Think of FRED as a "sanity checker + enricher" — it doesn't replace EIA
but fills gaps and adds macroeconomic context.
"""

import logging
import os
from pathlib import Path
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from fredapi import Fred

load_dotenv()

logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent.parent / "data" / "raw"

# All series we pull from FRED
FRED_SERIES = {
    "DHHNGSP":   "henry_hub_fred",   # Henry Hub natural gas spot (cross-check)
    "DCOILWTICO": "wti_fred",         # WTI crude (gap-fill for EIA)
    "CPIAUCSL":   "cpi",              # CPI — used for real price calculation
    "DEXUSEU":    "usd_eur",          # USD/EUR exchange rate
}


def _get_client() -> Fred:
    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "FRED_API_KEY not found. Add it to your .env file."
        )
    return Fred(api_key=api_key)


def fetch_series(
    series_ids: Optional[list[str]] = None,
    start: str = "2003-01-01",
    end: Optional[str] = None,
) -> pd.DataFrame:
    """
    Fetch one or more FRED series and merge into a single wide DataFrame.

    Args:
        series_ids: List of FRED series codes. Defaults to all FRED_SERIES.
        start:      Start date string (YYYY-MM-DD).
        end:        End date string (YYYY-MM-DD). Defaults to today.

    Saves to: data/raw/fred_indicators.parquet
    Returns:  Wide DataFrame indexed by date.
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / "fred_indicators.parquet"

    client = _get_client()

    # Default to all defined series
    if series_ids is None:
        targets = FRED_SERIES
    else:
        targets = {k: v for k, v in FRED_SERIES.items() if k in series_ids}

    frames = []

    for fred_code, col_name in targets.items():
        logger.info(f"Fetching FRED series {fred_code} → {col_name}")
        try:
            series = client.get_series(
                fred_code,
                observation_start=start,
                observation_end=end,
            )
            df = series.reset_index()
            df.columns = ["date", col_name]
            df["date"] = pd.to_datetime(df["date"])
            df[col_name] = pd.to_numeric(df[col_name], errors="coerce")
            frames.append(df)

        except Exception as e:
            logger.warning(f"Failed to fetch {fred_code}: {e}. Skipping.")

    if not frames:
        raise RuntimeError("No FRED data fetched. Check your API key.")

    # Merge all series on date
    merged = frames[0]
    for frame in frames[1:]:
        merged = merged.merge(frame, on="date", how="outer")

    merged = merged.sort_values("date").reset_index(drop=True)

    # CPI is monthly — forward-fill to daily so we can join with price series
    if "cpi" in merged.columns:
        merged["cpi"] = merged["cpi"].ffill()

    merged.to_parquet(out_path, index=False)
    logger.info(f"[fred] Indicators saved → {out_path}  ({len(merged):,} rows)")

    return merged


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = fetch_series(start="2023-01-01")
    print(df.tail(10))
    print(df.dtypes)
