from types import SimpleNamespace

import anthropic
import pytest

from app.ai.provider import ClaudeProvider, LLMError, QueryPlan


def provider_with(result):
    provider = ClaudeProvider(api_key="test-key", model="claude-opus-5-5")
    calls = []

    def parse(**kwargs):
        calls.append(kwargs)
        if isinstance(result, Exception):
            raise result
        return result

    provider.client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    return provider, calls


def test_sends_context_history_and_question():
    plan = QueryPlan(sql="SELECT 1", explanation="x")
    provider, calls = provider_with(SimpleNamespace(stop_reason="end_turn", parsed_output=plan))
    assert provider.plan_query("THE CONTEXT", "Now by region?", [("Total?", "SELECT sum(amount) FROM sales")]) == plan
    request = calls[0]
    assert request["model"] == "claude-opus-5-5"
    assert "THE CONTEXT" in request["system"]
    assert [m["role"] for m in request["messages"]] == ["user", "assistant", "user"]
    assert request["messages"][-1]["content"] == "Now by region?"
    assert request["output_format"] is QueryPlan


@pytest.mark.parametrize(
    "result",
    [
        SimpleNamespace(stop_reason="refusal", parsed_output=None),
        SimpleNamespace(stop_reason="max_tokens", parsed_output=None),
        anthropic.APIConnectionError(request=None),
        TypeError("Could not resolve authentication method"),
    ],
    ids=["refused", "cut-off", "network", "no-credentials"],
)
def test_failures_become_messages(result):
    provider, _ = provider_with(result)
    with pytest.raises(LLMError):
        provider.plan_query("c", "q", [])
