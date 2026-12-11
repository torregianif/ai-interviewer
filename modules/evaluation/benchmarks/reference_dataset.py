"""Load and validate reference cases without running model inference."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
from typing import Any


DEFAULT_DATASET_PATH = Path(__file__).with_name("question_reference_v1.json")


class InvalidReferenceDataset(ValueError):
    """A reference dataset could not be read or failed validation."""


def _object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InvalidReferenceDataset(f"{path}: must be an object")
    return value


def _text(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidReferenceDataset(f"{path}: must be a nonempty string")
    return value


def _items(value: Any, path: str) -> list[Any]:
    if not isinstance(value, list) or not value:
        raise InvalidReferenceDataset(f"{path}: must be a nonempty list")
    return value


def _text_items(value: Any, path: str) -> list[str]:
    return [_text(item, f"{path}[{index}]")
            for index, item in enumerate(_items(value, path))]


def _choice(value: Any, path: str, choices: tuple[str, ...]) -> None:
    _text(value, path)
    if value not in choices:
        raise InvalidReferenceDataset(f"{path}: must be one of {', '.join(choices)}")


def _validate_case(value: Any, path: str, case_ids: set[str]) -> None:
    case = _object(value, path)
    case_id = _text(case.get("id"), f"{path}.id")
    if case_id in case_ids:
        raise InvalidReferenceDataset(f"{path}.id: duplicate case id {case_id!r}")
    case_ids.add(case_id)

    answers = _text_items(case.get("answers"), f"{path}.answers")
    score = case.get("expected_score")
    if type(score) is not int or score not in (0, 1, 2):
        raise InvalidReferenceDataset(
            f"{path}.expected_score: must be an integer in {{0, 1, 2}}"
        )
    _text(case.get("expected_reasoning"), f"{path}.expected_reasoning")
    evidence = _text_items(case.get("evidence"), f"{path}.evidence")
    _text_items(case.get("focus"), f"{path}.focus")
    for index, fragment in enumerate(evidence):
        if not any(fragment in answer for answer in answers):
            raise InvalidReferenceDataset(
                f"{path}.evidence[{index}]: must be a verbatim substring of an answer"
            )


def _validate_dataset(value: Any) -> dict[str, Any]:
    dataset = _object(value, "$")
    for field in ("version", "label_status", "description"):
        _text(dataset.get(field), f"$.{field}")
    questions = _items(dataset.get("questions"), "$.questions")
    question_ids: set[str] = set()
    case_ids: set[str] = set()
    for index, value in enumerate(questions):
        path = f"$.questions[{index}]"
        question = _object(value, path)
        question_id = _text(question.get("id"), f"{path}.id")
        if question_id in question_ids:
            raise InvalidReferenceDataset(
                f"{path}.id: duplicate question id {question_id!r}"
            )
        question_ids.add(question_id)
        _choice(question.get("category"), f"{path}.category", ("technical", "behavioral"))
        _choice(question.get("subset"), f"{path}.subset", ("core", "supplemental"))
        for field in ("question", "rubric"):
            _text(question.get(field), f"{path}.{field}")
        cases = _items(question.get("cases"), f"{path}.cases")
        for case_index, case in enumerate(cases):
            _validate_case(case, f"{path}.cases[{case_index}]", case_ids)
    return dataset


def load_reference_dataset(
    path: str | Path = DEFAULT_DATASET_PATH,
) -> dict[str, Any]:
    """Read the complete dataset, returning it only after all entries validate."""
    dataset_path = Path(path)
    try:
        content = dataset_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise InvalidReferenceDataset(f"{dataset_path}: file does not exist") from exc
    except UnicodeError as exc:
        raise InvalidReferenceDataset(f"{dataset_path}: must contain UTF-8 text") from exc
    except OSError as exc:
        raise InvalidReferenceDataset(
            f"{dataset_path}: cannot read file ({exc.strerror or 'read failed'})"
        ) from exc
    try:
        value = json.loads(content)
    except json.JSONDecodeError as exc:
        raise InvalidReferenceDataset(
            f"{dataset_path}: invalid JSON at line {exc.lineno}, column {exc.colno}"
        ) from exc
    return _validate_dataset(value)


def evaluation_input(question: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    """Project a validated case into the existing evaluator's three arguments."""
    return {
        "question": question["question"],
        "rubric": question["rubric"],
        "answers": list(case["answers"]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", type=Path, default=DEFAULT_DATASET_PATH,
                        help="reference JSON file, defaults to the file beside this script")
    args = parser.parse_args(argv)
    try:
        dataset = load_reference_dataset(args.path)
    except InvalidReferenceDataset as exc:
        print(f"Dataset validation: FAILED\n{exc}", file=sys.stderr)
        return 1

    counts: Counter[str] = Counter()
    score_counts: dict[str, Counter[int]] = {
        name: Counter() for name in ("total", "core", "supplemental")
    }
    for question in dataset["questions"]:
        subset = question["subset"]
        counts[subset] += len(question["cases"])
        for case in question["cases"]:
            score_counts["total"][case["expected_score"]] += 1
            score_counts[subset][case["expected_score"]] += 1

    print("Dataset validation: PASSED")
    print(f"Version: {dataset['version']}")
    print(f"Label status: {dataset['label_status']}")
    print(f"Questions: {len(dataset['questions'])}")
    print(f"Cases: total={sum(counts.values())} core={counts['core']} "
          f"supplemental={counts['supplemental']}")
    for subset, balance in score_counts.items():
        values = " ".join(f"{score}={balance[score]}" for score in (0, 1, 2))
        print(f"Expected score balance ({subset}): {values}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
