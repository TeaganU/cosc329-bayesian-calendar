import unittest
from datetime import date, time

from calendar_plan import create_calendar_proposal, set_proposal_start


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

    def test_rest_has_no_proposal(self):
        self.assertIsNone(
            create_calendar_proposal({"title": "COSC 329"}, "Rest", date(2026, 12, 2))
        )


if __name__ == "__main__":
    unittest.main()
