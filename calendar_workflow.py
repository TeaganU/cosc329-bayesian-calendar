from calendar_plan import (
    validate_calendar_availability,
    validate_proposal_timing,
)
from google_calendar import update_study_event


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
