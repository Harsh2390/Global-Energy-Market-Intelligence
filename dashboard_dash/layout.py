"""
dashboard_dash/layout.py
-------------------------
Top-level app layout: navbar + page container.
"""
import dash_bootstrap_components as dbc
from dash import dcc, html

PAGES = [
    ("/",            "🛢️  Oil Prices"),
    ("/opec",        "🏭  OPEC Intel"),
    ("/renewables",  "🌱  Renewables"),
    ("/emissions",   "🌍  CO₂ Intensity"),
    ("/forecast",    "📈  Forecast"),
]

def create_layout() -> html.Div:
    navbar = dbc.NavbarSimple(
        brand=html.Span([
            html.Span("⚡", style={"marginRight": "8px"}),
            "Global Energy Intelligence",
        ]),
        brand_href="/",
        brand_style={"fontWeight": "600", "fontSize": "16px"},
        children=[
            dbc.NavItem(dbc.NavLink(label, href=path, active="exact"))
            for path, label in PAGES
        ],
        color="dark", dark=True, sticky="top",
        className="mb-0",
    )

    return html.Div([
        dcc.Location(id="url"),
        navbar,
        html.Div(id="page-content", style={"padding": "24px", "maxWidth": "1400px", "margin": "0 auto"}),
    ])
