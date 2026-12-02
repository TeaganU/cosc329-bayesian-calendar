from decision import ACTION_MINUTES


def create_calendar_proposal(exam, action, plan_date):
    # Build an unsaved study-session proposal from the selected action
    if action == "Rest":
        return None
    return {
        "status": "unsaved",
        "exam_title": exam["title"],
        "date": plan_date,
        "action": action,
        "duration_minutes": ACTION_MINUTES[action]
    }
