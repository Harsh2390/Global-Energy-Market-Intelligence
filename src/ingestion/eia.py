"""
src/ingestion/eia.py
--------------------
EIA Open Data API v2 client.

KEY ARCHITECTURE NOTE — v1 vs v2:
    v1 (deprecated): One universal endpoint /seriesid — pass full series ID like PET.RWTC.D
    v2 (current):    Category-specific endpoints — strip the prefix/suffix and use the
                     correct sub-path. Think of it like separate department drawers:
                       Petroleum prices  → /v2/petroleum/pri/spt/data/
                       Natural gas       → /v2/natural-gas/pri/sum/data/
                       International     → /v2/international/data/

API docs: https://www.eia.gov/opendata/documentation.php
Rate limit: 5,000 requests/hour per key
"""

import os
import time
import logging
from pathlib import Path
from typing import Optional

import pandas as pd
import requests
from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()

logger = logging.getLogger(__name__)

EIA_BASE_URL = "https://api.eia.gov/v2"
RAW_DIR = Path(__file__).parent.parent.parent / "data" / "raw"

# ------------------------------------------------------------------ #
#  SERIES DEFINITIONS — v2 format                                     #
#  Each entry: (endpoint_path, facet_series_id, col_name, frequency) #
# ------------------------------------------------------------------ #

PRICE_SERIES = [
    # WTI crude spot price
    ("petroleum/pri/spt/data/", "RWTC",    "wti_spot",  "daily"),
    # Brent crude spot price
    ("petroleum/pri/spt/data/", "RBRTE",   "brent_spot","daily"),
    # Henry Hub natural gas spot price
    ("natural-gas/pri/sum/data/", "RNGWHHD", "henry_hub", "daily"),
]

# OPEC members — ISO alpha-3 codes for the international/data/ endpoint
OPEC_MEMBERS = {
    "Saudi Arabia": "SAU",
    "Iraq":         "IRQ",
    "UAE":          "ARE",
    "Kuwait":       "KWT",
    "Iran":         "IRN",
    "Venezuela":    "VEN",
    "Libya":        "LBY",
    "Nigeria":      "NGA",
    "Gabon":        "GAB",
    "Congo":        "COG",
    "Eq. Guinea":   "GNQ",
}


# ------------------------------------------------------------------ #
#  CORE HTTP HELPER                                                    #
# ------------------------------------------------------------------ #

def _get(endpoint: str, params: dict, retries: int = 3) -> dict:
    """
    GET request against EIA v2 with retry on transient errors.
    endpoint is relative, e.g. 'petroleum/pri/spt/data/'
    """
    api_key = os.getenv("EIA_API_KEY")
    if not api_key:
        raise EnvironmentError("EIA_API_KEY not set. Add it to your .env file.")

    params = {**params, "api_key": api_key}
    url = f"{EIA_BASE_URL}/{endpoint}"

    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=30)
            resp.raise_for_status()
            body = resp.json()

            if "response" not in body:
                raise ValueError(f"Unexpected EIA response: {body}")

            return body["response"]

        except requests.exceptions.HTTPError as e:
            status = resp.status_code
            if status == 429:
                wait = 60 * attempt
                logger.warning(f"Rate limited — waiting {wait}s (attempt {attempt}/{retries})")
                time.sleep(wait)
            elif status == 404:
                raise RuntimeError(
                    f"EIA 404 for endpoint '{endpoint}'. "
                    f"Full URL: {resp.url}"
                ) from e
            else:
                raise RuntimeError(f"EIA HTTP {status}: {e}") from e

        except requests.exceptions.RequestException as e:
            if attempt == retries:
                raise RuntimeError(f"EIA request failed after {retries} attempts: {e}") from e
            time.sleep(5 * attempt)

    raise RuntimeError("Exhausted retries")


# ------------------------------------------------------------------ #
#  PAGINATION HELPER                                                   #
# ------------------------------------------------------------------ #

def _fetch_all_pages(endpoint: str, base_params: dict) -> list:
    """
    EIA v2 returns max 5,000 rows per call. Page through until total is reached.
    """
    all_data = []
    offset = 0
    page_size = 5000

    while True:
        params = {**base_params, "offset": offset, "length": page_size}
        response = _get(endpoint, params)

        rows = response.get("data", [])
        all_data.extend(rows)

        total = int(response.get("total", 0))
        logger.debug(f"  {endpoint}: {len(all_data):,} / {total:,} rows")

        if len(all_data) >= total:
            break

        offset += page_size
        time.sleep(0.25)

    return all_data


# ------------------------------------------------------------------ #
#  PUBLIC: PRICE FETCHER                                               #
# ------------------------------------------------------------------ #

def fetch_prices(start: str = "2003-01-01", end: Optional[str] = None) -> pd.DataFrame:
    """
    Fetch WTI, Brent, and Henry Hub daily spot prices from EIA v2.

    Saves to: data/raw/eia_prices.parquet
    Returns:  Wide DataFrame — columns [date, wti_spot, brent_spot, henry_hub]
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / "eia_prices.parquet"

    series_frames = []

    for endpoint, facet_id, col_name, freq in tqdm(PRICE_SERIES, desc="EIA prices"):
        logger.info(f"Fetching {col_name} from /{endpoint} (facet={facet_id})")

        params = {
            "frequency":              freq,
            "data[0]":                "value",
            "facets[series][]":       facet_id,
            "start":                  start,
            "sort[0][column]":        "period",
            "sort[0][direction]":     "asc",
        }
        if end:
            params["end"] = end

        try:
            rows = _fetch_all_pages(endpoint, params)
        except Exception as e:
            logger.warning(f"Skipping {col_name}: {e}")
            continue

        if not rows:
            logger.warning(f"No data returned for {col_name}")
            continue

        df = pd.DataFrame(rows)
        df = df.rename(columns={"period": "date", "value": col_name})
        df["date"]    = pd.to_datetime(df["date"])
        df[col_name]  = pd.to_numeric(df[col_name], errors="coerce")
        df = df[["date", col_name]].dropna()

        series_frames.append(df)
        logger.info(f"  {col_name}: {len(df):,} rows")

    if not series_frames:
        raise RuntimeError("No price data fetched — check API key and network.")

    merged = series_frames[0]
    for frame in series_frames[1:]:
        merged = merged.merge(frame, on="date", how="outer")

    merged = merged.sort_values("date").reset_index(drop=True)

    # Resample to daily and forward-fill gaps <= 3 days (weekends/holidays)
    merged = merged.set_index("date").resample("D").asfreq()
    merged = merged.ffill(limit=3).reset_index()

    merged.to_parquet(out_path, index=False)
    logger.info(f"[eia] Prices saved -> {out_path}  ({len(merged):,} rows)")
    return merged


# ------------------------------------------------------------------ #
#  PUBLIC: OPEC PRODUCTION FETCHER                                    #
# ------------------------------------------------------------------ #

def fetch_opec_production(start: str = "2003-01-01", end: Optional[str] = None) -> pd.DataFrame:
    """
    Fetch monthly crude oil production for OPEC member countries via EIA international data.

    EIA international endpoint facets:
        activityId        = 1    (production)
        productId         = 55   (crude oil, TBPD)
        countryRegionId   = ISO alpha-3 country code
        unit              = TBPD (thousand barrels per day)

    Saves to: data/raw/eia_production.parquet
    Returns:  Long DataFrame — columns [month, country, production]
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / "eia_production.parquet"

    ENDPOINT = "international/data/"
    all_frames = []

    for country_name, iso3 in tqdm(OPEC_MEMBERS.items(), desc="OPEC production"):
        logger.info(f"Fetching production: {country_name} ({iso3})")

        params = {
            "frequency":                   "monthly",
            "data[0]":                     "value",
            "facets[activityId][]":        "1",
            "facets[productId][]":         "55",
            "facets[countryRegionId][]":   iso3,
            "facets[unit][]":              "TBPD",
            "start":                       start,
            "sort[0][column]":             "period",
            "sort[0][direction]":          "asc",
        }
        if end:
            params["end"] = end

        try:
            rows = _fetch_all_pages(ENDPOINT, params)
        except Exception as e:
            logger.warning(f"Skipping {country_name}: {e}")
            continue

        if not rows:
            logger.warning(f"No production data for {country_name} ({iso3})")
            continue

        df = pd.DataFrame(rows)
        df = df.rename(columns={"period": "month", "value": "production"})
        df["month"]      = pd.to_datetime(df["month"])
        df["production"] = pd.to_numeric(df["production"], errors="coerce")
        df["country"]    = country_name
        df = df[["month", "country", "production"]].dropna()

        all_frames.append(df)
        logger.info(f"  {country_name}: {len(df):,} months")

    if not all_frames:
        raise RuntimeError("No OPEC production data fetched.")

    result = pd.concat(all_frames, ignore_index=True)
    result = result.sort_values(["month", "country"]).reset_index(drop=True)

    result.to_parquet(out_path, index=False)
    logger.info(f"[eia] OPEC production -> {out_path}  ({len(result):,} rows)")
    return result


# ------------------------------------------------------------------ #
#  QUICK TEST                                                          #
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    from datetime import date, timedelta
    start_test = (date.today() - timedelta(days=60)).isoformat()

    print("=== Price test (last 60 days) ===")
    df_p = fetch_prices(start=start_test)
    print(df_p.tail(5).to_string())

    print("\n=== OPEC test (last 6 months) ===")
    start_opec = (date.today() - timedelta(days=180)).isoformat()
    df_o = fetch_opec_production(start=start_opec)
    print(df_o.tail(10).to_string())