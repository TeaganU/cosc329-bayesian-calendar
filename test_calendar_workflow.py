import unittest
from datetime import date, datetime, time
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from calendar_plan import CalendarConflictError, create_calendar_proposal
from calendar_workflow import update_saved_session


class TestCalendarWorkflow(unittest.TestCase):
    def setUp(self):
        self.zone = ZoneInfo("America/Vancouver")
        self.now = datetime(2026, 12, 9, 9, tzinfo=self.zone)
        self.exam = {
            "title": "COSC 329 final",
            "date": date(2026, 12, 13),
            "time": time(14),
            "time_zone": "America/Vancouver",
        }
        self.proposal = create_calendar_proposal(
            self.exam, "Light review", date(2026, 12, 9), time(15)
        )
        self.saved_event = {
            "event_id": "bsp12345", "calendar_id": "study-calendar"
        }

    @patch("calendar_workflow.update_study_event")
    def test_rechecks_timing_and_availability_before_update(self, update):
        update.return_value = {"status": "updated", "event_id": "bsp12345"}
        events = [{
            "id": "bsp12345", "title": "Old study time", "all_day": False,
            "start": datetime(2026, 12, 9, 14, tzinfo=self.zone),
            "end": datetime(2026, 12, 9, 15, tzinfo=self.zone),
        }]

        result = update_saved_session(
            Mock(), {"id": "study-calendar"}, self.saved_event,
            self.proposal, self.exam, events, self.now
        )

        self.assertEqual(result["status"], "updated")
        update.assert_called_once()

    @patch("calendar_workflow.update_study_event")
    def test_conflict_prevents_the_google_update(self, update):
        events = [{
            "id": "class-1", "title": "COSC 329 class", "all_day": False,
            "start": datetime(2026, 12, 9, 15, 30, tzinfo=self.zone),
            "end": datetime(2026, 12, 9, 16, 30, tzinfo=self.zone),
        }]

        with self.assertRaisesRegex(CalendarConflictError, "COSC 329 class"):
            update_saved_session(
                Mock(), {"id": "study-calendar"}, self.saved_event,
                self.proposal, self.exam, events, self.now
            )
        update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
