import argparse
from datetime import date

from decision import ACTION_MINUTES, get_meu_action
from exam_dates import get_exam_timing, parse_date
from model import build_model, infer_student


def parse_date_argument(value):
    # Preserve date validation messages in command-line errors
    try:
        return parse_date(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def main(argv=None):
    # Read the exam date and student evidence
    parser = argparse.ArgumentParser(description="Recommend a study action for today.")
    parser.add_argument("--exam-date", required=True, type=parse_date_argument, metavar="YYYY-MM-DD")
    parser.add_argument(
        "--today", type=parse_date_argument, metavar="YYYY-MM-DD",
        help="override the computer's local date for a repeatable demonstration"
    )
    answers = ["incorrect", "correct", "not_sure"]
    parser.add_argument("--bayes-answer", required=True, choices=answers)
    parser.add_argument("--clustering-answer", required=True, choices=answers)
    parser.add_argument("--utility-answer", required=True, choices=answers)
    parser.add_argument("--stress", required=True, choices=["low", "medium", "high"])
    args = parser.parse_args(argv)
    today = args.today if args.today is not None else date.today()
    try:
        days_remaining, category = get_exam_timing(args.exam_date, today)
    except ValueError as error:
        parser.error(str(error))

    evidence = {
        "BayesAnswer": args.bayes_answer,
        "ClusteringAnswer": args.clustering_answer,
        "UtilityAnswer": args.utility_answer,
        "DaysRemaining": category,
        "CurrentStress": args.stress
    }
    belief = infer_student(build_model(), evidence)
    best_action, expected_utilities = get_meu_action(belief)

    # Show the evidence and today's recommendation
    print(f"Today: {today}")
    print(f"Exam date: {args.exam_date}")
    print(f"Days remaining: {days_remaining} ({category})")
    for variable, state in evidence.items():
        print(f"{variable}: {state}")
    print("\nJoint probabilities:")
    print(belief)
    print("\nExpected utilities:")
    for action, value in expected_utilities.items():
        print(f"{action}: {value:.4f}")
    print(f"Selected action: {best_action} ({ACTION_MINUTES[best_action]} minutes)")
    if best_action == "Rest":
        print("Recommendation for today: add no study session.")
    else:
        print(f"Recommendation for today: {ACTION_MINUTES[best_action]} minutes of {best_action.lower()}.")
    print("No calendar event has been created.")


if __name__ == "__main__":
    main()
