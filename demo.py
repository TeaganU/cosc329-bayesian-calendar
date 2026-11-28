from model import build_model, infer_student


def main():
    model = build_model()

    # Define student scenarios
    scenarios = {
        "Advanced student": {
            "BayesDifficulty": "easy",
            "ClusteringDifficulty": "easy",
            "UtilityDifficulty": "easy",
            "DaysRemaining": "far",
            "CurrentStress": "low"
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
            "DaysRemaining": "near",
            "CurrentStress": "high"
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


if __name__ == "__main__":
    main()
