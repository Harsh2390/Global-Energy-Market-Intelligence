import sys
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go
from dash import Input, Output, callback, dcc, html
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import dash_bootstrap_components as dbc
from dashboard_dash.data_loader import load_renewables
from dashboard_dash import ui

DARK="#0d1117"; CARD="#161b22"; BORDER="#30363d"; TEXT="#e6edf3"; MUTED="#8b949e"

def layout():
    df = load_renewables()
    ymin=int(df["year"].min()); ymax=int(df["year"].max())
    countries=sorted(df["country"].dropna().unique())
    return html.Div([
        dbc.Row([
            dbc.Col([html.Label("Year",style={"color":MUTED,"fontSize":"11px"}),
                ui.dark_slider("re-year", min=ymin, max=ymax, value=ymax,
                    marks={y:str(y) for y in range(ymin,ymax+1,3)})], width=8),
            dbc.Col([html.Label("Country (detail view)",style={"color":MUTED,"fontSize":"11px"}),
                ui.dark_dropdown("re-country",
                    options=[{"label":c,"value":c} for c in countries],
                    value="United States")], width=4),
        ], className="mb-3"),
        dbc.Row([
            dbc.Col(dcc.Graph(id="re-bar-chart",  config={"displayModeBar":False}), width=8),
            dbc.Col(dcc.Graph(id="re-share-trend",config={"displayModeBar":False}), width=4),
        ]),
        dbc.Row([dbc.Col(dcc.Graph(id="re-area-chart",config={"displayModeBar":False}))]),
    ], style={"backgroundColor":DARK,"minHeight":"100vh","padding":"8px"})

@callback(
    Output("re-bar-chart","figure"),
    Output("re-share-trend","figure"),
    Output("re-area-chart","figure"),
    Input("re-year","value"),
    Input("re-country","value"))
def update_renewables(yr, country):
    df = load_renewables()

    # Bar — RE share by country
    yr_df = df[df["year"]==yr].dropna(subset=["re_share_elec"]).sort_values("re_share_elec").tail(25)
    fig_bar = go.Figure(go.Bar(
        x=yr_df["re_share_elec"], y=yr_df["country"], orientation="h",
        marker=dict(color=yr_df["re_share_elec"],colorscale="Greens",showscale=False),
        hovertemplate="%{y}: %{x:.1f}%<extra></extra>"))
    fig_bar.update_layout(paper_bgcolor=CARD,plot_bgcolor=CARD,
        font=dict(color=TEXT,size=10),height=420,
        margin=dict(l=120,r=20,t=40,b=40),
        xaxis=dict(gridcolor=BORDER,linecolor=BORDER,title="Renewables share (%)"),
        yaxis=dict(gridcolor=BORDER,linecolor=BORDER),
        title=dict(text=f"Renewable Electricity Share — {yr}",font_size=13,font_color=TEXT))

    # Line — country trend
    cdf = df[df["country"]==country].sort_values("year")
    fig_trend = go.Figure()
    for col,name,color in [("solar_share_elec","Solar","#f5a623"),
                            ("wind_share_elec","Wind","#58a6ff"),
                            ("re_share_elec","Total RE","#3fb950")]:
        if col in cdf.columns:
            fig_trend.add_trace(go.Scatter(x=cdf["year"],y=cdf[col],name=name,
                line=dict(color=color,width=2),
                hovertemplate=f"{name}: %{{y:.1f}}%<extra></extra>"))
    fig_trend.update_layout(paper_bgcolor=CARD,plot_bgcolor=CARD,
        font=dict(color=TEXT,size=10),height=420,
        margin=dict(l=50,r=10,t=40,b=40),
        xaxis=dict(gridcolor=BORDER,linecolor=BORDER),
        yaxis=dict(gridcolor=BORDER,linecolor=BORDER,title="Share (%)"),
        legend=dict(orientation="h",y=1.08,bgcolor="rgba(0,0,0,0)"),
        title=dict(text=f"RE Transition — {country}",font_size=13,font_color=TEXT))

    # Stacked area — global capacity
    g = df.groupby("year")[["solar_gw","wind_gw","hydro_gw"]].sum().reset_index()
    fig_area = go.Figure()
    for col,name,color in [("hydro_gw","Hydro","#58a6ff"),
                             ("wind_gw","Wind","#3fb950"),
                             ("solar_gw","Solar","#f5a623")]:
        if col in g.columns:
            fig_area.add_trace(go.Scatter(x=g["year"],y=g[col],name=name,
                fill="tonexty",line=dict(color=color,width=1.5),
                hovertemplate=f"{name}: %{{y:,.0f}}<extra></extra>"))
    fig_area.update_layout(paper_bgcolor=CARD,plot_bgcolor=CARD,
        font=dict(color=TEXT,size=11),height=260,
        margin=dict(l=60,r=20,t=40,b=40),
        xaxis=dict(gridcolor=BORDER,linecolor=BORDER),
        yaxis=dict(gridcolor=BORDER,linecolor=BORDER,title="Capacity (focus countries)"),
        hovermode="x unified",hoverlabel=dict(bgcolor=CARD,font_color=TEXT),
        legend=dict(orientation="h",y=1.08,bgcolor="rgba(0,0,0,0)"),
        title=dict(text="Renewable Capacity Growth by Technology",font_size=13,font_color=TEXT))
    return fig_bar, fig_trend, fig_area
