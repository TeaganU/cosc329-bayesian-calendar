# Bayesian Study Planner

A personalized study planning system for COSC 329 (Learning Analytics) at UBC Okanagan.

The goal of this project is to use a Bayesian network to estimate a student's understanding of different course concepts and recommend study sessions based on their current knowledge, concept difficulty, and available time.

Rather than scheduling study time equally across all topics, the system will use probabilities and expected utility to determine which study actions would be most beneficial, while considering both exam performance and stress.

## Features

- Bayesian network to model a student's understanding of at least 3 concepts
- Handcrafted conditional probability tables (CPTs)
- Bayesian inference to estimate knowledge and identify areas that need improvement
- Expected utility calculations to compare different study actions
- Google Calendar integration to schedule recommended study sessions

## Technologies

- Python
- Bayesian networks
- Google Calendar API

## Current Progress

The Bayesian network and inference are implemented. The model has 10 variables, each with 3 states. A three-question knowledge check provides observable evidence about 3 hidden concept-difficulty variables. The model uses those difficulties, days remaining, and current stress to estimate exam readiness and cramming risk.

Expected utility, action selection, exam-date handling, the local Streamlit interface, and Google Calendar integration are implemented. The system compares focused study, light review, and rest, then selects the action with the highest expected utility. It can read a writable secondary Google calendar, add the exam, check for scheduling conflicts, and save the selected study session.

## Setup and Running

Tested with Python 3.13 and pgmpy 1.1.2. Run these commands from the project folder on Windows:

```sh
npm run setup
npm start
```

Open `http://127.0.0.1:8501` after the server starts. Google Calendar is optional, so the planner and simulated calendar can be used without credentials.

To run the command-line scenarios or tests after setup:

```sh
.venv\Scripts\python.exe demo.py
npm test
```

The demo prints the input evidence, probabilities, expected utility of each action, and selected action for three students. Days remaining and current stress are kept at moderate and medium, so only concept difficulty changes. It does not create any calendar events.

### Optional Google Calendar setup

1. Enable the Google Calendar API in a Google Cloud project.
2. Create an OAuth client with the Desktop app application type.
3. Download the client file, rename it to `credentials.json`, and place it in the project folder.
4. Create a separate secondary calendar for the planner. The primary calendar is never offered for planner changes.
5. Start the website, request a recommendation, and select **Connect Google Calendar**.

The first connection opens Google's sign-in and consent flow. Google creates `token.json` after approval. Both credential files are ignored by Git and must not be committed.

## Code Organization

- `model.py`: Defines the network and CPTs, validates the model, and runs inference.
- `decision.py`: Defines the actions and utility values, calculates expected utilities, and selects the best action.
- `demo.py`: Defines the student scenarios and displays their results.
- `app.py`: Provides the Streamlit website and connects the model, decisions, and calendar workflow.
- `calendar_plan.py`: Builds study proposals and validates timing and conflicts.
- `calendar_preview.py`: Builds the simulated weekly calendar display.
- `google_calendar.py`: Handles Google authentication, calendar reading, and event creation.
- `calendar_workflow.py`: Coordinates safe saves, refreshes, retries, and user-facing errors.
- `test_model.py`: Checks the CPTs, inference results, and model behaviour.
- `test_decision.py`: Checks utility calculations, action selection, ties, and changing difficulty.

The model, decision-making, calendar planning, and Google Calendar access remain separate. The decision code receives the joint distribution and does not build or query the network. The website connects these parts without putting API access inside the Bayesian model.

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

## Testing

```sh
python -m unittest -v
```

The model tests check the 10-variable limit, valid CPTs, answer likelihoods, inferred concept difficulty, a hand-calculated joint distribution, missing evidence, invalid evidence, and the effect of changing inputs. They cover all 243 direct-difficulty combinations when checking normalization and the effect of urgency and stress. They also check that increasing any concept's difficulty reduces the probability of high readiness.

The calendar tests use mocked Google services, so they do not require credentials or change a real calendar. They cover authentication, calendar selection, event reading, timing and conflict checks, duplicate prevention, retry recovery, exam events, study-session finalization, dragging, and Streamlit reruns.

The decision tests check hand-calculated expected utilities, reordered variable/state labels, uncertainty, exact ties, stress costs, and different actions for different difficulties. Across all 243 complete inputs, they check finite utilities and selection of a maximum-utility action.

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
