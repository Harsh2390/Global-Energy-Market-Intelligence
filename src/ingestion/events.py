"""
src/ingestion/events.py
-----------------------
Static geopolitical events loader.

This is the "intelligence" layer that separates this dashboard from a
plain price chart. By tagging 20+ major energy market events directly
onto the price series, the dashboard tells a causal story:
  "Why did WTI spike to $130? → Russia invaded Ukraine on Feb 24 2022"

Events are stored as a hardcoded list here (no external dependency),
then written to both CSV and returned as a DataFrame for the transform layer.
"""

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent.parent / "data" / "raw"

# ------------------------------------------------------------------ #
#  MASTER EVENT LIST                                                   #
#  Add more events here as needed — the transform layer handles       #
#  the date-matching automatically.                                    #
# ------------------------------------------------------------------ #

EVENTS = [
    # ---- 2003–2008: Iraq war & the commodity supercycle ----
    {"event_date": "2003-03-20", "event_name": "Iraq War begins",
     "event_type": "Conflict",  "impact": "Bullish oil"},
    {"event_date": "2005-08-29", "event_name": "Hurricane Katrina",
     "event_type": "Macro",     "impact": "Supply disruption"},
    {"event_date": "2008-07-11", "event_name": "WTI peaks at $147/bbl",
     "event_type": "Market",    "impact": "Price spike"},
    {"event_date": "2008-09-15", "event_name": "Lehman Brothers collapse",
     "event_type": "Macro",     "impact": "Demand crash"},

    # ---- 2009–2013: Recovery & Arab Spring ----
    {"event_date": "2010-09-01", "event_name": "OPEC holds output steady",
     "event_type": "OPEC",      "impact": "Neutral"},
    {"event_date": "2011-02-17", "event_name": "Libyan Civil War starts",
     "event_type": "Conflict",  "impact": "Bullish oil"},
    {"event_date": "2012-07-01", "event_name": "EU Iran oil embargo",
     "event_type": "Sanctions", "impact": "Bullish oil"},

    # ---- 2014–2016: The great price crash ----
    {"event_date": "2014-06-01", "event_name": "ISIS seizes Mosul",
     "event_type": "Conflict",  "impact": "Short-term spike"},
    {"event_date": "2014-11-27", "event_name": "OPEC refuses output cut",
     "event_type": "OPEC",      "impact": "Bearish — price crash"},
    {"event_date": "2016-01-16", "event_name": "Iran sanctions lifted",
     "event_type": "Sanctions", "impact": "Bearish oil"},
    {"event_date": "2016-11-30", "event_name": "OPEC+ deal: first cut",
     "event_type": "OPEC",      "impact": "Bullish oil"},

    # ---- 2018–2019: US sanctions & trade war ----
    {"event_date": "2018-05-08", "event_name": "US exits Iran nuclear deal",
     "event_type": "Sanctions", "impact": "Bullish oil"},
    {"event_date": "2018-11-05", "event_name": "US Iran sanctions restored",
     "event_type": "Sanctions", "impact": "Bullish oil"},
    {"event_date": "2019-09-14", "event_name": "Saudi Aramco drone attack",
     "event_type": "Conflict",  "impact": "Supply shock +5%"},

    # ---- 2020: COVID & oil price war ----
    {"event_date": "2020-03-08", "event_name": "Saudi-Russia price war",
     "event_type": "OPEC",      "impact": "Crash to $20"},
    {"event_date": "2020-03-11", "event_name": "WHO declares COVID pandemic",
     "event_type": "Macro",     "impact": "Demand collapse"},
    {"event_date": "2020-04-12", "event_name": "OPEC+ record 9.7M bbl cut",
     "event_type": "OPEC",      "impact": "Attempted floor"},
    {"event_date": "2020-04-20", "event_name": "WTI goes negative: -$37",
     "event_type": "Market",    "impact": "Storage crisis"},

    # ---- 2021–2022: Recovery & Ukraine war ----
    {"event_date": "2021-07-18", "event_name": "OPEC+ gradual unwind begins",
     "event_type": "OPEC",      "impact": "Gradual supply increase"},
    {"event_date": "2021-11-26", "event_name": "Omicron variant detected",
     "event_type": "Macro",     "impact": "Demand shock"},
    {"event_date": "2022-02-24", "event_name": "Russia invades Ukraine",
     "event_type": "Conflict",  "impact": "Spike to $130"},
    {"event_date": "2022-03-08", "event_name": "US bans Russian oil imports",
     "event_type": "Sanctions", "impact": "Supply tightening"},
    {"event_date": "2022-10-05", "event_name": "OPEC+ cuts 2M bbl/day",
     "event_type": "OPEC",      "impact": "Bullish"},

    # ---- 2023–2024 ----
    {"event_date": "2023-04-02", "event_name": "OPEC+ surprise cut 1.6M",
     "event_type": "OPEC",      "impact": "Bullish"},
    {"event_date": "2023-10-07", "event_name": "Hamas attacks Israel",
     "event_type": "Conflict",  "impact": "Middle East risk premium"},
    {"event_date": "2024-01-12", "event_name": "US/UK strikes Yemen (Houthis)",
     "event_type": "Conflict",  "impact": "Shipping disruption"},
]


def load_static_events() -> pd.DataFrame:
    """
    Load the curated geopolitical events list into a DataFrame and save to CSV.

    Saves to: data/raw/geopolitical_events.csv
    Returns:  DataFrame with columns [event_date, event_name, event_type, impact]
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / "geopolitical_events.csv"

    df = pd.DataFrame(EVENTS)
    df["event_date"] = pd.to_datetime(df["event_date"])
    df = df.sort_values("event_date").reset_index(drop=True)

    df.to_csv(out_path, index=False)
    logger.info(f"[events] {len(df)} geopolitical events saved → {out_path}")

    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    df = load_static_events()
    print(df.to_string())
