import unittest
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from calendar_plan import (
    CalendarPlanError,
    create_calendar_proposal,
    set_proposal_start,
    validate_proposal_timing,
)


class TestCalendarPlan(unittest.TestCase):
    def test_create_unsaved_proposal(self):
        exam = {"title": "COSC 329 final"}
        proposal = create_calendar_proposal(exam, "Focused study", date(2026, 12, 2))
        self.assertEqual({
            key: proposal[key] for key in [
                "status", "exam_title", "date", "action", "duration_minutes"
            ]
        }, {
            "status": "unsaved",
            "exam_title": "COSC 329 final",
            "date": date(2026, 12, 2),
            "action": "Focused study",
            "duration_minutes": 120
        })
        self.assertEqual(proposal["start"].time(), time(15))
        self.assertEqual(proposal["end"].time(), time(17))
        self.assertEqual(proposal["time_zone"], "America/Vancouver")

    def test_selected_start_calculates_end(self):
        proposal = create_calendar_proposal(
            {"title": "COSC 329 final"},
            "Light review",
            date(2026, 12, 2),
        )

        updated = set_proposal_start(proposal, time(16, 30))

        self.assertEqual(updated["start"].time(), time(16, 30))
        self.assertEqual(updated["end"].time(), time(17, 30))

    def test_rejects_past_start_but_allows_exact_current_time(self):
        zone = ZoneInfo("America/Vancouver")
        now = datetime(2026, 12, 2, 15, tzinfo=zone)
        exam = {
            "date": date(2026, 12, 3),
            "time": time(9),
            "time_zone": "America/Vancouver",
        }
        proposal = create_calendar_proposal(
            {"title": "COSC 329", "time_zone": "America/Vancouver"},
            "Light review",
            date(2026, 12, 2),
            time(15),
        )

        self.assertIs(validate_proposal_timing(proposal, exam, now), proposal)
        with self.assertRaisesRegex(CalendarPlanError, "in the future"):
            validate_proposal_timing(
                set_proposal_start(proposal, time(14, 59)), exam, now
            )

    def test_session_may_end_exactly_at_exam_but_not_after(self):
        zone = ZoneInfo("America/Vancouver")
        now = datetime(2026, 12, 2, 8, tzinfo=zone)
        exam = {
            "date": date(2026, 12, 2),
            "time": time(17),
            "time_zone": "America/Vancouver",
        }
        proposal = create_calendar_proposal(
            {"title": "COSC 329", "time_zone": "America/Vancouver"},
            "Focused study",
            date(2026, 12, 2),
            time(15),
        )

        exam_datetime = datetime(2026, 12, 2, 17, tzinfo=zone)
        self.assertEqual(proposal["end"], exam_datetime)
        self.assertIs(validate_proposal_timing(proposal, exam, now), proposal)
        proposal["end"] = exam_datetime + timedelta(minutes=1)
        with self.assertRaisesRegex(CalendarPlanError, "before the exam"):
            validate_proposal_timing(proposal, exam, now)

    def test_rest_has_no_proposal(self):
        self.assertIsNone(
            create_calendar_proposal({"title": "COSC 329"}, "Rest", date(2026, 12, 2))
        )


if __name__ == "__main__":
    unittest.main()
