from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# Allow event changes and read the calendar list used for calendar selection.
CALENDAR_SCOPES = (
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.calendarlist.readonly",
)
DEFAULT_EXAM_DURATION_MINUTES = 120


class CalendarAuthenticationError(RuntimeError):
    pass


class CalendarSelectionError(ValueError):
    pass


class CalendarEventError(RuntimeError):
    pass


def _save_token(credentials, token_path):
    token_path.write_text(credentials.to_json(), encoding="utf-8")


def authenticate_google_calendar(
    credentials_path="credentials.json", token_path="token.json"
):
    """Return authorized Google credentials for the planner."""
    credentials_path = Path(credentials_path)
    token_path = Path(token_path)
    credentials = None

    if token_path.exists():
        try:
            credentials = Credentials.from_authorized_user_file(
                token_path, CALENDAR_SCOPES
            )
        except (OSError, ValueError):
            # A damaged local token should be replaced through sign-in.
            credentials = None

    if credentials and credentials.valid:
        return credentials

    if credentials and credentials.expired and credentials.refresh_token:
        try:
            credentials.refresh(Request())
            _save_token(credentials, token_path)
            return credentials
        except RefreshError:
            # Revoked access requires a fresh sign-in.
            token_path.unlink(missing_ok=True)

    if not credentials_path.exists():
        raise CalendarAuthenticationError(
            "Google Calendar is not configured. Add credentials.json from "
            "Google Cloud, then connect again."
        )

    try:
        flow = InstalledAppFlow.from_client_secrets_file(
            credentials_path, CALENDAR_SCOPES
        )
        credentials = flow.run_local_server(port=0)
    except (OSError, ValueError) as error:
        raise CalendarAuthenticationError(
            "Google Calendar sign-in could not start. Check credentials.json."
        ) from error

    _save_token(credentials, token_path)
    return credentials


def build_google_calendar_service(
    credentials_path="credentials.json", token_path="token.json"
):
    """Build the Google Calendar service after authentication."""
    credentials = authenticate_google_calendar(credentials_path, token_path)
    return build(
        "calendar", "v3", credentials=credentials, cache_discovery=False
    )


def list_calendars(service):
    """Return the account calendars with selection safety information."""
    calendars = []
    page_token = None

    while True:
        response = service.calendarList().list(pageToken=page_token).execute()
        for item in response.get("items", []):
            calendars.append({
                "id": item["id"],
                "name": item.get("summary", "Untitled calendar"),
                "primary": item.get("primary", False),
                "writable": item.get("accessRole") in {"owner", "writer"},
                "time_zone": item.get("timeZone"),
            })
        page_token = response.get("nextPageToken")
        if not page_token:
            return calendars


def get_selectable_calendars(calendars):
    """Keep writable secondary calendars available for planner events."""
    return [
        calendar for calendar in calendars
        if calendar["writable"] and not calendar["primary"]
    ]


def select_calendar(calendars, calendar_id):
    """Select a writable secondary calendar by its Google ID."""
    selected = next(
        (calendar for calendar in calendars if calendar["id"] == calendar_id),
        None,
    )
    if selected is None:
        raise CalendarSelectionError("The selected calendar was not found.")
    if selected["primary"]:
        raise CalendarSelectionError(
            "Choose a separate calendar instead of your primary calendar."
        )
    if not selected["writable"]:
        raise CalendarSelectionError("Choose a calendar you can edit.")
    return selected


def _parse_google_event(item, calendar_id=None, calendar_name=None):
    start_data = item["start"]
    end_data = item["end"]
    all_day = "date" in start_data

    if all_day:
        start = date.fromisoformat(start_data["date"])
        end = date.fromisoformat(end_data["date"])
    else:
        start = datetime.fromisoformat(
            start_data["dateTime"].replace("Z", "+00:00")
        )
        end = datetime.fromisoformat(
            end_data["dateTime"].replace("Z", "+00:00")
        )

    return {
        "id": item["id"],
        "title": item.get("summary", "Untitled event"),
        "start": start,
        "end": end,
        "all_day": all_day,
        "busy": item.get("transparency") != "transparent",
        "calendar_id": calendar_id,
        "calendar_name": calendar_name,
        "html_link": item.get("htmlLink"),
    }


def read_calendar_events(
    service, calendar_id, range_start, range_end, calendar_name=None
):
    """Read every event page in the requested display range."""
    events = []
    page_token = None

    while True:
        response = service.events().list(
            calendarId=calendar_id,
            timeMin=range_start.isoformat(),
            timeMax=range_end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
            showDeleted=False,
            pageToken=page_token,
        ).execute()
        events.extend(
            _parse_google_event(item, calendar_id, calendar_name)
            for item in response.get("items", [])
        )
        page_token = response.get("nextPageToken")
        if not page_token:
            return events


def read_calendar_events_for_calendars(
    service, calendars, calendar_ids, range_start, range_end
):
    """Read events from each calendar selected for availability."""
    calendars_by_id = {calendar["id"]: calendar for calendar in calendars}
    events = []
    for calendar_id in dict.fromkeys(calendar_ids):
        calendar = calendars_by_id.get(calendar_id)
        if calendar is None:
            raise CalendarSelectionError(
                "An availability calendar is no longer available."
            )
        events.extend(read_calendar_events(
            service, calendar_id, range_start, range_end, calendar["name"]
        ))
    return events


def create_exam_event(service, calendar, exam):
    """Add an exam to a writable secondary calendar without duplicates."""
    if calendar["primary"] or not calendar["writable"]:
        raise CalendarSelectionError(
            "Exam events require a writable secondary calendar."
        )

    start = datetime.combine(
        exam["date"], exam["time"], tzinfo=ZoneInfo(exam["time_zone"])
    )
    end = start + timedelta(minutes=DEFAULT_EXAM_DURATION_MINUTES)
    event_id = get_exam_event_id(calendar, exam)
    event_body = _build_exam_event_body(event_id, exam, start, end)
    try:
        saved = service.events().insert(
            calendarId=calendar["id"], body=event_body
        ).execute()
        status = "saved"
    except HttpError as error:
        if error.resp.status != 409:
            raise
        saved = service.events().get(
            calendarId=calendar["id"], eventId=event_id
        ).execute()
        private_data = saved.get("extendedProperties", {}).get("private", {})
        if (
            private_data.get("source") != "bayesian-study-planner"
            or private_data.get("examKey") != event_id
        ):
            raise CalendarEventError(
                "The existing Google event does not match this exam."
            ) from error
        status = "already_saved"

    if not saved.get("id"):
        raise CalendarEventError(
            "Google Calendar did not confirm that the exam was created."
        )
    return _exam_event_result(
        status, saved, calendar["id"], exam, start, end
    )


def update_exam_event(service, calendar, saved_event, exam):
    """Update one verified exam event previously created by this app."""
    if calendar["primary"] or not calendar["writable"]:
        raise CalendarSelectionError(
            "Exam events require a writable secondary calendar."
        )
    if saved_event.get("calendar_id") != calendar["id"]:
        raise CalendarEventError("The saved exam belongs to another calendar.")

    event_id = saved_event.get("event_id")
    existing = service.events().get(
        calendarId=calendar["id"], eventId=event_id
    ).execute()
    private_data = existing.get("extendedProperties", {}).get("private", {})
    if (
        private_data.get("source") != "bayesian-study-planner"
        or private_data.get("examKey") != event_id
    ):
        raise CalendarEventError(
            "Only an exam event created by this app can be updated."
        )

    start = datetime.combine(
        exam["date"], exam["time"], tzinfo=ZoneInfo(exam["time_zone"])
    )
    end = start + timedelta(minutes=DEFAULT_EXAM_DURATION_MINUTES)
    updated = service.events().update(
        calendarId=calendar["id"],
        eventId=event_id,
        body=_build_exam_event_body(event_id, exam, start, end),
    ).execute()
    if updated.get("id") != event_id:
        raise CalendarEventError(
            "Google Calendar did not confirm that the exam was updated."
        )
    return _exam_event_result(
        "updated", updated, calendar["id"], exam, start, end
    )


def get_exam_event_id(calendar, exam):
    """Build a stable Google event ID for one exam."""
    values = (
        calendar["id"], exam["title"], exam["date"].isoformat(),
        exam["time"].isoformat(), exam["time_zone"], "exam",
    )
    digest = sha256("|".join(values).encode("utf-8")).hexdigest()
    return f"bspe{digest[:39]}"


def _build_exam_event_body(event_id, exam, start, end):
    return {
        "id": event_id,
        "summary": exam["title"],
        "description": (
            "Exam added by Bayesian Study Planner.\n"
            "The two-hour duration is a planning default and can be edited "
            "in Google Calendar."
        ),
        "start": {
            "dateTime": start.isoformat(), "timeZone": exam["time_zone"]
        },
        "end": {
            "dateTime": end.isoformat(), "timeZone": exam["time_zone"]
        },
        "extendedProperties": {
            "private": {
                "source": "bayesian-study-planner",
                "eventType": "exam",
                "examKey": event_id,
            }
        },
    }


def _exam_event_result(status, saved, calendar_id, exam, start, end):
    return {
        "status": status,
        "event_id": saved["id"],
        "html_link": saved.get("htmlLink"),
        "calendar_id": calendar_id,
        "exam_title": exam["title"],
        "start": start,
        "end": end,
    }


def create_study_event(
    service, calendar, proposal, exam, start, time_zone
):
    """Save an approved proposal and return the confirmed Google event."""
    if calendar["primary"] or not calendar["writable"]:
        raise CalendarSelectionError(
            "Study events require a writable secondary calendar."
        )
    if proposal is None or proposal.get("status") != "unsaved":
        raise CalendarEventError("Only an unsaved study proposal can be saved.")
    if start.tzinfo is None or start.utcoffset() is None:
        raise CalendarEventError("The study-session start must include a timezone.")

    end = start + timedelta(minutes=proposal["duration_minutes"])
    event_id = get_study_event_id(calendar, proposal, exam, start)
    event_body = _build_study_event_body(
        event_id, proposal, exam, start, end, time_zone
    )
    try:
        saved = service.events().insert(
            calendarId=calendar["id"], body=event_body
        ).execute()
        status = "saved"
    except HttpError as error:
        if error.resp.status != 409:
            raise
        saved = service.events().get(
            calendarId=calendar["id"], eventId=event_id
        ).execute()
        private_data = saved.get("extendedProperties", {}).get("private", {})
        if private_data.get("proposalKey") != event_id:
            raise CalendarEventError(
                "The existing Google event does not match this proposal."
            ) from error
        status = "already_saved"

    if not saved.get("id"):
        raise CalendarEventError(
            "Google Calendar did not confirm that the event was created."
        )

    return {
        "status": status,
        "event_id": saved["id"],
        "html_link": saved.get("htmlLink"),
        "calendar_id": calendar["id"],
        "exam_title": exam["title"],
        "proposal_key": event_id,
        "start": start,
        "end": end,
    }


def get_study_event_id(calendar, proposal, exam, start):
    """Build the same Google event ID for every retry of one proposal."""
    values = (
        calendar["id"],
        exam["title"],
        exam["date"].isoformat(),
        exam["time"].isoformat(),
        proposal["action"],
        str(proposal["duration_minutes"]),
        start.isoformat(),
    )
    digest = sha256("|".join(values).encode("utf-8")).hexdigest()
    return f"bsp{digest[:40]}"


def _build_study_event_body(
    event_id, proposal, exam, start, end, time_zone
):
    exam_time = exam["time"].strftime("%I:%M %p").lstrip("0")
    return {
        "id": event_id,
        "summary": f"{proposal['action']} for {proposal['exam_title']}",
        "description": (
            "Bayesian Study Planner recommendation.\n"
            f"Exam: {exam['title']}\n"
            f"Exam date: {exam['date'].isoformat()} at {exam_time}\n"
            f"Study action: {proposal['action']}"
        ),
        "start": {"dateTime": start.isoformat(), "timeZone": time_zone},
        "end": {"dateTime": end.isoformat(), "timeZone": time_zone},
        "extendedProperties": {
            "private": {
                "source": "bayesian-study-planner",
                "examTitle": exam["title"],
                "proposalKey": event_id,
            }
        },
    }


def update_study_event(service, calendar, saved_event, proposal, exam):
    """Update one verified app-created event without changing its ID."""
    if calendar["primary"] or not calendar["writable"]:
        raise CalendarSelectionError(
            "Study events require a writable secondary calendar."
        )
    if saved_event.get("calendar_id") != calendar["id"]:
        raise CalendarEventError("The saved event belongs to another calendar.")

    event_id = saved_event.get("event_id")
    existing = service.events().get(
        calendarId=calendar["id"], eventId=event_id
    ).execute()
    private_data = existing.get("extendedProperties", {}).get("private", {})
    if (
        private_data.get("source") != "bayesian-study-planner"
        or private_data.get("proposalKey") != event_id
    ):
        raise CalendarEventError("Only an event created by this app can be updated.")

    start = proposal["start"]
    end = proposal["end"]
    event_body = _build_study_event_body(
        event_id, proposal, exam, start, end, proposal["time_zone"]
    )
    updated = service.events().update(
        calendarId=calendar["id"], eventId=event_id, body=event_body
    ).execute()
    if updated.get("id") != event_id:
        raise CalendarEventError(
            "Google Calendar did not confirm that the event was updated."
        )
    return {
        "status": "updated",
        "event_id": event_id,
        "html_link": updated.get("htmlLink"),
        "calendar_id": calendar["id"],
        "exam_title": exam["title"],
        "proposal_key": event_id,
        "start": start,
        "end": end,
    }
