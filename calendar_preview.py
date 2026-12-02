from datetime import time, timedelta
from html import escape


def get_week_dates(reference_date):
    # Display the Monday-to-Sunday week containing the reference date
    monday = reference_date - timedelta(days=reference_date.weekday())
    return [monday + timedelta(days=offset) for offset in range(7)]


def get_sample_events(reference_date):
    # Provide clearly labelled demonstration events for the calendar preview
    monday = get_week_dates(reference_date)[0]
    return [
        {
            "date": monday, "start": time(10), "end": time(11),
            "title": "Sample: Algorithms lecture", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=1), "start": time(14), "end": time(15, 30),
            "title": "Sample: COSC 329 lecture", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=2), "start": time(12), "end": time(13),
            "title": "Sample: Lunch with a friend", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=4), "start": time(16), "end": time(18),
            "title": "Sample: Work shift", "kind": "sample"
        }
    ]


def build_calendar_events(exams, proposal, reference_date, include_samples=True):
    # Combine sample events, saved exams, and the current unsaved proposal
    events = get_sample_events(reference_date) if include_samples else []
    for exam in exams:
        events.append({
            "date": exam["date"],
            "start": exam["time"],
            "end": None,
            "title": f"{exam['title']} exam",
            "kind": "exam"
        })
    if proposal is not None:
        events.append({
            "date": proposal["date"],
            "start": None,
            "end": None,
            "title": f"{proposal['action']} ({proposal['duration_minutes']} min)",
            "kind": "proposal"
        })
    return events


def format_event_time(event):
    if event["kind"] == "proposal":
        return "Time not chosen"
    start = event["start"].strftime("%I:%M %p").lstrip("0")
    if event["end"] is None:
        return start
    end = event["end"].strftime("%I:%M %p").lstrip("0")
    return f"{start}–{end}"


def build_week_calendar_html(events, reference_date):
    # Render a responsive weekly calendar without writing any external events
    days = get_week_dates(reference_date)
    cards = []
    for day in days:
        day_events = [event for event in events if event["date"] == day]
        event_html = "".join(
            (
                f'<div class="planner-event {escape(event["kind"])}">'
                f'<div class="planner-time">{escape(format_event_time(event))}</div>'
                f'<div class="planner-title">{escape(event["title"])}</div>'
                f'<div class="planner-kind">{escape(event["kind"].capitalize())}</div>'
                "</div>"
            )
            for event in day_events
        )
        if not event_html:
            event_html = '<div class="planner-empty">No events</div>'
        today_class = " today" if day == reference_date else ""
        cards.append(
            f'<section class="planner-day{today_class}">'
            f'<div class="planner-day-name">{day:%A}</div>'
            f'<div class="planner-date">{day:%b %d}</div>'
            f'{event_html}</section>'
        )
    return f"""
    <style>
        .planner-calendar {{
            display: grid;
            grid-template-columns: repeat(7, minmax(0, 1fr));
            gap: 8px;
            padding: 4px 0 12px;
            font-family: sans-serif;
        }}
        .planner-day {{
            min-height: 190px;
            padding: 10px;
            border: 1px solid #CBD5E1;
            border-radius: 10px;
            background: #FFFFFF;
        }}
        .planner-day.today {{ border: 2px solid #0F766E; }}
        .planner-day-name {{ font-weight: 700; color: #172B3A; }}
        .planner-date {{ margin-bottom: 10px; color: #64748B; font-size: 0.9rem; }}
        .planner-event {{
            margin-bottom: 8px;
            padding: 8px;
            border-radius: 7px;
            border-left: 4px solid #64748B;
            background: #F1F5F9;
            color: #172B3A;
        }}
        .planner-event.exam {{ border-left-color: #DC2626; background: #FEF2F2; }}
        .planner-event.proposal {{
            border: 2px dashed #0F766E;
            background: #ECFDF5;
        }}
        .planner-time {{ font-size: 0.78rem; font-weight: 700; }}
        .planner-title {{ margin: 3px 0; font-size: 0.88rem; line-height: 1.2; }}
        .planner-kind {{ font-size: 0.72rem; color: #64748B; text-transform: uppercase; }}
        .planner-empty {{ color: #94A3B8; font-size: 0.8rem; }}
        @media (max-width: 1000px) {{
            .planner-calendar {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }}
        }}
        @media (max-width: 600px) {{
            .planner-calendar {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
    </style>
    <div class="planner-calendar">{''.join(cards)}</div>
    """
