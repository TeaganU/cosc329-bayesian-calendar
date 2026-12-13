import unittest
from itertools import product

import numpy as np

from model import ANSWER_VARIABLES, build_model, infer_difficulties, infer_student


class TestModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = build_model()

    def setUp(self):
        self.evidence = {
            "BayesDifficulty": "easy",
            "ClusteringDifficulty": "easy",
            "UtilityDifficulty": "easy",
            "DaysRemaining": "far",
            "CurrentStress": "low"
        }

    def test_valid_cpts(self):
        self.assertTrue(self.model.check_model())
        self.assertEqual(len(self.model.nodes()), 10)
        for cpd in self.model.get_cpds():
            self.assertEqual(cpd.variable_card, 3)
            values = cpd.get_values()
            self.assertTrue(np.all(values >= 0))
            self.assertTrue(np.all(values <= 1))
            np.testing.assert_allclose(values.sum(axis=0), 1)

    def test_answer_cpts_reflect_concept_difficulty(self):
        pairs = [
            ("BayesDifficulty", "BayesAnswer"),
            ("ClusteringDifficulty", "ClusteringAnswer"),
            ("UtilityDifficulty", "UtilityAnswer")
        ]
        for difficulty, answer in pairs:
            with self.subTest(answer=answer):
                cpd = self.model.get_cpds(answer)
                correct = cpd.get_value(**{answer: "correct", difficulty: "easy"})
                medium = cpd.get_value(**{answer: "correct", difficulty: "medium"})
                hard = cpd.get_value(**{answer: "correct", difficulty: "hard"})
                self.assertGreater(correct, medium)
                self.assertGreater(medium, hard)

    def test_answers_update_hidden_difficulties(self):
        evidence = {
            answer: "correct" for answer in ANSWER_VARIABLES
        }
        difficulties = infer_difficulties(self.model, evidence)
        for result in difficulties.values():
            self.assertAlmostEqual(result.get_value(**{result.variables[0]: "easy"}), 9 / 14)
            self.assertAlmostEqual(result.get_value(**{result.variables[0]: "medium"}), 2 / 7)
            self.assertAlmostEqual(result.get_value(**{result.variables[0]: "hard"}), 1 / 14)

    def test_hand_calculated_query(self):
        result = infer_student(self.model, self.evidence)

        # Compare all nine outcomes
        expected = [
            [0.0250, 0.0175, 0.0075],
            [0.1050, 0.0300, 0.0150],
            [0.6800, 0.0800, 0.0400]
        ]
        states = ["low", "medium", "high"]
        for i, readiness in enumerate(states):
            for j, risk in enumerate(states):
                probability = result.get_value(
                    ExamReadiness=readiness, CrammingRisk=risk
                )
                self.assertAlmostEqual(probability, expected[i][j])

    def test_missing_days_uses_prior(self):
        del self.evidence["DaysRemaining"]
        result = infer_student(self.model, self.evidence)
        risk = result.marginalize(["ExamReadiness"], inplace=False)
        self.assertAlmostEqual(risk.get_value(CrammingRisk="high"), 0.12)

    def test_invalid_state(self):
        self.evidence["CurrentStress"] = "unknown"
        with self.assertRaises(KeyError):
            infer_student(self.model, self.evidence)

    def test_difficulty_changes_readiness(self):
        variables = ["BayesDifficulty", "ClusteringDifficulty", "UtilityDifficulty"]
        states = ["easy", "medium", "hard"]
        probabilities = {}

        # Check every difficulty combination
        for combination in product(range(3), repeat=3):
            evidence = self.evidence.copy()
            for variable, index in zip(variables, combination):
                evidence[variable] = states[index]
            result = infer_student(self.model, evidence)
            readiness = result.marginalize(["CrammingRisk"], inplace=False)
            probabilities[combination] = readiness.get_value(ExamReadiness="high")

        for combination, probability in probabilities.items():
            for index in range(3):
                if combination[index] < 2:
                    harder = list(combination)
                    harder[index] += 1
                    self.assertLess(probabilities[tuple(harder)], probability)

    def test_urgency_and_stress_change_risk(self):
        difficulties = ["easy", "medium", "hard"]
        days = ["far", "moderate", "near"]
        stress = ["low", "medium", "high"]

        # Check every complete input combination
        for concept_states in product(difficulties, repeat=3):
            probabilities = {}
            for day_index, stress_index in product(range(3), repeat=2):
                evidence = {
                    "BayesDifficulty": concept_states[0],
                    "ClusteringDifficulty": concept_states[1],
                    "UtilityDifficulty": concept_states[2],
                    "DaysRemaining": days[day_index],
                    "CurrentStress": stress[stress_index]
                }
                result = infer_student(self.model, evidence)
                self.assertAlmostEqual(result.values.sum(), 1)
                readiness = result.marginalize(["CrammingRisk"], inplace=False)
                risk = result.marginalize(["ExamReadiness"], inplace=False)
                probabilities[day_index, stress_index] = risk.get_value(CrammingRisk="high")

                # Readiness only depends on concept difficulty
                if day_index == 0 and stress_index == 0:
                    baseline = readiness.values.copy()
                np.testing.assert_allclose(readiness.values, baseline)

            for day_index, stress_index in product(range(3), repeat=2):
                current = probabilities[day_index, stress_index]
                if day_index < 2:
                    self.assertGreater(probabilities[day_index + 1, stress_index], current)
                if stress_index < 2:
                    self.assertGreater(probabilities[day_index, stress_index + 1], current)


if __name__ == "__main__":
    unittest.main()
