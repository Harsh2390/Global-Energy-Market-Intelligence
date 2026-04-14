"""
dashboard_dash/app.py  — Dark theme edition
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import dash
import dash_bootstrap_components as dbc

from dashboard_dash.layout import create_layout

app = dash.Dash(
    __name__,
    external_stylesheets=[
        dbc.themes.DARKLY,          # dark Bootstrap base
        dbc.icons.BOOTSTRAP,
    ],
    suppress_callback_exceptions=True,
    meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}],
)
server = app.server

app.layout = create_layout()

# ── Import all page modules NOW so their @callback decorators
#    register before the app starts serving requests.
#    Without this, callbacks only register on first page visit
#    and the initial render fires before registration → empty charts.
import dashboard_dash.callbacks                          # noqa: F401 routing
import dashboard_dash.components.page_prices             # noqa: F401
import dashboard_dash.components.page_opec               # noqa: F401
import dashboard_dash.components.page_renewables         # noqa: F401
import dashboard_dash.components.page_emissions          # noqa: F401
import dashboard_dash.components.page_forecast           # noqa: F401

if __name__ == "__main__":
    app.run(debug=True, port=8050)
