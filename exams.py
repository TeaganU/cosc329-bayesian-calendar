from exam_dates import get_exam_timing

DIFFICULTY_STATES = ["easy", "medium", "hard"]
STRESS_STATES = ["low", "medium", "high"]


def create_exam(title, exam_date, exam_time, student_evidence, today=None):
    # Validate exam details before saving them
    title = title.strip()
    if not title:
        raise ValueError("Enter an exam title.")
    if exam_date is None or exam_time is None:
        raise ValueError("Enter an exam date and time.")
    get_exam_timing(exam_date, today)
    for variable in ["BayesDifficulty", "ClusteringDifficulty", "UtilityDifficulty"]:
        if student_evidence.get(variable) not in DIFFICULTY_STATES:
            raise ValueError("Choose easy, medium, or hard for each concept.")
    if student_evidence.get("CurrentStress") not in STRESS_STATES:
        raise ValueError("Choose low, medium, or high for current stress.")
    return {
        "title": title, "date": exam_date, "time": exam_time,
        "student_evidence": student_evidence.copy()
    }


def get_exam_evidence(exam, today=None):
    # Derive time evidence when the recommendation is requested
    days, category = get_exam_timing(exam["date"], today)
    evidence = exam["student_evidence"].copy()
    evidence["DaysRemaining"] = category
    return days, evidence
