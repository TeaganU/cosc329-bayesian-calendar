from datetime import date, time, timedelta

import streamlit as st

from exams import DIFFICULTY_STATES, STRESS_STATES, create_exam


def render_exam_form():
    with st.form("exam_form"):
        title = st.text_input("Exam title", key="exam_title")
        exam_date = st.date_input(
            "Exam date", value=date.today() + timedelta(days=4), key="exam_date"
        )
        exam_time = st.time_input("Exam time", value=time(9), key="exam_time")
        st.write("How difficult do you currently find each concept?")
        student_evidence = {
            "BayesDifficulty": st.selectbox("Bayesian inference", DIFFICULTY_STATES, index=1, key="bayes"),
            "ClusteringDifficulty": st.selectbox("Clustering", DIFFICULTY_STATES, index=1, key="clustering"),
            "UtilityDifficulty": st.selectbox("Expected utility", DIFFICULTY_STATES, index=1, key="utility"),
            "CurrentStress": st.selectbox("Current stress", STRESS_STATES, index=1, key="stress")
        }
        submitted = st.form_submit_button("Save exam", type="primary")
    if submitted:
        try:
            st.session_state.exam = create_exam(title, exam_date, exam_time, student_evidence)
            st.success("Exam saved.")
        except ValueError as error:
            st.error(str(error))


def main():
    st.set_page_config(page_title="Bayesian Study Planner", layout="wide")
    st.title("Bayesian Study Planner")
    st.write("Choose a study action based on your understanding, exam date, and stress.")

    inputs, results = st.columns([1, 1.2], gap="large")
    with inputs:
        st.subheader("Your exam")
        render_exam_form()
        if "exam" in st.session_state:
            exam = st.session_state.exam
            st.write(f"Saved exam: {exam['title']}")
            st.caption(f"{exam['date']:%B %d, %Y} at {exam['time']:%H:%M}")
    with results:
        st.subheader("Today's recommendation")
        st.info("Add an exam to get started.")
        st.divider()
        st.subheader("Calendar")
        st.caption("Calendar preview and Google Calendar saving are coming in a later milestone.")


if __name__ == "__main__":
    main()
