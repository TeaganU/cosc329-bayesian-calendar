import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from streamlit.testing.v1 import AppTest

from exams import get_exam_evidence

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class TestApp(unittest.TestCase):
    def setUp(self):
        self.calendar_now = datetime.combine(
            date.today(), time(9), tzinfo=ZoneInfo("America/Vancouver")
        )
        datetime_patch = patch("calendar_plan.datetime", wraps=datetime)
        calendar_datetime = datetime_patch.start()
        calendar_datetime.now.return_value = self.calendar_now
        self.addCleanup(datetime_patch.stop)
        self.app = AppTest.from_file(
            str(PROJECT_ROOT / "app.py"), default_timeout=15
        ).run()

    def save_exam(self, title="COSC 329", days=4):
        self.app.text_input(key="exam_title").set_value(title)
        self.app.date_input(key="exam_date").set_value(date.today() + timedelta(days=days))
        self.app.time_input(key="exam_time").set_value(time(14))
        for key in ["bayes_answer", "clustering_answer", "utility_answer"]:
            radio = self.app.radio(key=key)
            if radio.value is None:
                radio.set_value("correct")
        self.app.button(key="save_exam").click().run()

    def test_save_exam_details(self):
        self.save_exam("  COSC 329  ")
        self.assertFalse(self.app.exception)
        exam = self.app.session_state["exams"][0]
        self.assertEqual(exam["title"], "COSC 329")
        self.assertEqual(exam["date"], date.today() + timedelta(days=4))
        self.assertEqual(exam["time"], time(14))
        self.assertEqual(exam["time_zone"], "America/Vancouver")
        self.assertEqual(self.app.session_state["active_tab"], "Recommendation")

    def test_reject_blank_title(self):
        self.save_exam("   ")
        self.assertEqual(self.app.error[0].value, "Enter an exam title.")
        self.assertEqual(self.app.session_state["exams"], [])

    def test_reject_past_date(self):
        self.save_exam(days=-1)
        self.assertEqual(self.app.error[0].value, "Exam date cannot be before today.")
        self.assertEqual(self.app.session_state["exams"], [])

    def test_reject_unanswered_check_in(self):
        self.app.text_input(key="exam_title").set_value("COSC 329")
        self.app.button(key="save_exam").click().run()
        self.assertEqual(self.app.error[0].value, "Answer every knowledge-check question.")
        self.assertEqual(self.app.session_state["exams"], [])

    def test_save_student_evidence(self):
        self.app.radio(key="bayes_answer").set_value("incorrect")
        self.app.radio(key="clustering_answer").set_value("correct")
        self.app.radio(key="utility_answer").set_value("not_sure")
        self.app.radio(key="stress").set_value("high")
        self.save_exam()
        exam = self.app.session_state["exams"][0]
        days, evidence = get_exam_evidence(exam)
        self.assertEqual(days, 4)
        self.assertEqual(evidence, {
            "BayesAnswer": "incorrect", "ClusteringAnswer": "correct",
            "UtilityAnswer": "not_sure", "CurrentStress": "high",
            "DaysRemaining": "moderate"
        })
        self.assertNotIn("DaysRemaining", exam["student_evidence"])

    def test_form_uses_three_question_check_in(self):
        questions = {
            "bayes_answer": "A software bug is uncommon.",
            "clustering_answer": "Points A = (1,1), B = (1,2), and C = (8,8).",
            "utility_answer": "Plan A has a 50% chance of utility 8"
        }
        for key, question_start in questions.items():
            radio = self.app.radio(key=key)
            self.assertTrue(radio.label.startswith(question_start))
            self.assertIsNone(radio.value)
            self.assertIn("I'm not sure.", radio.options)
        stress = self.app.radio(key="stress")
        self.assertEqual(stress.options, ["Calm", "Some pressure", "Overwhelmed"])

    def test_preserve_multiple_exams_across_reruns(self):
        self.save_exam("First exam")
        self.app.run()
        self.app.button(key="add_exam").click().run()
        self.assertEqual(self.app.text_input(key="exam_title").value, "")
        self.assertEqual(self.app.session_state["active_tab"], "Exam details")
        self.app.radio(key="bayes_answer").set_value("not_sure")
        self.save_exam("Second exam", days=7)
        self.app.run()
        exams = self.app.session_state["exams"]
        self.assertEqual([exam["title"] for exam in exams], ["First exam", "Second exam"])
        self.assertEqual(exams[0]["student_evidence"]["BayesAnswer"], "correct")
        self.assertEqual(exams[1]["student_evidence"]["BayesAnswer"], "not_sure")

    def test_select_and_edit_only_the_selected_exam(self):
        self.save_exam("First exam")
        self.app.button(key="add_exam").click().run()
        self.save_exam("Second exam", days=7)
        self.app.selectbox(key="selected_exam").select(0).run()
        self.assertEqual(self.app.text_input(key="exam_title").value, "First exam")
        self.assertEqual(self.app.date_input(key="exam_date").value, date.today() + timedelta(days=4))
        self.app.session_state["recommendation"] = {"action": "Rest"}
        self.app.radio(key="bayes_answer").set_value("incorrect").run()
        self.assertIsNone(self.app.session_state["recommendation"])
        self.save_exam("Updated exam", days=6)
        exams = self.app.session_state["exams"]
        self.assertEqual(len(exams), 2)
        self.assertEqual(exams[0]["title"], "Updated exam")
        self.assertEqual(exams[0]["student_evidence"]["BayesAnswer"], "incorrect")
        self.assertEqual(exams[1]["title"], "Second exam")
        self.app.selectbox(key="selected_exam").select(1).run()
        self.assertEqual(self.app.radio(key="bayes_answer").value, "correct")
        self.assertFalse(self.app.exception)

    def test_invalid_edit_preserves_saved_exam(self):
        self.save_exam()
        self.save_exam("   ")
        self.assertEqual(self.app.session_state["exams"][0]["title"], "COSC 329")
        self.assertEqual(self.app.error[0].value, "Enter an exam title.")

    def test_answer_profiles_produce_expected_recommendations(self):
        cases = [
            (("correct", "correct", "correct"), "Rest"),
            (("incorrect", "correct", "not_sure"), "Light review"),
            (("not_sure", "incorrect", "not_sure"), "Focused study")
        ]
        for answers, action in cases:
            with self.subTest(action=action):
                keys = ["bayes_answer", "clustering_answer", "utility_answer"]
                for key, answer in zip(keys, answers):
                    self.app.radio(key=key).set_value(answer)
                self.save_exam()
                self.app.button(key="recommend").click().run()
                self.assertFalse(self.app.exception)
                self.assertEqual(self.app.session_state["recommendation"]["action"], action)
                self.assertIn(action, [heading.value for heading in self.app.subheader])

    def test_demo_scenarios_use_same_context_and_different_actions(self):
        cases = {
            "advanced": (
                ("correct", "correct", "correct"), "Rest"
            ),
            "mixed": (
                ("incorrect", "correct", "not_sure"), "Light review"
            ),
            "struggling": (
                ("not_sure", "incorrect", "not_sure"), "Focused study"
            ),
        }
        app = AppTest.from_file(
            str(PROJECT_ROOT / "app.py"), default_timeout=15
        ).run()
        for scenario, (answers, action) in cases.items():
            with self.subTest(scenario=scenario):
                app.button(key=f"demo_{scenario}").click().run()

                self.assertEqual(len(app.session_state["exams"]), 1)
                exam = app.session_state["exams"][0]
                self.assertEqual(exam["demo_scenario"], scenario)
                evidence = exam["student_evidence"]
                self.assertEqual(exam["date"], date.today() + timedelta(days=4))
                self.assertEqual(exam["time"], time(9))
                self.assertEqual(evidence["CurrentStress"], "medium")
                self.assertEqual(
                    (
                        evidence["BayesAnswer"], evidence["ClusteringAnswer"],
                        evidence["UtilityAnswer"]
                    ),
                    answers,
                )
                self.assertEqual(app.session_state["active_tab"], "Recommendation")

                app.button(key="recommend").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state["recommendation"]["action"], action)

    def test_recommendation_creates_only_an_unsaved_calendar_proposal(self):
        self.app.radio(key="bayes_answer").set_value("incorrect")
        self.app.radio(key="clustering_answer").set_value("correct")
        self.app.radio(key="utility_answer").set_value("not_sure")
        self.save_exam()
        self.app.button(key="recommend").click().run()

        proposal = self.app.session_state["calendar_proposal"]
        self.assertEqual({
            key: proposal[key] for key in [
                "status", "exam_title", "date", "action", "duration_minutes"
            ]
        }, {
            "status": "unsaved",
            "exam_title": "COSC 329",
            "date": date.today(),
            "action": "Light review",
            "duration_minutes": 60
        })
        self.assertEqual(proposal["start"].time(), time(15))
        self.assertEqual(proposal["end"].time(), time(16))
        self.assertNotIn("event_id", proposal)
        self.app.run()
        self.assertEqual(self.app.session_state["calendar_proposal"], proposal)

    def test_user_selects_study_start_time(self):
        self.app.radio(key="bayes_answer").set_value("incorrect")
        self.app.radio(key="clustering_answer").set_value("correct")
        self.app.radio(key="utility_answer").set_value("not_sure")
        self.save_exam()
        self.app.button(key="recommend").click().run()

        self.app.time_input(key="study_start_time").set_value(time(16, 30)).run()

        proposal = self.app.session_state["calendar_proposal"]
        self.assertEqual(proposal["start"].time(), time(16, 30))
        self.assertEqual(proposal["end"].time(), time(17, 30))

    def test_dragged_time_is_applied_before_the_time_widget_renders(self):
        self.app.radio(key="bayes_answer").set_value("incorrect")
        self.app.radio(key="clustering_answer").set_value("correct")
        self.app.radio(key="utility_answer").set_value("not_sure")
        self.save_exam()
        self.app.button(key="recommend").click().run()

        self.app.session_state["pending_study_start_time"] = time(16, 45)
        self.app.run()

        proposal = self.app.session_state["calendar_proposal"]
        self.assertFalse(self.app.exception)
        self.assertEqual(
            self.app.time_input(key="study_start_time").value, time(16, 45)
        )
        self.assertEqual(proposal["start"].time(), time(16, 45))
        self.assertEqual(proposal["end"].time(), time(17, 45))
        self.assertNotIn("pending_study_start_time", self.app.session_state)

    def test_sample_calendar_events_are_hidden_by_default(self):
        self.app.radio(key="bayes_answer").set_value("incorrect")
        self.app.radio(key="clustering_answer").set_value("correct")
        self.app.radio(key="utility_answer").set_value("not_sure")
        self.save_exam()
        self.app.button(key="recommend").click().run()

        self.assertFalse(self.app.session_state["show_sample_calendar"])

    def test_rest_creates_no_calendar_proposal(self):
        self.save_exam()
        self.app.button(key="recommend").click().run()
        self.assertEqual(self.app.session_state["recommendation"]["action"], "Rest")
        self.assertIsNone(self.app.session_state["calendar_proposal"])

    def test_edit_requires_saving_before_recalculation(self):
        self.save_exam()
        self.app.button(key="recommend").click().run()
        self.app.radio(key="stress").set_value("high").run()
        self.assertIsNone(self.app.session_state["recommendation"])
        self.assertIsNone(self.app.session_state["calendar_proposal"])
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
        from app import build_joint_probability_heatmap

        self.app.radio(key="bayes_answer").set_value("incorrect")
        self.app.radio(key="clustering_answer").set_value("correct")
        self.app.radio(key="utility_answer").set_value("not_sure")
        self.save_exam()
        self.app.button(key="recommend").click().run()
        self.assertEqual(self.app.expander[0].label, "Technical calculation details")
        difficulties = self.app.table[1].value
        self.assertEqual(difficulties["Concept"].tolist(), [
            "Bayesian reasoning", "Clustering", "Expected utility"
        ])
        marginals = self.app.table[2].value
        self.assertAlmostEqual(marginals["Exam readiness"].astype(float).sum(), 1, places=3)
        self.assertAlmostEqual(marginals["Cramming risk"].astype(float).sum(), 1, places=3)
        belief = self.app.session_state["recommendation"]["belief"]
        joint = build_joint_probability_heatmap(belief)["data"]["values"]
        self.assertEqual(len(joint), 9)
        self.assertAlmostEqual(
            sum(outcome["Probability"] for outcome in joint), 1, places=3
        )
        explanation = " ".join(element.value for element in self.app.markdown)
        self.assertIn("handcrafted assumptions", explanation)
        self.assertIn("lightweight evidence", explanation)
        self.assertIn("future cost of postponing study", explanation)

    def test_course_style_result_summary(self):
        self.app.radio(key="bayes_answer").set_value("incorrect")
        self.app.radio(key="clustering_answer").set_value("correct")
        self.app.radio(key="utility_answer").set_value("not_sure")
        self.save_exam()
        self.app.button(key="recommend").click().run()

        evidence = self.app.table[0].value
        self.assertEqual(evidence["Observation"].tolist(), [
            "Bayesian reasoning question", "Clustering question",
            "Expected-utility question", "Current stress", "Days remaining"
        ])
        self.assertEqual(evidence["Result"].tolist(), [
            "Incorrect", "Correct", "Not sure", "Some pressure", "4 (moderate)"
        ])

        utilities = self.app.table[3].value
        self.assertEqual(utilities["Action"].tolist(), [
            "Rest", "Light review", "Focused study"
        ])
        self.assertEqual(utilities["Result"].tolist(), ["", "Selected", ""])
        self.assertEqual(utilities["Expected utility"].tolist(), [
            "1.0572", "2.0333", "1.8195"
        ])
        success_messages = [message.value for message in self.app.success]
        self.assertIn(
            "Light review is selected because it has the highest expected utility (2.0333).",
            success_messages
        )

    def test_recommendation_uses_charts_and_shows_calendar_before_details(self):
        self.app.radio(key="bayes_answer").set_value("incorrect")
        self.app.radio(key="clustering_answer").set_value("correct")
        self.app.radio(key="utility_answer").set_value("not_sure")
        self.save_exam()
        self.app.button(key="recommend").click().run()

        self.assertEqual(len(self.app.get("vega_lite_chart")), 5)
        markdown = [element.value for element in self.app.markdown]
        self.assertLess(
            markdown.index("#### Calendar plan"),
            markdown.index("#### Why this recommendation"),
        )
        self.assertEqual(
            self.app.expander[0].label, "Technical calculation details"
        )
        self.assertIn(
            "**Week preview** · Exam · Selected proposal", markdown
        )
        self.assertNotIn(
            "**Week preview** · Google Calendar · Exam · Selected proposal",
            markdown,
        )

    def test_probability_chart_keeps_all_states_visible(self):
        from app import build_probability_chart

        class Factor:
            state_names = {"ExamReadiness": ["low", "medium", "high"]}

            def get_value(self, **values):
                return {
                    "low": 0.20,
                    "medium": 0.30,
                    "high": 0.50,
                }[values["ExamReadiness"]]

        chart = build_probability_chart(Factor(), "ExamReadiness", "#2563EB")

        self.assertEqual(
            [row["State"] for row in chart["data"]["values"]],
            ["Low", "Medium", "High"],
        )
        self.assertNotIn("encoding", chart["layer"][0])

    def test_joint_probability_heatmap_contains_all_nine_outcomes(self):
        from app import build_joint_probability_heatmap

        class Belief:
            def get_value(self, **values):
                readiness = ["low", "medium", "high"].index(
                    values["ExamReadiness"]
                )
                risk = ["low", "medium", "high"].index(
                    values["CrammingRisk"]
                )
                return (readiness * 3 + risk + 1) / 45

        chart = build_joint_probability_heatmap(Belief())

        self.assertEqual(len(chart["data"]["values"]), 9)
        self.assertEqual(chart["layer"][0]["mark"]["type"], "rect")
        self.assertEqual(chart["layer"][1]["mark"]["type"], "text")
        self.assertEqual(
            chart["encoding"]["x"]["field"], "Cramming risk"
        )
        self.assertEqual(
            chart["encoding"]["y"]["field"], "Exam readiness"
        )

    def test_variable_details_show_evidence_and_inference(self):
        self.save_exam()
        variables = self.app.selectbox(key="variable_detail")
        self.assertEqual(len(variables.options), 10)
        variables.select("BayesAnswer").run()
        self.assertIn("Current evidence: correct", [info.value for info in self.app.info])
        self.app.button(key="recommend").click().run()
        self.app.selectbox(key="variable_detail").select("ExamReadiness").run()
        probabilities = self.app.table[-1].value
        self.assertEqual(probabilities["State"].tolist(), ["low", "medium", "high"])
        self.assertAlmostEqual(probabilities["Probability"].astype(float).sum(), 1, places=3)

    def test_google_calendar_save_writes_once_across_ui_reruns(self):
        service, created_events = self.create_mock_calendar_service()
        events_api = service.events.return_value
        app = self.create_connected_calendar_app(service)
        self.save_exam_in_app(app)
        app.button(key="recommend").click().run()
        self.set_future_study_time(app)

        app.button(key="save_google_event").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(events_api.insert.call_count, 1)
        saved = app.session_state["exams"][0]["calendar_event"]
        self.assertEqual(saved["event_id"], created_events[0]["id"])
        self.assertIsNone(app.session_state["calendar_proposal"])
        self.assertNotIn("study_start_time", [widget.key for widget in app.time_input])
        self.assertNotIn("save_google_event", [widget.key for widget in app.button])
        self.assertEqual(app.session_state["calendar_component_revision"], 1)
        app.run()
        self.assertEqual(events_api.insert.call_count, 1)

    def test_google_calendar_exam_save_writes_once_across_ui_reruns(self):
        service, created_events = self.create_mock_calendar_service()
        events_api = service.events.return_value
        app = self.create_connected_calendar_app(service)
        self.save_exam_in_app(app)
        app.button(key="recommend").click().run()

        app.button(key="save_google_exam").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(events_api.insert.call_count, 1)
        saved = app.session_state["exams"][0]["exam_calendar_event"]
        self.assertEqual(saved["event_id"], created_events[0]["id"])
        self.assertEqual(app.session_state["calendar_component_revision"], 1)
        app.run()
        self.assertEqual(events_api.insert.call_count, 1)

    def test_failed_calendar_refresh_can_return_to_connect_state(self):
        service, _ = self.create_mock_calendar_service()
        service.events.return_value.list.return_value.execute.side_effect = OSError(
            "offline"
        )
        app = self.create_connected_calendar_app(service)
        self.save_exam_in_app(app)
        app.button(key="recommend").click().run()

        app.button(key="reconnect_google_calendar").click().run()

        self.assertFalse(app.exception)
        self.assertIsNone(app.session_state["google_calendar_service"])
        self.assertEqual(app.session_state["google_calendars"], [])
        self.assertEqual(app.session_state["google_calendar_events"], [])
        self.assertIn("connect_google_calendar", [button.key for button in app.button])

    def test_saved_study_session_cannot_be_edited_in_the_planner(self):
        service, created_events = self.create_mock_calendar_service()
        events_api = service.events.return_value
        app = self.create_connected_calendar_app(service)
        self.save_exam_in_app(app)
        app.button(key="recommend").click().run()
        self.set_future_study_time(app, hours=2)
        app.button(key="save_google_event").click().run()
        event_id = app.session_state["exams"][0]["calendar_event"]["event_id"]

        app.button(key="recommend").click().run()

        self.assertFalse(app.exception)
        self.assertEqual(events_api.insert.call_count, 1)
        self.assertEqual(events_api.update.call_count, 0)
        self.assertEqual(app.session_state["calendar_component_revision"], 1)
        self.assertIsNone(app.session_state["calendar_proposal"])
        self.assertNotIn("study_start_time", [widget.key for widget in app.time_input])
        self.assertNotIn("save_google_event", [widget.key for widget in app.button])
        self.assertEqual(created_events[0]["id"], event_id)
        self.assertEqual(
            app.session_state["exams"][0]["calendar_event"]["event_id"],
            event_id,
        )

    def test_previous_day_session_does_not_block_a_new_proposal(self):
        service, _ = self.create_mock_calendar_service()
        app = self.create_connected_calendar_app(service)
        self.save_exam_in_app(app)
        app.button(key="recommend").click().run()
        self.set_future_study_time(app, hours=2)
        app.button(key="save_google_event").click().run()
        saved_event = app.session_state["exams"][0]["calendar_event"]
        saved_event["start"] -= timedelta(days=1)
        saved_event["end"] -= timedelta(days=1)

        app.button(key="recommend").click().run()

        self.assertFalse(app.exception)
        self.assertIsNotNone(app.session_state["calendar_proposal"])
        self.assertIn("study_start_time", [widget.key for widget in app.time_input])

    def test_existing_calendar_event_populates_exam_without_duplicate_button(self):
        service, _ = self.create_mock_calendar_service()
        app = self.create_connected_calendar_app(service)
        zone = ZoneInfo("America/Vancouver")
        event_start = datetime.combine(
            date.today() + timedelta(days=4), time(14), tzinfo=zone
        )
        event = {
            "id": "existing-exam", "title": "COSC 329 final",
            "start": event_start, "end": event_start + timedelta(hours=2),
            "all_day": False, "busy": True,
            "calendar_id": "study-calendar",
            "calendar_name": "Bayesian Study Planner",
            "html_link": "https://calendar.google.com/existing-exam",
        }
        app.session_state["show_exam_calendar"] = True
        app.session_state["pending_calendar_exam_event"] = event
        app.run()

        app.button(key="use_calendar_exam").click().run()

        self.assertEqual(app.text_input(key="exam_title").value, "COSC 329 final")
        self.assertEqual(app.date_input(key="exam_date").value, event_start.date())
        self.assertEqual(app.time_input(key="exam_time").value, time(14))
        for key in ["bayes_answer", "clustering_answer", "utility_answer"]:
            app.radio(key=key).set_value("correct")
        app.button(key="save_exam").click().run()
        saved = app.session_state["exams"][0]
        self.assertEqual(
            saved["source_calendar_event"]["event_id"], "existing-exam"
        )
        app.button(key="recommend").click().run()
        self.assertNotIn("save_google_exam", [button.key for button in app.button])

    def test_exam_picker_excludes_events_that_already_started(self):
        from app import calendar_event_is_future

        zone = ZoneInfo("America/Vancouver")
        now = datetime(2026, 12, 11, 14, tzinfo=zone)
        current_event = {
            "all_day": False,
            "start": now - timedelta(minutes=30),
            "end": now + timedelta(minutes=30),
        }
        future_event = {
            "all_day": False,
            "start": now + timedelta(minutes=30),
            "end": now + timedelta(minutes=90),
        }
        today_event = {
            "all_day": True,
            "start": now.date(),
            "end": now.date() + timedelta(days=1),
        }

        self.assertFalse(calendar_event_is_future(current_event, now))
        self.assertTrue(calendar_event_is_future(future_event, now))
        self.assertTrue(calendar_event_is_future(today_event, now))

    def test_recommendation_uses_nearby_free_calendar_time(self):
        service, calendar_items = self.create_mock_calendar_service()
        zone = ZoneInfo("America/Vancouver")
        busy_start = datetime.combine(date.today(), time(15), tzinfo=zone)
        calendar_items.append({
            "id": "class-1", "summary": "Class",
            "start": {"dateTime": busy_start.isoformat()},
            "end": {"dateTime": (busy_start + timedelta(hours=1)).isoformat()},
        })
        app = self.create_connected_calendar_app(service)
        self.save_exam_in_app(app)

        app.button(key="recommend").click().run()

        proposal = app.session_state["calendar_proposal"]
        self.assertEqual(proposal["start"].time(), time(16))
        self.assertEqual(proposal["end"].time(), time(17))
        self.assertEqual(app.time_input(key="study_start_time").value, time(16))
        self.assertIn(
            "The suggested time is free across the calendars selected above.",
            [caption.value for caption in app.caption],
        )

    def create_mock_calendar_service(self):
        service = Mock()
        created_events = []
        events_api = service.events.return_value
        events_api.list.return_value.execute.side_effect = lambda: {
            "items": created_events.copy()
        }

        def insert_event(calendarId, body):
            request = Mock()
            saved = body | {
                "htmlLink": "https://calendar.google.com/saved-event"
            }
            request.execute.return_value = saved
            created_events.append(saved)
            return request

        def get_event(calendarId, eventId):
            request = Mock()
            request.execute.return_value = next(
                event for event in created_events if event["id"] == eventId
            )
            return request

        def update_event(calendarId, eventId, body):
            request = Mock()
            saved = body | {
                "htmlLink": "https://calendar.google.com/saved-event"
            }
            index = next(
                index for index, event in enumerate(created_events)
                if event["id"] == eventId
            )
            created_events[index] = saved
            request.execute.return_value = saved
            return request

        events_api.insert.side_effect = insert_event
        events_api.get.side_effect = get_event
        events_api.update.side_effect = update_event
        return service, created_events

    def create_connected_calendar_app(self, service):
        app = AppTest.from_file(
            str(PROJECT_ROOT / "app.py"), default_timeout=15
        )
        app.session_state["google_calendar_service"] = service
        app.session_state["google_calendars"] = [{
            "id": "study-calendar",
            "name": "Bayesian Study Planner",
            "primary": False,
            "writable": True,
            "time_zone": "America/Vancouver",
        }]
        app.session_state["google_calendar_id"] = "study-calendar"
        app.session_state["google_calendar_events"] = []
        return app.run()

    def save_exam_in_app(self, app):
        app.text_input(key="exam_title").set_value("COSC 329")
        app.date_input(key="exam_date").set_value(date.today() + timedelta(days=4))
        app.time_input(key="exam_time").set_value(time(14))
        app.radio(key="bayes_answer").set_value("incorrect")
        app.radio(key="clustering_answer").set_value("correct")
        app.radio(key="utility_answer").set_value("not_sure")
        app.button(key="save_exam").click().run()

    def set_future_study_time(self, app, hours=2):
        future = self.calendar_now + timedelta(hours=hours)
        selected_time = future.time().replace(second=0, microsecond=0)
        app.time_input(key="study_start_time").set_value(selected_time).run()
        return selected_time


if __name__ == "__main__":
    unittest.main()
