# ⚡ Global Energy Market Intelligence Dashboard

> An analyst-grade energy intelligence platform tracking crude oil prices, OPEC production dynamics, renewable energy transition, and CO₂ intensity with automated 12-month price forecasts.

---

## 📸 Dashboard Preview

| Oil Price Command Centre | OPEC Production Intelligence |
|:---:|:---:|
| *WTI & Brent with geopolitical event markers* | *Member compliance heatmap + dual-axis price* |

| Renewables Transition Tracker | 12-Month Price Forecast |
|:---:|:---:|
| *RE share by country + capacity growth* | *Prophet CI ribbon + quarterly scenario table* |

> **Live Demo:** `[Deploy to Render/Railway and add URL here]`

---

## 🎯 Project Motivation

During my internship at SGC Limited, I was performing energy market analysis manually — looking up WTI/Brent prices, tracking OPEC decisions, and building Excel models for price context. This project formalises that workflow into a live, automated intelligence platform:

- **Before:** ad-hoc price lookups, manual event tracking, static spreadsheets
- **After:** automated daily data pipeline, event-tagged price history, ML forecasts, interactive dashboard

---

## 📊 Key Findings

- **Brent–WTI spread** averaged **$2–4/bbl** over the 20-year history, spiking to **$7+** during the 2022 Ukraine invasion as European demand for non-Russian crude surged
- **OPEC compliance** averaged ~95% where quotas exist, but fell sharply in 2020 during the Saudi-Russia price war before recovering post-COVID
- **WTI real price** (CPI-adjusted) shows that the 2022 spike, while extreme in nominal terms, did not exceed the 2008 peak in real purchasing-power terms
- **Solar capacity** additions in G20 nations outpaced wind from 2019 onward, driven by China, the US, and India
- **Henry Hub gas** Prophet forecast (Apr 2026–Apr 2027): **$1.7 – $2.7/MMBTU** — reflecting post-2022 structural normalisation
- **26 geopolitical events** annotated directly on price charts — from the 2003 Iraq War to the 2024 Houthi shipping disruptions

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  INGESTION  — 4 live API sources                            │
│  EIA v2 API · FRED API · OWID GitHub · World Bank           │
│  → data/raw/*.parquet                                        │
└─────────────────────────┬───────────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────────┐
│  TRANSFORM  — DuckDB analytics schema                        │
│  Price merge · CPI deflation · Event tagging                │
│  OPEC quota compliance · Renewables · CO₂ intensity         │
│  → analytics.price_series / opec_production / renewables    │
└─────────────────────────┬───────────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────────┐
│  FORECAST  — Meta Prophet (logistic growth)                  │
│  WTI · Brent · Henry Hub — 12 months forward                │
│  7 explicit structural changepoints (COVID, Ukraine, etc.)  │
│  → forecast.price_forecast (90% CI)                         │
└─────────────────────────┬───────────────────────────────────┘
                          │
        ┌─────────────────┴─────────────────┐
        ▼                                   ▼
┌───────────────┐                 ┌──────────────────┐
│  Dash + Plotly │                │  CSV exports       │
│  5-page app    │                │  Tableau-ready     │
│  Dark theme    │                │  data/processed/   │
└───────────────┘                 └──────────────────┘
```

---

## 📡 Data Sources

| Source | Data | Update Frequency |
|--------|------|-----------------|
| [EIA Open Data API v2](https://www.eia.gov/opendata/) | WTI, Brent daily prices · OPEC production by member | Daily / Monthly |
| [FRED API](https://fred.stlouisfed.org/) | Henry Hub gas · CPI · USD/EUR | Daily / Monthly |
| [Our World in Data](https://github.com/owid/energy-data) | Renewables capacity · CO₂ intensity · Energy mix | Annual |
| [World Bank API](https://datahelpdesk.worldbank.org/) | GDP · Energy intensity per capita | Annual |
| Curated (manual) | 26 geopolitical event markers | Static + maintained |

---

## 🔮 Forecasting Methodology

Forecasts use **Meta's Prophet** time-series model with the following design choices:

| Decision | Value | Reasoning |
|----------|-------|-----------|
| Growth mode | `logistic` | Prices are bounded — prevents unbounded extrapolation |
| Yearly seasonality | On | Summer driving / winter heating demand cycles |
| Weekly seasonality | Off | Energy spot prices don't cycle weekly |
| Confidence interval | 90% | Wider bands honest about energy price uncertainty |
| Structural changepoints | 7 explicit | COVID (Mar 2020), Ukraine (Feb 2022), + 5 others |
| Henry Hub extra seasonality | 8 Fourier harmonics | Sharper winter heating spike than crude oil |

**Disclaimer:** Forecasts do not account for future geopolitical shocks, OPEC decisions, or black swan events. Use for directional trend analysis only.

---

## 📁 Repository Structure

```
global-energy-dashboard/
├── src/
│   ├── ingestion/          # API clients: EIA, FRED, OWID, World Bank, Events
│   ├── transform/          # Prices, OPEC production, Renewables, CO₂ intensity
│   ├── forecast/           # Prophet model with changepoints
│   ├── export/             # CSV export for Tableau
│   ├── db.py               # DuckDB schema initializer
│   └── pipeline.py         # Orchestrator (--phase 0–4)
│
├── dashboard_dash/
│   ├── app.py              # Dash entry point (gunicorn-ready)
│   ├── layout.py           # Navbar + page routing
│   ├── callbacks.py        # URL → page routing callback
│   ├── data_loader.py      # lru_cache DuckDB queries
│   ├── chart_helpers.py    # Safe vline/annotation utilities
│   ├── ui.py               # Dark-themed slider/dropdown wrappers
│   ├── assets/             # style.css + dark_inputs.js
│   └── components/
│       ├── page_prices.py      # Oil Price Command Centre
│       ├── page_opec.py        # OPEC Production Intelligence
│       ├── page_renewables.py  # Renewables Transition Tracker
│       ├── page_emissions.py   # CO₂ & Energy Intensity
│       └── page_forecast.py    # 12-Month Price Forecast
│
├── data/
│   ├── raw/                # Parquet files (gitignored)
│   ├── processed/          # CSV exports for Tableau (gitignored)
│   └── energy.duckdb       # Local analytics DB (gitignored)
│
├── .github/workflows/
│   └── monthly_refresh.yml # Automated data refresh (1st of each month)
├── .env.example
├── requirements.txt
└── README.md
```

---

## 🚀 Running Locally

### Prerequisites
- Python 3.11+
- EIA API key (free at [eia.gov/opendata](https://www.eia.gov/opendata/))
- FRED API key (free at [fred.stlouisfed.org](https://fred.stlouisfed.org/docs/api/api_key.html))

### Setup

```bash
# Clone and install
git clone https://github.com/YOUR_USERNAME/global-energy-dashboard.git
cd global-energy-dashboard
pip install -r requirements.txt

# Configure API keys
cp .env.example .env
# Edit .env — add EIA_API_KEY and FRED_API_KEY

# Run the full pipeline (takes ~3–5 minutes)
python src/pipeline.py

# Or run phases individually
python src/pipeline.py --phase 1   # Ingest raw data from APIs
python src/pipeline.py --phase 2   # Transform → DuckDB analytics tables
python src/pipeline.py --phase 3   # Fit Prophet forecast models
python src/pipeline.py --phase 4   # Export CSVs for Tableau

# Launch the dashboard
python dashboard_dash/app.py
# → http://localhost:8050
```

---

## ☁️ Deployment (Render)

```bash
# Add to requirements.txt (already included):
# gunicorn>=21.0.0

# Start command for Render:
gunicorn dashboard_dash.app:server

# Environment variables to set in Render dashboard:
# EIA_API_KEY=...
# FRED_API_KEY=...
```

---

## 🔄 Automated Refresh

A GitHub Actions workflow runs on the **1st of every month at 08:00 UTC**, re-fetches all data sources, re-fits Prophet models, and commits updated Parquet files back to the repo.

```bash
# Trigger manually via GitHub UI:
# Actions → Monthly Energy Data Refresh → Run workflow

# Required GitHub Secrets:
# Settings → Secrets → EIA_API_KEY, FRED_API_KEY
```

---

## ⚠️ Known Limitations

| Limitation | Detail |
|-----------|--------|
| OPEC quota data | EIA does not publish official OPEC quotas. Compliance ratios are approximated from OPEC press release dates held constant between meetings. Exempt members (Iran, Libya) show no compliance data. |
| CO₂ per capita | OWID renamed this column between annual releases; it falls back to World Bank data where available. |
| Henry Hub EIA | EIA v2 natural-gas endpoint returned HTTP 400; Henry Hub prices sourced from FRED (`DHHNGSP`) instead — same underlying data, different delivery path. |
| OWID data lag | OWID publishes annual energy data in Q1 of the following year. Renewables and CO₂ data is typically 12–18 months behind current date. |
| Tableau refresh | Tableau Public uses static CSV extracts. Re-run `python src/pipeline.py --phase 4` and re-publish to update. |

---

## 🛠️ Tech Stack

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat&logo=python&logoColor=white)
![Dash](https://img.shields.io/badge/Dash-2.14-008DE4?style=flat&logo=plotly&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-5.18-3F4F75?style=flat&logo=plotly&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-0.10-FFF000?style=flat&logoColor=black)
![Prophet](https://img.shields.io/badge/Prophet-1.1-0064A4?style=flat&logo=meta&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-2.1-150458?style=flat&logo=pandas&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-monthly_refresh-2088FF?style=flat&logo=githubactions&logoColor=white)


*Data refreshed monthly via GitHub Actions. Forecasts updated with each refresh.*
