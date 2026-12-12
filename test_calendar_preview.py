import unittest
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from calendar_preview import (
    assign_event_lanes, build_calendar_events, build_week_calendar_html,
    get_week_dates
)
from calendar_plan import get_exam_key


class TestCalendarPreview(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 12, 2)
        self.exam = {
            "title": "COSC 329 final", "date": date(2026, 12, 4),
            "time": time(14), "student_evidence": {}
        }
        self.proposal = {
            "status": "unsaved", "exam_title": "COSC 329 final",
            "exam_key": get_exam_key(self.exam),
            "date": self.today, "action": "Light review", "duration_minutes": 60,
            "start": datetime(
                2026, 12, 2, 15, tzinfo=ZoneInfo("America/Vancouver")
            ),
            "end": datetime(
                2026, 12, 2, 16, tzinfo=ZoneInfo("America/Vancouver")
            ),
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
        self.assertEqual([event["kind"] for event in events].count("sample"), 11)
        self.assertEqual([event["kind"] for event in events].count("exam"), 1)
        self.assertEqual([event["kind"] for event in events].count("proposal"), 1)

        calendar = build_week_calendar_html(events, self.today)
        self.assertIn("COSC 329 class", calendar)
        self.assertIn("Database systems class", calendar)
        self.assertIn("Algorithms lab", calendar)
        self.assertIn("Gym", calendar)
        self.assertIn("COSC 329 final exam", calendar)
        self.assertIn("Light review", calendar)
        self.assertIn("Selected · 60 min", calendar)
        self.assertIn("3–4 PM", calendar)
        self.assertIn("planner-hour-line", calendar)
        self.assertIn("12 AM", calendar)
        self.assertIn("11 PM", calendar)
        self.assertIn("viewport.scrollTop = 576", calendar)
        self.assertIn('tabindex="0"', calendar)

    def test_proposal_block_uses_action_duration(self):
        focused = self.proposal | {
            "action": "Focused study", "duration_minutes": 120,
            "end": self.proposal["end"].replace(hour=17),
        }
        events = build_calendar_events(
            [], focused, self.today, include_samples=False
        )
        proposal = events[0]
        self.assertEqual(proposal["start"], time(15))
        self.assertEqual(proposal["end"], time(17))
        calendar = build_week_calendar_html(events, self.today)
        self.assertIn("3–5 PM", calendar)
        self.assertNotIn("Simulated 3–5 PM", calendar)
        self.assertIn('data-draggable="true"', calendar)
        self.assertIn("plannerSelectStart", calendar)
        self.assertIn("pointerdown", calendar)
        self.assertNotIn("sessionStorage", calendar)

    def test_overlapping_events_use_separate_lanes(self):
        events = [
            {"start_minutes": 840, "end_minutes": 930},
            {"start_minutes": 900, "end_minutes": 1020},
            {"start_minutes": 930, "end_minutes": 960},
        ]
        assign_event_lanes(events)
        self.assertEqual(
            [(event["lane"], event["lane_count"]) for event in events],
            [(0, 2), (1, 2), (0, 2)],
        )

        overlapping_exam = self.exam | {
            "date": self.today,
            "time": time(15),
        }
        calendar_events = build_calendar_events(
            [overlapping_exam], self.proposal, self.today, include_samples=False
        )
        calendar = build_week_calendar_html(calendar_events, self.today)
        self.assertEqual(
            calendar.count("width:calc(7.142857% - 6px)"),
            2,
        )

    def test_short_events_hide_text_that_cannot_fit(self):
        events = [
            {
                "date": self.today, "start": time(9), "end": time(9, 30),
                "title": "Thirty minute event", "meta": "Personal",
                "kind": "google",
            },
            {
                "date": self.today, "start": time(10), "end": time(11),
                "title": "One hour event", "meta": "Personal",
                "kind": "google",
            },
            {
                "date": self.today, "start": time(12), "end": time(13, 30),
                "title": "Ninety minute event", "meta": "Personal",
                "kind": "google",
            },
            {
                "date": self.today, "start": time(14), "end": time(16),
                "title": "Two hour event", "meta": "Personal",
                "kind": "google",
            },
        ]

        calendar = build_week_calendar_html(events, self.today)

        self.assertIn('class="planner-event google tiny"', calendar)
        self.assertIn('class="planner-event google compact"', calendar)
        self.assertIn('class="planner-event google medium"', calendar)
        self.assertIn('class="planner-event google"', calendar)
        self.assertIn(
            '<div class="planner-title">Thirty minute event</div>'
            '<div class="planner-time">9–9:30 AM</div>',
            calendar,
        )
        self.assertIn(".planner-event.compact .planner-meta", calendar)
        self.assertIn(".planner-event.tiny .planner-time", calendar)

    def test_current_time_marker_uses_today_and_current_time(self):
        current = datetime(2026, 12, 2, 14, 30)
        calendar = build_week_calendar_html([], self.today, current)
        self.assertIn('class="planner-now-line"', calendar)
        self.assertIn("Current time: 2:30 PM", calendar)
        self.assertIn("top:696.00px", calendar)
        self.assertIn("left:28.571429%", calendar)

        next_week = build_week_calendar_html(
            [], self.today, datetime(2026, 12, 9, 14, 30)
        )
        self.assertNotIn('class="planner-now-line"', next_week)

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

    def test_calendar_without_proposal_starts_near_eight_am(self):
        calendar = build_week_calendar_html([], self.today)
        self.assertIn("viewport.scrollTop = 372", calendar)

    def test_google_events_are_added_to_the_preview(self):
        zone = ZoneInfo("America/Vancouver")
        google_events = [
            {
                "id": "class-1", "title": "COSC 329 lab", "all_day": False,
                "start": datetime(2026, 12, 2, 10, tzinfo=zone),
                "end": datetime(2026, 12, 2, 11, 30, tzinfo=zone),
            },
            {
                "id": "break-1", "title": "Study break", "all_day": True,
                "start": date(2026, 12, 3), "end": date(2026, 12, 4),
            },
        ]

        events = build_calendar_events(
            [], None, self.today, include_samples=False,
            google_events=google_events
        )

        self.assertEqual([event["kind"] for event in events], ["google", "google"])
        self.assertEqual(events[0]["start"], time(10))
        self.assertEqual(events[0]["end"], time(11, 30))
        self.assertEqual(events[1]["meta"], "Google Calendar · All day")

    def test_google_events_use_the_planner_time_zone(self):
        toronto = ZoneInfo("America/Toronto")
        google_events = [{
            "id": "remote-1", "title": "Remote lecture", "all_day": False,
            "start": datetime(2026, 12, 2, 10, tzinfo=toronto),
            "end": datetime(2026, 12, 2, 11, tzinfo=toronto),
        }]

        events = build_calendar_events(
            [], None, self.today, include_samples=False,
            google_events=google_events, time_zone="America/Vancouver"
        )

        self.assertEqual(events[0]["date"], date(2026, 12, 2))
        expected_start = google_events[0]["start"].astimezone(
            ZoneInfo("America/Vancouver")
        ).time().replace(tzinfo=None)
        expected_end = google_events[0]["end"].astimezone(
            ZoneInfo("America/Vancouver")
        ).time().replace(tzinfo=None)
        self.assertEqual(events[0]["start"], expected_start)
        self.assertEqual(events[0]["end"], expected_end)

    def test_overnight_google_event_is_split_across_both_days(self):
        zone = ZoneInfo("America/Vancouver")
        google_events = [{
            "id": "shift-1", "title": "Work shift", "all_day": False,
            "start": datetime(2026, 12, 2, 23, 30, tzinfo=zone),
            "end": datetime(2026, 12, 3, 1, 30, tzinfo=zone),
        }]

        events = build_calendar_events(
            [], None, self.today, include_samples=False,
            google_events=google_events
        )
        calendar = build_week_calendar_html(events, self.today)

        self.assertEqual([event["date"] for event in events], [
            date(2026, 12, 2), date(2026, 12, 3)
        ])
        self.assertTrue(events[0]["ends_at_day_boundary"])
        self.assertEqual(events[1]["start"], time.min)
        self.assertIn("11:30 PM–12 AM", calendar)
        self.assertIn("12–1:30 AM", calendar)

    def test_multi_day_all_day_event_uses_the_all_day_row(self):
        google_events = [{
            "id": "break-1", "title": "Reading break", "all_day": True,
            "start": date(2026, 12, 2), "end": date(2026, 12, 4),
        }]

        events = build_calendar_events(
            [], None, self.today, include_samples=False,
            google_events=google_events
        )
        calendar = build_week_calendar_html(events, self.today)

        self.assertEqual([event["date"] for event in events], [
            date(2026, 12, 2), date(2026, 12, 3)
        ])
        self.assertTrue(all(event["all_day"] for event in events))
        self.assertEqual(calendar.count("planner-all-day-event google"), 2)
        self.assertIn('data-end-minutes="1440"', calendar)
        self.assertIn("All day", calendar)

    def test_saved_exam_is_not_repeated_beside_its_google_event(self):
        zone = ZoneInfo("America/Vancouver")
        self.exam["exam_calendar_event"] = {"event_id": "exam-1"}
        google_events = [{
            "id": "exam-1", "title": "COSC 329 final exam", "all_day": False,
            "start": datetime(2026, 12, 4, 14, tzinfo=zone),
            "end": datetime(2026, 12, 4, 16, tzinfo=zone),
        }]

        events = build_calendar_events(
            [self.exam], None, self.today, include_samples=False,
            google_events=google_events
        )

        self.assertEqual([event["kind"] for event in events], ["google"])

    def test_linked_calendar_exam_is_not_repeated_and_is_selectable(self):
        zone = ZoneInfo("America/Vancouver")
        self.exam["source_calendar_event"] = {
            "event_id": "existing-exam", "calendar_id": "primary"
        }
        google_events = [{
            "id": "existing-exam", "calendar_id": "primary",
            "calendar_name": "Personal", "title": "COSC 329 final",
            "all_day": False,
            "start": datetime(2026, 12, 4, 14, tzinfo=zone),
            "end": datetime(2026, 12, 4, 16, tzinfo=zone),
        }]

        events = build_calendar_events(
            [self.exam], None, self.today, include_samples=False,
            google_events=google_events
        )
        calendar = build_week_calendar_html(events, self.today)

        self.assertEqual([event["kind"] for event in events], ["google"])
        self.assertIn('data-event-id="existing-exam"', calendar)
        self.assertIn('data-calendar-id="primary"', calendar)
        self.assertIn("window.plannerSelectEvent", calendar)

    def test_saved_study_session_replaces_the_draggable_proposal(self):
        zone = ZoneInfo("America/Vancouver")
        self.exam["calendar_event"] = {
            "event_id": "study-1",
            "start": datetime(2026, 12, 2, 15, tzinfo=zone),
        }
        google_events = [{
            "id": "study-1", "title": "Light review for COSC 329 final",
            "all_day": False,
            "start": datetime(2026, 12, 2, 15, tzinfo=zone),
            "end": datetime(2026, 12, 2, 16, tzinfo=zone),
        }]

        events = build_calendar_events(
            [self.exam], self.proposal, self.today, include_samples=False,
            google_events=google_events
        )

        self.assertEqual([event["kind"] for event in events], ["google", "exam"])
        self.assertFalse(any(event["kind"] == "proposal" for event in events))

    def test_saved_session_for_same_title_does_not_hide_another_exam(self):
        zone = ZoneInfo("America/Vancouver")
        self.exam["calendar_event"] = {
            "event_id": "study-1",
            "start": datetime(2026, 12, 2, 15, tzinfo=zone),
        }
        other_exam = self.exam | {
            "date": date(2026, 12, 6),
            "time": time(9),
        }
        other_exam.pop("calendar_event")
        other_proposal = self.proposal | {
            "exam_key": get_exam_key(other_exam),
        }
        google_events = [{
            "id": "study-1", "title": "Light review for COSC 329 final",
            "all_day": False,
            "start": datetime(2026, 12, 2, 15, tzinfo=zone),
            "end": datetime(2026, 12, 2, 16, tzinfo=zone),
        }]

        events = build_calendar_events(
            [self.exam, other_exam], other_proposal, self.today,
            include_samples=False, google_events=google_events
        )

        self.assertTrue(any(event["kind"] == "proposal" for event in events))


if __name__ == "__main__":
    unittest.main()
