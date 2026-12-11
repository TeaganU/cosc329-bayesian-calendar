from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


DEFAULT_TIME_ZONE = "America/Vancouver"


def parse_date(value):
    # Accept a calendar date in YYYY-MM-DD format
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    except ValueError:
        pass
    raise ValueError("Use a valid date in YYYY-MM-DD format.")


def get_exam_timing(exam_date, today=None):
    # Convert calendar days into model evidence
    if today is None:
        today = date.today()
    days_remaining = (exam_date - today).days
    if days_remaining < 0:
        raise ValueError("Exam date cannot be before today.")
    if days_remaining <= 2:
        category = "near"
    elif days_remaining <= 6:
        category = "moderate"
    else:
        category = "far"
    return days_remaining, category


def get_exam_datetime(exam_date, exam_time, time_zone=DEFAULT_TIME_ZONE):
    """Combine an exam date and time in an explicit timezone."""
    try:
        zone = ZoneInfo(time_zone)
    except ZoneInfoNotFoundError as error:
        raise ValueError("Choose a valid timezone.") from error

    local_value = datetime.combine(exam_date, exam_time)
    first = local_value.replace(tzinfo=zone, fold=0)
    second = local_value.replace(tzinfo=zone, fold=1)
    first_round_trip = first.astimezone(UTC).astimezone(zone).replace(tzinfo=None)
    second_round_trip = second.astimezone(UTC).astimezone(zone).replace(tzinfo=None)

    if first_round_trip != local_value and second_round_trip != local_value:
        raise ValueError("That local time does not exist because of daylight saving time.")
    if first.utcoffset() != second.utcoffset():
        raise ValueError("That local time is ambiguous because of daylight saving time.")
    return first


def validate_exam_datetime(
    exam_date, exam_time, time_zone=DEFAULT_TIME_ZONE, now=None
):
    """Reject an exam whose timezone-aware start has already passed."""
    exam_datetime = get_exam_datetime(exam_date, exam_time, time_zone)
    if now is None:
        now = datetime.now(ZoneInfo(time_zone))
    elif now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("The current time must include a timezone.")
    if exam_datetime <= now.astimezone(exam_datetime.tzinfo):
        raise ValueError("Exam date and time must be in the future.")
    return exam_datetime
