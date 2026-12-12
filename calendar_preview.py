from datetime import datetime, time, timedelta
from html import escape
from zoneinfo import ZoneInfo

from calendar_plan import get_exam_key, get_saved_session_for_date
from exam_dates import DEFAULT_TIME_ZONE


START_HOUR = 0
END_HOUR = 24
HOUR_HEIGHT = 48
HEADER_HEIGHT = 58
VIEWPORT_HEIGHT = 650
INITIAL_SCROLL_HOUR = 8


def get_google_preview_events(event, time_zone):
    # Convert Google events to the planner timezone and split them by day
    if event["all_day"]:
        event_date = event["start"]
        while event_date < event["end"]:
            yield {
                "date": event_date,
                "start": time.min,
                "end": None,
                "all_day": True,
            }
            event_date += timedelta(days=1)
        return

    zone = ZoneInfo(time_zone)
    event_start = event["start"].astimezone(zone)
    event_end = event["end"].astimezone(zone)
    event_date = event_start.date()
    while event_date <= event_end.date():
        segment_start = event_start.time().replace(tzinfo=None) if (
            event_date == event_start.date()
        ) else time.min
        ends_at_day_boundary = event_date < event_end.date()
        segment_end = time.min if ends_at_day_boundary else (
            event_end.time().replace(tzinfo=None)
        )
        start_minutes = segment_start.hour * 60 + segment_start.minute
        end_minutes = 24 * 60 if ends_at_day_boundary else (
            segment_end.hour * 60 + segment_end.minute
        )
        if end_minutes > start_minutes:
            yield {
                "date": event_date,
                "start": segment_start,
                "end": segment_end,
                "ends_at_day_boundary": ends_at_day_boundary,
            }
        event_date += timedelta(days=1)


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
            "date": monday, "start": time(13), "end": time(14, 30),
            "title": "Database systems class", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=1), "start": time(9), "end": time(10),
            "title": "Statistics lecture", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=1), "start": time(14), "end": time(15, 30),
            "title": "COSC 329 class", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=2), "start": time(9), "end": time(10, 30),
            "title": "Software engineering class", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=2), "start": time(12), "end": time(13),
            "title": "Lunch", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=3), "start": time(11), "end": time(12, 30),
            "title": "Algorithms lab", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=3), "start": time(15), "end": time(16),
            "title": "Study group", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=4), "start": time(11), "end": time(12),
            "title": "Office hours", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=4), "start": time(16), "end": time(18),
            "title": "Work shift", "kind": "sample"
        },
        {
            "date": monday + timedelta(days=5), "start": time(11), "end": time(12),
            "title": "Gym", "kind": "sample"
        }
    ]


def build_calendar_events(
    exams, proposal, reference_date, include_samples=True, google_events=None,
    time_zone=DEFAULT_TIME_ZONE,
):
    # Combine calendar events, saved exams, and the current proposal
    events = get_sample_events(reference_date) if include_samples else []
    google_events = google_events or []
    google_event_ids = {event["id"] for event in google_events}
    google_event_keys = {
        (event.get("calendar_id"), event["id"]) for event in google_events
    }
    for event in google_events:
        meta = "Google Calendar · All day" if event["all_day"] else (
            "Google Calendar"
        )
        if event.get("calendar_name"):
            meta = f"{event['calendar_name']} · " + (
                "All day" if event["all_day"] else "Google Calendar"
            )
        for preview_event in get_google_preview_events(event, time_zone):
            events.append({
                **preview_event,
                "title": event["title"],
                "meta": meta,
                "kind": "google",
                "busy": event.get("busy", True),
                "source_id": event["id"],
                "source_calendar_id": event.get("calendar_id"),
            })
    for exam in exams:
        saved_exam = exam.get("exam_calendar_event")
        source_exam = exam.get("source_calendar_event")
        linked_event_id = (
            (saved_exam or {}).get("event_id")
            or (source_exam or {}).get("event_id")
        )
        linked_calendar_id = (
            (saved_exam or {}).get("calendar_id")
            or (source_exam or {}).get("calendar_id")
        )
        linked_event_is_visible = (
            (linked_calendar_id, linked_event_id) in google_event_keys
            if linked_calendar_id
            else linked_event_id in google_event_ids
        )
        if linked_event_is_visible:
            continue
        events.append({
            "date": exam["date"],
            "start": exam["time"],
            "end": None,
            "title": f"{exam['title']} exam",
            "kind": "exam"
        })
    proposal_is_saved = any(
        get_exam_key(exam) == proposal.get("exam_key")
        and (
            get_saved_session_for_date(exam, proposal["date"]) or {}
        ).get("event_id") in google_event_ids
        for exam in exams
    ) if proposal is not None else False
    if proposal is not None and not proposal_is_saved:
        events.append({
            "date": proposal["date"],
            "start": proposal["start"].time(),
            "end": proposal["end"].time(),
            "title": proposal["action"],
            "meta": f"Selected · {proposal['duration_minutes']} min",
            "drag_key": (
                f"{proposal['date']}|{proposal['exam_title']}|"
                f"{proposal['action']}|{proposal['duration_minutes']}"
            ),
            "kind": "proposal"
        })
    return events


def format_event_time(event):
    if event.get("all_day"):
        return "All day"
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
    if event.get("ends_at_day_boundary"):
        return start, 24 * 60
    end = event["end"].hour * 60 + event["end"].minute
    return start, end


def get_google_interaction_attributes(event, tooltip):
    if event["kind"] != "google" or not event.get("source_id"):
        return ""
    return (
        ' data-selectable-event="true" tabindex="0" role="button"'
        f' data-event-id="{escape(event["source_id"])}"'
        f' data-calendar-id="{escape(event.get("source_calendar_id") or "")}"'
        f' aria-label="{escape(tooltip)}. Select this calendar event."'
    )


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


def build_week_calendar_html(events, reference_date, current_datetime=None):
    # Render an hourly weekly calendar without writing any external events
    current_datetime = current_datetime or datetime.now()
    days = get_week_dates(reference_date)
    header_days = "".join(
        (
            f'<div class="planner-day-heading{" today" if day == reference_date else ""}">'
            f'<strong>{day:%a}</strong><span>{day:%b %d}</span></div>'
        )
        for day in days
    )
    all_day_events = [
        event for event in events
        if event.get("all_day") and event["date"] in days
    ]
    all_day_counts = [
        sum(event["date"] == day for event in all_day_events) for day in days
    ]
    all_day_height = max(34, max(all_day_counts, default=0) * 28 + 4)
    all_day_cells = []
    for day in days:
        blocks = []
        for event in all_day_events:
            if event["date"] != day:
                continue
            tooltip = f'All day — {event["title"]}'
            if event.get("meta"):
                tooltip += f' — {event["meta"]}'
            interaction_attributes = get_google_interaction_attributes(
                event, tooltip
            )
            blocks.append(
                f'<div class="planner-all-day-event {escape(event["kind"])}" '
                f'title="{escape(tooltip)}" data-day-index="{days.index(day)}" '
                'data-start-minutes="0" data-end-minutes="1440" '
                f'data-busy="{str(event.get("busy", True)).lower()}"'
                f'{interaction_attributes}>'
                f'{escape(event["title"])}</div>'
            )
        all_day_cells.append(
            f'<div class="planner-all-day-cell">{"".join(blocks)}</div>'
        )
    total_header_height = HEADER_HEIGHT + all_day_height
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
        if event.get("all_day") or event["date"] not in days:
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
        if item["height"] < 44:
            size_class = " tiny"
        elif item["height"] < 70:
            size_class = " compact"
        elif item["height"] < 94:
            size_class = " medium"
        else:
            size_class = ""
        day_width = 100 / 7
        lane_width = day_width / item["lane_count"]
        left = item["day_index"] * day_width + item["lane"] * lane_width
        width = lane_width
        meta = event.get("meta", "")
        tooltip = f'{format_event_time(event)} — {event["title"]}'
        if meta:
            tooltip += f' — {meta}'
        interaction_attributes = ""
        if event["kind"] == "proposal":
            interaction_attributes = (
                ' data-draggable="true" tabindex="0" role="button"'
                f' data-duration-minutes="{item["end_minutes"] - item["start_minutes"]}"'
                f' data-day-left="{item["day_index"] * day_width:.6f}"'
                f' data-day-width="{day_width:.6f}"'
                f' aria-label="{escape(tooltip)}. Drag vertically or use arrow keys '
                'to change the preview time."'
            )
        elif event["kind"] == "google" and event.get("source_id"):
            interaction_attributes = get_google_interaction_attributes(
                event, tooltip
            )
        event_blocks.append(
            f'<div class="planner-event {escape(event["kind"])}{size_class}" '
            f'title="{escape(tooltip)}" '
            f'data-day-index="{item["day_index"]}" '
            f'data-start-minutes="{item["start_minutes"]}" '
            f'data-end-minutes="{item["end_minutes"]}" '
            f'data-busy="{str(event.get("busy", True)).lower()}"'
            f'{interaction_attributes} '
            f'style="top:{item["top"]:.2f}px;height:{item["height"]:.2f}px;'
            f'left:calc({left:.6f}% + 3px);width:calc({width:.6f}% - 6px)">'
            f'<div class="planner-title">{escape(event["title"])}</div>'
            f'<div class="planner-time">{escape(format_event_time(event))}</div>'
            f'{f"<div class=\"planner-meta\">{escape(meta)}</div>" if meta else ""}'
            '</div>'
        )
    current_time_marker = ""
    if current_datetime.date() in days:
        current_minutes = current_datetime.hour * 60 + current_datetime.minute
        marker_top = (
            (current_minutes - START_HOUR * 60) / total_minutes * calendar_height
        )
        marker_day = days.index(current_datetime.date())
        marker_left = marker_day * 100 / 7
        marker_width = 100 / 7
        marker_label = current_datetime.strftime("%I:%M %p").lstrip("0")
        current_time_marker = (
            f'<div class="planner-now-line" title="Current time: {marker_label}" '
            f'style="top:{marker_top:.2f}px;left:{marker_left:.6f}%;'
            f'width:{marker_width:.6f}%">'
            f'<span>{marker_label}</span></div>'
        )
    proposal_event = next(
        (item for item in visible_events if item["event"]["kind"] == "proposal"),
        None,
    )
    if proposal_event is None:
        initial_scroll = (
            (INITIAL_SCROLL_HOUR - START_HOUR) * HOUR_HEIGHT - 12
        )
    else:
        # Keep three hours above the selected study block for useful context.
        context_minutes = 3 * 60
        initial_scroll = (
            proposal_event["start_minutes"] - START_HOUR * 60 - context_minutes
        ) / 60 * HOUR_HEIGHT
    max_scroll = total_header_height + calendar_height - VIEWPORT_HEIGHT
    initial_scroll = round(max(0, min(initial_scroll, max_scroll)))
    return f"""
    <style>
        .planner-calendar-scroll {{
            height: {VIEWPORT_HEIGHT}px;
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
            height: {total_header_height}px;
            background: #F8FAFC;
        }}
        .planner-day-header-grid {{
            display: grid;
            grid-template-columns: 58px repeat(7, minmax(0, 1fr));
            height: {HEADER_HEIGHT}px;
            border-bottom: 1px solid #CBD5E1;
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
        .planner-all-day-grid {{
            display: grid;
            grid-template-columns: 58px repeat(7, minmax(0, 1fr));
            min-height: {all_day_height}px;
            border-bottom: 1px solid #CBD5E1;
            background: #FFFFFF;
        }}
        .planner-all-day-label {{
            padding: 8px 5px;
            border-right: 1px solid #CBD5E1;
            color: #64748B;
            font-size: 0.7rem;
            text-align: right;
        }}
        .planner-all-day-cell {{
            min-width: 0;
            padding: 2px 3px;
            border-right: 1px solid #E2E8F0;
        }}
        .planner-all-day-event {{
            box-sizing: border-box;
            height: 24px;
            margin-bottom: 2px;
            padding: 3px 5px;
            border-left: 4px solid #64748B;
            border-radius: 4px;
            background: #F1F5F9;
            color: #172B3A;
            cursor: pointer;
            font-size: 0.72rem;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .planner-all-day-event:hover {{ background: #E2E8F0; }}
        .planner-all-day-event:focus-visible {{
            outline: 3px solid rgba(37, 99, 235, 0.3);
            outline-offset: 1px;
        }}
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
        .planner-event.google[data-selectable-event="true"] {{ cursor: pointer; }}
        .planner-event.google[data-selectable-event="true"]:hover {{
            background: #E2E8F0;
        }}
        .planner-event.google[data-selectable-event="true"]:focus-visible {{
            outline: 3px solid rgba(37, 99, 235, 0.3);
            outline-offset: 2px;
        }}
        .planner-event.proposal {{
            border: 2px dashed #0F766E;
            background: #ECFDF5;
            cursor: grab;
            touch-action: none;
            user-select: none;
        }}
        .planner-event.proposal.dragging {{ cursor: grabbing; opacity: 0.88; }}
        .planner-event.proposal:focus-visible {{
            outline: 3px solid rgba(15, 118, 110, 0.35);
            outline-offset: 2px;
        }}
        .planner-now-line {{
            position: absolute;
            z-index: 4;
            border-top: 2px solid #DC2626;
            pointer-events: none;
        }}
        .planner-now-line::before {{
            position: absolute;
            top: -5px;
            left: -4px;
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #DC2626;
            content: "";
        }}
        .planner-now-line span {{
            position: absolute;
            top: -18px;
            left: 5px;
            padding: 1px 3px;
            border-radius: 3px;
            background: #FFFFFF;
            color: #B91C1C;
            font-size: 0.75rem;
            font-weight: 700;
            white-space: nowrap;
        }}
        .planner-time {{
            margin-top: 2px;
            color: #475569;
            font-size: 0.72rem;
            font-weight: 600;
            line-height: 1.15;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .planner-title {{
            display: -webkit-box;
            font-size: 0.8rem;
            font-weight: 600;
            line-height: 1.15;
            overflow: hidden;
            -webkit-box-orient: vertical;
            -webkit-line-clamp: 2;
        }}
        .planner-meta {{
            margin-top: 3px;
            color: #64748B;
            font-size: 0.72rem;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .planner-event.compact .planner-title {{
            display: block;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .planner-event.tiny .planner-title {{
            display: block;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .planner-event.compact .planner-meta,
        .planner-event.medium .planner-meta,
        .planner-event.tiny .planner-time,
        .planner-event.tiny .planner-meta {{ display: none; }}
    </style>
    <div class="planner-calendar-scroll" id="planner-calendar-viewport"
         tabindex="0" aria-label="Hourly calendar from midnight to midnight">
        <div class="planner-calendar">
            <div class="planner-calendar-header">
                <div class="planner-day-header-grid">
                    <div class="planner-time-heading"></div>{header_days}
                </div>
                <div class="planner-all-day-grid">
                    <div class="planner-all-day-label">All day</div>
                    {"".join(all_day_cells)}
                </div>
            </div>
            <div class="planner-calendar-body">
                <div class="planner-time-axis">{hour_labels}</div>
                <div class="planner-days-area">
                    {hour_lines}
                    <div class="planner-day-columns">{day_columns}</div>
                    {current_time_marker}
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

        const proposal = document.querySelector(
            '.planner-event.proposal[data-draggable="true"]'
        );
        document.querySelectorAll(
            '[data-selectable-event="true"]'
        ).forEach(event => {{
            function selectEvent() {{
                window.plannerSelectEvent({{
                    id: event.dataset.eventId,
                    calendar_id: event.dataset.calendarId,
                }});
            }}
            event.addEventListener('click', selectEvent);
            event.addEventListener('keydown', keyEvent => {{
                if (!['Enter', ' '].includes(keyEvent.key)) return;
                keyEvent.preventDefault();
                selectEvent();
            }});
        }});
        if (proposal) {{
            const snapMinutes = 15;
            const dayStart = {START_HOUR * 60};
            const dayEnd = {END_HOUR * 60};
            const pixelsPerMinute = {HOUR_HEIGHT} / 60;
            const duration = Number(proposal.dataset.durationMinutes);
            let dragOriginY = null;
            let dragOriginStart = null;

            function clampStart(minutes) {{
                return Math.max(dayStart, Math.min(minutes, dayEnd - duration));
            }}

            function isAvailable(start) {{
                const end = start + duration;
                return Array.from(document.querySelectorAll(
                    '.planner-event, .planner-all-day-event'
                ))
                    .filter(event => event !== proposal)
                    .filter(event => event.dataset.busy !== 'false')
                    .filter(event => event.dataset.dayIndex === proposal.dataset.dayIndex)
                    .every(event => (
                        end <= Number(event.dataset.startMinutes)
                        || start >= Number(event.dataset.endMinutes)
                    ));
            }}

            function nearestAvailable(minutes) {{
                const start = clampStart(
                    Math.round(minutes / snapMinutes) * snapMinutes
                );
                for (let offset = 0; offset <= dayEnd - dayStart; offset += snapMinutes) {{
                    for (const candidate of [start - offset, start + offset]) {{
                        const bounded = clampStart(candidate);
                        if (bounded === candidate && isAvailable(candidate)) {{
                            return candidate;
                        }}
                    }}
                }}
                return start;
            }}

            function formatTime(totalMinutes) {{
                const hour = Math.floor(totalMinutes / 60) % 24;
                const minute = totalMinutes % 60;
                const suffix = hour >= 12 ? 'PM' : 'AM';
                const displayHour = hour % 12 || 12;
                return `${{displayHour}}${{minute ? `:${{String(minute).padStart(2, '0')}}` : ''}} ${{suffix}}`;
            }}

            function formatRange(start, end) {{
                const startText = formatTime(start);
                const endText = formatTime(end);
                if (startText.slice(-2) === endText.slice(-2)) {{
                    return `${{startText.slice(0, -3)}}–${{endText}}`;
                }}
                return `${{startText}}–${{endText}}`;
            }}

            function applyStart(minutes) {{
                const start = nearestAvailable(minutes);
                const end = start + duration;
                const timeText = formatRange(start, end);
                proposal.dataset.startMinutes = String(start);
                proposal.dataset.endMinutes = String(end);
                proposal.style.top = `${{(start - dayStart) * pixelsPerMinute}}px`;
                proposal.style.left = `calc(${{proposal.dataset.dayLeft}}% + 3px)`;
                proposal.style.width = `calc(${{proposal.dataset.dayWidth}}% - 6px)`;
                proposal.querySelector('.planner-time').textContent = timeText;
                proposal.title = `${{timeText}} — ${{proposal.querySelector('.planner-title').textContent}}`;
                proposal.setAttribute(
                    'aria-label',
                    `${{proposal.title}}. Drag vertically or use arrow keys to change the preview time.`
                );
            }}

            proposal.addEventListener('pointerdown', event => {{
                if (event.button !== 0) return;
                dragOriginY = event.clientY;
                dragOriginStart = Number(proposal.dataset.startMinutes);
                proposal.setPointerCapture(event.pointerId);
                proposal.classList.add('dragging');
            }});
            proposal.addEventListener('pointermove', event => {{
                if (dragOriginY === null) return;
                const minuteChange = (event.clientY - dragOriginY) / pixelsPerMinute;
                applyStart(dragOriginStart + minuteChange);
            }});
            function finishDrag() {{
                if (dragOriginY === null) return;
                applyStart(Number(proposal.dataset.startMinutes));
                window.plannerSelectStart(
                    Number(proposal.dataset.startMinutes)
                );
                dragOriginY = null;
                dragOriginStart = null;
                proposal.classList.remove('dragging');
            }}
            proposal.addEventListener('pointerup', finishDrag);
            proposal.addEventListener('pointercancel', finishDrag);
            proposal.addEventListener('keydown', event => {{
                if (!['ArrowUp', 'ArrowDown'].includes(event.key)) return;
                event.preventDefault();
                const change = event.key === 'ArrowUp' ? -snapMinutes : snapMinutes;
                applyStart(Number(proposal.dataset.startMinutes) + change);
                window.plannerSelectStart(
                    Number(proposal.dataset.startMinutes)
                );
            }});
        }}
    </script>
    """
