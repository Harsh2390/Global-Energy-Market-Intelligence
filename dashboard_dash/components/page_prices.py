import sys
from pathlib import Path
import plotly.graph_objects as go
from dash import Input, Output, callback, dcc, html
from plotly.subplots import make_subplots
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import dash_bootstrap_components as dbc
from dashboard_dash.data_loader import load_price_series
from dashboard_dash.chart_helpers import add_event_lines
from dashboard_dash import ui

DARK="#0d1117"; CARD="#161b22"; BORDER="#30363d"; TEXT="#e6edf3"; MUTED="#8b949e"
EVENT_COLORS = {"Conflict":"#ff6b6b","OPEC":"#f5a623","Sanctions":"#ff9f43",
                "Market":"#8b949e","Macro":"#a29bfe"}

def _kpi(title, value, sub=""):
    return dbc.Card(dbc.CardBody([
        html.P(title, style={"fontSize":"10px","textTransform":"uppercase",
                             "color":MUTED,"marginBottom":"4px","letterSpacing":"0.06em"}),
        html.H4(value, style={"fontWeight":"700","color":TEXT,"marginBottom":"2px"}),
        html.P(sub,   style={"fontSize":"10px","color":MUTED,"marginBottom":"0"}),
    ]), className="h-100")

def layout():
    df  = load_price_series()
    wti = df["wti_spot"].dropna().iloc[-1]
    yoy = df["wti_yoy_chg"].dropna().iloc[-1]
    spd = df["spread_wb"].dropna().iloc[-1]
    hi  = df["wti_spot"].tail(365).max()
    lo  = df["wti_spot"].tail(365).min()
    n   = len(df)
    yoy_color = "#3fb950" if yoy >= 0 else "#ff6b6b"
    arrow     = "▲" if yoy >= 0 else "▼"
    raw_marks = {i: str(df["date"].iloc[i].year) for i in range(0, n, 365*2) if i < n}
    return html.Div([
        dbc.Row([
            dbc.Col(_kpi("WTI Spot", f"${wti:.2f}", "per barrel"), width=3),
            dbc.Col(_kpi("YoY Change",
                html.Span(f"{arrow} {abs(yoy):.1f}%", style={"color":yoy_color}),
                "vs. same day last year"), width=3),
            dbc.Col(_kpi("52-Week Range", f"${lo:.0f} – ${hi:.0f}", "WTI"), width=3),
            dbc.Col(_kpi("Brent–WTI Spread", f"${spd:.2f}", "per barrel"), width=3),
        ], className="mb-4 g-3"),
        dbc.Row([dbc.Col([
            html.Label("Date range", style={"color":MUTED,"fontSize":"11px"}),
            ui.dark_slider("price-date-range", min=0, max=n-1,
                value=[max(0,n-1826), n-1], marks=raw_marks, range_slider=True),
        ])], className="mb-3"),
        dbc.Row([dbc.Col(dcc.Graph(id="price-main-chart", config={"displayModeBar":False}))]),
        dbc.Row([dbc.Col(dcc.Graph(id="spread-chart",     config={"displayModeBar":False}))]),
        dbc.Row([dbc.Col([
            html.Small("Event types: ", style={"color":MUTED,"fontSize":"10px"}),
            *[html.Span([
                html.Span("━ ", style={"color":c,"fontWeight":"bold"}),
                html.Span(t+"  ", style={"color":MUTED,"fontSize":"10px","marginRight":"10px"}),
            ]) for t, c in EVENT_COLORS.items()],
        ])], className="mt-2"),
    ], style={"backgroundColor":DARK,"minHeight":"100vh","padding":"8px"})


def _base_layout(height, title):
    return dict(
        paper_bgcolor=CARD, plot_bgcolor=CARD,
        font=dict(color=TEXT, size=11), height=height,
        margin=dict(l=60,r=20,t=40,b=40),
        xaxis=dict(gridcolor=BORDER, linecolor=BORDER, color=TEXT),
        yaxis=dict(gridcolor=BORDER, linecolor=BORDER, color=TEXT),
        hovermode="x unified", hoverlabel=dict(bgcolor="#21262d", font_color=TEXT),
        legend=dict(orientation="h", y=1.02, bgcolor="rgba(0,0,0,0)",
                    font=dict(color=TEXT, size=10)),
        title=dict(text=title, font=dict(size=13, color=TEXT)),
    )


@callback(Output("price-main-chart","figure"), Input("price-date-range","value"))
def update_price_chart(range_idx):
    df = load_price_series().iloc[range_idx[0]:range_idx[1]].copy()
    events = df[df["event_name"].notna()]

    fig = make_subplots(specs=[[{"secondary_y":False}]])
    fig.add_trace(go.Scatter(x=df["date"], y=df["wti_spot"], name="WTI (nominal)",
        line=dict(color="#f5a623",width=1.8),
        hovertemplate="WTI: $%{y:.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=df["date"], y=df["wti_real"], name="WTI (real 2023$)",
        line=dict(color="#f5a623",width=1,dash="dot"),
        hovertemplate="WTI real: $%{y:.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=df["date"], y=df["brent_spot"], name="Brent",
        line=dict(color="#58a6ff",width=1.8),
        hovertemplate="Brent: $%{y:.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=df["date"], y=df["wti_30d_ma"], name="30d MA",
        line=dict(color="#e8884a",width=1,dash="dash"),
        hovertemplate="30d MA: $%{y:.2f}<extra></extra>"))

    # Use safe helper instead of add_vline
    add_event_lines(fig, events, EVENT_COLORS)

    fig.update_layout(**_base_layout(420, "Crude Oil Prices — Nominal vs Real (CPI-adjusted)"))
    fig.update_yaxes(title_text="Price (USD/bbl)")
    return fig


@callback(Output("spread-chart","figure"), Input("price-date-range","value"))
def update_spread_chart(range_idx):
    df  = load_price_series().iloc[range_idx[0]:range_idx[1]].copy()
    pos = df["spread_wb"].clip(lower=0)
    neg = df["spread_wb"].clip(upper=0)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["date"], y=pos, fill="tozeroy", name="Brent premium",
        fillcolor="rgba(88,166,255,0.15)", line=dict(color="#58a6ff",width=1),
        hovertemplate="Spread: $%{y:.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(x=df["date"], y=neg, fill="tozeroy", name="WTI premium",
        fillcolor="rgba(255,107,107,0.15)", line=dict(color="#ff6b6b",width=1),
        hovertemplate="Spread: $%{y:.2f}<extra></extra>"))
    fig.add_hline(y=0, line_width=0.8, line_color=BORDER)
    fig.update_layout(**_base_layout(200, "Brent – WTI Spread"))
    fig.update_yaxes(title_text="Spread ($/bbl)")
    return fig
