from questions import acknowledge, generate_questions
from questions.service import STUB_ACKNOWLEDGEMENT


def test_generate_questions_returns_the_requested_count() -> None:
    questions = generate_questions("Plumber", ["leak detection"], 2)

    assert questions == [
        "Describe your experience with leak detection.",
        "Describe your experience with leak detection.",
    ]


def test_acknowledge_returns_neutral_text() -> None:
    assert acknowledge("What is overfitting?", "It memorizes the training set.") == STUB_ACKNOWLEDGEMENT
