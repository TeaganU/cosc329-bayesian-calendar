import unittest
from datetime import date, timedelta
from unittest.mock import patch

from exam_dates import get_exam_timing, parse_date


class TestExamDates(unittest.TestCase):
    def test_parse_valid_dates(self):
        self.assertEqual(parse_date("2026-12-04"), date(2026, 12, 4))
        self.assertEqual(parse_date("2028-02-29"), date(2028, 2, 29))

    def test_reject_invalid_dates_and_formats(self):
        for value in ["", "2026-02-29", "2026-04-31", "2026-13-01",
                      "12/04/2026", "20261204", "2026-W49-5", "2026-12-4",
                      "2026-12-04T09:00:00"]:
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
                    parse_date(value)

    def test_category_boundaries(self):
        today = date(2026, 11, 30)
        for days, category in [(0, "near"), (1, "near"), (2, "near"),
                               (3, "moderate"), (6, "moderate"),
                               (7, "far"), (30, "far")]:
            with self.subTest(days=days):
                exam_date = today + timedelta(days=days)
                self.assertEqual(get_exam_timing(exam_date, today), (days, category))

    def test_calendar_rollovers(self):
        cases = [
            (date(2026, 12, 31), date(2027, 1, 3), (3, "moderate")),
            (date(2028, 2, 28), date(2028, 3, 1), (2, "near")),
            (date(2027, 2, 28), date(2027, 3, 1), (1, "near"))
        ]
        for today, exam_date, expected in cases:
            with self.subTest(today=today):
                self.assertEqual(get_exam_timing(exam_date, today), expected)

    def test_reject_past_exam(self):
        with self.assertRaisesRegex(ValueError, "before today"):
            get_exam_timing(date(2026, 11, 29), date(2026, 11, 30))

    def test_default_uses_local_today(self):
        with patch("exam_dates.date") as mock_date:
            mock_date.today.return_value = date(2026, 11, 30)
            self.assertEqual(get_exam_timing(date(2026, 12, 4)), (4, "moderate"))


if __name__ == "__main__":
    unittest.main()
