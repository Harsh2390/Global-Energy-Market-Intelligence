"""
dashboard_dash/chart_helpers.py
--------------------------------
Plotly helper utilities.

add_vline is broken with annotation_text on date axes in plotly >= 5.13
when the axis uses string dates. Use add_event_lines() instead which
draws shapes + annotations separately — fully compatible.
"""

import plotly.graph_objects as go


def add_event_lines(fig: go.Figure, events_df, color_map: dict,
                    y_ref: str = "paper") -> go.Figure:
    """
    Draw vertical event marker lines + rotated labels on a date-axis figure.
    Replaces add_vline(annotation_text=...) which is broken in plotly >= 5.13.

    Args:
        fig:        Plotly Figure to modify in place
        events_df:  DataFrame with columns [date, event_name, event_type]
        color_map:  Dict mapping event_type → hex color
        y_ref:      'paper' for full-height lines
    """
    for _, row in events_df.iterrows():
        x_str = str(row["date"])[:10]
        color = color_map.get(row["event_type"], "#8b949e")
        label = str(row["event_name"])[:22]

        # Vertical line via shape
        fig.add_shape(
            type="line",
            x0=x_str, x1=x_str,
            y0=0, y1=1,
            xref="x", yref=y_ref,
            line=dict(color=color, width=1.2, dash="dash"),
        )
        # Label via annotation (no arithmetic needed)
        fig.add_annotation(
            x=x_str, y=0.98,
            xref="x", yref=y_ref,
            text=label,
            showarrow=False,
            textangle=-90,
            font=dict(size=8, color=color),
            xanchor="right",
            yanchor="top",
        )
    return fig


def add_forecast_cutoff(fig: go.Figure, cutoff_str: str,
                        color: str = "#8b949e") -> go.Figure:
    """
    Draw a vertical dotted line + 'Forecast →' label at the forecast start date.
    Uses add_shape + add_annotation to avoid the plotly add_vline bug.
    """
    fig.add_shape(
        type="line",
        x0=cutoff_str, x1=cutoff_str,
        y0=0, y1=1,
        xref="x", yref="paper",
        line=dict(color=color, width=1.5, dash="dot"),
    )
    fig.add_annotation(
        x=cutoff_str, y=0.98,
        xref="x", yref="paper",
        text="Forecast →",
        showarrow=False,
        font=dict(size=10, color=color),
        xanchor="left",
        yanchor="top",
    )
    return fig
