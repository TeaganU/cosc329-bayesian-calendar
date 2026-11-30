# Define study durations
ACTION_MINUTES = {"Rest": 0, "Light review": 60, "Focused study": 120}

# Define preparation benefits
PREPARATION_BENEFIT = {
    "Rest": {"low": 0, "medium": 0, "high": 0},
    "Light review": {"low": 4, "medium": 6, "high": 0},
    "Focused study": {"low": 10, "medium": 7, "high": 0}
}

# Define stress costs
STRESS_COST = {
    "Rest": {"low": 0, "medium": -1, "high": -2},
    "Light review": {"low": 1, "medium": 2, "high": 3},
    "Focused study": {"low": 3, "medium": 5, "high": 7}
}


def get_utility(action, readiness, cramming_risk):
    # Balance preparation and stress
    return (
        PREPARATION_BENEFIT[action][readiness]
        - STRESS_COST[action][cramming_risk]
    )


def get_meu_action(belief):
    expected_utilities = {}

    # Calculate expected utility
    for action in ACTION_MINUTES:
        expected_utility = 0.0
        for readiness in belief.state_names["ExamReadiness"]:
            for cramming_risk in belief.state_names["CrammingRisk"]:
                probability = belief.get_value(
                    ExamReadiness=readiness,
                    CrammingRisk=cramming_risk
                )
                expected_utility += probability * get_utility(
                    action, readiness, cramming_risk
                )
        expected_utilities[action] = float(expected_utility)

    # Prefer the shorter action on an exact tie
    best_action = max(expected_utilities, key=expected_utilities.get)
    return best_action, expected_utilities
