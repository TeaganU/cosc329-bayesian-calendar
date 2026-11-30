import unittest
from datetime import date, time, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

from exams import get_exam_evidence


class TestApp(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(
            str(Path(__file__).with_name("app.py")), default_timeout=15
        ).run()

    def save_exam(self, title="COSC 329", days=4):
        self.app.text_input(key="exam_title").set_value(title)
        self.app.date_input(key="exam_date").set_value(date.today() + timedelta(days=days))
        self.app.time_input(key="exam_time").set_value(time(14))
        self.app.button(key="save_exam").click().run()

    def test_save_exam_details(self):
        self.save_exam("  COSC 329  ")
        self.assertFalse(self.app.exception)
        exam = self.app.session_state["exams"][0]
        self.assertEqual(exam["title"], "COSC 329")
        self.assertEqual(exam["date"], date.today() + timedelta(days=4))
        self.assertEqual(exam["time"], time(14))

    def test_reject_blank_title(self):
        self.save_exam("   ")
        self.assertEqual(self.app.error[0].value, "Enter an exam title.")
        self.assertEqual(self.app.session_state["exams"], [])

    def test_reject_past_date(self):
        self.save_exam(days=-1)
        self.assertEqual(self.app.error[0].value, "Exam date cannot be before today.")
        self.assertEqual(self.app.session_state["exams"], [])

    def test_save_student_evidence(self):
        self.app.selectbox(key="bayes").select("hard")
        self.app.selectbox(key="clustering").select("easy")
        self.app.selectbox(key="stress").select("high")
        self.save_exam()
        exam = self.app.session_state["exams"][0]
        days, evidence = get_exam_evidence(exam)
        self.assertEqual(days, 4)
        self.assertEqual(evidence, {
            "BayesDifficulty": "hard", "ClusteringDifficulty": "easy",
            "UtilityDifficulty": "medium", "CurrentStress": "high",
            "DaysRemaining": "moderate"
        })
        self.assertNotIn("DaysRemaining", exam["student_evidence"])

    def test_preserve_multiple_exams_across_reruns(self):
        self.save_exam("First exam")
        self.app.run()
        self.app.selectbox(key="selected_exam").select(None).run()
        self.app.selectbox(key="bayes").select("hard")
        self.save_exam("Second exam", days=7)
        self.app.run()
        exams = self.app.session_state["exams"]
        self.assertEqual([exam["title"] for exam in exams], ["First exam", "Second exam"])
        self.assertEqual(exams[0]["student_evidence"]["BayesDifficulty"], "medium")
        self.assertEqual(exams[1]["student_evidence"]["BayesDifficulty"], "hard")

    def test_select_and_edit_only_the_selected_exam(self):
        self.save_exam("First exam")
        self.app.selectbox(key="selected_exam").select(None).run()
        self.save_exam("Second exam", days=7)
        self.app.selectbox(key="selected_exam").select(0).run()
        self.assertEqual(self.app.text_input(key="exam_title").value, "First exam")
        self.assertEqual(self.app.date_input(key="exam_date").value, date.today() + timedelta(days=4))
        self.app.session_state["recommendation"] = {"action": "Rest"}
        self.app.selectbox(key="bayes").select("hard").run()
        self.assertIsNone(self.app.session_state["recommendation"])
        self.save_exam("Updated exam", days=6)
        exams = self.app.session_state["exams"]
        self.assertEqual(len(exams), 2)
        self.assertEqual(exams[0]["title"], "Updated exam")
        self.assertEqual(exams[0]["student_evidence"]["BayesDifficulty"], "hard")
        self.assertEqual(exams[1]["title"], "Second exam")
        self.app.selectbox(key="selected_exam").select(1).run()
        self.assertEqual(self.app.selectbox(key="bayes").value, "medium")
        self.assertFalse(self.app.exception)

    def test_invalid_edit_preserves_saved_exam(self):
        self.save_exam()
        self.save_exam("   ")
        self.assertEqual(self.app.session_state["exams"][0]["title"], "COSC 329")
        self.assertEqual(self.app.error[0].value, "Enter an exam title.")


if __name__ == "__main__":
    unittest.main()
