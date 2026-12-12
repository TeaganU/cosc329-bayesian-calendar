import unittest
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from calendar_plan import (
    CalendarConflictError,
    CalendarPlanError,
    choose_suggested_start,
    create_calendar_proposal,
    find_available_start_times,
    find_calendar_conflicts,
    set_proposal_start,
    validate_calendar_availability,
    validate_proposal_timing,
)


class TestCalendarPlan(unittest.TestCase):
    def test_suggested_start_avoids_busy_events_near_preferred_time(self):
        zone = ZoneInfo("America/Vancouver")
        now = datetime(2026, 12, 2, 9, tzinfo=zone)
        exam = {
            "date": date(2026, 12, 4), "time": time(9),
            "time_zone": "America/Vancouver",
        }
        proposal = create_calendar_proposal(
            {"title": "COSC 329", "time_zone": "America/Vancouver"},
            "Light review", date(2026, 12, 2), time(15)
        )
        events = [{
            "title": "Class", "all_day": False, "busy": True,
            "start": datetime(2026, 12, 2, 15, tzinfo=zone),
            "end": datetime(2026, 12, 2, 16, tzinfo=zone),
        }]

        selected = choose_suggested_start(proposal, exam, events, now)

        self.assertEqual(selected, time(16))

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

    def test_detects_timed_overlap_but_allows_touching_boundaries(self):
        proposal = create_calendar_proposal(
            {"title": "COSC 329", "time_zone": "America/Vancouver"},
            "Light review",
            date(2026, 12, 2),
            time(10),
        )
        zone = ZoneInfo("America/Vancouver")
        events = [
            {
                "title": "Earlier class", "all_day": False,
                "start": datetime(2026, 12, 2, 9, tzinfo=zone),
                "end": datetime(2026, 12, 2, 10, tzinfo=zone),
            },
            {
                "title": "Conflicting class", "all_day": False,
                "start": datetime(2026, 12, 2, 10, 30, tzinfo=zone),
                "end": datetime(2026, 12, 2, 11, 30, tzinfo=zone),
            },
            {
                "title": "Later class", "all_day": False,
                "start": datetime(2026, 12, 2, 11, tzinfo=zone),
                "end": datetime(2026, 12, 2, 12, tzinfo=zone),
            },
        ]

        conflicts = find_calendar_conflicts(proposal, events)

        self.assertEqual(
            [event["title"] for event in conflicts], ["Conflicting class"]
        )
        with self.assertRaisesRegex(
            CalendarConflictError, "Conflicting class"
        ):
            validate_calendar_availability(proposal, events)

    def test_all_day_events_are_busy_and_transparent_events_are_free(self):
        proposal = create_calendar_proposal(
            {"title": "COSC 329", "time_zone": "America/Vancouver"},
            "Focused study",
            date(2026, 12, 2),
            time(15),
        )
        zone = ZoneInfo("America/Vancouver")
        events = [
            {
                "title": "Reading week", "all_day": True,
                "start": date(2026, 12, 2), "end": date(2026, 12, 3),
            },
            {
                "title": "Available office hours", "all_day": False,
                "start": datetime(2026, 12, 2, 15, tzinfo=zone),
                "end": datetime(2026, 12, 2, 17, tzinfo=zone),
                "busy": False,
            },
        ]

        conflicts = find_calendar_conflicts(proposal, events)

        self.assertEqual(
            [event["title"] for event in conflicts], ["Reading week"]
        )

    def test_finds_only_times_that_fit_the_recommended_duration(self):
        zone = ZoneInfo("America/Vancouver")
        now = datetime(2026, 12, 2, 9, tzinfo=zone)
        exam = {
            "date": date(2026, 12, 2),
            "time": time(10),
            "time_zone": "America/Vancouver",
        }
        light = create_calendar_proposal(
            {"title": "COSC 329", "time_zone": "America/Vancouver"},
            "Light review", date(2026, 12, 2), time(9)
        )
        focused = create_calendar_proposal(
            {"title": "COSC 329", "time_zone": "America/Vancouver"},
            "Focused study", date(2026, 12, 2), time(9)
        )

        self.assertEqual(
            find_available_start_times(light, exam, [], now), [time(9)]
        )
        self.assertEqual(
            find_available_start_times(focused, exam, [], now), []
        )
        self.assertEqual(focused["action"], "Focused study")
        self.assertEqual(focused["duration_minutes"], 120)

    def test_session_cannot_run_past_the_end_of_today(self):
        zone = ZoneInfo("America/Vancouver")
        now = datetime(2026, 12, 2, 22, 55, tzinfo=zone)
        exam = {
            "date": date(2026, 12, 3),
            "time": time(12),
            "time_zone": "America/Vancouver",
        }
        proposal = create_calendar_proposal(
            {"title": "COSC 329", "time_zone": "America/Vancouver"},
            "Focused study", date(2026, 12, 2), time(23)
        )

        with self.assertRaisesRegex(CalendarPlanError, "end of today"):
            validate_proposal_timing(proposal, exam, now)
        self.assertEqual(
            find_available_start_times(proposal, exam, [], now), []
        )

    def test_rest_has_no_proposal(self):
        self.assertIsNone(
            create_calendar_proposal({"title": "COSC 329"}, "Rest", date(2026, 12, 2))
        )


if __name__ == "__main__":
    unittest.main()
