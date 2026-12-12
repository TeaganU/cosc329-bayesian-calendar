import unittest
from datetime import date, datetime, time
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from calendar_plan import CalendarConflictError, create_calendar_proposal
from calendar_workflow import (
    CalendarWorkflowError,
    save_exam_to_calendar,
    save_new_session,
    update_and_refresh_session,
    update_saved_session,
)
from googleapiclient.errors import HttpError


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
        self.calendar = {
            "id": "study-calendar", "primary": False, "writable": True
        }
        self.range_start = datetime(2026, 12, 8, tzinfo=self.zone)
        self.range_end = datetime(2026, 12, 15, tzinfo=self.zone)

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

    @patch("calendar_workflow.create_study_event")
    @patch("calendar_workflow.read_calendar_events")
    def test_successful_save_refreshes_events(self, read_events, create_event):
        existing = []
        refreshed = [{"id": "bsp12345", "title": "Light review"}]
        read_events.side_effect = [existing, refreshed]
        create_event.return_value = self.saved_event

        saved, calendar_events = save_new_session(
            Mock(), self.calendar, self.proposal, self.exam,
            self.range_start, self.range_end, self.now
        )

        self.assertEqual(saved, self.saved_event)
        self.assertEqual(calendar_events, refreshed)
        self.assertEqual(read_events.call_count, 2)

    @patch("calendar_workflow.create_study_event")
    @patch("calendar_workflow.read_calendar_events_for_calendars")
    def test_save_rechecks_every_availability_calendar(
        self, read_events, create_event
    ):
        read_events.return_value = [{
            "id": "work-1", "title": "Work shift", "all_day": False,
            "start": datetime(2026, 12, 9, 15, 30, tzinfo=self.zone),
            "end": datetime(2026, 12, 9, 17, tzinfo=self.zone),
        }]
        calendars = [
            {"id": "primary", "name": "Personal"},
            self.calendar | {"name": "Study Planner"},
        ]

        with self.assertRaisesRegex(CalendarConflictError, "Work shift"):
            save_new_session(
                Mock(), self.calendar, self.proposal, self.exam,
                self.range_start, self.range_end, self.now,
                availability_calendars=calendars,
                availability_calendar_ids=["primary"],
            )

        create_event.assert_not_called()
        self.assertEqual(
            read_events.call_args.args[2], ["primary", "study-calendar"]
        )

    @patch("calendar_workflow.get_study_event_id", return_value="bsp12345")
    @patch("calendar_workflow.create_study_event")
    @patch("calendar_workflow.read_calendar_events")
    def test_retry_recovers_when_creation_succeeded_before_refresh_failed(
        self, read_events, create_event, get_event_id
    ):
        matching_event = {
            "id": "bsp12345", "title": "Light review", "all_day": False,
            "start": self.proposal["start"], "end": self.proposal["end"],
        }
        read_events.side_effect = [
            [], OSError("offline"), [matching_event], [matching_event]
        ]
        create_event.side_effect = [
            self.saved_event,
            self.saved_event | {"status": "already_saved"},
        ]

        with self.assertRaisesRegex(CalendarWorkflowError, "retry"):
            save_new_session(
                Mock(), self.calendar, self.proposal, self.exam,
                self.range_start, self.range_end, self.now
            )

        saved, events = save_new_session(
            Mock(), self.calendar, self.proposal, self.exam,
            self.range_start, self.range_end, self.now
        )

        self.assertEqual(saved["status"], "already_saved")
        self.assertEqual(events, [matching_event])
        self.assertEqual(create_event.call_count, 2)
        self.assertEqual(get_event_id.call_count, 2)

    @patch("calendar_workflow.create_exam_event")
    @patch("calendar_workflow.read_calendar_events")
    def test_exam_save_refreshes_calendar_events(self, read_events, create_event):
        saved_exam = {
            "status": "saved", "event_id": "exam-1",
            "calendar_id": "study-calendar",
        }
        create_event.return_value = saved_exam
        read_events.return_value = [{"id": "exam-1", "title": "COSC 329 final"}]

        saved, events = save_exam_to_calendar(
            Mock(), self.calendar, self.exam, None,
            self.range_start, self.range_end
        )

        self.assertEqual(saved, saved_exam)
        self.assertEqual(events[0]["id"], "exam-1")
        create_event.assert_called_once()

    @patch("calendar_workflow.update_exam_event")
    @patch("calendar_workflow.read_calendar_events")
    def test_existing_exam_event_is_updated(self, read_events, update_event):
        saved_exam = {
            "status": "updated", "event_id": "exam-1",
            "calendar_id": "study-calendar",
        }
        update_event.return_value = saved_exam
        read_events.return_value = []

        saved, _ = save_exam_to_calendar(
            Mock(), self.calendar, self.exam, saved_exam,
            self.range_start, self.range_end
        )

        self.assertEqual(saved["status"], "updated")
        update_event.assert_called_once()

    @patch("calendar_workflow.create_study_event")
    @patch("calendar_workflow.read_calendar_events")
    def test_permission_error_preserves_proposal_for_retry(
        self, read_events, create_event
    ):
        original = self.proposal.copy()
        read_events.return_value = []
        response = Mock(status=403, reason="Forbidden")
        create_event.side_effect = HttpError(
            response, b'{"error": {"message": "forbidden"}}'
        )

        with self.assertRaisesRegex(CalendarWorkflowError, "permission"):
            save_new_session(
                Mock(), self.calendar, self.proposal, self.exam,
                self.range_start, self.range_end, self.now
            )

        self.assertEqual(self.proposal, original)

    @patch("calendar_workflow.read_calendar_events")
    def test_connection_error_has_recovery_message(self, read_events):
        read_events.side_effect = OSError("offline")

        with self.assertRaisesRegex(
            CalendarWorkflowError, "Check your connection and retry"
        ):
            save_new_session(
                Mock(), self.calendar, self.proposal, self.exam,
                self.range_start, self.range_end, self.now
            )

    @patch("calendar_workflow.update_saved_session")
    @patch("calendar_workflow.read_calendar_events")
    def test_successful_edit_refreshes_events(self, read_events, update):
        current = [{"id": "bsp12345", "title": "Old time"}]
        refreshed = [{"id": "bsp12345", "title": "New time"}]
        read_events.side_effect = [current, refreshed]
        update.return_value = {"status": "updated", "event_id": "bsp12345"}

        saved, calendar_events = update_and_refresh_session(
            Mock(), self.calendar, self.saved_event, self.proposal, self.exam,
            self.range_start, self.range_end, self.now
        )

        self.assertEqual(saved["status"], "updated")
        self.assertEqual(calendar_events, refreshed)
        self.assertEqual(read_events.call_count, 2)


if __name__ == "__main__":
    unittest.main()
