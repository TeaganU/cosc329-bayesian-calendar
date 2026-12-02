import unittest
from datetime import date

from calendar_plan import create_calendar_proposal


class TestCalendarPlan(unittest.TestCase):
    def test_create_unsaved_proposal(self):
        exam = {"title": "COSC 329 final"}
        proposal = create_calendar_proposal(exam, "Focused study", date(2026, 12, 2))
        self.assertEqual(proposal, {
            "status": "unsaved",
            "exam_title": "COSC 329 final",
            "date": date(2026, 12, 2),
            "action": "Focused study",
            "duration_minutes": 120
        })

    def test_rest_has_no_proposal(self):
        self.assertIsNone(
            create_calendar_proposal({"title": "COSC 329"}, "Rest", date(2026, 12, 2))
        )


if __name__ == "__main__":
    unittest.main()
