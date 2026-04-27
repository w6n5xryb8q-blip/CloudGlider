"""Integration tests for the Perplexity-backed /research/* endpoints.

We don't make real network calls — instead, we patch the module-level
PerplexityClient on the FastAPI app to return canned ResearchAnswer objects.
"""
from __future__ import annotations

import os
from unittest.mock import patch, MagicMock

import pytest
from fastapi.testclient import TestClient

# Ensure the API key dep is satisfied by setting env BEFORE importing app.
os.environ["CRYPTO_SUBLEDGER_API_KEY"] = "test-key"

from crypto_subledger.api.app import app, _perplexity  # noqa: E402
from crypto_subledger.research import ResearchAnswer  # noqa: E402


client = TestClient(app)
HEADERS = {"X-API-Key": "test-key"}


# ---------------------------------------------------------------------------
# Auth gating
# ---------------------------------------------------------------------------

def test_research_recommendation_requires_api_key():
    r = client.post("/research/recommendation",
                    json={"query": "What is AEA?", "jurisdiction": "UK"})
    assert r.status_code == 401


def test_flag_explainer_requires_api_key():
    r = client.post("/research/flag-explainer",
                    json={"flag": "missing_fmv_at_receipt",
                          "jurisdiction": "US"})
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# 503 when Perplexity not configured
# ---------------------------------------------------------------------------

def test_research_recommendation_503_when_unconfigured():
    with patch.object(_perplexity, "is_configured", return_value=False):
        r = client.post("/research/recommendation",
                        headers=HEADERS,
                        json={"query": "x", "jurisdiction": "US"})
    assert r.status_code == 503
    assert "PERPLEXITY_API_KEY" in r.json()["detail"]


def test_flag_explainer_503_when_unconfigured():
    with patch.object(_perplexity, "is_configured", return_value=False):
        r = client.post("/research/flag-explainer",
                        headers=HEADERS,
                        json={"flag": "x", "jurisdiction": "US"})
    assert r.status_code == 503


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_research_recommendation_returns_answer_and_citations():
    fake = ResearchAnswer(
        answer="The 2024/25 UK Annual Exempt Amount is £3,000.",
        citations=["https://www.gov.uk/capital-gains-tax/allowances"],
    )
    with patch.object(_perplexity, "is_configured", return_value=True), \
         patch.object(_perplexity, "ask", return_value=fake) as ask_mock:
        r = client.post(
            "/research/recommendation",
            headers=HEADERS,
            json={"query": "What is the current UK AEA?", "jurisdiction": "UK"},
        )

    assert r.status_code == 200
    body = r.json()
    assert "£3,000" in body["answer"]
    assert body["citations"] == ["https://www.gov.uk/capital-gains-tax/allowances"]
    # Confirm the system prompt named the right authority.
    system_arg = ask_mock.call_args[0][0]
    assert "United Kingdom" in system_arg


def test_flag_explainer_returns_answer_and_citations():
    fake = ResearchAnswer(
        answer="This flag means staking income lacks FMV at receipt.",
        citations=["https://www.irs.gov/notices/n2014-21"],
    )
    with patch.object(_perplexity, "is_configured", return_value=True), \
         patch.object(_perplexity, "ask", return_value=fake) as ask_mock:
        r = client.post(
            "/research/flag-explainer",
            headers=HEADERS,
            json={"flag": "missing_fmv_at_receipt", "jurisdiction": "US"},
        )

    assert r.status_code == 200
    body = r.json()
    assert "FMV" in body["answer"]
    assert body["citations"][0].startswith("https://www.irs.gov")
    user_arg = ask_mock.call_args[0][1]
    assert "missing_fmv_at_receipt" in user_arg


# ---------------------------------------------------------------------------
# Upstream error mapping
# ---------------------------------------------------------------------------

def test_research_recommendation_502_on_upstream_error():
    from crypto_subledger.research import PerplexityError
    with patch.object(_perplexity, "is_configured", return_value=True), \
         patch.object(_perplexity, "ask",
                      side_effect=PerplexityError("upstream 500")):
        r = client.post("/research/recommendation",
                        headers=HEADERS,
                        json={"query": "x", "jurisdiction": "US"})
    assert r.status_code == 502


# ---------------------------------------------------------------------------
# Request validation
# ---------------------------------------------------------------------------

def test_research_recommendation_rejects_missing_query():
    r = client.post("/research/recommendation",
                    headers=HEADERS,
                    json={"jurisdiction": "US"})
    assert r.status_code == 422


def test_flag_explainer_rejects_missing_flag():
    r = client.post("/research/flag-explainer",
                    headers=HEADERS,
                    json={"jurisdiction": "US"})
    assert r.status_code == 422
