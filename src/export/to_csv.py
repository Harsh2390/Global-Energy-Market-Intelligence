"""
src/export/to_csv.py
---------------------
Export all DuckDB analytics tables to CSV for Tableau consumption.

Tableau Public can only read static file extracts — it has no live DB
connection. This module is the bridge between our DuckDB and Tableau.
Think of it like printing finished reports from a filing system.
"""

import logging
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.db import get_connection

logger = logging.getLogger(__name__)

PROCESSED_DIR = Path(__file__).parent.parent.parent / "data" / "processed"


def _export(query: str, filename: str) -> int:
    """Run a query, write result to CSV, return row count."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PROCESSED_DIR / filename

    con = get_connection(read_only=True)
    df  = con.execute(query).df()
    con.close()

    df.to_csv(out_path, index=False)
    logger.info(f"  {filename:<35} {len(df):>7,} rows → {out_path}")
    return len(df)


def export_all() -> None:
    """Export all five analytics tables to data/processed/ as CSVs."""
    logger.info("[export] Writing CSVs for Tableau...")

    _export(
        "SELECT * FROM analytics.price_series ORDER BY date",
        "price_series.csv",
    )
    _export(
        "SELECT * FROM analytics.opec_production ORDER BY month, country",
        "production_opec.csv",
    )
    _export(
        "SELECT * FROM analytics.renewables ORDER BY year, country",
        "renewables_capacity.csv",
    )
    _export(
        "SELECT * FROM analytics.co2_intensity ORDER BY year, country",
        "co2_intensity.csv",
    )
    # Export geopolitical events CSV (already in raw, copy to processed)
    raw_events = Path(__file__).parent.parent.parent / "data" / "raw" / "geopolitical_events.csv"
    if raw_events.exists():
        import shutil
        shutil.copy(raw_events, PROCESSED_DIR / "geopolitical_events.csv")
        logger.info(f"  {'geopolitical_events.csv':<35} (copied from raw)")

    # Also export forecast if it exists
    try:
        _export(
            "SELECT * FROM forecast.price_forecast ORDER BY ds, series",
            "forecasts.csv",
        )
    except Exception:
        logger.info("  forecasts.csv skipped — run Phase 3 first")

    logger.info("[export] All CSVs written to data/processed/ ✓")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    export_all()
