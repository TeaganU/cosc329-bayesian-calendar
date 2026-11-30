from exam_dates import get_exam_timing


def create_exam(title, exam_date, exam_time, today=None):
    # Validate exam details before saving them
    title = title.strip()
    if not title:
        raise ValueError("Enter an exam title.")
    if exam_date is None or exam_time is None:
        raise ValueError("Enter an exam date and time.")
    get_exam_timing(exam_date, today)
    return {"title": title, "date": exam_date, "time": exam_time}
