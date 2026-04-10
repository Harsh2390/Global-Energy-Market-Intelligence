"""
src/db.py
---------
Central DuckDB connection factory and schema initializer.

Think of DuckDB like a smart file — it lives at data/energy.duckdb and
understands SQL, Parquet, and CSV natively. No server, no config.
Every other module imports get_connection() from here.
"""

import duckdb
import os
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "energy.duckdb"


def get_connection(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection. Creates the DB file if it doesn't exist."""
    return duckdb.connect(str(DB_PATH), read_only=read_only)


def init_schema() -> None:
    """
    Create all schemas and tables if they don't already exist.
    Safe to call multiple times — uses IF NOT EXISTS throughout.

    Schema layout:
        raw.*       — untouched data exactly as received from APIs
        analytics.* — cleaned, joined, feature-engineered tables
        forecast.*  — Prophet model outputs
    """
    con = get_connection()

    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    con.execute("CREATE SCHEMA IF NOT EXISTS analytics")
    con.execute("CREATE SCHEMA IF NOT EXISTS forecast")

    # ------------------------------------------------------------------ #
    #  ANALYTICS LAYER                                                     #
    # ------------------------------------------------------------------ #

    con.execute("""
        CREATE TABLE IF NOT EXISTS analytics.price_series (
            date            DATE PRIMARY KEY,
            wti_spot        DOUBLE,
            brent_spot      DOUBLE,
            henry_hub       DOUBLE,
            wti_real        DOUBLE,   -- CPI-deflated, base = last observation
            spread_wb       DOUBLE,   -- Brent minus WTI
            wti_30d_ma      DOUBLE,
            wti_90d_ma      DOUBLE,
            wti_yoy_chg     DOUBLE,   -- % change vs same date last year
            event_name      VARCHAR,  -- NULL when no event on this date
            event_type      VARCHAR   -- Conflict / OPEC / Sanctions / Market / Macro
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS analytics.opec_production (
            month           DATE,
            country         VARCHAR,
            production      DOUBLE,   -- thousand barrels per day
            quota           DOUBLE,   -- approximated from press releases (nullable)
            compliance      DOUBLE,   -- production / quota (nullable)
            PRIMARY KEY (month, country)
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS analytics.renewables (
            year            INTEGER,
            country         VARCHAR,
            solar_gw        DOUBLE,
            wind_gw         DOUBLE,
            hydro_gw        DOUBLE,
            total_re_gw     DOUBLE,
            re_share_elec   DOUBLE,   -- % of electricity from renewables
            fossil_share    DOUBLE,   -- % fossil fuel in primary energy
            PRIMARY KEY (year, country)
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS analytics.co2_intensity (
            year            INTEGER,
            country         VARCHAR,
            co2_per_kwh     DOUBLE,   -- kg CO2 per kWh
            co2_per_capita  DOUBLE,   -- tonnes per person
            energy_per_gdp  DOUBLE,   -- kWh per $1000 GDP
            gdp_usd         DOUBLE,
            PRIMARY KEY (year, country)
        )
    """)

    # ------------------------------------------------------------------ #
    #  FORECAST LAYER                                                      #
    # ------------------------------------------------------------------ #

    con.execute("""
        CREATE TABLE IF NOT EXISTS forecast.price_forecast (
            ds              DATE,
            series          VARCHAR,  -- 'wti' | 'brent' | 'henry_hub'
            yhat            DOUBLE,
            yhat_lower      DOUBLE,
            yhat_upper      DOUBLE,
            is_forecast     BOOLEAN,  -- TRUE = future date, FALSE = historical fit
            PRIMARY KEY (ds, series)
        )
    """)

    con.close()
    print("[db] Schema initialized successfully.")


if __name__ == "__main__":
    init_schema()
