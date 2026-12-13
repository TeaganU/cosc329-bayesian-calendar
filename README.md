# Bayesian Study Planner

This project is a personalized study planner for COSC 329 at UBC Okanagan. It uses a Bayesian network to estimate a student's exam readiness and cramming risk from a short learning check-in, their stress, and the time remaining before an exam.

The planner compares three study actions with expected utility. It recommends rest, a light review, or focused study by balancing preparation benefit against stress cost. The recommendation can then be placed on a separate Google Calendar without changing the user's primary calendar.

## Features

- A 10-variable Bayesian network with 3 hidden concept-difficulty variables
- A three-question check-in that provides observable evidence about concept difficulty
- Handcrafted conditional probability tables with documented assumptions
- Variable Elimination queries for exam readiness, cramming risk, and concept difficulty
- Expected-utility comparison of rest, light review, and focused study
- Three demo students that produce different study actions
- A weekly calendar preview with conflict-aware study placement
- Google Calendar reading and event creation on a writable secondary calendar
- Charts and exact values that explain each recommendation

## Technologies

- Python 3.13
- pgmpy 1.1.2 for the Bayesian network and Variable Elimination
- Streamlit for the local website
- Google Calendar API with OAuth 2.0
- Python unittest and Streamlit AppTest
- Node.js and npm for cross-platform project commands

## Project Status

The planned model, inference, decision, interface, exam-date, calendar-preview, and Google Calendar features are implemented. The website calculates days remaining from the exam date, reads calendar events for availability, proposes a conflict-free study time when possible, and saves approved exam or study events to a selected secondary calendar.

All 117 automated tests pass. The command-line demo also produces the three intended actions: rest for the advanced student, light review for the mixed student, and focused study for the struggling student.

## Setup and Running

The project is tested with Python 3.13 and pgmpy 1.1.2. The npm commands require Node.js and work from PowerShell, Command Prompt, macOS, and Linux.

### Run with npm

Run these commands from the project folder:

```sh
npm run setup
npm start
```

Open `http://127.0.0.1:8501` after the server starts. Google Calendar is optional, so the planner and simulated calendar can be used without credentials.

Use the same commands on Windows, macOS, or Linux to run the demo and tests:

```sh
npm run demo
npm test
```

The demo prints the input evidence, probabilities, expected utility of each action, and selected action for three students. Days remaining and current stress are kept at moderate and medium, so only concept difficulty changes. It does not create any calendar events.

### Run without npm

On Windows:

```sh
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

On macOS or Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Both approaches open the same website at `http://127.0.0.1:8501`.

### Optional Google Calendar setup

1. Enable the Google Calendar API in a Google Cloud project.
2. Create an OAuth client with the Desktop app application type.
3. Download the client file, rename it to `credentials.json`, and place it in the project folder.
4. Create a separate secondary calendar for the planner. The primary calendar is never offered for planner changes.
5. Start the website, request a recommendation, and select **Connect Google Calendar**.

The first connection opens Google's sign-in and consent flow. Google creates `token.json` after approval. Both credential files are ignored by Git and must not be committed.

## Code Organization

### Model and decision making

- `model.py`: Defines the network, CPTs, validation, and inference queries.
- `decision.py`: Defines the actions, utility values, expected utility, and action selection.
- `exams.py`: Converts a saved exam into evidence for the model.
- `exam_dates.py`: Validates exam dates and calculates days remaining.
- `demo.py`: Runs the three direct-difficulty student scenarios.
- `planner.py`: Provides the command-line planning workflow.

### Website and calendar

- `app.py`: Provides the Streamlit interface and connects the model, decisions, and calendar workflow.
- `calendar_plan.py`: Creates study proposals and checks their timing and conflicts.
- `calendar_preview.py`: Builds the events used by the weekly preview.
- `calendar_component.py`: Connects Streamlit to the interactive calendar component.
- `week_calendar_component/index.html`: Renders the weekly calendar and handles event selection and dragging.
- `google_calendar.py`: Handles Google authentication, calendar reading, and event creation.
- `calendar_workflow.py`: Coordinates safe saves, refreshes, duplicate prevention, and user-facing errors.

### Tests and project setup

- `tests/`: Contains the model, decision, calendar, Google API, and Streamlit interface tests.
- `.github/workflows/tests.yml`: Runs the full test suite on Windows and Ubuntu for pull requests.
- `requirements.txt`: Lists the fixed direct Python dependency versions.
- `package.json`: Provides the setup, start, and test commands.
- `scripts/`: Selects the correct virtual-environment path for Windows, macOS, and Linux npm commands.

The model, decision-making, calendar planning, and Google Calendar access remain separate. The decision code receives an inference result and does not build or query the network. The website coordinates these parts without putting calendar access inside the model.

## Model Variables

| Variable | States | Purpose |
| --- | --- | --- |
| BayesDifficulty | easy, medium, hard | Hidden difficulty with Bayesian reasoning |
| ClusteringDifficulty | easy, medium, hard | Hidden difficulty with clustering |
| UtilityDifficulty | easy, medium, hard | Hidden difficulty with expected utility |
| BayesAnswer | incorrect, correct, not_sure | Observed result of the Bayesian question |
| ClusteringAnswer | incorrect, correct, not_sure | Observed result of the clustering question |
| UtilityAnswer | incorrect, correct, not_sure | Observed result of the expected-utility question |
| DaysRemaining | near, moderate, far | Time remaining before the exam |
| CurrentStress | low, medium, high | Student's reported stress |
| ExamReadiness | low, medium, high | Estimated overall preparation |
| CrammingRisk | low, medium, high | Estimated risk of stressful last-minute studying |

Difficulty means how difficult the student currently finds the concept. It is inferred from a lightweight knowledge-check answer and does not describe an objective difficulty shared by every student. One question cannot measure mastery reliably, so these estimates are demonstration assumptions rather than formal assessments.

For DaysRemaining, near means 0-2 days, moderate means 3-6 days, and far means 7 or more days. The command-line demo supplies these categories directly. The website calculates the category from the saved exam date.

```mermaid
flowchart TD
    B[BayesDifficulty] --> BA[BayesAnswer]
    C[ClusteringDifficulty] --> CA[ClusteringAnswer]
    U[UtilityDifficulty] --> UA[UtilityAnswer]
    B[BayesDifficulty] --> R[ExamReadiness]
    C[ClusteringDifficulty] --> R
    U[UtilityDifficulty] --> R
    R --> K[CrammingRisk]
    D[DaysRemaining] --> K
    S[CurrentStress] --> K
```

## CPT Assumptions

The probabilities are handcrafted assumptions, not values learned from student data. The 3 difficulty variables, DaysRemaining, and CurrentStress have uniform priors of 1/3 for each state. The website observes the three answers, DaysRemaining, and CurrentStress. The direct-difficulty demo conditions on the hidden difficulty states so it can clearly demonstrate the required easy, mixed, and hard scenarios.

Each answer CPT uses the same assumptions:

| Answer result | Easy difficulty | Medium difficulty | Hard difficulty |
| --- | --- | --- | --- |
| Incorrect | 0.08 | 0.40 | 0.50 |
| Correct | 0.90 | 0.40 | 0.10 |
| Not sure | 0.02 | 0.20 | 0.40 |

A correct answer is most likely when the concept is easy. Incorrect and not-sure answers become more likely as difficulty increases. No value is 0 or 1 because one answer does not determine mastery with certainty.

The readiness CPT treats the three concepts as equally important. To choose its columns consistently, easy counts as 0, medium as 1, and hard as 2. The total difficulty determines the probabilities below.

The cramming CPT uses the same approach to count risk factors: readiness low/medium/high counts as 2/1/0, days near/moderate/far counts as 2/1/0, and stress low/medium/high counts as 0/1/2. These contributions are also weighted equally.

| Total | Readiness: low, medium, high | Cramming risk: low, medium, high |
| --- | --- | --- |
| 0 | 0.05, 0.15, 0.80 | 0.85, 0.10, 0.05 |
| 1 | 0.10, 0.25, 0.65 | 0.70, 0.20, 0.10 |
| 2 | 0.20, 0.40, 0.40 | 0.50, 0.35, 0.15 |
| 3 | 0.30, 0.50, 0.20 | 0.30, 0.45, 0.25 |
| 4 | 0.50, 0.40, 0.10 | 0.15, 0.35, 0.50 |
| 5 | 0.65, 0.30, 0.05 | 0.10, 0.20, 0.70 |
| 6 | 0.80, 0.18, 0.02 | 0.05, 0.10, 0.85 |

These totals explain how the CPTs were filled. They are not extra network variables. Both conditional CPTs contain all 27 parent combinations explicitly in the code. Rows follow low, medium, high. Columns follow the listed evidence order, with the last parent changing fastest.

More difficulty shifts probability towards low readiness. Lower readiness, less time, and higher stress shift probability towards high cramming risk. No outcome has probability 0 or 1 because the inputs do not determine the student's outcome with certainty.

The model assumes the 3 concept difficulties, stress, and days remaining are independent before observing evidence. Each answer depends only on its corresponding difficulty. Stress and days remaining affect cramming risk but do not directly change estimated readiness. Readiness is a simplified estimate of preparation, not a validated probability of passing an exam.

## Inference

`infer_student(model, evidence)` uses VariableElimination to query:

```text
P(ExamReadiness, CrammingRisk | evidence)
```

For the website, evidence contains BayesAnswer, ClusteringAnswer, UtilityAnswer, DaysRemaining, and CurrentStress. The result contains all 9 combinations of readiness and risk. Keeping the joint distribution allows the utility calculation to use both variables together later.

`infer_difficulties(model, evidence)` also queries each hidden difficulty distribution so the interface can explain how the knowledge-check answers affected the model.

## Actions and Utility

| Action | Duration | Intended use |
| --- | --- | --- |
| Rest | 0 minutes | Add no study session today |
| Light review | 60 minutes | Review material the student partly understands |
| Focused study | 120 minutes | Spend more time working through difficult material |

Rest creates no study proposal and does not remove existing calendar events.

The utility function is:

```text
U(action, readiness, risk) = preparation benefit(action, readiness)
                          - stress cost(action, risk)
```

Preparation benefits are scored as follows:

| Action | Low readiness | Medium readiness | High readiness |
| --- | --- | --- | --- |
| Rest | 0 | 0 | 0 |
| Light review | 4 | 6 | 0 |
| Focused study | 10 | 7 | 0 |

Focused study has the largest benefit when readiness is low. Light review is most useful at medium readiness, where the student already has some understanding. Both have zero additional benefit at high readiness in this simple model. Rest adds no preparation benefit.

Stress costs depend on the inferred cramming risk:

| Action | Low risk | Medium risk | High risk |
| --- | --- | --- | --- |
| Rest | 0 | -1 | -2 |
| Light review | 1 | 2 | 3 |
| Focused study | 3 | 5 | 7 |

Longer sessions have a higher stress cost. Higher cramming risk increases that cost. The negative costs for rest represent short-term stress relief, so subtracting them adds utility. The scores use the same utility scale, with one preparation point balancing one stress point. They are handcrafted preferences, not probabilities or predicted grade changes.

The values favour focused study when the student has substantial gaps, light review when they have partial understanding, and rest when extra study has little benefit. For example, at low readiness and high risk, focused study has utility 10 - 7 = 3, review has 4 - 3 = 1, and rest has 0 - (-2) = 2. At medium readiness and high risk, review has the highest utility of 6 - 3 = 3.

For each action, the system uses all nine outcomes in the joint distribution:

```text
EU(action) = sum_readiness sum_risk P(readiness, risk | evidence)
                                  * U(action, readiness, risk)
```

`get_meu_action(belief)` returns the selected action and all three expected utilities. It selects the largest value before rounding for display. Exact ties prefer rest, then light review, then focused study, following their increasing duration. It does not select an action using only the most likely state.

This additive utility can also be calculated from the two marginal distributions. We use the joint distribution directly to keep the expected-utility calculation explicit.

Cramming risk combines readiness, time, and stress. Here it is used as an indication of stress burden, not a separate measurement of current stress. The model does not simulate how an action changes future readiness or cramming risk. In particular, rest is given short-term relief without modelling the cost of postponing study. These assumptions limit the recommendations and should be discussed in the report.

## Known Limitations and Bug Status

No known issue prevents the required model, recommendation, demo, calendar reading, or calendar saving workflows from running. All automated tests pass.

The project still has these limitations:

- The CPT and utility values are handcrafted assumptions. They were not learned from student data or validated as predictions of exam performance.
- Three questions provide only lightweight evidence about understanding. The inferred difficulty and readiness values should not be treated as formal assessments.
- The recommendation is for the current day. The model does not simulate how studying or resting changes a student's future state.
- Rest creates no study event and does not remove existing calendar events. This avoids deleting a user's schedule automatically.
- The app writes only to a selected secondary calendar. It never offers the primary calendar for changes.
- A saved study session cannot currently be edited through the app. This is tracked in [issue #41](https://github.com/TeaganU/cosc329-bayesian-calendar/issues/41).
- Google Calendar requires the user to create their own OAuth credentials. The simulated calendar remains available without them.

## Testing

```sh
npm test
```

The same suite can be run directly after activating an environment with the dependencies installed:

```sh
python -m unittest discover -s tests -v
```

The automated acceptance criterion is that all 117 tests pass. The tests cover the required model behaviour, all three action outcomes, calendar calculations, API failures, and the main interface workflows. Google Calendar calls are mocked, so automated tests do not create or change real events.

The model tests check the 10-variable limit, valid CPTs, answer likelihoods, inferred concept difficulty, a hand-calculated joint distribution, missing evidence, invalid evidence, and the effect of changing inputs. They cover all 243 direct-difficulty combinations when checking normalization and the effect of urgency and stress. They also check that increasing any concept's difficulty reduces the probability of high readiness.

The calendar tests use mocked Google services, so they do not require credentials or change a real calendar. They cover authentication, calendar selection, event reading, timing and conflict checks, duplicate prevention, retry recovery, exam events, study-session finalization, dragging, and Streamlit reruns.

The decision tests check hand-calculated expected utilities, reordered variable/state labels, uncertainty, exact ties, stress costs, and different actions for different difficulties. Across all 243 complete inputs, they check finite utilities and selection of a maximum-utility action.

The final manual checks use a separate test calendar:

1. Connect Google Calendar and select a writable secondary calendar.
2. Select a future calendar event as an exam.
3. Load each demo student and confirm that the recommended action changes.
4. Confirm that the proposed session avoids an existing event when another time is available.
5. Drag the proposed session and confirm that its start time changes.
6. Save the session and confirm that only one finalized event appears.
7. Refresh the page and confirm that Google events still load without leaving an editable duplicate.

For example, with all concepts easy, far from the exam, and low stress:

```text
P(readiness=high, risk=low | evidence) = 0.80 * 0.85 = 0.68
P(readiness=low, risk=high | evidence) = 0.05 * 0.15 = 0.0075
```

Expected demo results:

| Scenario | P(high readiness) | P(high cramming risk) | EU(rest) | EU(review) | EU(focused) | Selected action |
| --- | --- | --- | --- | --- | --- | --- |
| Advanced student | 0.8000 | 0.1825 | 0.7300 | -0.6300 | -2.9100 | Rest |
| Mixed understanding | 0.2000 | 0.3050 | 1.0100 | 2.1900 | 1.4800 | Light review |
| Struggling student | 0.0200 | 0.4480 | 1.2640 | 2.0160 | 3.7320 | Focused study |

For the mixed student, P(readiness) is [0.30, 0.50, 0.20] and P(risk) is [0.295, 0.400, 0.305]. As a hand check for light review:

```text
Expected preparation benefit = 0.30 * 4 + 0.50 * 6 + 0.20 * 0 = 4.20
Expected stress cost = 0.295 * 1 + 0.400 * 2 + 0.305 * 3 = 2.01
EU(light review) = 4.20 - 2.01 = 2.19
```

These checks show that inference follows the chosen CPTs and their intended behaviour. They do not establish that the probabilities accurately describe real students.
