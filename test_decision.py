import unittest
from itertools import product

import numpy as np
from pgmpy.factors.discrete import DiscreteFactor

from decision import get_meu_action, get_utility
from model import build_model, infer_student


class TestDecision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = build_model()

    def test_hand_calculated_utilities(self):
        # Use a known joint distribution
        belief = DiscreteFactor(
            variables=["ExamReadiness", "CrammingRisk"],
            cardinality=[3, 3],
            values=[
                [0.0250, 0.0175, 0.0075],
                [0.1050, 0.0300, 0.0150],
                [0.6800, 0.0800, 0.0400]
            ],
            state_names={
                "ExamReadiness": ["low", "medium", "high"],
                "CrammingRisk": ["low", "medium", "high"]
            }
        )
        action, utilities = get_meu_action(belief)
        self.assertEqual(action, "Rest")
        self.assertAlmostEqual(utilities["Rest"], 0.2525)
        self.assertAlmostEqual(utilities["Light review"], -0.1525)
        self.assertAlmostEqual(utilities["Focused study"], -1.9550)

        # Check named states with reversed axes and state order
        reordered = DiscreteFactor(
            variables=["CrammingRisk", "ExamReadiness"],
            cardinality=[3, 3],
            values=belief.values[::-1, ::-1].T,
            state_names={
                "CrammingRisk": ["high", "medium", "low"],
                "ExamReadiness": ["high", "medium", "low"]
            }
        )
        reordered_action, reordered_utilities = get_meu_action(reordered)
        self.assertEqual(reordered_action, action)
        for name in utilities:
            self.assertAlmostEqual(reordered_utilities[name], utilities[name])

    def test_uses_uncertainty(self):
        # Most likely state alone favours focused study
        belief = DiscreteFactor(
            variables=["ExamReadiness", "CrammingRisk"],
            cardinality=[3, 3],
            values=[[0, 0, 0.4], [0, 0, 0.3], [0, 0, 0.3]],
            state_names={
                "ExamReadiness": ["low", "medium", "high"],
                "CrammingRisk": ["low", "medium", "high"]
            }
        )
        action, utilities = get_meu_action(belief)
        self.assertEqual(action, "Rest")
        self.assertAlmostEqual(utilities["Rest"], 2)
        self.assertAlmostEqual(utilities["Light review"], 0.4)
        self.assertAlmostEqual(utilities["Focused study"], -0.9)

    def test_exact_tie_prefers_shorter_action(self):
        # Use probabilities with an exact utility tie
        belief = DiscreteFactor(
            variables=["ExamReadiness", "CrammingRisk"],
            cardinality=[3, 3],
            values=[[0.4375, 0, 0], [0, 0, 0.5], [0, 0, 0.0625]],
            state_names={
                "ExamReadiness": ["low", "medium", "high"],
                "CrammingRisk": ["low", "medium", "high"]
            }
        )
        action, utilities = get_meu_action(belief)
        self.assertEqual(utilities["Focused study"], utilities["Light review"])
        self.assertEqual(action, "Light review")

    def test_difficulty_changes_action(self):
        cases = [
            (("easy", "easy", "easy"), "Rest"),
            (("hard", "easy", "medium"), "Light review"),
            (("hard", "hard", "hard"), "Focused study")
        ]
        for difficulties, expected_action in cases:
            with self.subTest(difficulties=difficulties):
                evidence = {
                    "BayesDifficulty": difficulties[0],
                    "ClusteringDifficulty": difficulties[1],
                    "UtilityDifficulty": difficulties[2],
                    "DaysRemaining": "moderate",
                    "CurrentStress": "medium"
                }
                action, _ = get_meu_action(infer_student(self.model, evidence))
                self.assertEqual(action, expected_action)

    def test_stress_changes_costs_and_action(self):
        for readiness in ["low", "medium", "high"]:
            for action in ["Light review", "Focused study"]:
                self.assertGreater(
                    get_utility(action, readiness, "low"),
                    get_utility(action, readiness, "medium")
                )
                self.assertGreater(
                    get_utility(action, readiness, "medium"),
                    get_utility(action, readiness, "high")
                )

        # Change stress while keeping difficulty and time fixed
        for stress, expected_action in [("low", "Focused study"), ("high", "Light review")]:
            evidence = {
                "BayesDifficulty": "hard",
                "ClusteringDifficulty": "medium",
                "UtilityDifficulty": "medium",
                "DaysRemaining": "moderate",
                "CurrentStress": stress
            }
            action, _ = get_meu_action(infer_student(self.model, evidence))
            self.assertEqual(action, expected_action)

    def test_all_inputs_select_maximum(self):
        variables = [
            "BayesDifficulty", "ClusteringDifficulty", "UtilityDifficulty",
            "DaysRemaining", "CurrentStress"
        ]
        states = [self.model.get_cpds(name).state_names[name] for name in variables]
        selected_actions = set()

        # Check all 243 input combinations
        for combination in product(*states):
            evidence = dict(zip(variables, combination))
            belief = infer_student(self.model, evidence)
            action, utilities = get_meu_action(belief)
            self.assertEqual(len(utilities), 3)
            self.assertTrue(all(np.isfinite(value) for value in utilities.values()))
            self.assertEqual(utilities[action], max(utilities.values()))
            selected_actions.add(action)

        self.assertEqual(selected_actions, {"Rest", "Light review", "Focused study"})


if __name__ == "__main__":
    unittest.main()
