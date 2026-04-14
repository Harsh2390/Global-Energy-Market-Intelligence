import sys
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from dash import dcc, html
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import dash_bootstrap_components as dbc
from dashboard_dash.data_loader import load_forecast, load_price_series
from dashboard_dash.chart_helpers import add_forecast_cutoff

DARK="#0d1117"; CARD="#161b22"; BORDER="#30363d"; TEXT="#e6edf3"; MUTED="#8b949e"

SERIES_META = {
    "wti":       {"label":"WTI Crude",    "color":"#f5a623","hist_col":"wti_spot"},
    "brent":     {"label":"Brent Crude",  "color":"#58a6ff","hist_col":"brent_spot"},
    "henry_hub": {"label":"Henry Hub Gas","color":"#3fb950","hist_col":"henry_hub"},
}

def _rgba(h, a):
    h=h.lstrip("#"); r,g,b=int(h[0:2],16),int(h[2:4],16),int(h[4:6],16)
    return f"rgba({r},{g},{b},{a})"

def _quarterly_table(fc_df):
    fc = fc_df[fc_df["is_forecast"]].copy()
    fc["quarter"] = pd.to_datetime(fc["ds"]).dt.to_period("Q").astype(str)
    rows = []
    for series, meta in SERIES_META.items():
        sub = fc[fc["series"]==series]
        if sub.empty: continue
        for q, grp in sub.groupby("quarter"):
            rows.append({"Series":meta["label"],"Quarter":q,
                "Low":f"${grp['yhat_lower'].min():.1f}",
                "Median":f"${grp['yhat'].mean():.1f}",
                "High":f"${grp['yhat_upper'].max():.1f}"})
    if not rows: return html.P("No forecast data.", style={"color":MUTED})
    tdf = pd.DataFrame(rows)
    th_style = {"color":MUTED,"fontSize":"11px","fontWeight":"600",
                "borderColor":BORDER,"backgroundColor":CARD}
    td_style = {"color":TEXT,"fontSize":"11px","borderColor":BORDER,"backgroundColor":CARD}
    header = html.Thead(html.Tr([html.Th(c, style=th_style) for c in tdf.columns]))
    body   = html.Tbody([
        html.Tr([html.Td(tdf.iloc[i][c], style=td_style) for c in tdf.columns])
        for i in range(len(tdf))
    ])
    return dbc.Table([header,body], bordered=True, hover=True, size="sm",
                     style={"borderColor":BORDER})

def layout():
    hist_df = load_price_series().tail(730)
    fc_df   = load_forecast()
    fig = go.Figure()

    for series, meta in SERIES_META.items():
        color=meta["color"]; hist_col=meta["hist_col"]; label=meta["label"]
        h = hist_df[["date",hist_col]].dropna()
        fig.add_trace(go.Scatter(x=h["date"], y=h[hist_col], name=label,
            line=dict(color=color,width=2),
            hovertemplate=f"{label}: $%{{y:.2f}}<extra></extra>"))
        fc = fc_df[fc_df["series"]==series]
        fc_future = fc[fc["is_forecast"]].copy()
        if fc_future.empty: continue
        # CI ribbon
        fig.add_trace(go.Scatter(
            x=pd.concat([fc_future["ds"], fc_future["ds"][::-1]]),
            y=pd.concat([fc_future["yhat_upper"], fc_future["yhat_lower"][::-1]]),
            fill="toself", fillcolor=_rgba(color,0.12),
            line=dict(color="rgba(0,0,0,0)"), showlegend=False, hoverinfo="skip"))
        # Forecast line
        fig.add_trace(go.Scatter(x=fc_future["ds"], y=fc_future["yhat"],
            name=f"{label} forecast",
            line=dict(color=color,width=1.5,dash="dash"),
            hovertemplate=f"{label} fcst: $%{{y:.2f}}<extra></extra>"))

    # Safe cutoff line (no add_vline)
    cutoff_str = hist_df["date"].max().strftime("%Y-%m-%d")
    add_forecast_cutoff(fig, cutoff_str, color=MUTED)

    fig.update_layout(
        paper_bgcolor=CARD, plot_bgcolor=CARD,
        font=dict(color=TEXT,size=11), height=500,
        margin=dict(l=60,r=20,t=50,b=40),
        xaxis=dict(gridcolor=BORDER,linecolor=BORDER,color=TEXT),
        yaxis=dict(gridcolor=BORDER,linecolor=BORDER,color=TEXT,title="Price (USD)"),
        hovermode="x unified", hoverlabel=dict(bgcolor="#21262d",font_color=TEXT),
        legend=dict(orientation="h",y=1.02,bgcolor="rgba(0,0,0,0)",
                    font=dict(color=TEXT,size=10)),
        title=dict(text="12-Month Price Forecast — Prophet Model (90% CI)",
                   font=dict(size=13,color=TEXT)))

    return html.Div([
        dbc.Alert([html.Strong("Disclaimer: ", style={"color":"#e3b341"}),
            html.Span("Prophet time-series forecast. Does not account for geopolitical "
            "shocks or OPEC decisions. Use for directional analysis only.",
            style={"color":"#e3b341"})],
            color="warning", className="mb-3 small",
            style={"backgroundColor":"#2d2200","borderColor":"#9e6a03"}),
        dcc.Graph(figure=fig, config={"displayModeBar":False}),
        html.Hr(style={"borderColor":BORDER}),
        html.H6("Quarterly Scenario Table",
                style={"color":MUTED,"fontSize":"12px","marginTop":"12px"}),
        _quarterly_table(fc_df),
    ], style={"backgroundColor":DARK,"minHeight":"100vh","padding":"8px"})
