from app.services.evaluation_metrics import _add_cost


def attempt(response_model="response-model", requested_model="requested-model"):
    return {
        "model": response_model,
        "provider": {
            "requestedModel": requested_model,
            "prompt_eval_count": 100,
            "eval_count": 10,
        },
    }


def rate(version, input_rate, output_rate):
    return {
        "version": version,
        "inputUsdPerMillion": input_rate,
        "outputUsdPerMillion": output_rate,
    }


def test_add_cost_prefers_response_model_pricing():
    item = attempt()

    _add_cost(item, {
        "response-model": rate("response-rate", "1", "2"),
        "requested-model": rate("requested-rate", "3", "4"),
    })

    assert item["cost"]["pricingVersion"] == "response-rate"
    assert item["cost"]["totalUsd"] == "0.00012"


def test_add_cost_falls_back_to_requested_model_pricing():
    item = attempt(response_model="response-model:latest")

    _add_cost(item, {
        "requested-model": rate("requested-rate", "3", "4"),
    })

    assert item["cost"]["pricingVersion"] == "requested-rate"
    assert item["cost"]["totalUsd"] == "0.00034"


def test_add_cost_logs_unmatched_models(caplog):
    item = attempt(response_model="response-model:latest")

    _add_cost(item, {
        "another-model": rate("another-rate", "1", "2"),
    })

    assert "cost" not in item
    assert "response-model:latest" in caplog.text
    assert "requested-model" in caplog.text
