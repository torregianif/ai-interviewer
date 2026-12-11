"""Offline checks for benchmark selection and the evaluator call boundary."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import importlib.util
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from evaluation import (
    EvaluationProviderError,
    EvaluationStructureError,
    InvalidEvaluationInput,
    InvalidEvaluationResponse,
    QuestionJudgment,
)


BENCHMARKS_DIR = Path(__file__).resolve().parents[1] / "benchmarks"
SPEC = importlib.util.spec_from_file_location(
    "run_question_benchmark", BENCHMARKS_DIR / "run_question_benchmark.py"
)
assert SPEC is not None and SPEC.loader is not None
benchmark = importlib.util.module_from_spec(SPEC)
sys.path.insert(0, str(BENCHMARKS_DIR))
try:
    SPEC.loader.exec_module(benchmark)
finally:
    sys.path.pop(0)
run_cases = benchmark.run_cases


class QuestionBenchmarkTests(unittest.TestCase):
    CASE_IDS = ("REF-001", "REF-002", "REF-006")

    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads(
            (BENCHMARKS_DIR / "question_reference_v1.json").read_text(encoding="utf-8")
        )

    def setUp(self):
        self.data = deepcopy(self.fixture)
        self.data["questions"] = self.data["questions"][:2]
        self.data["questions"][0]["cases"] = self.data["questions"][0]["cases"][:2]
        self.data["questions"][1]["cases"] = self.data["questions"][1]["cases"][2:]

    @staticmethod
    def judgment(score=1):
        return QuestionJudgment(
            score=score, summary="A validated explanation.",
            model="test-model", prompt_version="test-prompt-v1",
        )

    def test_default_selection_runs_all_twelve_core_cases(self):
        evaluator = Mock(return_value=self.judgment())
        rows = run_cases(self.fixture, evaluator=evaluator)
        self.assertEqual(len(rows), 12)
        self.assertEqual(evaluator.call_count, 12)
        self.assertEqual({row["subset"] for row in rows}, {"core"})
        self.assertEqual([row["case_id"] for row in rows],
                         [f"REF-{number:03d}" for number in range(1, 13)])

    def test_supplemental_selection_runs_three_cases(self):
        evaluator = Mock(return_value=self.judgment())
        rows = run_cases(self.fixture, evaluator=evaluator, subset="supplemental")
        self.assertEqual(evaluator.call_count, 3)
        self.assertEqual([row["case_id"] for row in rows],
                         ["REF-013", "REF-014", "REF-015"])
        self.assertEqual({row["subset"] for row in rows}, {"supplemental"})

    def test_selected_cases_repeat_in_dataset_order(self):
        evaluator = Mock(return_value=self.judgment())
        rows = run_cases(self.data, evaluator=evaluator,
                         case_ids=["REF-002", "REF-006"], repetitions=2)
        self.assertEqual(evaluator.call_count, 4)
        self.assertEqual([(row["repeat"], row["case_id"]) for row in rows],
                         [(1, "REF-002"), (1, "REF-006"),
                          (2, "REF-002"), (2, "REF-006")])

    def test_evaluator_receives_only_the_three_public_arguments(self):
        evaluator = Mock(return_value=self.judgment())
        run_cases(self.data, evaluator=evaluator)
        pairs = [(question, case) for question in self.data["questions"]
                 for case in question["cases"]]
        self.assertEqual(evaluator.call_count, len(pairs))
        for call, (question, case) in zip(evaluator.call_args_list, pairs):
            self.assertEqual(call.args, ())
            self.assertEqual(call.kwargs, {
                "question": question["question"], "rubric": question["rubric"],
                "answers": case["answers"],
            })

    def test_evaluator_cannot_mutate_dataset_answers(self):
        original = deepcopy(self.data)

        def evaluator(**kwargs):
            kwargs["answers"][0] = "Changed inside the evaluator"
            kwargs["answers"].append("Extra answer")
            return self.judgment()

        run_cases(self.data, evaluator=evaluator, repetitions=2)
        self.assertEqual(self.data, original)

    def test_zero_is_a_successful_score_with_complete_metadata(self):
        rows = run_cases(self.data, evaluator=Mock(return_value=self.judgment(0)),
                         case_ids=["REF-001"])
        row = rows[0]
        self.assertEqual(set(row), {
            "case_id", "question_id", "category", "subset", "repeat", "status",
            "expected_score", "actual_score", "summary", "model", "prompt_version",
            "latency_seconds", "score_match", "error_type", "error_message",
        })
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["question_id"], "q_precision_recall")
        self.assertEqual(row["category"], "technical")
        self.assertEqual(row["expected_score"], 0)
        self.assertEqual(row["actual_score"], 0)
        self.assertIs(row["score_match"], True)
        self.assertEqual(row["summary"], "A validated explanation.")
        self.assertEqual(row["model"], "test-model")
        self.assertEqual(row["prompt_version"], "test-prompt-v1")
        self.assertIsNone(row["error_type"])
        self.assertIsNone(row["error_message"])

    def test_known_errors_preserve_type_and_allow_later_cases(self):
        for error_type in (InvalidEvaluationInput, EvaluationProviderError,
                           InvalidEvaluationResponse, EvaluationStructureError):
            with self.subTest(error_type=error_type.__name__):
                evaluator = Mock(side_effect=[error_type("known failure"),
                                              self.judgment(), self.judgment()])
                completed = []
                rows = run_cases(self.data, evaluator=evaluator, on_result=completed.append)
                self.assertEqual(evaluator.call_count, 3)
                self.assertEqual(completed, rows)
                self.assertEqual([row["status"] for row in rows], ["error", "ok", "ok"])
                self.assertEqual(rows[0]["error_type"], error_type.__name__)
                self.assertEqual(rows[0]["error_message"], "known failure")
                for field in ("actual_score", "summary", "model", "prompt_version",
                              "score_match"):
                    self.assertIsNone(rows[0][field])

    def test_score_mismatch_is_successful_and_has_no_runner_retry(self):
        evaluator = Mock(return_value=self.judgment(2))
        rows = run_cases(self.data, evaluator=evaluator, case_ids=["REF-001"])
        self.assertEqual(evaluator.call_count, 1)
        self.assertEqual(rows[0]["status"], "ok")
        self.assertEqual(rows[0]["actual_score"], 2)
        self.assertIs(rows[0]["score_match"], False)
        self.assertIsNone(rows[0]["error_type"])

    def test_invalid_selection_fails_before_any_evaluation(self):
        invalid_options = (
            {"subset": "unknown"}, {"case_ids": []}, {"case_ids": ["UNKNOWN"]},
            {"case_ids": ["REF-001", "UNKNOWN"]}, {"case_ids": ["REF-013"]},
            {"case_ids": ["REF-001", "REF-013"]}, {"case_ids": "REF-001"},
        )
        for options in invalid_options:
            with self.subTest(options=options):
                evaluator = Mock(return_value=self.judgment())
                with self.assertRaises(ValueError):
                    run_cases(self.fixture, evaluator=evaluator, **options)
                evaluator.assert_not_called()

    def test_repetitions_must_be_a_positive_exact_integer(self):
        for repetitions in (True, False, 0, -1, 1.0, "2"):
            with self.subTest(repetitions=repetitions):
                evaluator = Mock(return_value=self.judgment())
                with self.assertRaises(ValueError):
                    run_cases(self.data, evaluator=evaluator, repetitions=repetitions)
                evaluator.assert_not_called()

    def test_unexpected_errors_propagate(self):
        evaluator = Mock(side_effect=RuntimeError("unexpected defect"))
        callback = Mock()
        with self.assertRaisesRegex(RuntimeError, "unexpected defect"):
            run_cases(self.data, evaluator=evaluator, on_result=callback)
        self.assertEqual(evaluator.call_count, 1)
        callback.assert_not_called()

    def test_progress_follows_each_result_and_latency_uses_injected_clock(self):
        evaluator = Mock(return_value=self.judgment())
        clock = Mock(side_effect=[time for start in range(6)
                                  for time in (float(start), start + 0.25)])
        progress, completed = [], []

        def on_result(row):
            progress.append((row["repeat"], row["case_id"], evaluator.call_count))
            completed.append(dict(row))

        rows = run_cases(self.data, evaluator=evaluator, repetitions=2,
                         clock=clock, on_result=on_result)
        order = [(repeat, case_id) for repeat in (1, 2) for case_id in self.CASE_IDS]
        self.assertEqual(progress, [(repeat, case_id, index)
                                    for index, (repeat, case_id) in enumerate(order, 1)])
        self.assertEqual(completed, rows)
        self.assertEqual([row["latency_seconds"] for row in rows], [0.25] * 6)
        self.assertEqual(clock.call_count, 12)

    def test_cli_saves_known_failures_without_inventing_a_score(self):
        with tempfile.TemporaryDirectory() as directory:
            evaluator = Mock(side_effect=[EvaluationProviderError("offline"), self.judgment(1)])
            with patch.object(benchmark, "evaluate_question", evaluator), \
                    patch.object(benchmark, "_git_state", return_value={}), \
                    redirect_stdout(StringIO()):
                exit_code = benchmark.main([
                    "--case-ids", "REF-001", "REF-002", "--output-dir", directory,
                ])
            report_files = list(Path(directory).glob("*.json"))
            self.assertEqual(len(report_files), 1)
            report = json.loads(report_files[0].read_text(encoding="utf-8"))
        self.assertEqual(exit_code, 1)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["planned_evaluations"], 2)
        self.assertIsNone(report["results"][0]["actual_score"])
        self.assertEqual(report["results"][0]["error_type"], "EvaluationProviderError")
        self.assertEqual(report["metrics"]["agreement_all_attempts"], 0.5)
        self.assertEqual(report["metrics"]["agreement_valid_only"], 1.0)
        self.assertEqual(report["dataset"]["label_status"], "proposed")
        self.assertEqual(len(report["dataset"]["sha256"]), 64)
        self.assertIsNotNone(report["finished_at"])

    def test_cli_checkpoints_before_an_unexpected_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = 0

            def evaluator(**kwargs):
                nonlocal calls
                calls += 1
                if calls == 1:
                    return self.judgment(0)
                path = next(Path(directory).glob("*.json"))
                checkpoint = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(checkpoint["status"], "running")
                self.assertEqual(len(checkpoint["results"]), 1)
                raise RuntimeError("unexpected defect")

            with patch.object(benchmark, "evaluate_question", evaluator), \
                    patch.object(benchmark, "_git_state", return_value={}), \
                    redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                exit_code = benchmark.main([
                    "--case-ids", "REF-001", "REF-002", "--output-dir", directory,
                ])
            path = next(Path(directory).glob("*.json"))
            report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(exit_code, 1)
        self.assertEqual(calls, 2)
        self.assertEqual(report["status"], "aborted")
        self.assertEqual(report["metrics"]["attempts"], 1)
        self.assertEqual(report["planned_evaluations"], 2)
        self.assertEqual(report["run_error"]["type"], "RuntimeError")

    def test_cli_preserves_completed_results_when_interrupted(self):
        with tempfile.TemporaryDirectory() as directory:
            evaluator = Mock(side_effect=[self.judgment(0), KeyboardInterrupt()])
            with patch.object(benchmark, "evaluate_question", evaluator), \
                    patch.object(benchmark, "_git_state", return_value={}), \
                    redirect_stdout(StringIO()):
                exit_code = benchmark.main([
                    "--case-ids", "REF-001", "REF-002", "--output-dir", directory,
                ])
            path = next(Path(directory).glob("*.json"))
            report = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(exit_code, 130)
        self.assertEqual(report["status"], "interrupted")
        self.assertEqual(len(report["results"]), 1)
        self.assertEqual(report["run_error"]["type"], "KeyboardInterrupt")


    def test_cli_records_runtime_system_prompt_hash(self):
        experimental_prompt = "Experimental candidate-3 system prompt"
        original_builder = benchmark.evaluation_service.build_question_messages

        def experimental_builder(**kwargs):
            messages = original_builder(**kwargs)
            messages[0]["content"] = experimental_prompt
            return messages

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(
                benchmark.evaluation_service,
                "build_question_messages",
                side_effect=experimental_builder,
            ), patch.object(
                benchmark,
                "evaluate_question",
                return_value=self.judgment(1),
            ), patch.object(
                benchmark,
                "_git_state",
                return_value={},
            ), redirect_stdout(StringIO()):
                exit_code = benchmark.main([
                    "--case-ids", "REF-002",
                    "--output-dir", directory,
                ])

            report_path = next(Path(directory).glob("*.json"))
            report = json.loads(
                report_path.read_text(encoding="utf-8")
            )

        expected_hash = hashlib.sha256(
            experimental_prompt.encode("utf-8")
        ).hexdigest()

        self.assertEqual(exit_code, 0)
        self.assertEqual(
            report["configuration"]["initial_system_prompt_sha256"],
            expected_hash,
        )


    def test_cli_aborts_when_checkpoint_write_fails(self):
        """A checkpoint failure must not be reported as a successful run."""
        real_write = benchmark._write_report
        write_count = 0

        def fail_second_write(path, report):
            nonlocal write_count
            write_count += 1

            if write_count == 2:
                raise OSError("Simulated checkpoint failure")

            return real_write(path, report)

        evaluator = Mock(return_value=self.judgment(0))

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(
                benchmark, "evaluate_question", evaluator
            ), patch.object(
                benchmark, "_write_report",
                side_effect=fail_second_write
            ), patch.object(
                benchmark, "_git_state", return_value={}
            ), redirect_stdout(StringIO()), redirect_stderr(StringIO()):

                exit_code = benchmark.main([
                    "--case-ids", "REF-001",
                    "--output-dir", directory,
                ])

            report_path = next(Path(directory).glob("*.json"))
            report = json.loads(
                report_path.read_text(encoding="utf-8")
            )

        self.assertEqual(exit_code, 1)
        self.assertEqual(evaluator.call_count, 1)
        self.assertEqual(write_count, 3)
        self.assertEqual(report["status"], "aborted")
        self.assertEqual(report["run_error"]["type"], "OSError")
        self.assertEqual(report["metrics"]["attempts"], 1)
        self.assertEqual(report["results"][0]["actual_score"], 0)


if __name__ == "__main__":
    unittest.main()
