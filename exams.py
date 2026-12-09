from exam_dates import (
    DEFAULT_TIME_ZONE,
    get_exam_timing,
    validate_exam_datetime,
)

ANSWER_STATES = ["incorrect", "correct", "not_sure"]
STRESS_STATES = ["low", "medium", "high"]


def create_exam(
    title, exam_date, exam_time, student_evidence, today=None,
    time_zone=DEFAULT_TIME_ZONE, now=None
):
    # Validate exam details before saving them
    title = title.strip()
    if not title:
        raise ValueError("Enter an exam title.")
    if exam_date is None or exam_time is None:
        raise ValueError("Enter an exam date and time.")
    get_exam_timing(exam_date, today)
    if today is None or now is not None:
        validate_exam_datetime(exam_date, exam_time, time_zone, now)
    for variable in ["BayesAnswer", "ClusteringAnswer", "UtilityAnswer"]:
        if student_evidence.get(variable) not in ANSWER_STATES:
            raise ValueError("Answer every knowledge-check question.")
    if student_evidence.get("CurrentStress") not in STRESS_STATES:
        raise ValueError("Choose low, medium, or high for current stress.")
    return {
        "title": title, "date": exam_date, "time": exam_time,
        "time_zone": time_zone,
        "student_evidence": student_evidence.copy()
    }


def get_exam_evidence(exam, today=None):
    # Derive time evidence when the recommendation is requested
    days, category = get_exam_timing(exam["date"], today)
    evidence = exam["student_evidence"].copy()
    evidence["DaysRemaining"] = category
    return days, evidence
