from datetime import date, time, timedelta

import streamlit as st

from decision import ACTION_MINUTES, get_meu_action
from exams import DIFFICULTY_STATES, STRESS_STATES, create_exam, get_exam_evidence
from model import build_model, infer_student


DIFFICULTY_LABELS = {
    "easy": "Confident",
    "medium": "Need review",
    "hard": "Need help"
}

STRESS_LABELS = {
    "low": "Calm",
    "medium": "Some pressure",
    "high": "Overwhelmed"
}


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
    if "pending_view" in st.session_state:
        st.session_state.active_tab = st.session_state.pop("pending_view")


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
    st.session_state.active_tab = "Exam details"


def start_new_exam():
    st.session_state.selected_exam = None
    load_selected_exam()


def render_exam_form():
    title = st.text_input("Exam name", placeholder="e.g. COSC 329 final", key="exam_title")
    date_column, time_column = st.columns(2)
    with date_column:
        exam_date = st.date_input("Exam date", key="exam_date", format="DD/MM/YYYY")
    with time_column:
        exam_time = st.time_input("Exam start time", key="exam_time", step=900)
    if exam_date is not None and exam_time is not None:
        st.caption(f"{exam_date:%A, %B %d, %Y} at {exam_time:%I:%M %p}")
    st.markdown("**How confident do you feel with these skills?**")
    st.caption("Choose the answer that best describes what you could do without notes.")
    student_evidence = {
        "BayesDifficulty": st.radio(
            "Updating a probability when you learn something new", DIFFICULTY_STATES,
            format_func=DIFFICULTY_LABELS.get, horizontal=True, key="bayes"
        ),
        "ClusteringDifficulty": st.radio(
            "Grouping similar data points", DIFFICULTY_STATES,
            format_func=DIFFICULTY_LABELS.get, horizontal=True, key="clustering"
        ),
        "UtilityDifficulty": st.radio(
            "Comparing the benefits and costs of a choice", DIFFICULTY_STATES,
            format_func=DIFFICULTY_LABELS.get, horizontal=True, key="utility"
        ),
        "CurrentStress": st.radio(
            "How stressed do you feel today?", STRESS_STATES,
            format_func=STRESS_LABELS.get, horizontal=True, key="stress"
        )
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
    save_label = "Save and continue" if selected is None else "Save changes and continue"
    if st.button(save_label, type="primary", key="save_exam"):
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
            st.session_state.pending_view = "Recommendation"
            st.rerun()
    if "save_message" in st.session_state:
        st.success(st.session_state.pop("save_message"))
    if saved is not None and dirty:
        st.caption("Unsaved changes. Save this exam before requesting a recommendation.")
    return saved, dirty


def render_recommendation(exam, dirty):
    if exam is None:
        st.info("Save an exam to get started.")
        return
    today = date.today()
    st.write(f"Selected exam: {exam['title']}")
    st.caption(f"{exam['date']:%B %d, %Y} at {exam['time']:%H:%M}")
    try:
        days, evidence = get_exam_evidence(exam, today)
    except ValueError as error:
        st.session_state.recommendation = None
        st.error(str(error))
        return
    st.metric("Days remaining", days)
    st.caption(f"Time category: {evidence['DaysRemaining']} | Today: {today:%B %d, %Y} (computer's local date)")
    result = st.session_state.recommendation
    if result is not None and result["date"] != today:
        st.session_state.recommendation = None
    if dirty:
        st.info("Save your changes to use the updated exam details.")
    if st.button("Recommend study action", disabled=dirty, type="primary", key="recommend"):
        belief = infer_student(build_model(), evidence)
        action, utilities = get_meu_action(belief)
        st.session_state.recommendation = {
            "date": today, "belief": belief, "action": action, "utilities": utilities
        }
    result = st.session_state.recommendation
    if result is None:
        return
    action = result["action"]
    st.subheader(action)
    if action == "Rest":
        st.write("0 minutes. No study session recommended today.")
    else:
        st.write(f"{ACTION_MINUTES[action]} minutes of {action.lower()} today.")
    st.table([
        {"Action": name, "Minutes": ACTION_MINUTES[name], "Expected utility": f"{value:.4f}"}
        for name, value in result["utilities"].items()
    ])
    render_explanation(result)


def render_explanation(result):
    with st.expander("Why this recommendation?"):
        st.write(
            "The planner estimates exam readiness and cramming risk, then compares "
            "the preparation benefit and stress cost of each action across all nine possible outcomes. "
            "It selects the highest expected utility. Exact ties favour the shorter action."
        )
        st.code("Utility = preparation benefit - stress cost", language=None)
        belief = result["belief"]
        readiness = belief.marginalize(["CrammingRisk"], inplace=False)
        risk = belief.marginalize(["ExamReadiness"], inplace=False)
        st.write("Estimated probabilities")
        st.table([
            {
                "State": state,
                "Exam readiness": f"{readiness.get_value(ExamReadiness=state):.4f}",
                "Cramming risk": f"{risk.get_value(CrammingRisk=state):.4f}"
            }
            for state in ["low", "medium", "high"]
        ])
        st.caption("Each probability column sums to 1 before rounding.")
        st.write("Joint probabilities used in the utility calculation")
        st.table([
            {
                "Exam readiness": readiness_state,
                "Cramming risk": risk_state,
                "Probability": f"{belief.get_value(ExamReadiness=readiness_state, CrammingRisk=risk_state):.4f}"
            }
            for readiness_state in belief.state_names["ExamReadiness"]
            for risk_state in belief.state_names["CrammingRisk"]
        ])
        st.write(
            "The probabilities and utility scores are handcrafted assumptions. "
            "Readiness is an estimate of preparation, not a measured probability of passing. "
            "This is a recommendation for today: rest receives short-term stress relief, "
            "but the model does not estimate the future cost of postponing study."
        )


def main():
    st.set_page_config(page_title="Bayesian Study Planner", layout="centered")
    initialize_session()
    st.title("Bayesian Study Planner")
    st.write("Choose a study action based on your understanding, exam date, and stress.")
    saved_exams, add_exam = st.columns([3, 1], vertical_alignment="bottom")
    with saved_exams:
        if st.session_state.exams:
            labels = {None: "New exam"}
            for index, exam in enumerate(st.session_state.exams):
                labels[index] = f"{index + 1}. {exam['title']} ({exam['date']:%b %d})"
            st.selectbox(
                "Saved exams", list(labels), format_func=labels.get,
                placeholder="New exam", key="selected_exam", on_change=load_selected_exam
            )
        else:
            st.write("Start by adding your first exam below.")
    with add_exam:
        st.button("Add exam", key="add_exam", on_click=start_new_exam, width="stretch")
    if st.session_state.exams:
        st.caption("Save changes before switching exams. Unsaved edits are discarded when you switch.")

    inputs, results = st.tabs(
        ["Exam details", "Recommendation"], key="active_tab", on_change="rerun"
    )
    with inputs:
        st.subheader("Add an exam" if st.session_state.selected_exam is None else "Edit exam")
        exam, dirty = render_exam_form()
    with results:
        st.subheader("Today's recommendation")
        render_recommendation(exam, dirty)
        st.caption("This is a study recommendation. No calendar event is created.")
    st.divider()
    st.caption("Exams stay in this browser session. Reloading the page or restarting the app clears them.")


if __name__ == "__main__":
    main()
