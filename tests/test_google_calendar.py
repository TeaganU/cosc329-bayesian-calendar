import tempfile
import unittest
from datetime import date, datetime, time, timezone
from pathlib import Path
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError

from google_calendar import (
    CALENDAR_SCOPES,
    CalendarAuthenticationError,
    CalendarEventError,
    CalendarSelectionError,
    authenticate_google_calendar,
    build_google_calendar_service,
    create_exam_event,
    create_study_event,
    get_exam_event_id,
    get_selectable_calendars,
    get_study_event_id,
    list_calendars,
    read_calendar_events,
    read_calendar_events_for_calendars,
    select_calendar,
    update_exam_event,
    update_study_event,
)


class TestGoogleCalendarAuthentication(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        directory = Path(self.temporary_directory.name)
        self.credentials_path = directory / "credentials.json"
        self.token_path = directory / "token.json"

    def tearDown(self):
        self.temporary_directory.cleanup()

    @patch("google_calendar.Credentials.from_authorized_user_file")
    def test_uses_valid_saved_token(self, load_credentials):
        self.token_path.write_text("{}", encoding="utf-8")
        saved_credentials = Mock(valid=True)
        load_credentials.return_value = saved_credentials

        result = authenticate_google_calendar(
            self.credentials_path, self.token_path
        )

        self.assertIs(result, saved_credentials)
        load_credentials.assert_called_once_with(
            self.token_path, CALENDAR_SCOPES
        )

    @patch("google_calendar.Request")
    @patch("google_calendar.Credentials.from_authorized_user_file")
    def test_refreshes_and_saves_expired_token(
        self, load_credentials, request_class
    ):
        self.token_path.write_text("old token", encoding="utf-8")
        saved_credentials = Mock(
            valid=False, expired=True, refresh_token="refresh token"
        )
        saved_credentials.to_json.return_value = "refreshed token"
        load_credentials.return_value = saved_credentials

        result = authenticate_google_calendar(
            self.credentials_path, self.token_path
        )

        self.assertIs(result, saved_credentials)
        saved_credentials.refresh.assert_called_once_with(
            request_class.return_value
        )
        self.assertEqual(
            self.token_path.read_text(encoding="utf-8"), "refreshed token"
        )

    @patch("google_calendar.InstalledAppFlow.from_client_secrets_file")
    @patch("google_calendar.Credentials.from_authorized_user_file")
    def test_revoked_token_starts_fresh_sign_in(
        self, load_credentials, create_flow
    ):
        self.credentials_path.write_text("{}", encoding="utf-8")
        self.token_path.write_text("revoked token", encoding="utf-8")
        revoked_credentials = Mock(
            valid=False, expired=True, refresh_token="refresh token"
        )
        revoked_credentials.refresh.side_effect = RefreshError("revoked")
        load_credentials.return_value = revoked_credentials
        new_credentials = Mock()
        new_credentials.to_json.return_value = "new token"
        create_flow.return_value.run_local_server.return_value = new_credentials

        result = authenticate_google_calendar(
            self.credentials_path, self.token_path
        )

        self.assertIs(result, new_credentials)
        create_flow.assert_called_once_with(
            self.credentials_path, CALENDAR_SCOPES
        )
        create_flow.return_value.run_local_server.assert_called_once_with(port=0)
        self.assertEqual(
            self.token_path.read_text(encoding="utf-8"), "new token"
        )

    def test_missing_configuration_has_clear_error(self):
        with self.assertRaisesRegex(
            CalendarAuthenticationError, "Add credentials.json"
        ):
            authenticate_google_calendar(
                self.credentials_path, self.token_path
            )

    @patch("google_calendar.build")
    @patch("google_calendar.authenticate_google_calendar")
    def test_builds_calendar_service(self, authenticate, build):
        credentials = Mock()
        authenticate.return_value = credentials
        service = Mock()
        build.return_value = service

        result = build_google_calendar_service(
            self.credentials_path, self.token_path
        )

        self.assertIs(result, service)
        authenticate.assert_called_once_with(
            self.credentials_path, self.token_path
        )
        build.assert_called_once_with(
            "calendar", "v3", credentials=credentials, cache_discovery=False
        )
class TestGoogleCalendarReading(unittest.TestCase):
    def test_lists_all_calendar_pages_and_permissions(self):
        service = Mock()
        list_request = service.calendarList.return_value.list
        list_request.return_value.execute.side_effect = [
            {
                "items": [
                    {
                        "id": "primary@example.com",
                        "summary": "Personal",
                        "primary": True,
                        "accessRole": "owner",
                        "timeZone": "America/Vancouver",
                    }
                ],
                "nextPageToken": "page-2",
            },
            {
                "items": [
                    {
                        "id": "study-calendar",
                        "summary": "Bayesian Study Planner",
                        "accessRole": "writer",
                        "timeZone": "America/Vancouver",
                    },
                    {
                        "id": "holidays",
                        "summary": "Holidays",
                        "accessRole": "reader",
                    },
                ]
            },
        ]

        calendars = list_calendars(service)

        self.assertEqual(len(calendars), 3)
        self.assertTrue(calendars[0]["primary"])
        self.assertTrue(calendars[1]["writable"])
        self.assertFalse(calendars[2]["writable"])
        self.assertEqual(
            get_selectable_calendars(calendars), [calendars[1]]
        )
        self.assertEqual(
            [call.kwargs["pageToken"] for call in list_request.call_args_list],
            [None, "page-2"],
        )


class TestGoogleCalendarEventCreation(unittest.TestCase):
    def setUp(self):
        self.service = Mock()
        self.calendar = {
            "id": "study-calendar",
            "name": "Bayesian Study Planner",
            "primary": False,
            "writable": True,
        }
        self.proposal = {
            "status": "unsaved",
            "exam_title": "COSC 329 final",
            "date": date(2026, 12, 9),
            "action": "Light review",
            "duration_minutes": 60,
        }
        self.exam = {
            "title": "COSC 329 final",
            "date": date(2026, 12, 13),
            "time": time(14),
            "time_zone": "America/Vancouver",
        }
        self.start = datetime(
            2026, 12, 9, 15, 0,
            tzinfo=ZoneInfo("America/Vancouver"),
        )

    def test_creates_event_and_returns_confirmed_identifier(self):
        insert = self.service.events.return_value.insert
        event_id = get_study_event_id(
            self.calendar, self.proposal, self.exam, self.start
        )
        insert.return_value.execute.return_value = {
            "id": event_id,
            "htmlLink": "https://calendar.google.com/event-123",
        }

        saved = create_study_event(
            self.service,
            self.calendar,
            self.proposal,
            self.exam,
            self.start,
            "America/Vancouver",
        )

        self.assertEqual(saved["status"], "saved")
        self.assertEqual(saved["event_id"], event_id)
        self.assertEqual(saved["proposal_key"], event_id)
        self.assertEqual(saved["exam_title"], "COSC 329 final")
        self.assertEqual(saved["calendar_id"], "study-calendar")
        self.assertEqual(saved["end"], datetime(
            2026, 12, 9, 16, 0,
            tzinfo=ZoneInfo("America/Vancouver"),
        ))
        event_body = insert.call_args.kwargs["body"]
        self.assertEqual(event_body["id"], event_id)
        self.assertEqual(
            event_body["summary"], "Light review for COSC 329 final"
        )
        self.assertEqual(event_body["start"], {
            "dateTime": self.start.isoformat(),
            "timeZone": "America/Vancouver",
        })
        self.assertEqual(event_body["end"], {
            "dateTime": saved["end"].isoformat(),
            "timeZone": "America/Vancouver",
        })
        self.assertIn("2026-12-13 at 2:00 PM", event_body["description"])
        self.assertEqual(
            event_body["extendedProperties"]["private"]["source"],
            "bayesian-study-planner",
        )
        self.assertEqual(
            event_body["extendedProperties"]["private"]["proposalKey"],
            event_id,
        )

    def test_repeated_save_returns_the_existing_event(self):
        event_id = get_study_event_id(
            self.calendar, self.proposal, self.exam, self.start
        )
        response = Mock(status=409, reason="Conflict")
        conflict = HttpError(response, b'{"error": {"message": "exists"}}')
        self.service.events.return_value.insert.return_value.execute.side_effect = conflict
        self.service.events.return_value.get.return_value.execute.return_value = {
            "id": event_id,
            "htmlLink": "https://calendar.google.com/existing",
            "extendedProperties": {
                "private": {"proposalKey": event_id}
            },
        }

        saved = create_study_event(
            self.service,
            self.calendar,
            self.proposal,
            self.exam,
            self.start,
            "America/Vancouver",
        )

        self.assertEqual(saved["status"], "already_saved")
        self.assertEqual(saved["event_id"], event_id)
        self.service.events.return_value.get.assert_called_once_with(
            calendarId="study-calendar", eventId=event_id
        )

    def test_deterministic_identifier_changes_with_the_session(self):
        first = get_study_event_id(
            self.calendar, self.proposal, self.exam, self.start
        )
        same = get_study_event_id(
            self.calendar, self.proposal, self.exam, self.start
        )
        later = get_study_event_id(
            self.calendar,
            self.proposal,
            self.exam,
            self.start.replace(hour=16),
        )

        self.assertEqual(first, same)
        self.assertNotEqual(first, later)
        self.assertRegex(first, r"^[a-v0-9]{43}$")

    def test_requires_api_confirmation(self):
        execute = self.service.events.return_value.insert.return_value.execute
        execute.return_value = {}

        with self.assertRaisesRegex(CalendarEventError, "did not confirm"):
            create_study_event(
                self.service,
                self.calendar,
                self.proposal,
                self.exam,
                self.start,
                "America/Vancouver",
            )

    def test_rejects_primary_calendar_and_naive_time(self):
        primary = {**self.calendar, "primary": True}
        with self.assertRaisesRegex(CalendarSelectionError, "secondary"):
            create_study_event(
                self.service,
                primary,
                self.proposal,
                self.exam,
                self.start,
                "America/Vancouver",
            )

        with self.assertRaisesRegex(CalendarEventError, "timezone"):
            create_study_event(
                self.service,
                self.calendar,
                self.proposal,
                self.exam,
                self.start.replace(tzinfo=None),
                "America/Vancouver",
            )


class TestGoogleCalendarExamEvents(unittest.TestCase):
    def setUp(self):
        self.service = Mock()
        self.calendar = {
            "id": "study-calendar",
            "name": "Bayesian Study Planner",
            "primary": False,
            "writable": True,
        }
        self.exam = {
            "title": "COSC 329 final",
            "date": date(2026, 12, 13),
            "time": time(14),
            "time_zone": "America/Vancouver",
        }

    def test_creates_a_two_hour_exam_event(self):
        event_id = get_exam_event_id(self.calendar, self.exam)
        self.service.events.return_value.insert.return_value.execute.return_value = {
            "id": event_id,
            "htmlLink": "https://calendar.google.com/exam",
        }

        saved = create_exam_event(self.service, self.calendar, self.exam)

        self.assertEqual(saved["status"], "saved")
        self.assertEqual(saved["event_id"], event_id)
        self.assertEqual(saved["start"].hour, 14)
        self.assertEqual(saved["end"].hour, 16)
        body = self.service.events.return_value.insert.call_args.kwargs["body"]
        self.assertEqual(body["summary"], "COSC 329 final")
        self.assertEqual(
            body["extendedProperties"]["private"]["eventType"], "exam"
        )

    def test_repeated_exam_save_reuses_the_existing_event(self):
        event_id = get_exam_event_id(self.calendar, self.exam)
        response = Mock(status=409, reason="Conflict")
        self.service.events.return_value.insert.return_value.execute.side_effect = (
            HttpError(response, b'{"error": {"message": "exists"}}')
        )
        self.service.events.return_value.get.return_value.execute.return_value = {
            "id": event_id,
            "extendedProperties": {"private": {
                "source": "bayesian-study-planner",
                "examKey": event_id,
            }},
        }

        saved = create_exam_event(self.service, self.calendar, self.exam)

        self.assertEqual(saved["status"], "already_saved")
        self.assertEqual(saved["event_id"], event_id)

    def test_updates_only_the_verified_exam_event(self):
        event_id = get_exam_event_id(self.calendar, self.exam)
        saved_event = {
            "event_id": event_id, "calendar_id": "study-calendar"
        }
        self.service.events.return_value.get.return_value.execute.return_value = {
            "id": event_id,
            "extendedProperties": {"private": {
                "source": "bayesian-study-planner",
                "examKey": event_id,
            }},
        }
        self.service.events.return_value.update.return_value.execute.return_value = {
            "id": event_id,
        }
        changed_exam = {**self.exam, "time": time(15)}

        updated = update_exam_event(
            self.service, self.calendar, saved_event, changed_exam
        )

        self.assertEqual(updated["status"], "updated")
        body = self.service.events.return_value.update.call_args.kwargs["body"]
        self.assertIn("T15:00:00", body["start"]["dateTime"])

class TestGoogleCalendarSelectionAndEventReading(unittest.TestCase):
    def test_reads_events_from_each_availability_calendar(self):
        service = Mock()
        service.events.return_value.list.return_value.execute.side_effect = [
            {"items": [{
                "id": "class-1", "summary": "Class",
                "start": {"dateTime": "2026-12-09T10:00:00-08:00"},
                "end": {"dateTime": "2026-12-09T11:00:00-08:00"},
            }]},
            {"items": [{
                "id": "work-1", "summary": "Work",
                "start": {"dateTime": "2026-12-09T16:00:00-08:00"},
                "end": {"dateTime": "2026-12-09T18:00:00-08:00"},
            }]},
        ]
        calendars = [
            {"id": "primary", "name": "Personal"},
            {"id": "study", "name": "Study Planner"},
        ]
        range_start = datetime(2026, 12, 7, tzinfo=timezone.utc)
        range_end = datetime(2026, 12, 14, tzinfo=timezone.utc)

        events = read_calendar_events_for_calendars(
            service, calendars, ["primary", "study"], range_start, range_end
        )

        self.assertEqual([event["title"] for event in events], ["Class", "Work"])
        self.assertEqual(
            [event["calendar_id"] for event in events], ["primary", "study"]
        )
        self.assertEqual(
            [event["calendar_name"] for event in events],
            ["Personal", "Study Planner"],
        )

    def test_selection_rejects_primary_and_read_only_calendars(self):
        calendars = [
            {"id": "primary", "primary": True, "writable": True},
            {"id": "read-only", "primary": False, "writable": False},
            {"id": "study", "primary": False, "writable": True},
        ]

        self.assertEqual(
            select_calendar(calendars, "study"), calendars[2]
        )
        with self.assertRaisesRegex(CalendarSelectionError, "primary"):
            select_calendar(calendars, "primary")
        with self.assertRaisesRegex(CalendarSelectionError, "can edit"):
            select_calendar(calendars, "read-only")
        with self.assertRaisesRegex(CalendarSelectionError, "not found"):
            select_calendar(calendars, "missing")

    def test_reads_timed_and_all_day_events_across_pages(self):
        service = Mock()
        list_request = service.events.return_value.list
        list_request.return_value.execute.side_effect = [
            {
                "items": [
                    {
                        "id": "class-1",
                        "summary": "COSC 329 class",
                        "start": {"dateTime": "2026-12-09T14:00:00-08:00"},
                        "end": {"dateTime": "2026-12-09T15:30:00-08:00"},
                    }
                ],
                "nextPageToken": "page-2",
            },
            {
                "items": [
                    {
                        "id": "holiday-1",
                        "summary": "Study break",
                        "start": {"date": "2026-12-10"},
                        "end": {"date": "2026-12-11"},
                        "transparency": "transparent",
                    }
                ]
            },
        ]
        range_start = datetime(2026, 12, 7, tzinfo=timezone.utc)
        range_end = datetime(2026, 12, 14, tzinfo=timezone.utc)

        events = read_calendar_events(
            service, "study-calendar", range_start, range_end
        )

        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["title"], "COSC 329 class")
        self.assertEqual(events[0]["start"].utcoffset().total_seconds(), -28800)
        self.assertFalse(events[0]["all_day"])
        self.assertEqual(events[1]["start"], date(2026, 12, 10))
        self.assertEqual(events[1]["end"], date(2026, 12, 11))
        self.assertTrue(events[1]["all_day"])
        self.assertFalse(events[1]["busy"])
        self.assertEqual(
            [call.kwargs["pageToken"] for call in list_request.call_args_list],
            [None, "page-2"],
        )


class TestGoogleCalendarEventUpdate(unittest.TestCase):
    def setUp(self):
        self.service = Mock()
        self.calendar = {
            "id": "study-calendar", "primary": False, "writable": True
        }
        self.saved_event = {
            "event_id": "bsp12345", "calendar_id": "study-calendar"
        }
        zone = ZoneInfo("America/Vancouver")
        self.proposal = {
            "exam_title": "COSC 329 final",
            "action": "Light review",
            "start": datetime(2026, 12, 9, 16, tzinfo=zone),
            "end": datetime(2026, 12, 9, 17, tzinfo=zone),
            "time_zone": "America/Vancouver",
        }
        self.exam = {
            "title": "COSC 329 final",
            "date": date(2026, 12, 13),
            "time": time(14),
        }

    def test_updates_the_verified_event_without_changing_its_id(self):
        self.service.events.return_value.get.return_value.execute.return_value = {
            "id": "bsp12345",
            "extendedProperties": {"private": {
                "source": "bayesian-study-planner",
                "proposalKey": "bsp12345",
            }},
        }
        update = self.service.events.return_value.update
        update.return_value.execute.return_value = {
            "id": "bsp12345", "htmlLink": "https://calendar.google.com/event"
        }

        result = update_study_event(
            self.service, self.calendar, self.saved_event,
            self.proposal, self.exam
        )

        self.assertEqual(result["status"], "updated")
        self.assertEqual(result["event_id"], "bsp12345")
        update.assert_called_once()
        self.assertEqual(update.call_args.kwargs["eventId"], "bsp12345")
        self.assertEqual(
            update.call_args.kwargs["body"]["start"]["dateTime"],
            self.proposal["start"].isoformat(),
        )

    def test_rejects_an_event_not_created_by_this_app(self):
        self.service.events.return_value.get.return_value.execute.return_value = {
            "id": "bsp12345", "extendedProperties": {"private": {}}
        }

        with self.assertRaisesRegex(CalendarEventError, "created by this app"):
            update_study_event(
                self.service, self.calendar, self.saved_event,
                self.proposal, self.exam
            )
        self.service.events.return_value.update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
