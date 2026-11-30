from model import build_model, infer_student
from decision import ACTION_MINUTES, get_meu_action


def main():
    model = build_model()

    # Compare difficulties with fixed time and stress
    scenarios = {
        "Advanced student": {
            "BayesDifficulty": "easy",
            "ClusteringDifficulty": "easy",
            "UtilityDifficulty": "easy",
            "DaysRemaining": "moderate",
            "CurrentStress": "medium"
        },
        "Mixed understanding": {
            "BayesDifficulty": "hard",
            "ClusteringDifficulty": "easy",
            "UtilityDifficulty": "medium",
            "DaysRemaining": "moderate",
            "CurrentStress": "medium"
        },
        "Struggling student": {
            "BayesDifficulty": "hard",
            "ClusteringDifficulty": "hard",
            "UtilityDifficulty": "hard",
            "DaysRemaining": "moderate",
            "CurrentStress": "medium"
        }
    }

    # Display inference results
    for name, evidence in scenarios.items():
        print(f"\n{name}")
        for variable, state in evidence.items():
            print(f"{variable}: {state}")

        result = infer_student(model, evidence)
        print("\nJoint probabilities:")
        print(result)

        print("\nExam readiness:")
        print(result.marginalize(["CrammingRisk"], inplace=False))
        print("\nCramming risk:")
        print(result.marginalize(["ExamReadiness"], inplace=False))

        # Display action utilities
        best_action, expected_utilities = get_meu_action(result)
        print("\nExpected utilities:")
        for action, value in expected_utilities.items():
            print(f"{action}: {value:.4f}")
        print(f"Selected action: {best_action} ({ACTION_MINUTES[best_action]} minutes)")


if __name__ == "__main__":
    main()
