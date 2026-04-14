"""
src/forecast/prophet_model.py
------------------------------
Prophet-based 12-month price forecasts for WTI, Brent, and Henry Hub.

Why Prophet for energy prices?
  - Energy prices have strong yearly seasonality (summer driving demand,
    winter heating demand) — Prophet decomposes this cleanly
  - Prophet handles the two massive structural breaks in our data
    (COVID crash 2020, Ukraine spike 2022) via explicit changepoints
  - Unlike ARIMA, Prophet doesn't require stationary data and is
    robust to missing values from weekends/holidays

Think of Prophet like a curve-fitter that separately models:
    1. Overall trend (up/down drift)
    2. Yearly seasonal cycle
    3. Known shock dates (changepoints)
  ...then adds them together for the forecast.

IMPORTANT DISCLAIMER: These forecasts do not account for future
geopolitical shocks or OPEC decisions. Use for directional trend only.
"""

import logging
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.db import get_connection

# Suppress Stan/Prophet verbose output
warnings.filterwarnings("ignore")
logging.getLogger("prophet").setLevel(logging.WARNING)
logging.getLogger("cmdstanpy").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
#  KNOWN STRUCTURAL BREAKS                                            #
#  Without these, Prophet would treat COVID and Ukraine as            #
#  "seasonal patterns" and extrapolate them — which is wrong.         #
# ------------------------------------------------------------------ #
STRUCTURAL_BREAKS = [
    "2008-09-15",  # Lehman collapse — demand crash
    "2014-11-27",  # OPEC price war begins
    "2020-03-01",  # COVID demand collapse
    "2020-04-20",  # WTI goes negative
    "2021-11-01",  # Post-COVID recovery inflection
    "2022-02-24",  # Russia invades Ukraine — price spike
    "2022-10-01",  # OPEC+ 2M cut
]

# Series → column name in analytics.price_series
SERIES_COL_MAP = {
    "wti":       "wti_spot",
    "brent":     "brent_spot",
    "henry_hub": "henry_hub",
}

# Per-series tuning — gas prices have different volatility characteristics
SERIES_CONFIG = {
    "wti": {
        "changepoint_prior_scale": 0.15,
        "seasonality_prior_scale": 10.0,
        "floor": 10.0,    # WTI floor — physically can't go deeply negative long-term
        "cap":   250.0,   # reasonable upper bound for 12-month horizon
    },
    "brent": {
        "changepoint_prior_scale": 0.15,
        "seasonality_prior_scale": 10.0,
        "floor": 10.0,
        "cap":   260.0,
    },
    "henry_hub": {
        "changepoint_prior_scale": 0.20,   # gas prices are more volatile
        "seasonality_prior_scale": 15.0,   # stronger seasonal pattern (heating)
        "floor": 1.0,
        "cap":   30.0,
    },
}


def _load_series(series: str) -> pd.DataFrame:
    """
    Load a price series from DuckDB and return Prophet-ready DataFrame.
    Prophet requires columns named exactly 'ds' (date) and 'y' (value).
    """
    col = SERIES_COL_MAP[series]
    con = get_connection(read_only=True)
    df = con.execute(
        f"SELECT date AS ds, {col} AS y "
        f"FROM analytics.price_series "
        f"WHERE {col} IS NOT NULL "
        f"ORDER BY date"
    ).df()
    con.close()

    df["ds"] = pd.to_datetime(df["ds"])
    df["y"]  = pd.to_numeric(df["y"], errors="coerce")
    df = df.dropna(subset=["y"])

    # Apply floor/cap for logistic growth mode
    cfg = SERIES_CONFIG[series]
    df["floor"] = cfg["floor"]
    df["cap"]   = cfg["cap"]

    return df


def forecast_series(
    series: str,
    periods: int = 365,
) -> pd.DataFrame:
    """
    Fit a Prophet model on historical prices and generate a forward forecast.

    Args:
        series:  One of 'wti', 'brent', 'henry_hub'
        periods: Number of calendar days to forecast forward

    Returns:
        DataFrame with columns:
            ds, yhat, yhat_lower, yhat_upper, is_forecast
        Includes last 60 days of historical fitted values for chart continuity.
    """
    from prophet import Prophet

    logger.info(f"[prophet] Fitting model for {series}...")

    df = _load_series(series)
    cfg = SERIES_CONFIG[series]

    logger.info(
        f"  Training data: {len(df):,} observations, "
        f"{df['ds'].min().date()} → {df['ds'].max().date()}"
    )

    # ------------------------------------------------------------------ #
    #  MODEL CONFIGURATION                                                #
    # ------------------------------------------------------------------ #
    # Filter structural breaks to dates within the training window.
    # Passed via the constructor — Prophet has no add_changepoint() method.
    valid_breaks = [
        pd.Timestamp(bp) for bp in STRUCTURAL_BREAKS
        if df["ds"].min() < pd.Timestamp(bp) < df["ds"].max()
    ]
    logger.info(f"  Using {len(valid_breaks)} structural changepoints")

    m = Prophet(
        growth="logistic",
        yearly_seasonality=True,
        weekly_seasonality=False,
        daily_seasonality=False,
        changepoint_prior_scale=cfg["changepoint_prior_scale"],
        seasonality_prior_scale=cfg["seasonality_prior_scale"],
        interval_width=0.90,
        uncertainty_samples=500,
        changepoints=valid_breaks,
    )

    # Henry Hub has a strong winter heating seasonality — model it explicitly
    if series == "henry_hub":
        m.add_seasonality(
            name="winter_heating",
            period=365.25,
            fourier_order=8,   # more harmonics for sharper winter peak
        )

    # ------------------------------------------------------------------ #
    #  FIT                                                                #
    # ------------------------------------------------------------------ #
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m.fit(df)

    # ------------------------------------------------------------------ #
    #  PREDICT                                                            #
    # ------------------------------------------------------------------ #
    future = m.make_future_dataframe(periods=periods, freq="D")
    future["floor"] = cfg["floor"]
    future["cap"]   = cfg["cap"]

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        forecast = m.predict(future)

    # Clip predictions to physical bounds
    for col in ["yhat", "yhat_lower", "yhat_upper"]:
        forecast[col] = forecast[col].clip(lower=cfg["floor"], upper=cfg["cap"])

    # ------------------------------------------------------------------ #
    #  ASSEMBLE OUTPUT                                                    #
    # ------------------------------------------------------------------ #
    cutoff = df["ds"].max()
    result = forecast[["ds", "yhat", "yhat_lower", "yhat_upper"]].copy()
    result["is_forecast"] = result["ds"] > cutoff

    # Keep last 60 days of history + all forecast days for the chart
    history_start = cutoff - pd.Timedelta(days=60)
    result = result[result["ds"] >= history_start].copy()

    result["series"] = series
    result = result.round({"yhat": 4, "yhat_lower": 4, "yhat_upper": 4})

    logger.info(
        f"  Forecast: {result['is_forecast'].sum()} future days, "
        f"yhat range ${result[result['is_forecast']]['yhat'].min():.1f} – "
        f"${result[result['is_forecast']]['yhat'].max():.1f}"
    )

    return result[["ds", "series", "yhat", "yhat_lower", "yhat_upper", "is_forecast"]]


def run_and_store(series: str, periods: int = 365) -> None:
    """
    Fit, forecast, and persist results to DuckDB forecast.price_forecast.
    Safe to call multiple times — clears previous forecast for this series first.
    """
    result = forecast_series(series=series, periods=periods)

    con = get_connection()
    con.execute(
        "DELETE FROM forecast.price_forecast WHERE series = ?", [series]
    )
    con.execute(
        "INSERT INTO forecast.price_forecast SELECT * FROM result"
    )
    row_count = con.execute(
        "SELECT COUNT(*) FROM forecast.price_forecast WHERE series = ?",
        [series]
    ).fetchone()[0]
    con.close()

    logger.info(f"[prophet] forecast.price_forecast ({series}) → {row_count} rows ✓")


def forecast_summary() -> pd.DataFrame:
    """
    Return a quarterly summary of all three forecasts.
    Useful for the dashboard's scenario table.
    """
    con = get_connection(read_only=True)
    df = con.execute("""
        SELECT
            series,
            DATE_TRUNC('quarter', ds)   AS quarter,
            ROUND(MIN(yhat_lower), 2)   AS low,
            ROUND(AVG(yhat), 2)         AS median,
            ROUND(MAX(yhat_upper), 2)   AS high
        FROM forecast.price_forecast
        WHERE is_forecast = TRUE
        GROUP BY series, DATE_TRUNC('quarter', ds)
        ORDER BY series, quarter
    """).df()
    con.close()
    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    for s in ["wti", "brent", "henry_hub"]:
        run_and_store(series=s, periods=365)

    print("\n=== Quarterly Forecast Summary ===")
    print(forecast_summary().to_string(index=False))