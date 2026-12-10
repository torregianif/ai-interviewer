"""Offline tests for benchmark metric denominators and repeat eligibility."""

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import unittest


BENCHMARKS_DIR = Path(__file__).resolve().parents[1] / "benchmarks"
SPEC = importlib.util.spec_from_file_location(
    "benchmark_metrics", BENCHMARKS_DIR / "benchmark_metrics.py"
)
assert SPEC is not None and SPEC.loader is not None
benchmark_metrics = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(benchmark_metrics)
summarize_results = benchmark_metrics.summarize_results


def row(case_id="REF-001", *, repeat=1, status="ok", expected=0,
        actual=0, latency=1.0, error_type=None):
    return {
        "case_id": case_id,
        "repeat": repeat,
        "status": status,
        "expected_score": expected,
        "actual_score": actual,
        "latency_seconds": latency,
        "error_type": error_type,
    }


class BenchmarkMetricsTests(unittest.TestCase):
    def test_zero_mismatch_and_failure_use_explicit_denominators(self):
        rows = [
            row("zero", expected=0, actual=0, latency=1.0),
            row("mismatch", expected=2, actual=1, latency=3.0),
            row("failure", status="error", expected=0, actual=None,
                latency=8.0, error_type="TimeoutError"),
        ]
        metrics = summarize_results(rows)
        self.assertEqual(metrics["attempts"], 3)
        self.assertEqual(metrics["unique_cases"], 3)
        self.assertEqual(metrics["valid_judgments"], 2)
        self.assertEqual(metrics["failed_evaluations"], 1)
        self.assertEqual(metrics["matches"], 1)
        self.assertAlmostEqual(metrics["agreement_all_attempts"], 1 / 3)
        self.assertEqual(metrics["agreement_valid_only"], 0.5)
        self.assertEqual(metrics["mean_latency_seconds_all"], 4.0)
        self.assertEqual(metrics["mean_latency_seconds_valid"], 2.0)
        self.assertEqual(metrics["errors_by_type"], {"TimeoutError": 1})
        self.assertEqual(metrics["repeat_consistency"], {
            "eligible_cases": 0, "consistent_cases": 0,
            "excluded_cases": 0, "rate": None,
        })

    def test_all_failures_have_zero_all_attempt_agreement_and_no_valid_mean(self):
        metrics = summarize_results([
            row("a", status="error", actual=None, error_type="TimeoutError"),
            row("b", status="error", actual=None, latency=3.0),
            row("c", status="error", actual=None, error_type="TimeoutError"),
        ])
        self.assertEqual(metrics["attempts"], 3)
        self.assertEqual(metrics["valid_judgments"], 0)
        self.assertEqual(metrics["failed_evaluations"], 3)
        self.assertEqual(metrics["matches"], 0)
        self.assertEqual(metrics["agreement_all_attempts"], 0.0)
        self.assertIsNone(metrics["agreement_valid_only"])
        self.assertIsNone(metrics["mean_latency_seconds_valid"])
        self.assertAlmostEqual(metrics["mean_latency_seconds_all"], 5 / 3)
        self.assertEqual(metrics["errors_by_type"], {"TimeoutError": 2, "unknown": 1})
        json.dumps(metrics, allow_nan=False)

    def test_empty_results_have_undefined_ratios_and_means(self):
        for repetitions in (1, 3):
            with self.subTest(repetitions=repetitions):
                metrics = summarize_results([], expected_repetitions=repetitions)
                for key in ("attempts", "unique_cases", "valid_judgments",
                            "failed_evaluations", "matches"):
                    self.assertEqual(metrics[key], 0)
                for key in ("agreement_all_attempts", "agreement_valid_only",
                            "mean_latency_seconds_all", "mean_latency_seconds_valid"):
                    self.assertIsNone(metrics[key])
                self.assertEqual(metrics["errors_by_type"], {})
                self.assertEqual(metrics["repeat_consistency"], {
                    "eligible_cases": 0, "consistent_cases": 0,
                    "excluded_cases": 0, "rate": None,
                })
                json.dumps(metrics, allow_nan=False)

    def test_repeats_separate_consistency_from_correctness_and_exclude_bad_groups(self):
        rows = [
            row("consistent_zero", repeat=2, actual=0, expected=0),
            row("disagreement", repeat=1, actual=0, expected=0),
            row("consistent_wrong", repeat=1, actual=1, expected=2),
            row("failed_group", repeat=1, actual=2, expected=2),
            row("incomplete", repeat=2, actual=1, expected=1),
            row("consistent_zero", repeat=1, actual=0, expected=0),
            row("disagreement", repeat=2, actual=1, expected=0),
            row("consistent_wrong", repeat=2, actual=1, expected=2),
            row("failed_group", repeat=2, status="error", actual=None,
                expected=2, error_type="InvalidOutput"),
        ]
        metrics = summarize_results(rows, expected_repetitions=2)
        self.assertEqual(metrics["attempts"], 9)
        self.assertEqual(metrics["unique_cases"], 5)
        self.assertEqual(metrics["valid_judgments"], 8)
        self.assertEqual(metrics["failed_evaluations"], 1)
        self.assertEqual(metrics["matches"], 5)
        self.assertEqual(metrics["repeat_consistency"], {
            "eligible_cases": 3, "consistent_cases": 2,
            "excluded_cases": 2, "rate": 2 / 3,
        })

    def test_repeats_with_no_eligible_case_have_undefined_consistency(self):
        metrics = summarize_results([
            row("failed", repeat=1, status="error", actual=None),
            row("failed", repeat=2, status="error", actual=None),
            row("partial", repeat=1),
        ], expected_repetitions=2)
        self.assertEqual(metrics["repeat_consistency"], {
            "eligible_cases": 0, "consistent_cases": 0,
            "excluded_cases": 2, "rate": None,
        })

    def test_duplicate_case_repeat_pairs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            summarize_results([row(), row()])

    def test_invalid_scores_are_rejected(self):
        for field in ("expected_score", "actual_score"):
            for value in (True, False, -1, 3, 1.0, "1", None):
                with self.subTest(field=field, value=value):
                    bad = row()
                    bad[field] = value
                    with self.assertRaisesRegex(ValueError, field):
                        summarize_results([bad])

    def test_error_rows_cannot_carry_an_actual_score(self):
        for actual in (0, 1, 2, False, "0"):
            with self.subTest(actual=actual):
                with self.assertRaisesRegex(ValueError, "actual_score"):
                    summarize_results([row(status="error", actual=actual)])

    def test_invalid_latency_and_status_are_rejected(self):
        for value in (-0.1, float("nan"), float("inf"), -float("inf"), True, "1", None):
            with self.subTest(latency=value):
                with self.assertRaisesRegex(ValueError, "latency_seconds"):
                    summarize_results([row(latency=value)])
        for value in ("failed", "OK", "", None, False, []):
            with self.subTest(status=value):
                with self.assertRaisesRegex(ValueError, "status"):
                    summarize_results([row(status=value)])

    def test_invalid_repetition_configuration_and_ids_are_rejected(self):
        for repetitions in (0, -1, True, False, 1.0, "2", None):
            with self.subTest(expected_repetitions=repetitions):
                with self.assertRaisesRegex(ValueError, "expected_repetitions"):
                    summarize_results([], expected_repetitions=repetitions)
        for repeat in (0, -1, 3, True, False, 1.0, "1", None):
            with self.subTest(repeat=repeat):
                with self.assertRaisesRegex(ValueError, "repeat"):
                    summarize_results([row(repeat=repeat)], expected_repetitions=2)

    def test_malformed_row_fields_are_rejected(self):
        for field, value in (("case_id", " "), ("case_id", 1), ("error_type", 1)):
            with self.subTest(field=field, value=value):
                bad = row()
                bad[field] = value
                with self.assertRaisesRegex(ValueError, field):
                    summarize_results([bad])
        bad = row()
        del bad["actual_score"]
        with self.assertRaisesRegex(ValueError, "actual_score"):
            summarize_results([bad])
        with self.assertRaises(ValueError):
            summarize_results([None])
        with self.assertRaises(ValueError):
            summarize_results(None)

    def test_extra_metadata_is_ignored_and_input_rows_are_unchanged(self):
        original = [row(latency=0.0)]
        enriched = deepcopy(original)
        enriched[0].update(summary="ignored", model="ignored", prompt_version="ignored",
                           error_message="ignored")
        snapshot = deepcopy(enriched)
        self.assertEqual(summarize_results(iter(enriched)), summarize_results(original))
        self.assertEqual(enriched, snapshot)

    def test_successful_judgment_rejects_error_metadata(self):
        for error_type in ("EvaluationProviderError", ""):
            with self.subTest(error_type=error_type):
                invalid = row(
                    status="ok",
                    expected=2,
                    actual=2,
                    error_type=error_type,
                )

                with self.assertRaisesRegex(ValueError, "error_type"):
                    summarize_results([invalid])


if __name__ == "__main__":
    unittest.main()
