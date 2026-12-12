from app.errors import INVALID_JSON_MESSAGE, describe_validation_errors


def test_describe_validation_errors_strips_request_location_prefix() -> None:
    errors = [
        {"type": "less_than_equal", "loc": ("body", "questionLimit"), "msg": "Input should be less than or equal to 10"},
    ]

    assert (
        describe_validation_errors(errors)
        == "questionLimit: Input should be less than or equal to 10"
    )


def test_describe_validation_errors_keeps_fields_named_like_request_locations() -> None:
    errors = [
        {"type": "string_type", "loc": ("body", "path"), "msg": "Input should be a valid string"},
        {"type": "string_type", "loc": ("body", "filters", "query"), "msg": "Input should be a valid string"},
    ]

    assert describe_validation_errors(errors) == (
        "path: Input should be a valid string; "
        "filters.query: Input should be a valid string"
    )


def test_describe_validation_errors_keeps_list_indexes() -> None:
    errors = [
        {"type": "missing", "loc": ("body", "items", 0, "name"), "msg": "Field required"},
    ]

    assert describe_validation_errors(errors) == "items.0.name: Field required"


def test_describe_validation_errors_reports_invalid_json_without_offset() -> None:
    errors = [
        {"type": "json_invalid", "loc": ("body", 20), "msg": "JSON decode error"},
    ]

    assert describe_validation_errors(errors) == INVALID_JSON_MESSAGE


def test_describe_validation_errors_uses_message_alone_for_model_level_errors() -> None:
    errors = [
        {"type": "value_error", "loc": ("body",), "msg": "Value error, Provide at least one setting to change."},
    ]

    assert describe_validation_errors(errors) == "Provide at least one setting to change."
