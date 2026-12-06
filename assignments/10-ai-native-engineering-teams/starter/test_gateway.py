"""Unit tests for Week 10 LLM gateway routing, fallback, loop guard, and telemetry."""

from __future__ import annotations

from unittest.mock import patch

import pytest

import gateway_app


def _fake_completion(content: str, prompt_tokens: int = 20, completion_tokens: int = 10):
    return {
        "choices": [{"message": {"content": content}}],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


@pytest.fixture(autouse=True)
def clear_metrics():
    gateway_app.METRICS_LOG.clear()
    yield
    gateway_app.METRICS_LOG.clear()


def test_select_model_routes_easy_and_hard():
    assert gateway_app.select_model("easy") == gateway_app.EASY_MODEL
    assert gateway_app.select_model("sentiment") == gateway_app.EASY_MODEL
    assert gateway_app.select_model("hard") == gateway_app.HARD_MODEL
    assert gateway_app.select_model("bug-explanation") == gateway_app.HARD_MODEL


def test_select_model_rejects_unknown_task():
    with pytest.raises(ValueError, match="Unknown task"):
        gateway_app.select_model("translate")


def test_classify_sentiment_routes_to_easy_model():
    with (
        patch("gateway_app.litellm.completion", return_value=_fake_completion("positive")) as mock_call,
        patch("gateway_app.litellm.completion_cost", return_value=0.00001),
    ):
        out = gateway_app.classify_sentiment("Love this!")

    assert out == "positive"
    mock_call.assert_called_once()
    assert mock_call.call_args.kwargs["model"] == gateway_app.EASY_MODEL
    assert len(gateway_app.METRICS_LOG) == 1
    assert gateway_app.METRICS_LOG[0].fallback_used is False
    assert gateway_app.METRICS_LOG[0].cost_usd == pytest.approx(0.00001)


def test_explain_bug_routes_to_hard_model():
    with (
        patch(
            "gateway_app.litellm.completion",
            return_value=_fake_completion("Divides by zero on empty list."),
        ) as mock_call,
        patch("gateway_app.litellm.completion_cost", return_value=0.00025),
    ):
        out = gateway_app.explain_bug("def avg(xs): return sum(xs)/len(xs)")

    assert "zero" in out
    mock_call.assert_called_once()
    assert mock_call.call_args.kwargs["model"] == gateway_app.HARD_MODEL
    assert gateway_app.METRICS_LOG[0].cost_usd == pytest.approx(0.00025)


def test_fallback_on_primary_timeout_or_error():
    calls: list[str] = []

    def flaky_completion(*, model, messages, timeout):
        calls.append(model)
        if model == gateway_app.HARD_MODEL:
            raise TimeoutError("primary timed out")
        return _fake_completion("fallback answer")

    with (
        patch("gateway_app.litellm.completion", side_effect=flaky_completion),
        patch("gateway_app.litellm.completion_cost", return_value=0.00002),
    ):
        res = gateway_app.route_with_metrics("hard", "Explain this bug")

    assert res.content == "fallback answer"
    assert res.fallback_used is True
    assert res.requested_model == gateway_app.HARD_MODEL
    assert res.model_used == gateway_app.FALLBACK_MODEL
    assert "TimeoutError" in (res.fallback_reason or "")
    assert calls == [gateway_app.HARD_MODEL, gateway_app.FALLBACK_MODEL]


def test_loop_guard_prevents_retry_when_primary_equals_fallback():
    calls: list[str] = []

    def always_fail(*, model, messages, timeout):
        calls.append(model)
        raise RuntimeError("provider down")

    with patch("gateway_app.litellm.completion", side_effect=always_fail):
        with pytest.raises(RuntimeError, match="provider down"):
            gateway_app.call_model_with_metrics(
                gateway_app.FALLBACK_MODEL,
                "hello",
                fallback_model=gateway_app.FALLBACK_MODEL,
            )

    # Loop guard ensures we never retry the same model
    assert calls == [gateway_app.FALLBACK_MODEL]


def test_loop_guard_stops_after_single_fallback_when_both_fail():
    calls: list[str] = []

    def always_fail(*, model, messages, timeout):
        calls.append(model)
        raise RuntimeError(f"{model} failed")

    with patch("gateway_app.litellm.completion", side_effect=always_fail):
        with pytest.raises(RuntimeError, match=f"{gateway_app.FALLBACK_MODEL} failed"):
            gateway_app.call_model_with_metrics(
                gateway_app.HARD_MODEL,
                "hello",
                fallback_model=gateway_app.FALLBACK_MODEL,
            )

    assert calls == [gateway_app.HARD_MODEL, gateway_app.FALLBACK_MODEL]


def test_local_ollama_model_reports_zero_cost():
    with patch(
        "gateway_app.litellm.completion", return_value=_fake_completion("neutral")
    ):
        res = gateway_app.call_model_with_metrics("ollama/llama3.1:8b", "test")
    assert res.cost_usd == 0.0
