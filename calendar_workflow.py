from calendar_plan import (
    validate_calendar_availability,
    validate_proposal_timing,
)
from google.auth.exceptions import GoogleAuthError
from googleapiclient.errors import HttpError

from google_calendar import (
    create_exam_event,
    create_study_event,
    get_study_event_id,
    read_calendar_events,
    read_calendar_events_for_calendars,
    update_exam_event,
    update_study_event,
)


class CalendarWorkflowError(RuntimeError):
    pass


def _raise_friendly_calendar_error(error):
    if isinstance(error, HttpError):
        status = error.resp.status
        if status == 401:
            message = "Google Calendar access expired. Connect your account again."
        elif status == 403:
            message = "Google denied permission for this calendar. Choose a writable calendar."
        elif status == 404:
            message = "The selected calendar event no longer exists. Refresh and try again."
        elif status == 429 or status >= 500:
            message = "Google Calendar is temporarily unavailable. Try again shortly."
        else:
            message = "Google Calendar could not complete the request."
    elif isinstance(error, GoogleAuthError):
        message = "Google Calendar could not verify the connection. Connect again."
    else:
        message = "Google Calendar could not be reached. Check your connection and retry."
    raise CalendarWorkflowError(message) from error


def save_new_session(
    service, calendar, proposal, exam, range_start, range_end, now=None,
    availability_calendars=None, availability_calendar_ids=None,
):
    """Recheck, save, and refresh one new calendar session."""
    try:
        if availability_calendars is None:
            calendar_events = read_calendar_events(
                service, calendar["id"], range_start, range_end
            )
        else:
            calendar_ids = list(availability_calendar_ids or [])
            if calendar["id"] not in calendar_ids:
                calendar_ids.append(calendar["id"])
            calendar_events = read_calendar_events_for_calendars(
                service, availability_calendars, calendar_ids,
                range_start, range_end
            )
        validate_proposal_timing(proposal, exam, now)
        expected_event_id = get_study_event_id(
            calendar, proposal, exam, proposal["start"]
        )
        other_events = [
            event for event in calendar_events
            if not (
                event.get("id") == expected_event_id
                and event.get("calendar_id") in {None, calendar["id"]}
            )
        ]
        validate_calendar_availability(proposal, other_events)
        saved_event = create_study_event(
            service, calendar, proposal, exam,
            proposal["start"], proposal["time_zone"]
        )
        if availability_calendars is None:
            refreshed_events = read_calendar_events(
                service, calendar["id"], range_start, range_end
            )
        else:
            refreshed_events = read_calendar_events_for_calendars(
                service, availability_calendars, calendar_ids,
                range_start, range_end
            )
    except (HttpError, GoogleAuthError, OSError) as error:
        _raise_friendly_calendar_error(error)
    return saved_event, refreshed_events


def save_exam_to_calendar(
    service, calendar, exam, saved_event, range_start, range_end
):
    """Create or update the exam event, then refresh the calendar preview."""
    try:
        if saved_event:
            exam_event = update_exam_event(
                service, calendar, saved_event, exam
            )
        else:
            exam_event = create_exam_event(service, calendar, exam)
        refreshed_events = read_calendar_events(
            service, calendar["id"], range_start, range_end
        )
    except (HttpError, GoogleAuthError, OSError) as error:
        _raise_friendly_calendar_error(error)
    return exam_event, refreshed_events


def update_saved_session(
    service, calendar, saved_event, proposal, exam, calendar_events, now=None
):
    """Recheck a changed session, then update its existing Google event."""
    validate_proposal_timing(proposal, exam, now)
    other_events = [
        event for event in calendar_events
        if event.get("id") != saved_event["event_id"]
    ]
    validate_calendar_availability(proposal, other_events)
    return update_study_event(
        service, calendar, saved_event, proposal, exam
    )


def update_and_refresh_session(
    service, calendar, saved_event, proposal, exam,
    range_start, range_end, now=None
):
    """Read current data, update one session, and refresh the display data."""
    try:
        calendar_events = read_calendar_events(
            service, calendar["id"], range_start, range_end
        )
        updated_event = update_saved_session(
            service, calendar, saved_event, proposal, exam,
            calendar_events, now
        )
        refreshed_events = read_calendar_events(
            service, calendar["id"], range_start, range_end
        )
    except (HttpError, GoogleAuthError, OSError) as error:
        _raise_friendly_calendar_error(error)
    return updated_event, refreshed_events
