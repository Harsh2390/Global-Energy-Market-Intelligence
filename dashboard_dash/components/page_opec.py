import sys
from pathlib import Path
import plotly.express as px
import plotly.graph_objects as go
from dash import Input, Output, callback, dcc, html
from plotly.subplots import make_subplots
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import dash_bootstrap_components as dbc
from dashboard_dash.data_loader import load_opec_production, load_price_series
from dashboard_dash import ui

DARK="#0d1117"; CARD="#161b22"; BORDER="#30363d"; TEXT="#e6edf3"; MUTED="#8b949e"

def _kpi(title, value, sub=""):
    return dbc.Card(dbc.CardBody([
        html.P(title, style={"fontSize":"10px","textTransform":"uppercase","color":MUTED,"marginBottom":"4px"}),
        html.H4(value, style={"fontWeight":"700","color":TEXT,"marginBottom":"2px"}),
        html.P(sub, style={"fontSize":"10px","color":MUTED,"marginBottom":"0"}),
    ]), className="h-100")

def layout():
    df = load_opec_production()
    latest_month = df["month"].max()
    latest = df[df["month"]==latest_month]
    total = latest["production"].sum()
    comp  = df[df["compliance"].notna()]["compliance"].mean()
    top   = latest.nlargest(1,"production")["country"].values[0] if len(latest) else "N/A"
    ymin  = int(df["month"].dt.year.min())
    ymax  = int(df["month"].dt.year.max())
    return html.Div([
        dbc.Row([
            dbc.Col(_kpi("OPEC Total Output", f"{total:,.0f}", "thousand bbl/day"), width=3),
            dbc.Col(_kpi("Avg Compliance", f"{comp*100:.1f}%" if comp else "N/A", "where quota set"), width=3),
            dbc.Col(_kpi("Data Period", f"{ymin}–{ymax}", "monthly EIA"), width=3),
            dbc.Col(_kpi("Top Producer", top, f"as of {latest_month.strftime('%b %Y')}"), width=3),
        ], className="mb-4 g-3"),
        dbc.Row([dbc.Col([
            html.Label("Year range", style={"color":MUTED,"fontSize":"11px"}),
            ui.dark_slider("opec-year-range", min=ymin, max=ymax,
                value=[ymax-10, ymax],
                marks={y:str(y) for y in range(ymin,ymax+1,2)},
                range_slider=True),
        ])], className="mb-3"),
        dbc.Row([
            dbc.Col(dcc.Graph(id="opec-stacked-bar",    config={"displayModeBar":False}), width=8),
            dbc.Col(dcc.Graph(id="opec-compliance-heat",config={"displayModeBar":False}), width=4),
        ]),
        dbc.Row([dbc.Col(dcc.Graph(id="opec-vs-price", config={"displayModeBar":False}))]),
    ], style={"backgroundColor":DARK,"minHeight":"100vh","padding":"8px"})

@callback(
    Output("opec-stacked-bar","figure"),
    Output("opec-compliance-heat","figure"),
    Output("opec-vs-price","figure"),
    Input("opec-year-range","value"))
def update_opec(yr):
    df = load_opec_production()
    df = df[(df["month"].dt.year>=yr[0])&(df["month"].dt.year<=yr[1])].copy()
    colors = px.colors.qualitative.Bold
    countries = sorted(df["country"].unique())
    cmap = {c:colors[i%len(colors)] for i,c in enumerate(countries)}

    # Stacked bar
    fig_bar = go.Figure()
    for c in countries:
        s = df[df["country"]==c]
        fig_bar.add_trace(go.Bar(x=s["month"],y=s["production"],name=c,
            marker_color=cmap[c],
            hovertemplate=f"{c}: %{{y:,.0f}} tbpd<extra></extra>"))
    fig_bar.update_layout(barmode="stack",paper_bgcolor=CARD,plot_bgcolor=CARD,
        font=dict(color=TEXT,size=10),height=380,
        margin=dict(l=60,r=10,t=40,b=40),
        xaxis=dict(gridcolor=BORDER,linecolor=BORDER),
        yaxis=dict(gridcolor=BORDER,linecolor=BORDER,title="Production (tbpd)"),
        legend=dict(font_size=9,bgcolor="rgba(0,0,0,0)"),
        hovermode="x unified",hoverlabel=dict(bgcolor=CARD,font_color=TEXT),
        title=dict(text="OPEC Production by Member",font_size=13,font_color=TEXT))

    # Compliance heatmap
    heat = (df[df["compliance"].notna()]
        .assign(year=lambda x:x["month"].dt.year)
        .groupby(["country","year"])["compliance"].mean().reset_index()
        .pivot(index="country",columns="year",values="compliance"))
    fig_heat = go.Figure(go.Heatmap(
        z=heat.values, x=[str(c) for c in heat.columns],
        y=heat.index.tolist(),
        colorscale=[[0,"#ff6b6b"],[0.8,"#21262d"],[1,"#3fb950"]],
        zmin=0.7,zmax=1.2,
        colorbar=dict(title="",thickness=10,tickfont=dict(color=TEXT)),
        hovertemplate="Country: %{y}<br>Year: %{x}<br>Compliance: %{z:.2f}<extra></extra>"))
    fig_heat.update_layout(paper_bgcolor=CARD,plot_bgcolor=CARD,
        font=dict(color=TEXT,size=9),height=380,
        margin=dict(l=10,r=10,t=40,b=40),
        xaxis=dict(tickangle=-45,gridcolor=BORDER,linecolor=BORDER),
        yaxis=dict(gridcolor=BORDER,linecolor=BORDER),
        title=dict(text="Quota Compliance",font_size=13,font_color=TEXT))

    # Dual axis: OPEC total vs WTI
    total_m = df.groupby("month")["production"].sum().reset_index()
    price = load_price_series()[["date","wti_spot"]].rename(columns={"date":"month"})
    merged = total_m.merge(price,on="month",how="left")
    fig_dual = make_subplots(specs=[[{"secondary_y":True}]])
    fig_dual.add_trace(go.Scatter(x=merged["month"],y=merged["production"],
        name="OPEC Total",line=dict(color="#58a6ff",width=2),
        hovertemplate="Production: %{y:,.0f} tbpd<extra></extra>"),secondary_y=False)
    fig_dual.add_trace(go.Scatter(x=merged["month"],y=merged["wti_spot"],
        name="WTI Price",line=dict(color="#f5a623",width=1.5),
        hovertemplate="WTI: $%{y:.2f}<extra></extra>"),secondary_y=True)
    fig_dual.update_layout(paper_bgcolor=CARD,plot_bgcolor=CARD,
        font=dict(color=TEXT,size=11),height=280,
        margin=dict(l=60,r=60,t=40,b=40),hovermode="x unified",
        hoverlabel=dict(bgcolor=CARD,font_color=TEXT),
        legend=dict(orientation="h",y=1.08,bgcolor="rgba(0,0,0,0)"),
        title=dict(text="OPEC Total Production vs WTI Price",font_size=13,font_color=TEXT))
    fig_dual.update_xaxes(gridcolor=BORDER,linecolor=BORDER)
    fig_dual.update_yaxes(title_text="Production (tbpd)",gridcolor=BORDER,linecolor=BORDER,secondary_y=False)
    fig_dual.update_yaxes(title_text="WTI ($/bbl)",gridcolor=BORDER,linecolor=BORDER,secondary_y=True)
    return fig_bar, fig_heat, fig_dual
