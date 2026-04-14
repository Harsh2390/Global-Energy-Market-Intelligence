import sys
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go
from dash import Input, Output, callback, dcc, html
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import dash_bootstrap_components as dbc
from dashboard_dash.data_loader import load_co2
from dashboard_dash import ui

DARK="#0d1117"; CARD="#161b22"; BORDER="#30363d"; TEXT="#e6edf3"; MUTED="#8b949e"

def layout():
    df = load_co2()
    # Use the latest year that actually has co2_per_kwh data — not just any year
    valid_years = df[df["co2_per_kwh"].notna()]["year"].dropna()
    ymin = int(valid_years.min())
    ymax = int(valid_years.max())
    default_yr = ymax  # guaranteed to have data

    return html.Div([
        dbc.Row([dbc.Col([
            html.Label(f"Year  (data available: {ymin}–{ymax})",
                       style={"color":MUTED,"fontSize":"11px"}),
            ui.dark_slider("co2-year", min=ymin, max=ymax, value=default_yr,
                marks={y:str(y) for y in range(ymin, ymax+1, 3)}),
        ])], className="mb-3"),
        dbc.Row([
            dbc.Col(dcc.Graph(id="co2-bar",    config={"displayModeBar":False}), width=6),
            dbc.Col(dcc.Graph(id="co2-scatter",config={"displayModeBar":False}), width=6),
        ]),
        dbc.Row([dbc.Col(dcc.Graph(id="co2-trend",config={"displayModeBar":False}))]),
    ], style={"backgroundColor":DARK,"minHeight":"100vh","padding":"8px"})


def _base(height, title):
    return dict(
        paper_bgcolor=CARD, plot_bgcolor=CARD,
        font=dict(color=TEXT,size=10), height=height,
        margin=dict(l=50,r=10,t=40,b=80),
        xaxis=dict(gridcolor=BORDER,linecolor=BORDER,color=TEXT),
        yaxis=dict(gridcolor=BORDER,linecolor=BORDER,color=TEXT),
        hoverlabel=dict(bgcolor="#21262d",font_color=TEXT),
        title=dict(text=title,font=dict(size=13,color=TEXT)),
    )


@callback(
    Output("co2-bar","figure"),
    Output("co2-scatter","figure"),
    Output("co2-trend","figure"),
    Input("co2-year","value"))
def update_co2(yr):
    df = load_co2()

    # ── Bar ───────────────────────────────────────────────────────── #
    yr_df = (df[df["year"]==yr]
             .dropna(subset=["co2_per_kwh"])
             .sort_values("co2_per_kwh", ascending=False)
             .head(30))

    if yr_df.empty:
        fig_bar = go.Figure()
        fig_bar.add_annotation(text=f"No CO₂ data for {yr}",
            xref="paper",yref="paper",x=0.5,y=0.5,showarrow=False,
            font=dict(color=MUTED,size=14))
    else:
        fig_bar = go.Figure(go.Bar(
            x=yr_df["country"], y=yr_df["co2_per_kwh"],
            marker=dict(color=yr_df["co2_per_kwh"],
                        colorscale="RdYlGn_r",showscale=False),
            hovertemplate="%{x}: %{y:.4f} kg/kWh<extra></extra>"))
    fig_bar.update_layout(**_base(360, f"CO₂ Intensity by Country — {yr}"))
    fig_bar.update_xaxes(tickangle=-45)
    fig_bar.update_yaxes(title_text="CO₂ intensity (kg/kWh)")

    # ── Scatter ───────────────────────────────────────────────────── #
    sc = df[df["year"]==yr].dropna(subset=["energy_per_gdp","co2_per_kwh"])
    if sc.empty:
        fig_sc = go.Figure()
        fig_sc.add_annotation(text=f"No data for {yr}",
            xref="paper",yref="paper",x=0.5,y=0.5,showarrow=False,
            font=dict(color=MUTED,size=14))
    else:
        fig_sc = px.scatter(sc, x="energy_per_gdp", y="co2_per_kwh",
            text="country", color="co2_per_kwh",
            color_continuous_scale="RdYlGn_r",
            labels={"energy_per_gdp":"Energy intensity (kWh/$GDP)",
                    "co2_per_kwh":"CO₂ (kg/kWh)"})
        fig_sc.update_traces(
            textposition="top center",
            textfont=dict(size=7, color=MUTED),
            marker_size=7)
        fig_sc.update_coloraxes(showscale=False)
    fig_sc.update_layout(**_base(360, f"Energy vs CO₂ Intensity — {yr}"))
    fig_sc.update_xaxes(title_text="Energy intensity (kWh/$GDP)")
    fig_sc.update_yaxes(title_text="CO₂ (kg/kWh)")

    # ── Trend lines ───────────────────────────────────────────────── #
    # Find top emitters from latest year that has data
    best_yr = df[df["co2_per_kwh"].notna()]["year"].max()
    top10 = (df[df["year"]==best_yr]
             .nlargest(10,"co2_per_kwh")["country"].tolist())
    t = df[df["country"].isin(top10)].sort_values("year")

    colors = ["#ff6b6b","#f5a623","#58a6ff","#3fb950","#a29bfe",
              "#fd79a8","#fdcb6e","#00cec9","#e17055","#74b9ff"]
    fig_trend = go.Figure()
    for i, country in enumerate(top10):
        cd = t[t["country"]==country]
        fig_trend.add_trace(go.Scatter(
            x=cd["year"], y=cd["co2_per_kwh"], name=country,
            line=dict(color=colors[i % len(colors)], width=1.8),
            hovertemplate=f"{country}: %{{y:.3f}} kg/kWh<extra></extra>"))
    trend_layout = _base(300, "CO₂ Intensity Trend — Top 10 Most Carbon-Intensive")
    trend_layout["margin"] = dict(l=60,r=10,t=40,b=40)
    trend_layout["hovermode"] = "x unified"
    trend_layout["legend"] = dict(orientation="h",y=1.08,
                                   bgcolor="rgba(0,0,0,0)",
                                   font=dict(color=TEXT,size=9))
    fig_trend.update_layout(**trend_layout)
    fig_trend.update_yaxes(title_text="CO₂ intensity (kg/kWh)")

    return fig_bar, fig_sc, fig_trend
