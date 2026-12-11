from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from decision import ACTION_MINUTES
from exam_dates import DEFAULT_TIME_ZONE, get_exam_datetime


DEFAULT_STUDY_START = time(15)


class CalendarPlanError(ValueError):
    pass


class CalendarConflictError(CalendarPlanError):
    def __init__(self, conflicts):
        self.conflicts = conflicts
        titles = ", ".join(event["title"] for event in conflicts)
        super().__init__(f"This time overlaps with: {titles}.")


def get_exam_key(exam):
    # Distinguish exams even when they use the same course title
    exam_date = exam.get("date")
    exam_time = exam.get("time")
    return "|".join([
        exam["title"],
        exam_date.isoformat() if exam_date else "",
        exam_time.isoformat() if exam_time else "",
        exam.get("time_zone", DEFAULT_TIME_ZONE),
    ])


def get_saved_session_for_date(exam, plan_date):
    # Finalize only the study session saved for the current planning date
    saved_event = exam.get("calendar_event")
    if saved_event and saved_event.get("start"):
        if saved_event["start"].date() == plan_date:
            return saved_event
    return None


def create_calendar_proposal(
    exam, action, plan_date, start_time=DEFAULT_STUDY_START
):
    # Build an unsaved study-session proposal from the selected action
    if action == "Rest":
        return None
    proposal = {
        "status": "unsaved",
        "exam_title": exam["title"],
        "exam_key": get_exam_key(exam),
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
    if proposal["end"].date() != proposal["date"]:
        raise CalendarPlanError(
            "The full recommended session must fit before the end of today."
        )
    exam_start = get_exam_datetime(
        exam["date"], exam["time"], exam["time_zone"]
    )
    if proposal["end"] > exam_start:
        raise CalendarPlanError(
            "The study session must finish before the exam starts."
        )
    return proposal


def find_calendar_conflicts(proposal, events):
    """Return busy events that overlap the proposed session."""
    conflicts = []
    zone = ZoneInfo(proposal["time_zone"])
    proposal_start = proposal["start"]
    proposal_end = proposal["end"]

    for event in events:
        if not event.get("busy", True):
            continue
        if event["all_day"]:
            event_start = datetime.combine(
                event["start"], time.min, tzinfo=zone
            )
            event_end = datetime.combine(event["end"], time.min, tzinfo=zone)
        else:
            event_start = event["start"].astimezone(zone)
            event_end = event["end"].astimezone(zone)
        if proposal_start < event_end and proposal_end > event_start:
            conflicts.append(event)
    return conflicts


def validate_calendar_availability(proposal, events):
    """Reject a proposal that overlaps current calendar data."""
    conflicts = find_calendar_conflicts(proposal, events)
    if conflicts:
        raise CalendarConflictError(conflicts)
    return proposal


def find_available_start_times(
    proposal, exam, events, now=None, step_minutes=15
):
    """Find times when the full recommended action can fit today."""
    zone = ZoneInfo(proposal["time_zone"])
    if now is None:
        now = datetime.now(zone)
    else:
        now = now.astimezone(zone)
    if now.date() != proposal["date"]:
        return []

    candidate = now.replace(second=0, microsecond=0)
    remainder = candidate.minute % step_minutes
    if remainder or now.second or now.microsecond:
        candidate += timedelta(minutes=step_minutes - remainder)

    available = []
    while candidate.date() == proposal["date"]:
        candidate_proposal = set_proposal_start(
            proposal, candidate.time().replace(tzinfo=None),
            proposal["time_zone"]
        )
        try:
            validate_proposal_timing(candidate_proposal, exam, now)
            validate_calendar_availability(candidate_proposal, events)
            available.append(candidate.time().replace(tzinfo=None))
        except CalendarPlanError:
            pass
        candidate += timedelta(minutes=step_minutes)
    return available


def choose_suggested_start(
    proposal, exam, events, now=None, preferred_time=DEFAULT_STUDY_START
):
    """Choose the free start closest to the preferred study time."""
    available = find_available_start_times(proposal, exam, events, now)
    if not available:
        return None
    preferred_minutes = preferred_time.hour * 60 + preferred_time.minute

    def rank(start_time):
        minutes = start_time.hour * 60 + start_time.minute
        return (
            abs(minutes - preferred_minutes),
            0 if minutes >= preferred_minutes else 1,
            minutes,
        )

    return min(available, key=rank)
