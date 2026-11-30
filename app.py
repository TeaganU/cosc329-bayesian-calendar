import streamlit as st


def main():
    st.set_page_config(page_title="Bayesian Study Planner", layout="wide")
    st.title("Bayesian Study Planner")
    st.write("Choose a study action based on your understanding, exam date, and stress.")

    inputs, results = st.columns([1, 1.2], gap="large")
    with inputs:
        st.subheader("Your exam")
        st.info("Exam entry will appear here.")
    with results:
        st.subheader("Today's recommendation")
        st.info("Add an exam to get started.")
        st.divider()
        st.subheader("Calendar")
        st.caption("Calendar preview and Google Calendar saving are coming in a later milestone.")


if __name__ == "__main__":
    main()
