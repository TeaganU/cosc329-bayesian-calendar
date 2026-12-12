import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from unittest.mock import patch

from planner import main


class TestPlanner(unittest.TestCase):
    def setUp(self):
        self.arguments = [
            "--exam-date", "2026-12-04", "--today", "2026-11-30",
            "--bayes-answer", "incorrect", "--clustering-answer", "correct",
            "--utility-answer", "not_sure", "--stress", "medium"
        ]

    def test_date_drives_inference_and_action(self):
        # Compare the documented mixed student across time categories
        cases = [
            ("2026-12-02", "2 (near)", "Light review", "1.3781", "1.7124", "1.1778"),
            ("2026-12-04", "4 (moderate)", "Light review", "1.0572", "2.0333", "1.8195"),
            ("2026-12-07", "7 (far)", "Focused study", "0.7258", "2.3647", "2.4823")
        ]
        for exam_date, timing, action, rest, review, focused in cases:
            with self.subTest(exam_date=exam_date):
                arguments = self.arguments.copy()
                arguments[1] = exam_date
                output = io.StringIO()
                with redirect_stdout(output):
                    main(arguments)
                text = output.getvalue()
                self.assertIn(f"Days remaining: {timing}", text)
                self.assertIn(f"Rest: {rest}", text)
                self.assertIn(f"Light review: {review}", text)
                self.assertIn(f"Focused study: {focused}", text)
                self.assertIn(f"Selected action: {action}", text)
                self.assertIn("No calendar event has been created.", text)

    def test_default_uses_local_today(self):
        arguments = self.arguments[:2] + self.arguments[4:]
        output = io.StringIO()
        with patch("planner.date") as mock_date, redirect_stdout(output):
            mock_date.today.return_value = date(2026, 11, 30)
            main(arguments)
        self.assertIn("Today: 2026-11-30", output.getvalue())
        self.assertIn("Days remaining: 4 (moderate)", output.getvalue())

    def test_reject_invalid_inputs_before_inference(self):
        date_message = "Use a valid date in YYYY-MM-DD format."
        cases = [
            ("--exam-date", "2026-02-29", f"argument --exam-date: {date_message}"),
            ("--exam-date", "2026-11-29", "Exam date cannot be before today."),
            ("--today", "yesterday", f"argument --today: {date_message}"),
            ("--bayes-answer", "unknown", "argument --bayes-answer: invalid choice"),
            ("--stress", "unknown", "argument --stress: invalid choice")
        ]
        for option, value, message in cases:
            with self.subTest(option=option, value=value):
                arguments = self.arguments.copy()
                arguments[arguments.index(option) + 1] = value
                output = io.StringIO()
                with patch("planner.build_model") as build_model:
                    with redirect_stderr(output), self.assertRaises(SystemExit) as error:
                        main(arguments)
                    self.assertEqual(error.exception.code, 2)
                    self.assertIn(message, output.getvalue())
                    build_model.assert_not_called()


if __name__ == "__main__":
    unittest.main()
