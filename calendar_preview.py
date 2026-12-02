from datetime import datetime, time, timedelta
from html import escape


START_HOUR = 0
END_HOUR = 24
HOUR_HEIGHT = 48
SIMULATED_STUDY_START = time(15)
HEADER_HEIGHT = 58
INITIAL_SCROLL_HOUR = 8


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
            "title": "Algorithms class", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=1), "start": time(14), "end": time(15, 30),
            "title": "COSC 329 class", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=2), "start": time(12), "end": time(13),
            "title": "Lunch", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=4), "start": time(16), "end": time(18),
            "title": "Work shift", "kind": "sample"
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
        start = datetime.combine(proposal["date"], SIMULATED_STUDY_START)
        end = start + timedelta(minutes=proposal["duration_minutes"])
        events.append({
            "date": proposal["date"],
            "start": start.time(),
            "end": end.time(),
            "title": proposal["action"],
            "meta": f"Simulated · {proposal['duration_minutes']} min",
            "kind": "proposal"
        })
    return events


def format_event_time(event):
    start = event["start"]
    if event["end"] is None:
        return start.strftime("%I:%M %p" if start.minute else "%I %p").lstrip("0")
    end = event["end"]
    start_text = start.strftime("%I:%M" if start.minute else "%I").lstrip("0")
    end_text = end.strftime("%I:%M %p" if end.minute else "%I %p").lstrip("0")
    if start.strftime("%p") != end.strftime("%p"):
        start_text += f" {start:%p}"
    return f"{start_text}–{end_text}"


def get_event_minutes(event):
    start = event["start"].hour * 60 + event["start"].minute
    if event["end"] is None:
        return start, start + 60
    end = event["end"].hour * 60 + event["end"].minute
    return start, end


def format_hour_label(hour):
    return time(hour % 24).strftime("%I %p").lstrip("0")


def assign_event_lanes(events):
    # Place overlapping events in separate lanes within the same day
    def assign_group(group):
        lane_ends = []
        for event in group:
            lane = next(
                (
                    index for index, lane_end in enumerate(lane_ends)
                    if event["start_minutes"] >= lane_end
                ),
                None,
            )
            if lane is None:
                lane = len(lane_ends)
                lane_ends.append(event["end_minutes"])
            else:
                lane_ends[lane] = event["end_minutes"]
            event["lane"] = lane
        for event in group:
            event["lane_count"] = len(lane_ends)

    group = []
    group_end = 0
    for event in sorted(
        events,
        key=lambda item: (item["start_minutes"], item["end_minutes"]),
    ):
        if group and event["start_minutes"] >= group_end:
            assign_group(group)
            group = []
            group_end = 0
        group.append(event)
        group_end = max(group_end, event["end_minutes"])
    if group:
        assign_group(group)


def build_week_calendar_html(events, reference_date):
    # Render an hourly weekly calendar without writing any external events
    days = get_week_dates(reference_date)
    header_days = "".join(
        (
            f'<div class="planner-day-heading{" today" if day == reference_date else ""}">'
            f'<strong>{day:%a}</strong><span>{day:%b %d}</span></div>'
        )
        for day in days
    )
    total_minutes = (END_HOUR - START_HOUR) * 60
    calendar_height = (END_HOUR - START_HOUR) * HOUR_HEIGHT
    hour_labels = "".join(
        (
            f'<div class="planner-hour-label" style="top:{offset * HOUR_HEIGHT}px">'
            f'{format_hour_label(START_HOUR + offset)}</div>'
        )
        for offset in range(END_HOUR - START_HOUR + 1)
    )
    hour_lines = "".join(
        f'<div class="planner-hour-line" style="top:{offset * HOUR_HEIGHT}px"></div>'
        for offset in range(END_HOUR - START_HOUR + 1)
    )
    day_columns = "".join(
        f'<div class="planner-day-column{" today" if day == reference_date else ""}"></div>'
        for day in days
    )
    visible_events = []
    for event in events:
        if event["date"] not in days:
            continue
        start_minutes, end_minutes = get_event_minutes(event)
        preview_start = START_HOUR * 60
        preview_end = END_HOUR * 60
        if end_minutes <= preview_start or start_minutes >= preview_end:
            continue
        visible_start = max(start_minutes, preview_start)
        visible_end = min(end_minutes, preview_end)
        top = (visible_start - preview_start) / total_minutes * calendar_height
        height = max((visible_end - visible_start) / total_minutes * calendar_height, 32)
        day_index = days.index(event["date"])
        visible_events.append({
            "event": event,
            "day_index": day_index,
            "start_minutes": visible_start,
            "end_minutes": visible_end,
            "top": top,
            "height": height,
        })
    for day_index in range(len(days)):
        assign_event_lanes([
            item for item in visible_events if item["day_index"] == day_index
        ])

    event_blocks = []
    for item in visible_events:
        event = item["event"]
        day_width = 100 / 7
        lane_width = day_width / item["lane_count"]
        left = item["day_index"] * day_width + item["lane"] * lane_width
        width = lane_width
        meta = event.get("meta", "")
        tooltip = f'{format_event_time(event)} — {event["title"]}'
        if meta:
            tooltip += f' — {meta}'
        event_blocks.append(
            f'<div class="planner-event {escape(event["kind"])}" '
            f'title="{escape(tooltip)}" '
            f'style="top:{item["top"]:.2f}px;height:{item["height"]:.2f}px;'
            f'left:calc({left:.6f}% + 3px);width:calc({width:.6f}% - 6px)">'
            f'<div class="planner-time">{escape(format_event_time(event))}</div>'
            f'<div class="planner-title">{escape(event["title"])}</div>'
            f'{f"<div class=\"planner-meta\">{escape(meta)}</div>" if meta else ""}'
            '</div>'
        )
    initial_scroll = max(
        0,
        (INITIAL_SCROLL_HOUR - START_HOUR) * HOUR_HEIGHT - 12,
    )
    return f"""
    <style>
        .planner-calendar-scroll {{
            height: 650px;
            overflow: auto;
            border: 1px solid #CBD5E1;
            border-radius: 10px;
            background: #FFFFFF;
        }}
        .planner-calendar {{
            min-width: 720px;
            background: #FFFFFF;
            font-family: sans-serif;
        }}
        .planner-calendar-header {{
            position: sticky;
            top: 0;
            z-index: 5;
            display: grid;
            grid-template-columns: 58px repeat(7, minmax(0, 1fr));
            height: {HEADER_HEIGHT}px;
            border-bottom: 1px solid #CBD5E1;
            background: #F8FAFC;
        }}
        .planner-time-heading {{ border-right: 1px solid #CBD5E1; }}
        .planner-day-heading {{
            padding: 10px 4px;
            border-right: 1px solid #E2E8F0;
            box-sizing: border-box;
            text-align: center;
            color: #172B3A;
        }}
        .planner-day-heading span {{ display: block; color: #64748B; font-size: 0.85rem; }}
        .planner-day-heading.today {{ background: #ECFDF5; color: #0F766E; }}
        .planner-calendar-body {{
            display: grid;
            grid-template-columns: 58px 1fr;
        }}
        .planner-time-axis {{ position: relative; height: {calendar_height}px; border-right: 1px solid #CBD5E1; }}
        .planner-hour-label {{
            position: absolute;
            right: 7px;
            transform: translateY(-50%);
            color: #64748B;
            font-size: 0.76rem;
            white-space: nowrap;
        }}
        .planner-days-area {{ position: relative; height: {calendar_height}px; }}
        .planner-hour-line {{
            position: absolute;
            left: 0;
            right: 0;
            border-top: 1px solid #E2E8F0;
        }}
        .planner-day-columns {{
            position: absolute;
            inset: 0;
            display: grid;
            grid-template-columns: repeat(7, minmax(0, 1fr));
        }}
        .planner-day-column {{ border-right: 1px solid #E2E8F0; }}
        .planner-day-column.today {{ background: rgba(236, 253, 245, 0.45); }}
        .planner-event {{
            position: absolute;
            z-index: 2;
            box-sizing: border-box;
            padding: 5px 6px;
            border-radius: 6px;
            border-left: 4px solid #64748B;
            background: #F1F5F9;
            color: #172B3A;
            overflow: hidden;
        }}
        .planner-event.exam {{ border-left-color: #DC2626; background: #FEF2F2; }}
        .planner-event.proposal {{
            border: 2px dashed #0F766E;
            background: #ECFDF5;
        }}
        .planner-time {{ font-size: 0.75rem; font-weight: 700; line-height: 1.15; }}
        .planner-time, .planner-title, .planner-meta {{
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .planner-title {{ margin-top: 3px; font-size: 0.8rem; line-height: 1.15; }}
        .planner-meta {{ margin-top: 3px; color: #64748B; font-size: 0.72rem; }}
    </style>
    <div class="planner-calendar-scroll" id="planner-calendar-viewport"
         tabindex="0" aria-label="Hourly calendar from midnight to midnight">
        <div class="planner-calendar">
            <div class="planner-calendar-header">
                <div class="planner-time-heading"></div>{header_days}
            </div>
            <div class="planner-calendar-body">
                <div class="planner-time-axis">{hour_labels}</div>
                <div class="planner-days-area">
                    {hour_lines}
                    <div class="planner-day-columns">{day_columns}</div>
                    {''.join(event_blocks)}
                </div>
            </div>
        </div>
    </div>
    <script>
        requestAnimationFrame(() => {{
            const viewport = document.getElementById("planner-calendar-viewport");
            viewport.scrollTop = {initial_scroll};
        }});
    </script>
    """
