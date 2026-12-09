from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from decision import ACTION_MINUTES
from exam_dates import DEFAULT_TIME_ZONE, get_exam_datetime


DEFAULT_STUDY_START = time(15)


class CalendarPlanError(ValueError):
    pass


def create_calendar_proposal(
    exam, action, plan_date, start_time=DEFAULT_STUDY_START
):
    # Build an unsaved study-session proposal from the selected action
    if action == "Rest":
        return None
    proposal = {
        "status": "unsaved",
        "exam_title": exam["title"],
        "date": plan_date,
        "action": action,
        "duration_minutes": ACTION_MINUTES[action]
    }
    return set_proposal_start(
        proposal, start_time, exam.get("time_zone", DEFAULT_TIME_ZONE)
    )


def set_proposal_start(proposal, start_time, time_zone=DEFAULT_TIME_ZONE):
    # Calculate the session end from the selected action duration
    start = get_exam_datetime(proposal["date"], start_time, time_zone)
    updated = proposal.copy()
    updated["start"] = start
    updated["end"] = start + timedelta(minutes=proposal["duration_minutes"])
    updated["time_zone"] = time_zone
    return updated


def validate_proposal_timing(proposal, exam, now=None):
    """Check that the selected session is still useful before the exam."""
    zone = ZoneInfo(proposal["time_zone"])
    if now is None:
        now = datetime.now(zone)
    elif now.tzinfo is None or now.utcoffset() is None:
        raise CalendarPlanError("The current time must include a timezone.")

    if proposal["start"] < now.astimezone(zone):
        raise CalendarPlanError("Choose a study-session start time in the future.")
    exam_start = get_exam_datetime(
        exam["date"], exam["time"], exam["time_zone"]
    )
    if proposal["end"] > exam_start:
        raise CalendarPlanError(
            "The study session must finish before the exam starts."
        )
    return proposal
