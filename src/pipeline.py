"""
src/pipeline.py
---------------
Master pipeline orchestrator.

Runs all four phases in sequence:
    1. Ingestion  — pull raw data from APIs → data/raw/
    2. Transform  — clean & join → DuckDB analytics schema
    3. Forecast   — Prophet models → DuckDB forecast schema
    4. Export     — write CSVs for Tableau → data/processed/

Usage:
    python src/pipeline.py              # full pipeline
    python src/pipeline.py --phase 1    # ingestion only
    python src/pipeline.py --phase 2    # transform only (requires raw data)
    python src/pipeline.py --phase 3    # forecast only  (requires transform)
    python src/pipeline.py --phase 4    # export only    (requires transform)
"""

import argparse
import logging
import sys
import time
from pathlib import Path

# Ensure project root is on sys.path when run directly
sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------ #
#  PHASE RUNNERS                                                       #
# ------------------------------------------------------------------ #

def run_ingestion():
    logger.info("━━━ PHASE 1: INGESTION ━━━")
    t0 = time.time()

    from src.ingestion import eia, fred, owid, worldbank, events
    from src.db import init_schema

    # Initialize DuckDB schema first
    init_schema()

    eia.fetch_prices(start="2003-01-01")
    eia.fetch_opec_production(start="2003-01-01")
    fred.fetch_series()
    owid.fetch_energy_dataset()
    worldbank.fetch_indicators()
    events.load_static_events()

    logger.info(f"Phase 1 complete in {time.time() - t0:.1f}s")


def run_transform():
    logger.info("━━━ PHASE 2: TRANSFORM ━━━")
    t0 = time.time()

    from src.transform import prices, production, renewables, emissions

    prices.build_price_series()
    production.build_opec_table()
    renewables.build_renewables_table()
    emissions.build_co2_table()

    logger.info(f"Phase 2 complete in {time.time() - t0:.1f}s")


def run_forecast():
    logger.info("━━━ PHASE 3: FORECAST ━━━")
    logger.info("  Note: Prophet fitting takes ~30–60s per series — please wait")
    t0 = time.time()

    from src.forecast import prophet_model

    for series in ["wti", "brent", "henry_hub"]:
        logger.info(f"  Fitting Prophet model: {series}...")
        prophet_model.run_and_store(series=series, periods=365)

    logger.info(f"Phase 3 complete in {time.time() - t0:.1f}s")


def run_export():
    logger.info("━━━ PHASE 4: CSV EXPORT ━━━")
    t0 = time.time()

    from src.export import to_csv

    to_csv.export_all()

    logger.info(f"Phase 4 complete in {time.time() - t0:.1f}s")


# ------------------------------------------------------------------ #
#  ENTRY POINT                                                         #
# ------------------------------------------------------------------ #

def run_pipeline(phase: int = 0):
    """
    phase=0 → run all phases
    phase=1 → ingestion only
    phase=2 → transform only
    phase=3 → forecast only
    phase=4 → export only
    """
    total_start = time.time()

    phase_map = {
        1: run_ingestion,
        2: run_transform,
        3: run_forecast,
        4: run_export,
    }

    if phase == 0:
        for fn in phase_map.values():
            fn()
    elif phase in phase_map:
        phase_map[phase]()
    else:
        raise ValueError(f"Unknown phase {phase}. Choose 0–4.")

    logger.info(f"✓ Pipeline finished in {time.time() - total_start:.1f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Global Energy Dashboard Pipeline")
    parser.add_argument(
        "--phase",
        type=int,
        default=0,
        help="Phase to run: 0=all, 1=ingest, 2=transform, 3=forecast, 4=export",
    )
    args = parser.parse_args()
    run_pipeline(phase=args.phase)
