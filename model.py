from pgmpy.factors.discrete import TabularCPD
from pgmpy.inference import VariableElimination
from pgmpy.models import DiscreteBayesianNetwork


DIFFICULTY_VARIABLES = [
    "BayesDifficulty", "ClusteringDifficulty", "UtilityDifficulty"
]

ANSWER_VARIABLES = [
    "BayesAnswer", "ClusteringAnswer", "UtilityAnswer"
]

STATES = {
    "BayesDifficulty": ["easy", "medium", "hard"],
    "ClusteringDifficulty": ["easy", "medium", "hard"],
    "UtilityDifficulty": ["easy", "medium", "hard"],
    "BayesAnswer": ["incorrect", "correct", "not_sure"],
    "ClusteringAnswer": ["incorrect", "correct", "not_sure"],
    "UtilityAnswer": ["incorrect", "correct", "not_sure"],
    "DaysRemaining": ["near", "moderate", "far"],
    "CurrentStress": ["low", "medium", "high"],
    "ExamReadiness": ["low", "medium", "high"],
    "CrammingRisk": ["low", "medium", "high"]
}


def build_model():
    # Define dependencies
    model = DiscreteBayesianNetwork([
        ("BayesDifficulty", "BayesAnswer"),
        ("ClusteringDifficulty", "ClusteringAnswer"),
        ("UtilityDifficulty", "UtilityAnswer"),
        ("BayesDifficulty", "ExamReadiness"),
        ("ClusteringDifficulty", "ExamReadiness"),
        ("UtilityDifficulty", "ExamReadiness"),
        ("ExamReadiness", "CrammingRisk"),
        ("DaysRemaining", "CrammingRisk"),
        ("CurrentStress", "CrammingRisk")
    ])

    # Define input priors
    for variable in [
        "BayesDifficulty", "ClusteringDifficulty", "UtilityDifficulty",
        "DaysRemaining", "CurrentStress"
    ]:
        model.add_cpds(TabularCPD(
            variable=variable,
            variable_card=3,
            values=[[1 / 3], [1 / 3], [1 / 3]],
            state_names={variable: STATES[variable]}
        ))

    # Define how likely each answer is for each difficulty
    answer_cpds = []
    for difficulty, answer in zip(DIFFICULTY_VARIABLES, ANSWER_VARIABLES):
        answer_cpds.append(TabularCPD(
            variable=answer,
            variable_card=3,
            values=[
                [0.08, 0.40, 0.50],  # Incorrect
                [0.90, 0.40, 0.10],  # Correct
                [0.02, 0.20, 0.40],  # Not sure
            ],
            evidence=[difficulty],
            evidence_card=[3],
            state_names={
                answer: STATES[answer],
                difficulty: STATES[difficulty]
            }
        ))

    # Define readiness CPT
    # Rows: low, medium, high.
    # Columns follow evidence order; UtilityDifficulty changes fastest.
    cpd_readiness = TabularCPD(
        variable="ExamReadiness",
        variable_card=3,
        values=[
            [
                0.05, 0.10, 0.20, 0.10, 0.20, 0.30, 0.20, 0.30, 0.50,
                0.10, 0.20, 0.30, 0.20, 0.30, 0.50, 0.30, 0.50, 0.65,
                0.20, 0.30, 0.50, 0.30, 0.50, 0.65, 0.50, 0.65, 0.80,
            ],
            [
                0.15, 0.25, 0.40, 0.25, 0.40, 0.50, 0.40, 0.50, 0.40,
                0.25, 0.40, 0.50, 0.40, 0.50, 0.40, 0.50, 0.40, 0.30,
                0.40, 0.50, 0.40, 0.50, 0.40, 0.30, 0.40, 0.30, 0.18,
            ],
            [
                0.80, 0.65, 0.40, 0.65, 0.40, 0.20, 0.40, 0.20, 0.10,
                0.65, 0.40, 0.20, 0.40, 0.20, 0.10, 0.20, 0.10, 0.05,
                0.40, 0.20, 0.10, 0.20, 0.10, 0.05, 0.10, 0.05, 0.02,
            ],
        ],
        evidence=["BayesDifficulty", "ClusteringDifficulty", "UtilityDifficulty"],
        evidence_card=[3, 3, 3],
        state_names={
            variable: STATES[variable] for variable in [
                "ExamReadiness", "BayesDifficulty",
                "ClusteringDifficulty", "UtilityDifficulty"
            ]
        }
    )

    # Define cramming CPT
    # Rows: low, medium, high.
    # Columns follow evidence order; CurrentStress changes fastest.
    cpd_cramming = TabularCPD(
        variable="CrammingRisk",
        variable_card=3,
        values=[
            [
                0.15, 0.10, 0.05, 0.30, 0.15, 0.10, 0.50, 0.30, 0.15,
                0.30, 0.15, 0.10, 0.50, 0.30, 0.15, 0.70, 0.50, 0.30,
                0.50, 0.30, 0.15, 0.70, 0.50, 0.30, 0.85, 0.70, 0.50,
            ],
            [
                0.35, 0.20, 0.10, 0.45, 0.35, 0.20, 0.35, 0.45, 0.35,
                0.45, 0.35, 0.20, 0.35, 0.45, 0.35, 0.20, 0.35, 0.45,
                0.35, 0.45, 0.35, 0.20, 0.35, 0.45, 0.10, 0.20, 0.35,
            ],
            [
                0.50, 0.70, 0.85, 0.25, 0.50, 0.70, 0.15, 0.25, 0.50,
                0.25, 0.50, 0.70, 0.15, 0.25, 0.50, 0.10, 0.15, 0.25,
                0.15, 0.25, 0.50, 0.10, 0.15, 0.25, 0.05, 0.10, 0.15,
            ],
        ],
        evidence=["ExamReadiness", "DaysRemaining", "CurrentStress"],
        evidence_card=[3, 3, 3],
        state_names={
            variable: STATES[variable] for variable in [
                "CrammingRisk", "ExamReadiness", "DaysRemaining", "CurrentStress"
            ]
        }
    )

    # Validate model
    model.add_cpds(*answer_cpds, cpd_readiness, cpd_cramming)
    model.check_model()
    return model


def infer_student(model, evidence):
    # Query readiness and cramming risk
    inference = VariableElimination(model)
    return inference.query(
        variables=["ExamReadiness", "CrammingRisk"],
        evidence=evidence,
        joint=True,
        show_progress=False
    )


def infer_difficulties(model, evidence):
    # Estimate each hidden concept difficulty from the observed answers
    inference = VariableElimination(model)
    return {
        variable: inference.query(
            variables=[variable],
            evidence=evidence,
            show_progress=False
        )
        for variable in DIFFICULTY_VARIABLES
    }
