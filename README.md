# Bayesian Study Planner

A personalized study planning system for COSC 329 (Learning Analytics) at UBC Okanagan.

The goal of this project is to use a Bayesian network to estimate a student's understanding of different course concepts and recommend study sessions based on their current knowledge, concept difficulty, and available time.

Rather than scheduling study time equally across all topics, the system will use probabilities and expected utility to determine which study actions would be most beneficial, while considering both exam performance and stress.

## Planned Features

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

The Bayesian network and inference are implemented. The model has 7 variables, each with 3 states. It estimates exam readiness and cramming risk using the student's difficulty with 3 concepts, days remaining, and current stress.

Expected utility, action selection, and Google Calendar integration are still to be implemented.

## Setup and Running

Tested with Python 3.13 and pgmpy 1.1.2. Run these commands from the project folder:

```sh
python -m pip install -r requirements.txt
python demo.py
```

The demo prints the input evidence, joint probabilities, and individual probabilities for an advanced student, a student with mixed understanding, and a struggling student. It does not create any calendar events.

## Code Organization

- `model.py`: Defines the network and CPTs, validates the model, and runs inference.
- `demo.py`: Defines the student scenarios and displays their results.
- `test_model.py`: Checks the CPTs, inference results, and model behaviour.

The model functions return results without printing or writing files. The demo handles the output, so the model can also be used by the decision and calendar code later.

## Model Variables

| Variable | States | Purpose |
| --- | --- | --- |
| BayesDifficulty | easy, medium, hard | Difficulty with Bayesian inference |
| ClusteringDifficulty | easy, medium, hard | Difficulty with clustering |
| UtilityDifficulty | easy, medium, hard | Difficulty with expected utility |
| DaysRemaining | near, moderate, far | Time remaining before the exam |
| CurrentStress | low, medium, high | Student's reported stress |
| ExamReadiness | low, medium, high | Estimated overall preparation |
| CrammingRisk | low, medium, high | Estimated risk of stressful last-minute studying |

Difficulty means how difficult the student currently finds the concept. It is used as an indication of their understanding. It does not describe an objective difficulty shared by every student.

For DaysRemaining, near means 0-2 days, moderate means 3-6 days, and far means 7 or more days. The current demo supplies these categories directly. Converting exam dates into categories will be added with scheduling.

```mermaid
flowchart TD
    B[BayesDifficulty] --> R[ExamReadiness]
    C[ClusteringDifficulty] --> R
    U[UtilityDifficulty] --> R
    R --> K[CrammingRisk]
    D[DaysRemaining] --> K
    S[CurrentStress] --> K
```

## CPT Assumptions

The probabilities are handcrafted assumptions, not values learned from student data. All input variables have uniform priors of 1/3 for each state. These priors are used when evidence is missing. The demo supplies all five inputs, so their priors cancel when conditioning on that evidence.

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

The model assumes the five input variables are independent before observing evidence. Stress and days remaining affect cramming risk but do not directly change estimated readiness. Readiness is a simplified estimate of preparation, not a validated probability of passing an exam.

## Inference

`infer_student(model, evidence)` uses VariableElimination to query:

```text
P(ExamReadiness, CrammingRisk | evidence)
```

The result contains all 9 combinations of readiness and risk. Keeping the joint distribution allows the utility calculation to use both variables together later. The demo also sums over each variable to display the individual distributions.

## Testing

```sh
python -m unittest -v
```

The tests check valid CPTs, a hand-calculated joint distribution, missing evidence, invalid evidence, and the effect of changing inputs. They cover all 243 complete input combinations when checking normalization and the effect of urgency and stress. They also check that increasing any concept's difficulty reduces the probability of high readiness.

For example, with all concepts easy, far from the exam, and low stress:

```text
P(readiness=high, risk=low | evidence) = 0.80 * 0.85 = 0.68
P(readiness=low, risk=high | evidence) = 0.05 * 0.15 = 0.0075
```

Expected demo results:

| Scenario | P(high readiness) | P(high cramming risk) |
| --- | --- | --- |
| Advanced student | 0.8000 | 0.0625 |
| Mixed understanding | 0.2000 | 0.3050 |
| Struggling student | 0.0200 | 0.8160 |

These checks show that inference follows the chosen CPTs and their intended behaviour. They do not establish that the probabilities accurately describe real students.
