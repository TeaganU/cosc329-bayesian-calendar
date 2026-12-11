from pathlib import Path

import streamlit.components.v1 as components


_week_calendar = components.declare_component(
    "week_calendar",
    path=str(Path(__file__).with_name("week_calendar_component")),
)


def render_week_calendar(calendar_html, key):
    """Render the calendar and return a drag or event-selection message."""
    return _week_calendar(calendar_html=calendar_html, key=key, default=None)
