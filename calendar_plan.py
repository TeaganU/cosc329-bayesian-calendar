from datetime import time, timedelta

from decision import ACTION_MINUTES
from exam_dates import DEFAULT_TIME_ZONE, get_exam_datetime


DEFAULT_STUDY_START = time(15)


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
