from datetime import date, time, timedelta

import streamlit as st

from exams import DIFFICULTY_STATES, STRESS_STATES, create_exam


def initialize_session():
    # Keep exams in the active browser session without writing personal data to disk
    if "exams" not in st.session_state:
        st.session_state.exams = []
    if "selected_exam" not in st.session_state:
        st.session_state.selected_exam = None
    if "pending_selection" in st.session_state:
        st.session_state.selected_exam = st.session_state.pop("pending_selection")
        load_selected_exam()
    if "exam_title" not in st.session_state:
        load_selected_exam()


def load_selected_exam():
    # Load saved inputs when switching exams
    selected = st.session_state.selected_exam
    exam = st.session_state.exams[selected] if selected is not None else {}
    evidence = exam.get("student_evidence", {})
    st.session_state.exam_title = exam.get("title", "")
    st.session_state.exam_date = exam.get("date", date.today() + timedelta(days=4))
    st.session_state.exam_time = exam.get("time", time(9))
    for key, variable in [
        ("bayes", "BayesDifficulty"), ("clustering", "ClusteringDifficulty"),
        ("utility", "UtilityDifficulty"), ("stress", "CurrentStress")
    ]:
        st.session_state[key] = evidence.get(variable, "medium")
    st.session_state.recommendation = None


def render_exam_form():
    title = st.text_input("Exam title", key="exam_title")
    exam_date = st.date_input("Exam date", key="exam_date")
    exam_time = st.time_input("Exam time", key="exam_time")
    st.write("How difficult do you currently find each concept?")
    student_evidence = {
        "BayesDifficulty": st.selectbox("Bayesian inference", DIFFICULTY_STATES, key="bayes"),
        "ClusteringDifficulty": st.selectbox("Clustering", DIFFICULTY_STATES, key="clustering"),
        "UtilityDifficulty": st.selectbox("Expected utility", DIFFICULTY_STATES, key="utility"),
        "CurrentStress": st.selectbox("Current stress", STRESS_STATES, key="stress")
    }
    selected = st.session_state.selected_exam
    saved = st.session_state.exams[selected] if selected is not None else None
    error_message = None
    try:
        exam = create_exam(title, exam_date, exam_time, student_evidence)
    except ValueError as error:
        exam = None
        error_message = str(error)
    dirty = exam is None or exam != saved
    if dirty:
        st.session_state.recommendation = None
    if st.button("Save exam", type="primary", key="save_exam"):
        if error_message:
            st.error(error_message)
        else:
            if selected is None:
                st.session_state.pending_selection = len(st.session_state.exams)
                st.session_state.exams.append(exam)
            else:
                st.session_state.exams[selected] = exam
            st.session_state.recommendation = None
            st.session_state.save_message = "Exam saved."
            st.rerun()
    if "save_message" in st.session_state:
        st.success(st.session_state.pop("save_message"))
    if saved is not None and dirty:
        st.caption("Unsaved changes. Save this exam before requesting a recommendation.")
    return saved, dirty


def main():
    st.set_page_config(page_title="Bayesian Study Planner", layout="wide")
    initialize_session()
    st.title("Bayesian Study Planner")
    st.write("Choose a study action based on your understanding, exam date, and stress.")
    st.caption("Exams stay in this browser session. Reloading the page or restarting the app clears them.")
    with st.sidebar:
        st.header("Your exams")
        labels = {None: "Add a new exam"}
        for index, exam in enumerate(st.session_state.exams):
            labels[index] = f"{index + 1}. {exam['title']} ({exam['date']:%b %d})"
        st.selectbox(
            "Choose an exam", list(labels), format_func=labels.get,
            key="selected_exam", on_change=load_selected_exam
        )
        st.caption("Save changes before switching exams. Unsaved edits are discarded when you switch.")

    inputs, results = st.columns([1, 1.2], gap="large")
    with inputs:
        st.subheader("Your exam")
        exam, dirty = render_exam_form()
    with results:
        st.subheader("Today's recommendation")
        if exam is None:
            st.info("Save an exam to get started.")
        elif dirty:
            st.info("Save your changes to use the updated exam details.")
        else:
            st.write(f"Selected exam: {exam['title']}")
            st.caption(f"{exam['date']:%B %d, %Y} at {exam['time']:%H:%M}")
        st.divider()
        st.subheader("Calendar")
        st.caption("Calendar preview and Google Calendar saving are coming in a later milestone.")


if __name__ == "__main__":
    main()
