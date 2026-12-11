"""Offline checks for the reference dataset and evaluation input boundary."""

from collections import Counter
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


BENCHMARKS_DIR = Path(__file__).resolve().parents[1] / "benchmarks"
SPEC = importlib.util.spec_from_file_location(
    "reference_dataset", BENCHMARKS_DIR / "reference_dataset.py"
)
assert SPEC is not None and SPEC.loader is not None
reference_dataset = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reference_dataset)
InvalidReferenceDataset = reference_dataset.InvalidReferenceDataset
load_reference_dataset = reference_dataset.load_reference_dataset
evaluation_input = reference_dataset.evaluation_input


class ReferenceDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads(
            (BENCHMARKS_DIR / "question_reference_v1.json").read_text(encoding="utf-8")
        )

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "reference.json"
        self.data = deepcopy(self.fixture)

    def assert_invalid(self, data, field=None):
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(InvalidReferenceDataset) as raised:
            load_reference_dataset(self.path)
        self.assertTrue(str(raised.exception))
        if field is not None:
            self.assertIn(field, str(raised.exception))

    def test_current_fixture_has_balanced_core_and_supplemental_cases(self):
        data = load_reference_dataset()
        self.assertEqual(data, self.fixture)
        self.assertEqual(data["version"], "question-reference-v1")
        self.assertEqual(data["label_status"], "proposed")
        by_subset = {"core": Counter(), "supplemental": Counter()}
        for question in data["questions"]:
            scores = Counter(case["expected_score"] for case in question["cases"])
            self.assertEqual(scores, Counter({0: 1, 1: 1, 2: 1}))
            by_subset[question["subset"]].update(scores)
        self.assertEqual(by_subset["core"], Counter({0: 4, 1: 4, 2: 4}))
        self.assertEqual(by_subset["supplemental"], Counter({0: 1, 1: 1, 2: 1}))
        self.assertEqual(sum(by_subset["core"].values()), 12)
        self.assertEqual(sum(by_subset["supplemental"].values()), 3)

    def test_score_rejects_booleans_and_other_invalid_values(self):
        for score in (True, False, -1, 3, 1.0, "1"):
            with self.subTest(score=score):
                self.data["questions"][0]["cases"][0]["expected_score"] = score
                self.assert_invalid(self.data, "questions[0].cases[0].expected_score")

    def test_duplicate_question_ids_are_rejected(self):
        questions = self.data["questions"]
        questions[1]["id"] = questions[0]["id"]
        self.assert_invalid(self.data, "questions[1].id")

    def test_case_ids_are_unique_across_questions(self):
        questions = self.data["questions"]
        questions[1]["cases"][0]["id"] = questions[0]["cases"][0]["id"]
        self.assert_invalid(self.data, "questions[1].cases[0].id")

    def test_missing_rubric_is_rejected(self):
        del self.data["questions"][0]["rubric"]
        self.assert_invalid(self.data, "questions[0].rubric")

    def test_empty_answer_list_or_text_is_rejected(self):
        for answers in ([], [""], ["   "]):
            with self.subTest(answers=answers):
                self.data["questions"][0]["cases"][0]["answers"] = answers
                self.assert_invalid(self.data, "questions[0].cases[0].answers")

    def test_evidence_must_appear_in_an_answer(self):
        self.data["questions"][0]["cases"][0]["evidence"] = [
            "This sentence does not occur in any candidate answer."
        ]
        self.assert_invalid(self.data, "questions[0].cases[0].evidence[0]")

    def test_malformed_json_has_a_dataset_error(self):
        self.path.write_text('{"questions": [', encoding="utf-8")
        with self.assertRaises(InvalidReferenceDataset):
            load_reference_dataset(self.path)

    def test_nonobject_json_is_rejected(self):
        for value in (None, [], "dataset", 7):
            with self.subTest(value=value):
                self.assert_invalid(value)

    def test_nonexistent_file_has_a_dataset_error(self):
        with self.assertRaises(InvalidReferenceDataset) as raised:
            load_reference_dataset(self.path)
        self.assertIn(self.path.name, str(raised.exception))

    def test_evaluation_input_excludes_metadata_and_copies_answers(self):
        question = self.data["questions"][0]
        case = question["cases"][0]
        question["private_metadata"] = "Question metadata stays local"
        case["hidden_label"] = 2
        original_answers = list(case["answers"])
        projected = evaluation_input(question, case)
        self.assertEqual(set(projected), {"question", "rubric", "answers"})
        self.assertEqual(projected, {
            "question": question["question"],
            "rubric": question["rubric"],
            "answers": original_answers,
        })
        self.assertIsNot(projected["answers"], case["answers"])
        projected["answers"][0] = "Changed only in the projected input"
        projected["answers"].append("Additional projected answer")
        self.assertEqual(case["answers"], original_answers)


if __name__ == "__main__":
    unittest.main()
