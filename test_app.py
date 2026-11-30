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
        self.assertEqual(self.app.session_state["active_tab"], "Recommendation")

    def test_reject_blank_title(self):
        self.save_exam("   ")
        self.assertEqual(self.app.error[0].value, "Enter an exam title.")
        self.assertEqual(self.app.session_state["exams"], [])

    def test_reject_past_date(self):
        self.save_exam(days=-1)
        self.assertEqual(self.app.error[0].value, "Exam date cannot be before today.")
        self.assertEqual(self.app.session_state["exams"], [])

    def test_save_student_evidence(self):
        self.app.radio(key="bayes").set_value("hard")
        self.app.radio(key="clustering").set_value("easy")
        self.app.radio(key="stress").set_value("high")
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

    def test_form_uses_student_friendly_wording(self):
        skill_labels = {
            "bayes": "Updating a probability when you learn something new",
            "clustering": "Grouping similar data points",
            "utility": "Comparing the benefits and costs of a choice"
        }
        for key, label in skill_labels.items():
            radio = self.app.radio(key=key)
            self.assertEqual(radio.label, label)
            self.assertEqual(radio.options, ["Confident", "Need review", "Need help"])
        stress = self.app.radio(key="stress")
        self.assertEqual(stress.options, ["Calm", "Some pressure", "Overwhelmed"])

    def test_preserve_multiple_exams_across_reruns(self):
        self.save_exam("First exam")
        self.app.run()
        self.app.button(key="add_exam").click().run()
        self.assertEqual(self.app.text_input(key="exam_title").value, "")
        self.assertEqual(self.app.session_state["active_tab"], "Exam details")
        self.app.radio(key="bayes").set_value("hard")
        self.save_exam("Second exam", days=7)
        self.app.run()
        exams = self.app.session_state["exams"]
        self.assertEqual([exam["title"] for exam in exams], ["First exam", "Second exam"])
        self.assertEqual(exams[0]["student_evidence"]["BayesDifficulty"], "medium")
        self.assertEqual(exams[1]["student_evidence"]["BayesDifficulty"], "hard")

    def test_select_and_edit_only_the_selected_exam(self):
        self.save_exam("First exam")
        self.app.button(key="add_exam").click().run()
        self.save_exam("Second exam", days=7)
        self.app.selectbox(key="selected_exam").select(0).run()
        self.assertEqual(self.app.text_input(key="exam_title").value, "First exam")
        self.assertEqual(self.app.date_input(key="exam_date").value, date.today() + timedelta(days=4))
        self.app.session_state["recommendation"] = {"action": "Rest"}
        self.app.radio(key="bayes").set_value("hard").run()
        self.assertIsNone(self.app.session_state["recommendation"])
        self.save_exam("Updated exam", days=6)
        exams = self.app.session_state["exams"]
        self.assertEqual(len(exams), 2)
        self.assertEqual(exams[0]["title"], "Updated exam")
        self.assertEqual(exams[0]["student_evidence"]["BayesDifficulty"], "hard")
        self.assertEqual(exams[1]["title"], "Second exam")
        self.app.selectbox(key="selected_exam").select(1).run()
        self.assertEqual(self.app.radio(key="bayes").value, "medium")
        self.assertFalse(self.app.exception)

    def test_invalid_edit_preserves_saved_exam(self):
        self.save_exam()
        self.save_exam("   ")
        self.assertEqual(self.app.session_state["exams"][0]["title"], "COSC 329")
        self.assertEqual(self.app.error[0].value, "Enter an exam title.")

    def test_difficulty_profiles_produce_expected_recommendations(self):
        cases = [
            (("easy", "easy", "easy"), "Rest", ["0.7300", "-0.6300", "-2.9100"]),
            (("hard", "easy", "medium"), "Light review", ["1.0100", "2.1900", "1.4800"]),
            (("hard", "hard", "hard"), "Focused study", ["1.2640", "2.0160", "3.7320"])
        ]
        for difficulties, action, utilities in cases:
            with self.subTest(action=action):
                for key, difficulty in zip(["bayes", "clustering", "utility"], difficulties):
                    self.app.radio(key=key).set_value(difficulty)
                self.save_exam()
                self.app.button(key="recommend").click().run()
                self.assertFalse(self.app.exception)
                self.assertEqual(self.app.session_state["recommendation"]["action"], action)
                self.assertIn(action, [heading.value for heading in self.app.subheader])
                self.assertEqual(self.app.table[0].value["Expected utility"].tolist(), utilities)

    def test_edit_requires_saving_before_recalculation(self):
        self.save_exam()
        self.app.button(key="recommend").click().run()
        self.app.radio(key="stress").set_value("high").run()
        self.assertIsNone(self.app.session_state["recommendation"])
        self.assertTrue(self.app.button(key="recommend").disabled)
        self.app.button(key="save_exam").click().run()
        self.assertFalse(self.app.button(key="recommend").disabled)
        self.app.button(key="recommend").click().run()
        self.assertIsNotNone(self.app.session_state["recommendation"])

    def test_switching_exams_clears_recommendation(self):
        self.save_exam("First exam")
        self.app.button(key="recommend").click().run()
        self.app.button(key="add_exam").click().run()
        self.assertIsNone(self.app.session_state["recommendation"])
        self.save_exam("Second exam", days=7)
        self.app.button(key="recommend").click().run()
        self.assertEqual(self.app.metric[0].value, "7")
        self.app.selectbox(key="selected_exam").select(0).run()
        self.assertIsNone(self.app.session_state["recommendation"])
        self.assertEqual(self.app.metric[0].value, "4")

    def test_previous_day_recommendation_is_cleared(self):
        self.save_exam()
        self.app.button(key="recommend").click().run()
        result = self.app.session_state["recommendation"]
        result["date"] = date.today() - timedelta(days=1)
        self.app.run()
        self.assertIsNone(self.app.session_state["recommendation"])

    def test_explanation_shows_inferred_probabilities_and_limits(self):
        self.app.radio(key="bayes").set_value("hard")
        self.app.radio(key="clustering").set_value("easy")
        self.save_exam()
        self.app.button(key="recommend").click().run()
        self.assertEqual(self.app.expander[0].label, "Why this recommendation?")
        marginals = self.app.table[1].value
        self.assertEqual(marginals["Exam readiness"].tolist(), ["0.3000", "0.5000", "0.2000"])
        self.assertEqual(marginals["Cramming risk"].tolist(), ["0.2950", "0.4000", "0.3050"])
        joint = self.app.table[2].value
        self.assertEqual(len(joint), 9)
        self.assertAlmostEqual(joint["Probability"].astype(float).sum(), 1)
        explanation = " ".join(element.value for element in self.app.markdown)
        self.assertIn("handcrafted assumptions", explanation)
        self.assertIn("future cost of postponing study", explanation)


if __name__ == "__main__":
    unittest.main()
