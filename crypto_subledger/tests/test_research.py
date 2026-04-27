"""Tests for the Perplexity-backed research module.

We mock httpx to avoid making real network calls. The PerplexityClient is
intentionally simple — these tests cover the wire format, error mapping,
and the prompt-builder helpers.
"""
from __future__ import annotations

from unittest.mock import patch, MagicMock

import httpx
import pytest

from crypto_subledger.research import (
    PerplexityClient,
    PerplexityError,
    explain_flag,
    research_recommendation,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _ok_response(answer: str = "Sample answer.",
                 citations: list[str] | None = None) -> MagicMock:
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = 200
    resp.json.return_value = {
        "choices": [{"message": {"content": answer}}],
        "citations": citations or [
            "https://www.irs.gov/publications/p544",
            "https://www.irs.gov/notices/n2014-21",
        ],
    }
    return resp


# ---------------------------------------------------------------------------
# is_configured / missing key
# ---------------------------------------------------------------------------

def test_is_configured_false_when_no_key(monkeypatch):
    monkeypatch.delenv("PERPLEXITY_API_KEY", raising=False)
    client = PerplexityClient()
    assert not client.is_configured()


def test_is_configured_true_when_key_set(monkeypatch):
    monkeypatch.setenv("PERPLEXITY_API_KEY", "sk-test")
    client = PerplexityClient()
    assert client.is_configured()


def test_ask_raises_when_unconfigured(monkeypatch):
    monkeypatch.delenv("PERPLEXITY_API_KEY", raising=False)
    client = PerplexityClient()
    with pytest.raises(PerplexityError, match="not set"):
        client.ask("system", "user")


# ---------------------------------------------------------------------------
# Successful response shape
# ---------------------------------------------------------------------------

def test_ask_returns_answer_and_citations():
    client = PerplexityClient(api_key="sk-test")
    fake = _ok_response(
        "The US long-term capital gains rate for 2024 is 0/15/20% by bracket.",
        ["https://www.irs.gov/x", "https://www.irs.gov/y"],
    )
    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        ctx.return_value.__enter__.return_value.post.return_value = fake
        result = client.ask("sys", "user")

    assert "long-term capital gains" in result.answer.lower()
    assert result.citations == ["https://www.irs.gov/x", "https://www.irs.gov/y"]
    assert result.model == "sonar-pro"


def test_ask_serializes_to_json_dict():
    client = PerplexityClient(api_key="sk-test")
    fake = _ok_response()
    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        ctx.return_value.__enter__.return_value.post.return_value = fake
        result = client.ask("sys", "user")

    out = result.to_json()
    assert set(out.keys()) == {"answer", "citations", "model"}


def test_ask_handles_missing_citations_field():
    client = PerplexityClient(api_key="sk-test")
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = 200
    resp.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        ctx.return_value.__enter__.return_value.post.return_value = resp
        result = client.ask("sys", "user")

    assert result.citations == []


# ---------------------------------------------------------------------------
# Error mapping
# ---------------------------------------------------------------------------

def test_ask_maps_non_2xx_to_perplexity_error():
    client = PerplexityClient(api_key="sk-test")
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = 401
    resp.text = "invalid api key"
    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        ctx.return_value.__enter__.return_value.post.return_value = resp
        with pytest.raises(PerplexityError, match="401"):
            client.ask("sys", "user")


def test_ask_maps_network_error_to_perplexity_error():
    client = PerplexityClient(api_key="sk-test")
    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        ctx.return_value.__enter__.return_value.post.side_effect = (
            httpx.ConnectError("dns failure")
        )
        with pytest.raises(PerplexityError, match="network error"):
            client.ask("sys", "user")


def test_ask_maps_unexpected_response_shape():
    client = PerplexityClient(api_key="sk-test")
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = 200
    resp.json.return_value = {"some": "garbage"}
    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        ctx.return_value.__enter__.return_value.post.return_value = resp
        with pytest.raises(PerplexityError, match="unexpected"):
            client.ask("sys", "user")


# ---------------------------------------------------------------------------
# Auth header is sent correctly
# ---------------------------------------------------------------------------

def test_ask_sends_bearer_token():
    client = PerplexityClient(api_key="sk-secret")
    fake = _ok_response()
    captured = {}
    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        client_inst = ctx.return_value.__enter__.return_value

        def capture(*args, **kwargs):
            captured["headers"] = kwargs.get("headers")
            captured["json"] = kwargs.get("json")
            return fake
        client_inst.post.side_effect = capture

        client.ask("system prompt", "user prompt")

    assert captured["headers"]["Authorization"] == "Bearer sk-secret"
    assert captured["json"]["messages"][0]["role"] == "system"
    assert captured["json"]["messages"][0]["content"] == "system prompt"
    assert captured["json"]["messages"][1]["role"] == "user"
    assert captured["json"]["messages"][1]["content"] == "user prompt"


# ---------------------------------------------------------------------------
# High-level helpers
# ---------------------------------------------------------------------------

def test_research_recommendation_injects_jurisdiction():
    client = PerplexityClient(api_key="sk-test")
    fake = _ok_response()
    captured_system = {}

    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        client_inst = ctx.return_value.__enter__.return_value

        def capture(*args, **kwargs):
            captured_system["sys"] = kwargs["json"]["messages"][0]["content"]
            return fake
        client_inst.post.side_effect = capture

        research_recommendation(client, query="What is AEA?", jurisdiction="UK")

    assert "United Kingdom" in captured_system["sys"]
    assert "HMRC" in captured_system["sys"]


def test_explain_flag_includes_flag_in_user_prompt():
    client = PerplexityClient(api_key="sk-test")
    fake = _ok_response()
    captured_user = {}

    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        client_inst = ctx.return_value.__enter__.return_value

        def capture(*args, **kwargs):
            captured_user["user"] = kwargs["json"]["messages"][1]["content"]
            return fake
        client_inst.post.side_effect = capture

        explain_flag(client, flag="post_tcja_casualty_loss_limited",
                     jurisdiction="US")

    assert "post_tcja_casualty_loss_limited" in captured_user["user"]


def test_jurisdiction_falls_back_to_raw_code():
    client = PerplexityClient(api_key="sk-test")
    fake = _ok_response()
    captured = {}

    with patch("crypto_subledger.research.perplexity.httpx.Client") as ctx:
        client_inst = ctx.return_value.__enter__.return_value

        def capture(*args, **kwargs):
            captured["sys"] = kwargs["json"]["messages"][0]["content"]
            return fake
        client_inst.post.side_effect = capture

        research_recommendation(client, query="?", jurisdiction="ZZ")
    # Unknown code is upper-cased and dropped in verbatim — never raises.
    assert "ZZ" in captured["sys"]
