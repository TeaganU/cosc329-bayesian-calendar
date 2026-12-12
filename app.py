from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import streamlit as st
from google.auth.exceptions import GoogleAuthError
from googleapiclient.errors import HttpError

from calendar_plan import (
    DEFAULT_STUDY_START,
    CalendarConflictError,
    choose_suggested_start,
    create_calendar_proposal,
    find_available_start_times,
    get_saved_session_for_date,
    set_proposal_start,
    validate_calendar_availability,
    validate_proposal_timing,
)
from calendar_component import render_week_calendar
from calendar_preview import build_calendar_events, build_week_calendar_html
from calendar_workflow import (
    CalendarWorkflowError,
    save_exam_to_calendar,
    save_new_session,
)
from decision import ACTION_MINUTES, get_meu_action
from exam_dates import DEFAULT_TIME_ZONE
from exams import STRESS_STATES, create_exam, get_exam_evidence
from google_calendar import (
    CalendarAuthenticationError,
    build_google_calendar_service,
    get_selectable_calendars,
    list_calendars,
    read_calendar_events_for_calendars,
    select_calendar,
)
from model import build_model, infer_difficulties, infer_student


STRESS_LABELS = {
    "low": "Calm",
    "medium": "Some pressure",
    "high": "Overwhelmed"
}

ANSWER_LABELS = {
    "incorrect": "Incorrect",
    "correct": "Correct",
    "not_sure": "Not sure"
}

CONCEPT_NAMES = {
    "BayesDifficulty": "Bayesian reasoning",
    "ClusteringDifficulty": "Clustering",
    "UtilityDifficulty": "Expected utility"
}

CHECK_IN_QUESTIONS = [
    {
        "key": "bayes_answer",
        "variable": "BayesAnswer",
        "title": "1 of 3: Update the belief",
        "question": (
            "A software bug is uncommon. A failed test is more likely when the bug "
            "exists than when it does not. The test just failed. What is the best conclusion?"
        ),
        "labels": {
            "correct": "The bug is more likely, but it is not certain.",
            "incorrect": "The bug definitely exists.",
            "not_sure": "I'm not sure."
        }
    },
    {
        "key": "clustering_answer",
        "variable": "ClusteringAnswer",
        "title": "2 of 3: Find the closest group",
        "question": (
            "Points A = (1,1), B = (1,2), and C = (8,8). Agglomerative clustering "
            "merges the closest pair first. Which pair should it merge?"
        ),
        "labels": {
            "correct": "A and B",
            "incorrect": "A and C",
            "not_sure": "I'm not sure."
        }
    },
    {
        "key": "utility_answer",
        "variable": "UtilityAnswer",
        "title": "3 of 3: Choose the better plan",
        "question": (
            "Plan A has a 50% chance of utility 8 and a 50% chance of utility 0. "
            "Plan B always has utility 3. Which plan has the higher expected utility?"
        ),
        "labels": {
            "correct": "Plan A",
            "incorrect": "Plan B",
            "not_sure": "I'm not sure."
        }
    }
]

DEMO_SCENARIOS = {
    "advanced": {
        "name": "Advanced student",
        "description": "Strong answers across all three concepts.",
        "answers": {
            "BayesAnswer": "correct",
            "ClusteringAnswer": "correct",
            "UtilityAnswer": "correct"
        }
    },
    "mixed": {
        "name": "Mixed understanding",
        "description": "Mixed results across the three concepts.",
        "answers": {
            "BayesAnswer": "incorrect",
            "ClusteringAnswer": "correct",
            "UtilityAnswer": "not_sure"
        }
    },
    "struggling": {
        "name": "Struggling student",
        "description": "Needs support across most concepts.",
        "answers": {
            "BayesAnswer": "not_sure",
            "ClusteringAnswer": "incorrect",
            "UtilityAnswer": "not_sure"
        }
    }
}

VARIABLE_DETAILS = {
    "BayesDifficulty": {
        "type": "Hidden", "states": ["easy", "medium", "hard"],
        "purpose": "How difficult the student currently finds Bayesian reasoning.",
        "connections": "Influences BayesAnswer and ExamReadiness."
    },
    "ClusteringDifficulty": {
        "type": "Hidden", "states": ["easy", "medium", "hard"],
        "purpose": "How difficult the student currently finds clustering.",
        "connections": "Influences ClusteringAnswer and ExamReadiness."
    },
    "UtilityDifficulty": {
        "type": "Hidden", "states": ["easy", "medium", "hard"],
        "purpose": "How difficult the student currently finds expected utility.",
        "connections": "Influences UtilityAnswer and ExamReadiness."
    },
    "BayesAnswer": {
        "type": "Observed", "states": ["incorrect", "correct", "not sure"],
        "purpose": "The scored result of the Bayesian reasoning question.",
        "connections": "Provides evidence about BayesDifficulty."
    },
    "ClusteringAnswer": {
        "type": "Observed", "states": ["incorrect", "correct", "not sure"],
        "purpose": "The scored result of the clustering question.",
        "connections": "Provides evidence about ClusteringDifficulty."
    },
    "UtilityAnswer": {
        "type": "Observed", "states": ["incorrect", "correct", "not sure"],
        "purpose": "The scored result of the expected-utility question.",
        "connections": "Provides evidence about UtilityDifficulty."
    },
    "DaysRemaining": {
        "type": "Observed", "states": ["near", "moderate", "far"],
        "purpose": "Time remaining, calculated from the exam date.",
        "connections": "Influences CrammingRisk."
    },
    "CurrentStress": {
        "type": "Observed", "states": ["low", "medium", "high"],
        "purpose": "The student's current reported stress.",
        "connections": "Influences CrammingRisk."
    },
    "ExamReadiness": {
        "type": "Hidden query", "states": ["low", "medium", "high"],
        "purpose": "Estimated overall preparation for the exam.",
        "connections": "Depends on all three concept difficulties and influences CrammingRisk."
    },
    "CrammingRisk": {
        "type": "Hidden query", "states": ["low", "medium", "high"],
        "purpose": "Estimated risk of stressful last-minute studying.",
        "connections": "Depends on ExamReadiness, DaysRemaining, and CurrentStress."
    }
}


def initialize_session():
    # Keep exams in the active browser session without writing personal data to disk
    if "exams" not in st.session_state:
        st.session_state.exams = []
    if "selected_exam" not in st.session_state:
        st.session_state.selected_exam = None
    if "calendar_proposal" not in st.session_state:
        st.session_state.calendar_proposal = None
    if "google_calendar_service" not in st.session_state:
        st.session_state.google_calendar_service = None
    if "google_calendars" not in st.session_state:
        st.session_state.google_calendars = []
    if "google_calendar_id" not in st.session_state:
        st.session_state.google_calendar_id = None
    if "google_availability_calendar_ids" not in st.session_state:
        st.session_state.google_availability_calendar_ids = [
            calendar["id"] for calendar in st.session_state.google_calendars
        ]
    if "google_calendar_events" not in st.session_state:
        st.session_state.google_calendar_events = []
    if "show_exam_calendar" not in st.session_state:
        st.session_state.show_exam_calendar = False
    if "calendar_browser_date" not in st.session_state:
        st.session_state.calendar_browser_date = date.today()
    if "pending_calendar_exam_event" not in st.session_state:
        st.session_state.pending_calendar_exam_event = None
    if "exam_source_event" not in st.session_state:
        st.session_state.exam_source_event = None
    if "calendar_component_revision" not in st.session_state:
        st.session_state.calendar_component_revision = 0
    if "pending_selection" in st.session_state:
        st.session_state.selected_exam = st.session_state.pop("pending_selection")
        load_selected_exam()
    if "exam_title" not in st.session_state or "bayes_answer" not in st.session_state:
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
    for question in CHECK_IN_QUESTIONS:
        st.session_state[question["key"]] = evidence.get(question["variable"])
    st.session_state.stress = evidence.get("CurrentStress", "medium")
    st.session_state.exam_source_event = exam.get("source_calendar_event")
    st.session_state.recommendation = None
    st.session_state.calendar_proposal = None
    st.session_state.calendar_suggestion_message = None
    st.session_state.study_start_time = DEFAULT_STUDY_START
    st.session_state.active_tab = "Exam details"


def start_new_exam():
    st.session_state.selected_exam = None
    load_selected_exam()


def load_demo_scenario(scenario_key):
    # Replace the previous demo exam so only the active scenario is shown
    scenario = DEMO_SCENARIOS[scenario_key]
    evidence = scenario["answers"] | {"CurrentStress": "medium"}
    demo_title = f"{scenario['name']} demo"
    demo_exam = create_exam(
        demo_title,
        date.today() + timedelta(days=4),
        time(9),
        evidence
    )
    demo_exam["demo_scenario"] = scenario_key
    selected = next(
        (
            index for index, exam in enumerate(st.session_state.exams)
            if "demo_scenario" in exam
        ),
        None,
    )
    if selected is None:
        st.session_state.exams.append(demo_exam)
        selected = len(st.session_state.exams) - 1
    else:
        st.session_state.exams[selected] = demo_exam
    st.session_state.recommendation = None
    st.session_state.calendar_proposal = None
    st.session_state.pending_selection = selected
    st.session_state.pending_view = "Recommendation"
    st.session_state.demo_message = (
        f"{scenario['name']} loaded. Request a recommendation to run the model."
    )


def render_demo_scenarios():
    st.markdown("### Try a demo student")
    st.caption(
        "The exam date and stress stay the same. Only the three check-in answers change."
    )
    columns = st.columns(3)
    for column, (key, scenario) in zip(columns, DEMO_SCENARIOS.items()):
        with column:
            st.button(
                scenario["name"], key=f"demo_{key}",
                on_click=load_demo_scenario, args=(key,), width="stretch",
                help=scenario["description"],
            )
    if "demo_message" in st.session_state:
        st.success(st.session_state.pop("demo_message"))


def render_exam_form():
    source_event = st.session_state.exam_source_event
    if source_event:
        st.info(
            f"Linked to the existing Google Calendar event: "
            f"{source_event['title']}. The planner will not duplicate or edit it."
        )
        if source_event.get("all_day"):
            st.caption(
                "This was an all-day event. Confirm the exam start time below."
            )
    title = st.text_input("Exam name", placeholder="e.g. COSC 329 final", key="exam_title")
    date_column, time_column = st.columns(2)
    with date_column:
        exam_date = st.date_input("Exam date", key="exam_date", format="DD/MM/YYYY")
    with time_column:
        exam_time = st.time_input("Exam start time", key="exam_time", step=900)
    if exam_date is not None and exam_time is not None:
        st.caption(f"{exam_date:%A, %B %d, %Y} at {exam_time:%I:%M %p}")
    st.markdown("**Quick learning check-in**")
    st.caption(
        "These answers are evidence. The Bayesian model uses them to estimate "
        "concept difficulty, exam readiness, and cramming risk."
    )
    student_evidence = {}
    for question in CHECK_IN_QUESTIONS:
        with st.container(border=True):
            st.markdown(f"**{question['title']}**")
            student_evidence[question["variable"]] = st.radio(
                question["question"], ["correct", "incorrect", "not_sure"],
                format_func=question["labels"].get, index=None,
                key=question["key"]
            )
    student_evidence["CurrentStress"] = st.radio(
        "How stressed do you feel today?", STRESS_STATES,
        format_func=STRESS_LABELS.get, horizontal=True, key="stress"
    )
    selected = st.session_state.selected_exam
    saved = st.session_state.exams[selected] if selected is not None else None
    error_message = None
    try:
        exam = create_exam(title, exam_date, exam_time, student_evidence)
        if source_event:
            exam["source_calendar_event"] = source_event.copy()
    except ValueError as error:
        exam = None
        error_message = str(error)
    saved_inputs = None if saved is None else {
        key: saved[key] for key in [
            "title", "date", "time", "time_zone", "student_evidence"
        ]
    }
    if saved_inputs is not None and saved.get("source_calendar_event"):
        saved_inputs["source_calendar_event"] = saved["source_calendar_event"]
    dirty = exam is None or exam != saved_inputs
    if dirty:
        st.session_state.recommendation = None
        st.session_state.calendar_proposal = None
    save_label = "Save and continue" if selected is None else "Save changes and continue"
    if st.button(save_label, type="primary", key="save_exam"):
        if error_message:
            st.error(error_message)
        else:
            if selected is None:
                st.session_state.pending_selection = len(st.session_state.exams)
                st.session_state.exams.append(exam)
            else:
                if saved.get("exam_calendar_event"):
                    exam["exam_calendar_event"] = saved["exam_calendar_event"]
                if saved.get("calendar_event"):
                    exam["calendar_event"] = saved["calendar_event"]
                st.session_state.exams[selected] = exam
            st.session_state.recommendation = None
            st.session_state.calendar_proposal = None
            st.session_state.save_message = "Exam saved."
            st.session_state.pending_view = "Recommendation"
            st.rerun()
    if "save_message" in st.session_state:
        st.success(st.session_state.pop("save_message"))
    if saved is not None and dirty:
        st.caption("Unsaved changes. Save this exam before requesting a recommendation.")
    return saved, dirty


def get_calendar_range(reference_date, time_zone):
    # Read the Monday-to-Sunday range shown in the calendar preview
    monday = reference_date - timedelta(days=reference_date.weekday())
    zone = ZoneInfo(time_zone)
    range_start = datetime.combine(monday, time.min, tzinfo=zone)
    return range_start, range_start + timedelta(days=7)


def get_availability_calendar_ids():
    # Always include the calendar where the planner writes new sessions
    available_ids = {
        calendar["id"] for calendar in st.session_state.google_calendars
    }
    calendar_ids = [
        calendar_id
        for calendar_id in st.session_state.google_availability_calendar_ids
        if calendar_id in available_ids
    ]
    write_calendar_id = st.session_state.google_calendar_id
    if write_calendar_id and write_calendar_id not in calendar_ids:
        calendar_ids.append(write_calendar_id)
    return calendar_ids


def read_availability_events(reference_date, time_zone):
    # Read the selected calendars used to avoid scheduling conflicts
    service = st.session_state.google_calendar_service
    if service is None:
        return []
    range_start, range_end = get_calendar_range(reference_date, time_zone)
    return read_calendar_events_for_calendars(
        service,
        st.session_state.google_calendars,
        get_availability_calendar_ids(),
        range_start,
        range_end,
    )


def calendar_event_is_future(event, now=None):
    zone = ZoneInfo(DEFAULT_TIME_ZONE)
    now = now or datetime.now(zone)
    if event["all_day"]:
        return event["start"] >= now.astimezone(zone).date()
    return event["start"] >= now.astimezone(event["start"].tzinfo)


def use_calendar_event_as_exam():
    # Load a selected Google event into the normal exam form
    event = st.session_state.pending_calendar_exam_event
    if event is None:
        return
    existing = next(
        (
            index for index, exam in enumerate(st.session_state.exams)
            if exam.get("source_calendar_event", {}).get("event_id") == event["id"]
            and exam.get("source_calendar_event", {}).get("calendar_id")
            == event.get("calendar_id")
        ),
        None,
    )
    if existing is not None:
        st.session_state.pending_selection = existing
        st.session_state.pending_view = "Exam details"
        st.session_state.calendar_import_message = (
            "That calendar event is already linked to this exam."
        )
    else:
        st.session_state.selected_exam = None
        load_selected_exam()
        if event["all_day"]:
            exam_date = event["start"]
            exam_time = time(9)
        else:
            local_start = event["start"].astimezone(ZoneInfo(DEFAULT_TIME_ZONE))
            exam_date = local_start.date()
            exam_time = local_start.time().replace(tzinfo=None)
        source_event = {
            "event_id": event["id"],
            "calendar_id": event.get("calendar_id"),
            "title": event["title"],
            "start": event["start"],
            "end": event["end"],
            "all_day": event["all_day"],
            "html_link": event.get("html_link"),
        }
        st.session_state.exam_title = event["title"]
        st.session_state.exam_date = exam_date
        st.session_state.exam_time = exam_time
        st.session_state.exam_source_event = source_event
        st.session_state.active_tab = "Exam details"
        st.session_state.calendar_import_message = (
            "Exam details loaded from Google Calendar. Complete the check-in to continue."
        )
    st.session_state.pending_calendar_exam_event = None
    st.session_state.show_exam_calendar = False


def render_calendar_exam_picker():
    st.markdown("#### Choose an exam event")
    st.caption(
        "Click a future event in the week view, or choose it from the list. "
        "Nothing in Google Calendar is changed."
    )
    reference_date = st.date_input(
        "Week containing", key="calendar_browser_date", format="DD/MM/YYYY"
    )
    try:
        events = read_availability_events(reference_date, DEFAULT_TIME_ZONE)
    except (GoogleAuthError, HttpError, OSError, CalendarAuthenticationError) as error:
        st.error(f"Google Calendar could not be read: {error}")
        return
    future_events = [event for event in events if calendar_event_is_future(event)]
    event_keys = {
        f"{event.get('calendar_id', '')}|{event['id']}": event
        for event in future_events
    }
    selected_key = st.selectbox(
        "Upcoming event in this week",
        [None, *event_keys],
        format_func=lambda key: "Choose an event" if key is None else (
            f"{event_keys[key]['title']} · "
            f"{event_keys[key]['start']:%a, %b %d}"
        ),
        key="calendar_exam_event_choice",
    )
    if st.button(
        "Select event", key="select_calendar_exam_event",
        disabled=selected_key is None
    ):
        st.session_state.pending_calendar_exam_event = event_keys[selected_key]
        st.rerun()

    pending = st.session_state.pending_calendar_exam_event
    if pending is not None:
        if pending["all_day"]:
            when = f"{pending['start']:%A, %B %d, %Y} · All day"
        else:
            local_start = pending["start"].astimezone(ZoneInfo(DEFAULT_TIME_ZONE))
            when = f"{local_start:%A, %B %d, %Y at %I:%M %p}"
        with st.container(border=True):
            st.markdown(f"**Use {pending['title']} as the exam?**")
            st.caption(when)
            confirm, cancel = st.columns(2)
            with confirm:
                st.button(
                    "Use as exam", key="use_calendar_exam", type="primary",
                    on_click=use_calendar_event_as_exam, width="stretch"
                )
            with cancel:
                st.button(
                    "Cancel", key="cancel_calendar_exam", width="stretch",
                    on_click=lambda: st.session_state.update(
                        pending_calendar_exam_event=None
                    ),
                )

    picker_events = build_calendar_events(
        [], None, reference_date, include_samples=False, google_events=events
    )
    component_value = render_week_calendar(
        build_week_calendar_html(picker_events, reference_date),
        f"exam-picker-{reference_date}-r{st.session_state.calendar_component_revision}",
    )
    if (
        isinstance(component_value, dict)
        and component_value.get("type") == "calendar_event"
    ):
        selected_event = next(
            (
                event for event in future_events
                if event["id"] == component_value.get("id")
                and (event.get("calendar_id") or "")
                == component_value.get("calendar_id", "")
            ),
            None,
        )
        if selected_event is not None:
            st.session_state.pending_calendar_exam_event = selected_event
            st.session_state.calendar_component_revision += 1
            st.rerun()


def render_google_calendar_setup():
    with st.container(border=True):
        st.markdown("### Google Calendar")
        st.caption(
            "Optional. Read selected calendars for availability and write only "
            "to a separate study-plan calendar."
        )
        service = st.session_state.google_calendar_service
        if service is None:
            if st.button("Connect Google Calendar", key="connect_google_calendar"):
                try:
                    service = build_google_calendar_service()
                    calendars = list_calendars(service)
                    writable = get_selectable_calendars(calendars)
                    if not writable:
                        raise CalendarAuthenticationError(
                            "Create a separate writable Google calendar first, then reconnect."
                        )
                    st.session_state.google_calendar_service = service
                    st.session_state.google_calendars = calendars
                    st.session_state.google_calendar_id = writable[0]["id"]
                    st.session_state.google_availability_calendar_ids = [
                        calendar["id"] for calendar in calendars
                    ]
                    st.session_state.calendar_component_revision += 1
                    st.rerun()
                except (
                    CalendarAuthenticationError, GoogleAuthError, HttpError, OSError
                ) as error:
                    st.error(str(error))
            return

        calendars = st.session_state.google_calendars
        writable = get_selectable_calendars(calendars)
        writable_ids = [calendar["id"] for calendar in writable]
        if st.session_state.google_calendar_id not in writable_ids:
            st.session_state.google_calendar_id = writable_ids[0]
        status_column, exam_column = st.columns([2, 1])
        with status_column:
            st.success("Connected. Existing events can be used to avoid conflicts.")
        with exam_column:
            if st.button(
                "Choose exam from calendar", key="show_exam_calendar_button",
                width="stretch"
            ):
                st.session_state.show_exam_calendar = not st.session_state.show_exam_calendar
                st.rerun()
        with st.expander("Calendar settings"):
            st.selectbox(
                "Calendar used to save study sessions",
                writable_ids,
                key="google_calendar_id",
                format_func=lambda value: next(
                    calendar["name"] for calendar in writable
                    if calendar["id"] == value
                ),
            )
            calendar_ids = [calendar["id"] for calendar in calendars]
            st.multiselect(
                "Calendars used to check availability",
                calendar_ids,
                key="google_availability_calendar_ids",
                format_func=lambda value: next(
                    calendar["name"] for calendar in calendars
                    if calendar["id"] == value
                ),
                help=(
                    "Events are read to avoid conflicts. They are never edited "
                    "or deleted."
                ),
            )
            st.button(
                "Disconnect", key="disconnect_google_calendar",
                on_click=clear_google_calendar_connection,
            )
        if st.session_state.show_exam_calendar:
            render_calendar_exam_picker()


def clear_google_calendar_connection():
    # Return the interface to its disconnected state
    st.session_state.google_calendar_service = None
    st.session_state.google_calendars = []
    st.session_state.google_calendar_id = None
    st.session_state.google_availability_calendar_ids = []
    st.session_state.google_calendar_events = []
    st.session_state.show_exam_calendar = False
    st.session_state.pending_calendar_exam_event = None
    st.session_state.calendar_component_revision += 1


def render_google_calendar(exam, proposal, reference_date):
    st.markdown("##### Google Calendar")
    st.caption(
        "Availability is read from the calendars selected above. New study events "
        "are saved only to the study-plan calendar."
    )
    service = st.session_state.google_calendar_service
    if service is None:
        st.info("Connect Google Calendar at the top of the page to check availability.")
        return []

    calendars = st.session_state.google_calendars
    calendar_id = st.session_state.google_calendar_id
    calendar = select_calendar(calendars, calendar_id)
    range_start, range_end = get_calendar_range(
        reference_date, exam["time_zone"]
    )
    try:
        calendar_events = read_calendar_events_for_calendars(
            service, calendars, get_availability_calendar_ids(),
            range_start, range_end
        )
        st.session_state.google_calendar_events = calendar_events
    except (GoogleAuthError, HttpError, OSError, CalendarAuthenticationError):
        st.error("Google Calendar could not be refreshed.")
        calendar_events = st.session_state.google_calendar_events
        st.button(
            "Reconnect Google Calendar",
            key="reconnect_google_calendar",
            on_click=clear_google_calendar_connection,
        )

    if "calendar_success" in st.session_state:
        st.success(st.session_state.pop("calendar_success"))

    source_exam_event = exam.get("source_calendar_event")
    saved_exam_event = exam.get("exam_calendar_event")
    exam_wrong_calendar = (
        saved_exam_event is not None
        and saved_exam_event["calendar_id"] != calendar["id"]
    )
    if source_exam_event:
        st.success(
            "This exam is linked to an existing Google Calendar event. "
            "The planner will not create a duplicate."
        )
        if source_exam_event.get("html_link"):
            st.link_button(
                "Open exam event", source_exam_event["html_link"]
            )
    elif saved_exam_event:
        st.caption(f"Exam event ID: {saved_exam_event['event_id']}")
        if saved_exam_event.get("html_link"):
            st.link_button(
                "Open exam event", saved_exam_event["html_link"]
            )
    if exam_wrong_calendar:
        st.warning(
            "This exam is saved in another calendar. Select that calendar "
            "before updating it."
        )
    exam_button_label = (
        "Update exam in Google Calendar"
        if saved_exam_event else "Add exam to Google Calendar"
    )
    if source_exam_event is None and st.button(
        exam_button_label, key="save_google_exam", disabled=exam_wrong_calendar
    ):
        try:
            saved_exam_event, calendar_events = save_exam_to_calendar(
                service, calendar, exam, saved_exam_event,
                range_start, range_end
            )
            exam["exam_calendar_event"] = saved_exam_event
            st.session_state.google_calendar_events = calendar_events
            action = (
                "updated"
                if saved_exam_event["status"] == "updated"
                else "added"
            )
            st.session_state.calendar_success = (
                f"Exam {action} in Google Calendar."
            )
            st.session_state.calendar_component_revision += 1
            st.rerun()
        except (CalendarWorkflowError, ValueError) as error:
            st.error(str(error))

    saved_event = get_saved_session_for_date(exam, reference_date)
    if saved_event:
        st.success("This study session is saved and no longer editable in the planner.")
        st.caption(f"Saved Google event ID: {saved_event['event_id']}")
        if saved_event.get("html_link"):
            st.link_button("Open saved event", saved_event["html_link"])

    if proposal is None or saved_event is not None:
        return calendar_events
    availability_error = None
    try:
        validate_calendar_availability(proposal, calendar_events)
    except CalendarConflictError as error:
        availability_error = str(error)
        st.error(
            f"{error} Choose another time or drag the study block to a free slot."
        )
    save_disabled = bool(
        st.session_state.get("calendar_timing_error") or availability_error
    )
    if st.button(
        "Save study session", key="save_google_event", type="primary",
        disabled=save_disabled
    ):
        try:
            saved_event, calendar_events = save_new_session(
                service, calendar, proposal, exam, range_start, range_end,
                availability_calendars=calendars,
                availability_calendar_ids=get_availability_calendar_ids(),
            )
            exam["calendar_event"] = saved_event
            st.session_state.calendar_proposal = None
            st.session_state.google_calendar_events = calendar_events
            st.session_state.calendar_success = (
                "Study session saved to Google Calendar."
            )
            st.session_state.calendar_component_revision += 1
            st.rerun()
        except (CalendarWorkflowError, ValueError) as error:
            st.error(str(error))
    return calendar_events


def render_recommendation(exam, dirty):
    if exam is None:
        st.info("Save an exam to get started.")
        return
    if "pending_study_start_time" in st.session_state:
        st.session_state.study_start_time = st.session_state.pop(
            "pending_study_start_time"
        )
    today = date.today()
    try:
        days, evidence = get_exam_evidence(exam, today)
    except ValueError as error:
        st.session_state.recommendation = None
        st.session_state.calendar_proposal = None
        st.error(str(error))
        return
    with st.container(border=True):
        exam_column, date_column, days_column = st.columns([2, 2, 1])
        with exam_column:
            st.caption("SELECTED EXAM")
            st.markdown(f"**{exam['title']}**")
        with date_column:
            st.caption("EXAM DATE")
            st.markdown(
                f"**{exam['date']:%B %d, %Y} at "
                f"{exam['time']:%I:%M %p}**"
            )
        with days_column:
            st.metric("Days remaining", days)
        st.caption(
            f"Time category: {evidence['DaysRemaining']} · "
            f"Today: {today:%B %d, %Y}"
        )
    result = st.session_state.recommendation
    if result is not None and result["date"] != today:
        st.session_state.recommendation = None
        st.session_state.calendar_proposal = None
    if dirty:
        st.info("Save your changes to use the updated exam details.")
    if st.button("Recommend study action", disabled=dirty, type="primary", key="recommend"):
        model = build_model()
        belief = infer_student(model, evidence)
        difficulties = infer_difficulties(model, evidence)
        action, utilities = get_meu_action(belief)
        st.session_state.recommendation = {
            "date": today, "belief": belief, "difficulties": difficulties,
            "action": action, "utilities": utilities
        }
        proposal = (
            None if get_saved_session_for_date(exam, today)
            else create_calendar_proposal(
                exam, action, today, st.session_state.study_start_time
            )
        )
        calendar_events = []
        st.session_state.calendar_suggestion_message = None
        if st.session_state.google_calendar_service is not None:
            try:
                calendar_events = read_availability_events(
                    today, exam["time_zone"]
                )
                st.session_state.google_calendar_events = calendar_events
            except (
                CalendarAuthenticationError, GoogleAuthError, HttpError, OSError
            ):
                st.session_state.google_calendar_events = []
                st.session_state.calendar_suggestion_message = (
                    "Google Calendar could not be read, so the default study time is shown."
                )
        if proposal is not None:
            suggested_start = choose_suggested_start(
                proposal, exam, calendar_events
            )
            if suggested_start is not None:
                proposal = set_proposal_start(
                    proposal, suggested_start, exam["time_zone"]
                )
                st.session_state.study_start_time = suggested_start
                if calendar_events:
                    st.session_state.calendar_suggestion_message = (
                        "The suggested time is free across the calendars selected above."
                    )
            elif calendar_events:
                st.session_state.calendar_suggestion_message = (
                    "No conflict-free time can fit the full recommendation today."
                )
        st.session_state.calendar_proposal = proposal
    result = st.session_state.recommendation
    if result is None:
        return
    action = result["action"]
    render_action_summary(action, result, days)
    render_calendar_plan(exam, action, today)
    render_visual_summary(result)
    with st.expander("Technical calculation details"):
        render_observed_evidence(evidence, days)
        render_inference_results(result)
        render_decision_results(result)
        render_explanation(result)


def render_action_summary(action, result, days):
    belief = result["belief"]
    readiness = belief.marginalize(["CrammingRisk"], inplace=False)
    risk = belief.marginalize(["ExamReadiness"], inplace=False)
    readiness_state, readiness_probability = get_most_likely(
        readiness, "ExamReadiness"
    )
    risk_state, risk_probability = get_most_likely(risk, "CrammingRisk")
    with st.container(border=True):
        action_column, duration_column, readiness_column, risk_column = st.columns(
            [2, 1, 1, 1]
        )
        with action_column:
            st.caption("TODAY'S RECOMMENDATION")
            st.subheader(action)
            if action == "Rest":
                st.write("Protect today as a rest day. No study block is recommended.")
            else:
                st.write(f"Study for {ACTION_MINUTES[action]} minutes today.")
        with duration_column:
            st.caption("DURATION")
            st.markdown(f"### {ACTION_MINUTES[action]} min")
        with readiness_column:
            st.caption("READINESS")
            st.markdown(f"### {readiness_state.capitalize()}")
            st.caption(f"{readiness_probability:.0%} probability")
        with risk_column:
            st.caption("CRAMMING RISK")
            st.markdown(f"### {risk_state.capitalize()}")
            st.caption(f"{risk_probability:.0%} probability")
        st.caption(f"Exam is {days} day{'s' if days != 1 else ''} away.")


def render_calendar_plan(exam, action, today):
    st.markdown("#### Calendar plan")
    if action == "Rest":
        st.info(
            "Rest recommendation: no study session is added. Existing calendar "
            "events remain unchanged."
        )
    else:
        proposal = st.session_state.calendar_proposal
        saved_event = get_saved_session_for_date(exam, today)
        if proposal is None and saved_event:
            st.caption("Status: Saved to Google Calendar")
            st.info(
                f"Finalized time: {saved_event['start']:%I:%M %p} to "
                f"{saved_event['end']:%I:%M %p}."
            )
        else:
            selected_start = st.time_input(
                "Study session start time",
                key="study_start_time",
                step=900,
                help="This is the time that will be used when the session is saved.",
            )
            proposal = set_proposal_start(
                proposal, selected_start, exam["time_zone"]
            )
            st.session_state.calendar_proposal = proposal
            try:
                validate_proposal_timing(proposal, exam)
                st.session_state.calendar_timing_error = None
            except ValueError as error:
                st.session_state.calendar_timing_error = str(error)
            st.caption("Status: Unsaved proposal")
            st.info(
                f"Preview: {proposal['duration_minutes']} minutes of {action.lower()}. "
                "No Google Calendar event has been created yet."
            )
            st.caption(
                f"Selected time: {proposal['start']:%I:%M %p} to "
                f"{proposal['end']:%I:%M %p} ({proposal['time_zone']})."
            )
            if st.session_state.get("calendar_suggestion_message"):
                st.caption(st.session_state.calendar_suggestion_message)
            if st.session_state.calendar_timing_error:
                st.error(st.session_state.calendar_timing_error)
            available_times = find_available_start_times(
                proposal, exam, st.session_state.google_calendar_events
            )
            if not available_times:
                st.warning(
                    f"The full {proposal['duration_minutes']}-minute {action.lower()} "
                    "session cannot fit today. The recommendation has not been "
                    "replaced with a shorter action."
                )
    show_samples = st.toggle(
        "Show sample calendar events", value=False, key="show_sample_calendar",
        help="Uses demonstration data only. It does not read or change Google Calendar."
    )
    if show_samples:
        st.caption(
            "Sample events are demonstration data shown only in this website. "
            "They are not from your Google Calendar."
        )
    if st.session_state.calendar_proposal is not None:
        st.caption(
            "Use the start-time field or drag the study block vertically. Both "
            "change the time that will be saved to Google Calendar."
        )
    google_events = render_google_calendar(
        exam, st.session_state.calendar_proposal, today
    )
    calendar_events = build_calendar_events(
        st.session_state.exams, st.session_state.calendar_proposal,
        today, include_samples=show_samples, google_events=google_events,
        time_zone=exam["time_zone"],
    )
    preview_sources = ["Exam"]
    if st.session_state.google_calendar_service is not None:
        preview_sources.insert(0, "Google Calendar")
    if st.session_state.calendar_proposal is not None:
        preview_sources.append("Selected proposal")
    if show_samples:
        preview_sources.insert(0, "Sample")
    st.markdown(f"**Week preview** · {' · '.join(preview_sources)}")
    proposal = st.session_state.calendar_proposal
    component_key = (
        f"week-calendar-{proposal['date']}-{proposal['exam_title']}-"
        f"{proposal['action']}-{proposal['duration_minutes']}-"
        f"r{st.session_state.calendar_component_revision}"
        if proposal
        else f"week-calendar-static-r{st.session_state.calendar_component_revision}"
    )
    component_value = render_week_calendar(
        build_week_calendar_html(calendar_events, today), component_key
    )
    dragged_minutes = None
    if isinstance(component_value, dict):
        if component_value.get("type") == "study_start":
            dragged_minutes = component_value.get("minutes")
    elif isinstance(component_value, (int, float)):
        # Accept values from calendar components opened before this update.
        dragged_minutes = component_value
    if proposal is not None and dragged_minutes is not None:
        dragged_time = time(
            int(dragged_minutes) // 60, int(dragged_minutes) % 60
        )
        if dragged_time != st.session_state.study_start_time:
            st.session_state.pending_study_start_time = dragged_time
            st.rerun()


def get_most_likely(factor, variable):
    states = factor.state_names[variable]
    state = max(states, key=lambda value: factor.get_value(**{variable: value}))
    return state, factor.get_value(**{variable: state})


def build_probability_chart(factor, variable, color):
    values = [
        {
            "State": state.capitalize(),
            "Probability": factor.get_value(**{variable: state}),
        }
        for state in ["low", "medium", "high"]
    ]
    return {
        "data": {"values": values},
        "layer": [
            {
                "mark": {
                    "type": "bar", "cornerRadiusEnd": 4,
                    "color": color, "size": 22,
                },
            },
            {
                "mark": {
                    "type": "text", "align": "left", "dx": 5,
                    "color": "#475569", "fontSize": 12,
                },
                "encoding": {
                    "text": {
                        "field": "Probability", "type": "quantitative",
                        "format": ".0%",
                    },
                },
            },
        ],
        "encoding": {
            "y": {
                "field": "State", "type": "nominal",
                "sort": ["Low", "Medium", "High"],
                "axis": {"title": None},
            },
            "x": {
                "field": "Probability", "type": "quantitative",
                "scale": {"domain": [0, 1]},
                "axis": {"title": None, "format": ".0%", "tickCount": 5},
            },
            "tooltip": [
                {"field": "State", "type": "nominal"},
                {
                    "field": "Probability", "type": "quantitative",
                    "format": ".1%",
                },
            ],
        },
        "height": {"step": 34},
    }


def build_joint_probability_heatmap(belief):
    values = [
        {
            "Exam readiness": readiness_state.capitalize(),
            "Cramming risk": risk_state.capitalize(),
            "Probability": belief.get_value(
                ExamReadiness=readiness_state,
                CrammingRisk=risk_state,
            ),
        }
        for readiness_state in ["low", "medium", "high"]
        for risk_state in ["low", "medium", "high"]
    ]
    return {
        "data": {"values": values},
        "layer": [
            {
                "mark": {"type": "rect", "cornerRadius": 4},
                "encoding": {
                    "color": {
                        "field": "Probability", "type": "quantitative",
                        "scale": {"scheme": "tealblues"},
                        "legend": {"title": "Probability", "format": ".0%"},
                    },
                },
            },
            {
                "mark": {"type": "text", "fontSize": 13, "fontWeight": 600},
                "encoding": {
                    "text": {
                        "field": "Probability", "type": "quantitative",
                        "format": ".1%",
                    },
                    "color": {
                        "condition": {
                            "test": "datum.Probability >= 0.14",
                            "value": "white",
                        },
                        "value": "#172B3A",
                    },
                },
            },
        ],
        "encoding": {
            "x": {
                "field": "Cramming risk", "type": "nominal",
                "sort": ["Low", "Medium", "High"],
                "axis": {"title": "Cramming risk", "labelAngle": 0},
            },
            "y": {
                "field": "Exam readiness", "type": "nominal",
                "sort": ["Low", "Medium", "High"],
                "axis": {"title": "Exam readiness"},
            },
            "tooltip": [
                {"field": "Exam readiness", "type": "nominal"},
                {"field": "Cramming risk", "type": "nominal"},
                {
                    "field": "Probability", "type": "quantitative",
                    "format": ".4f",
                },
            ],
        },
        "height": {"step": 52},
    }


def render_visual_summary(result):
    st.markdown("#### Why this recommendation")
    st.caption(
        "The charts summarize the same Bayesian probabilities and expected "
        "utilities shown as exact values below."
    )
    utility_rows = [
        {
            "Action": action,
            "Expected utility": value,
            "Selected": action == result["action"],
        }
        for action, value in result["utilities"].items()
    ]
    belief = result["belief"]
    readiness = belief.marginalize(["CrammingRisk"], inplace=False)
    risk = belief.marginalize(["ExamReadiness"], inplace=False)
    readiness_state, readiness_probability = get_most_likely(
        readiness, "ExamReadiness"
    )
    risk_state, risk_probability = get_most_likely(risk, "CrammingRisk")
    utility_column, readiness_column, risk_column = st.columns([1.35, 1, 1])
    with utility_column:
        st.markdown("##### Expected utility")
        st.vega_lite_chart({
            "data": {"values": utility_rows},
            "layer": [
                {"mark": {"type": "bar", "cornerRadiusEnd": 4, "size": 22}},
                {
                    "mark": {
                        "type": "text", "align": "left", "dx": 5,
                        "fontSize": 12,
                    },
                    "encoding": {
                        "text": {
                            "field": "Expected utility", "type": "quantitative",
                            "format": ".2f",
                        },
                        "color": {"value": "#475569"},
                    },
                },
            ],
            "encoding": {
                "y": {
                    "field": "Action", "type": "nominal",
                    "sort": list(result["utilities"]),
                    "axis": {"title": None},
                },
                "x": {
                    "field": "Expected utility", "type": "quantitative",
                    "axis": {"title": None, "tickCount": 5},
                },
                "color": {
                    "condition": {
                        "test": "datum.Selected === true", "value": "#0F766E"
                    },
                    "value": "#CBD5E1",
                },
                "tooltip": [
                    {"field": "Action", "type": "nominal"},
                    {
                        "field": "Expected utility", "type": "quantitative",
                        "format": ".3f",
                    },
                ],
            },
            "height": {"step": 34},
        }, width="stretch")
        st.caption(f"Selected: {result['action']}")
    with readiness_column:
        st.markdown("##### Exam readiness")
        st.vega_lite_chart(
            build_probability_chart(readiness, "ExamReadiness", "#2563EB"),
            width="stretch",
        )
        st.caption(
            f"Most likely: {readiness_state.capitalize()} "
            f"({readiness_probability:.1%})"
        )
    with risk_column:
        st.markdown("##### Cramming risk")
        st.vega_lite_chart(
            build_probability_chart(risk, "CrammingRisk", "#D97706"),
            width="stretch",
        )
        st.caption(
            f"Most likely: {risk_state.capitalize()} ({risk_probability:.1%})"
        )

    difficulty_rows = []
    for variable, factor in result["difficulties"].items():
        for state in ["easy", "medium", "hard"]:
            difficulty_rows.append({
                "Concept": CONCEPT_NAMES[variable],
                "Difficulty": state.capitalize(),
                "Probability": factor.get_value(**{variable: state}),
            })
    st.markdown("##### Estimated concept difficulty")
    st.vega_lite_chart({
        "data": {"values": difficulty_rows},
        "mark": {"type": "bar", "size": 24},
        "encoding": {
            "y": {
                "field": "Concept", "type": "nominal",
                "sort": list(CONCEPT_NAMES.values()),
                "axis": {"title": None},
            },
            "x": {
                "field": "Probability", "type": "quantitative",
                "stack": "normalize",
                "axis": {"title": None, "format": ".0%", "tickCount": 5},
            },
            "color": {
                "field": "Difficulty", "type": "nominal",
                "sort": ["Easy", "Medium", "Hard"],
                "scale": {
                    "domain": ["Easy", "Medium", "Hard"],
                    "range": ["#10B981", "#F59E0B", "#EF4444"],
                },
                "legend": {"orient": "bottom", "title": None},
            },
            "tooltip": [
                {"field": "Concept", "type": "nominal"},
                {"field": "Difficulty", "type": "nominal"},
                {
                    "field": "Probability", "type": "quantitative",
                    "format": ".1%",
                },
            ],
        },
        "height": {"step": 38},
    }, width="stretch")


def render_observed_evidence(evidence, days):
    st.markdown("#### 1. Observed evidence")
    st.caption("These observations are entered into the Bayesian network.")
    st.table([
        {"Observation": "Bayesian reasoning question", "Result": ANSWER_LABELS[evidence["BayesAnswer"]]},
        {"Observation": "Clustering question", "Result": ANSWER_LABELS[evidence["ClusteringAnswer"]]},
        {"Observation": "Expected-utility question", "Result": ANSWER_LABELS[evidence["UtilityAnswer"]]},
        {"Observation": "Current stress", "Result": STRESS_LABELS[evidence["CurrentStress"]]},
        {"Observation": "Days remaining", "Result": f"{days} ({evidence['DaysRemaining']})"}
    ])


def render_inference_results(result):
    st.markdown("#### 2. Bayesian inference")
    st.write("Estimated concept difficulty")
    difficulty_rows = []
    interpretations = []
    for variable, factor in result["difficulties"].items():
        state, probability = get_most_likely(factor, variable)
        difficulty_rows.append({
            "Concept": CONCEPT_NAMES[variable],
            "Easy": f"{factor.get_value(**{variable: 'easy'}):.4f}",
            "Medium": f"{factor.get_value(**{variable: 'medium'}):.4f}",
            "Hard": f"{factor.get_value(**{variable: 'hard'}):.4f}",
            "Most likely": f"{state.capitalize()} ({probability:.4f})"
        })
        interpretations.append(f"{CONCEPT_NAMES[variable]} is {state}")
    st.table(difficulty_rows)
    st.write("Most likely concept states: " + "; ".join(interpretations) + ".")

    belief = result["belief"]
    readiness = belief.marginalize(["CrammingRisk"], inplace=False)
    risk = belief.marginalize(["ExamReadiness"], inplace=False)
    st.write("Decision query: exam readiness and cramming risk")
    st.table([
        {
            "State": state,
            "Exam readiness": f"{readiness.get_value(ExamReadiness=state):.4f}",
            "Cramming risk": f"{risk.get_value(CrammingRisk=state):.4f}"
        }
        for state in ["low", "medium", "high"]
    ])
    readiness_state, readiness_probability = get_most_likely(readiness, "ExamReadiness")
    risk_state, risk_probability = get_most_likely(risk, "CrammingRisk")
    st.write(
        f"The most likely readiness state is {readiness_state} ({readiness_probability:.4f}), "
        f"and the most likely cramming-risk state is {risk_state} ({risk_probability:.4f})."
    )


def render_decision_results(result):
    st.markdown("#### 3. Expected-utility comparison")
    st.code(
        "EU(action) = sum P(readiness, risk | evidence) * U(action, readiness, risk)",
        language=None
    )
    action = result["action"]
    st.table([
        {
            "Action": name,
            "Minutes": ACTION_MINUTES[name],
            "Expected utility": f"{value:.4f}",
            "Result": "Selected" if name == action else ""
        }
        for name, value in result["utilities"].items()
    ])
    st.success(
        f"{action} is selected because it has the highest expected utility "
        f"({result['utilities'][action]:.4f})."
    )


def render_explanation(result):
    st.write(
        "The planner uses the check-in answers to estimate concept difficulty, "
        "exam readiness, and cramming risk. It then compares "
        "the preparation benefit and stress cost of each action across all nine possible outcomes. "
        "It selects the highest expected utility. Exact ties favour the shorter action."
    )
    st.code("Utility = preparation benefit - stress cost", language=None)
    belief = result["belief"]
    st.write("Joint probabilities used in the utility calculation")
    st.caption(
        "Each cell is one readiness and cramming-risk outcome. The expected-utility "
        "calculation weighs every action across all nine cells."
    )
    st.vega_lite_chart(
        build_joint_probability_heatmap(belief), width="stretch"
    )
    st.write(
        "The probabilities and utility scores are handcrafted assumptions. "
        "Three questions are only lightweight evidence of understanding. "
        "Readiness is an estimate of preparation, not a measured probability of passing. "
        "This is a recommendation for today: rest receives short-term stress relief, "
        "but the model does not estimate the future cost of postponing study."
    )


def render_variable_details(exam):
    with st.expander("View Bayesian variable details"):
        variable = st.selectbox(
            "Choose a variable", list(VARIABLE_DETAILS), key="variable_detail"
        )
        details = VARIABLE_DETAILS[variable]
        st.write(f"Type: {details['type']}")
        st.write(f"States: {', '.join(details['states'])}")
        st.write(details["purpose"])
        st.write(f"Connections: {details['connections']}")

        evidence = {}
        if exam is not None:
            try:
                _, evidence = get_exam_evidence(exam, date.today())
            except ValueError:
                evidence = exam["student_evidence"]
        if variable in evidence:
            st.info(f"Current evidence: {evidence[variable].replace('_', ' ')}")

        result = st.session_state.recommendation
        factor = None
        if result is not None and variable in result["difficulties"]:
            factor = result["difficulties"][variable]
        elif result is not None and variable == "ExamReadiness":
            factor = result["belief"].marginalize(["CrammingRisk"], inplace=False)
        elif result is not None and variable == "CrammingRisk":
            factor = result["belief"].marginalize(["ExamReadiness"], inplace=False)
        if factor is not None:
            st.write("Current inferred probabilities")
            st.table([
                {
                    "State": state.replace("_", " "),
                    "Probability": f"{factor.get_value(**{variable: state}):.4f}"
                }
                for state in factor.state_names[variable]
            ])


def main():
    st.set_page_config(page_title="Bayesian Study Planner", layout="wide")
    initialize_session()
    st.title("Bayesian Study Planner")
    st.write("Choose a study action based on your understanding, exam date, and stress.")
    render_google_calendar_setup()
    if "calendar_import_message" in st.session_state:
        st.success(st.session_state.pop("calendar_import_message"))
    render_demo_scenarios()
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

    st.markdown(
        "**1. Exam and check-in** &nbsp;→&nbsp; "
        "**2. Recommendation** &nbsp;→&nbsp; **3. Calendar plan**"
    )
    inputs, results = st.tabs(
        ["Exam details", "Recommendation"], key="active_tab", on_change="rerun"
    )
    with inputs:
        st.subheader("Add an exam" if st.session_state.selected_exam is None else "Edit exam")
        exam, dirty = render_exam_form()
    with results:
        st.subheader("Today's recommendation")
        render_recommendation(exam, dirty)
        st.caption(
            "A recommendation changes Google Calendar only after you choose an "
            "Add or Save button."
        )
    render_variable_details(exam)
    st.divider()
    st.caption("Exams stay in this browser session. Reloading the page or restarting the app clears them.")


if __name__ == "__main__":
    main()
