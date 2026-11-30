from datetime import date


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
