"""
dashboard_dash/callbacks.py
----------------------------
Global page routing callback.
"""
import importlib
from dash import Input, Output, callback

PAGE_MAP = {
    "/":            "dashboard_dash.components.page_prices",
    "/opec":        "dashboard_dash.components.page_opec",
    "/renewables":  "dashboard_dash.components.page_renewables",
    "/emissions":   "dashboard_dash.components.page_emissions",
    "/forecast":    "dashboard_dash.components.page_forecast",
}

@callback(Output("page-content", "children"), Input("url", "pathname"))
def render_page(pathname):
    module_path = PAGE_MAP.get(pathname, PAGE_MAP["/"])
    module = importlib.import_module(module_path)
    return module.layout()
