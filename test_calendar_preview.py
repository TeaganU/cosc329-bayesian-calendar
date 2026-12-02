import unittest
from datetime import date, time

from calendar_preview import (
    build_calendar_events, build_week_calendar_html, get_week_dates
)


class TestCalendarPreview(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 12, 2)
        self.exam = {
            "title": "COSC 329 final", "date": date(2026, 12, 4),
            "time": time(14), "student_evidence": {}
        }
        self.proposal = {
            "status": "unsaved", "exam_title": "COSC 329 final",
            "date": self.today, "action": "Light review", "duration_minutes": 60
        }

    def test_week_runs_from_monday_to_sunday(self):
        self.assertEqual(get_week_dates(self.today), [
            date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 2),
            date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 5),
            date(2026, 12, 6)
        ])

    def test_combine_sample_exam_and_proposal_events(self):
        events = build_calendar_events(
            [self.exam], self.proposal, self.today, include_samples=True
        )
        self.assertEqual([event["kind"] for event in events].count("sample"), 4)
        self.assertEqual([event["kind"] for event in events].count("exam"), 1)
        self.assertEqual([event["kind"] for event in events].count("proposal"), 1)

        calendar = build_week_calendar_html(events, self.today)
        self.assertIn("COSC 329 class", calendar)
        self.assertIn("COSC 329 final exam", calendar)
        self.assertIn("Light review", calendar)
        self.assertIn("Simulated · 60 min", calendar)
        self.assertIn("3–4 PM", calendar)
        self.assertIn("planner-hour-line", calendar)
        self.assertIn("12 AM", calendar)
        self.assertIn("11 PM", calendar)
        self.assertIn("viewport.scrollTop = 372", calendar)
        self.assertIn('tabindex="0"', calendar)

    def test_proposal_block_uses_action_duration(self):
        focused = self.proposal | {
            "action": "Focused study", "duration_minutes": 120
        }
        events = build_calendar_events(
            [], focused, self.today, include_samples=False
        )
        proposal = events[0]
        self.assertEqual(proposal["start"], time(15))
        self.assertEqual(proposal["end"], time(17))
        self.assertIn(
            "Simulated 3–5 PM",
            build_week_calendar_html(events, self.today)
        )

    def test_rest_preview_keeps_existing_events_without_a_proposal(self):
        events = build_calendar_events(
            [self.exam], None, self.today, include_samples=True
        )
        self.assertTrue(any(event["kind"] == "sample" for event in events))
        self.assertTrue(any(event["kind"] == "exam" for event in events))
        self.assertFalse(any(event["kind"] == "proposal" for event in events))

    def test_sample_events_can_be_hidden(self):
        events = build_calendar_events(
            [self.exam], self.proposal, self.today, include_samples=False
        )
        self.assertEqual([event["kind"] for event in events], ["exam", "proposal"])


if __name__ == "__main__":
    unittest.main()
