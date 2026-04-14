"""
dashboard_dash/ui.py
---------------------
Dark-themed wrappers for Dash core components.
Dash injects inline styles on sliders/dropdowns that beat CSS classes,
so we must pass style dicts directly into the component props.
"""
from dash import dcc

MUTED  = "#8b949e"
CARD   = "#21262d"
BORDER = "#30363d"
TEXT   = "#e6edf3"
ACCENT = "#6e40c9"


def dark_slider(id, min, max, value, marks=None, step=1,
                range_slider=False, **kwargs):
    """
    A dcc.Slider / dcc.RangeSlider with forced dark mark label styles.
    marks: dict of {value: label_string} — we wrap each in a styled span.
    """
    styled_marks = None
    if marks:
        styled_marks = {
            k: {"label": str(v), "style": {"color": MUTED, "fontSize": "10px"}}
            for k, v in marks.items()
        }

    common = dict(
        id=id, min=min, max=max, step=step,
        marks=styled_marks,
        tooltip={"placement": "bottom", "always_visible": False},
        **kwargs
    )

    if range_slider:
        return dcc.RangeSlider(value=value, **common)
    else:
        return dcc.Slider(value=value, **common)


def dark_dropdown(id, options, value, clearable=False, **kwargs):
    """dcc.Dropdown with dark background + white text via style prop."""
    return dcc.Dropdown(
        id=id,
        options=options,
        value=value,
        clearable=clearable,
        style={
            "backgroundColor": CARD,
            "color":           TEXT,
            "borderColor":     BORDER,
        },
        className="dark-dropdown",
        **kwargs
    )
