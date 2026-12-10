
"""Unit tests for the LLM gateway (no network calls)."""

from types import SimpleNamespace

import pytest

from app import llm_gateway
from app.llm_gateway import GatewayLLM, build_model_list, parse_models
from app.qa import LLMError


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setattr(llm_gateway.settings, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(llm_gateway.settings, "OPENROUTER_API_KEY", "")


def reply(text):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=text)
            )
        ]
    )


class FakeRouter:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def completion(self, **kwargs):
        self.calls.append(kwargs)

        if self.error:
            raise self.error

        return self.result


def make_llm(router):
    llm = GatewayLLM(models=["gemini/model-a", "gemini/model-b"])
    llm._router = router
    return llm


def test_parse_models_splits_and_strips():
    assert parse_models(" gemini/a , gemini/b ,") == [
        "gemini/a",
        "gemini/b",
    ]


def test_parse_models_rejects_empty():
    with pytest.raises(LLMError):
        parse_models(" , ")


def test_model_list_attaches_key_and_unique_names():
    entries = build_model_list(["gemini/a", "gemini/b"])

    assert [e["model_name"] for e in entries] == [
        "llm-0",
        "llm-1",
    ]

    assert entries[0]["litellm_params"] == {
        "model": "gemini/a",
        "api_key": "test-key",
    }


def test_missing_key_is_reported_without_a_network_call(monkeypatch):
    monkeypatch.setattr(llm_gateway.settings, "GEMINI_API_KEY", "")

    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        build_model_list(["gemini/a"])


def test_unsupported_provider_is_rejected():
    with pytest.raises(LLMError, match="Unsupported"):
        build_model_list(["mystery/model"])


def test_generate_returns_text_and_sends_system_and_user_messages():
    router = FakeRouter(result=reply('{"ok": true}'))

    assert make_llm(router).generate("be brief", "hello") == '{"ok": true}'

    sent = router.calls[0]

    assert sent["model"] == "llm-0"

    assert sent["messages"] == [
        {"role": "system", "content": "be brief"},
        {"role": "user", "content": "hello"},
    ]


def test_provider_failure_becomes_llm_error_without_leaking_details():
    router = FakeRouter(
        error=RuntimeError("secret-key-123 exploded")
    )

    with pytest.raises(LLMError) as info:
        make_llm(router).generate("s", "p")

    assert "secret-key-123" not in str(info.value)


@pytest.mark.parametrize("text", [None, "", "   "])
def test_empty_reply_is_llm_error(text):
    with pytest.raises(LLMError, match="empty"):
        make_llm(FakeRouter(result=reply(text))).generate("s", "p")
