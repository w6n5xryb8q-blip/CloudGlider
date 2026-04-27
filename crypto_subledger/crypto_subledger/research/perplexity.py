"""Thin Perplexity API wrapper.

Perplexity exposes an OpenAI-style chat completions endpoint with the bonus
of returning citations on top of the model's answer. We use the `sonar-pro`
model (web-grounded with citations).

Endpoint:  POST https://api.perplexity.ai/chat/completions
Auth:      Authorization: Bearer <PERPLEXITY_API_KEY>
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional

import httpx


PERPLEXITY_URL = "https://api.perplexity.ai/chat/completions"
DEFAULT_MODEL = "sonar-pro"
TIMEOUT_S = 30.0


class PerplexityError(RuntimeError):
    """Raised for any non-2xx response or network failure."""


@dataclass
class ResearchAnswer:
    answer: str
    citations: List[str] = field(default_factory=list)
    model: str = DEFAULT_MODEL

    def to_json(self) -> dict:
        return {
            "answer": self.answer,
            "citations": self.citations,
            "model": self.model,
        }


# ---------------------------------------------------------------------------
# Prompt builders
# ---------------------------------------------------------------------------

JURISDICTION_NAMES = {
    "US": "United States (IRS)",
    "UK": "United Kingdom (HMRC)",
    "DE": "Germany (Bundesfinanzministerium)",
}


_RESEARCH_SYSTEM = """\
You are a tax-research assistant for licensed accountants working on
cryptocurrency subledgers. Answer questions about {jurisdiction_name}
crypto-tax rules using authoritative primary sources only — official tax
authority publications, statutes, and regulations.

Rules:
- Answers must be under 200 words.
- Cite the specific statute or guidance document inline.
- Use the current tax year's figures unless asked otherwise.
- If a rule is unclear or recently changed, say so explicitly.
- Do NOT provide tax advice. Provide computational/research data only.
- No marketing copy, no hedging like "consult a professional" boilerplate.
"""


_FLAG_EXPLAINER_SYSTEM = """\
You are a tax compliance reference for licensed accountants. Given a
machine-generated compliance flag from a crypto subledger, explain in plain
English what the flag means and why it matters under {jurisdiction_name}
rules.

Rules:
- Under 150 words.
- Begin with one short sentence stating what the flag indicates.
- Cite the relevant statute, IRS notice, HMRC manual, or BMF letter.
- Note the action the accountant should take (review, amend, document, etc.).
- Do NOT provide tax advice. Reference primary sources only.
"""


def _build_messages(system: str, user: str) -> list[dict]:
    return [
        {"role": "system", "content": system},
        {"role": "user",   "content": user},
    ]


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------

class PerplexityClient:
    """Stateless wrapper around Perplexity's chat completions endpoint."""

    def __init__(self, api_key: Optional[str] = None,
                 model: str = DEFAULT_MODEL,
                 timeout: float = TIMEOUT_S):
        self.api_key = api_key or os.environ.get("PERPLEXITY_API_KEY", "")
        self.model = model
        self.timeout = timeout

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def ask(self, system_prompt: str, user_prompt: str) -> ResearchAnswer:
        if not self.is_configured():
            raise PerplexityError("PERPLEXITY_API_KEY not set on the server")

        body = {
            "model": self.model,
            "messages": _build_messages(system_prompt, user_prompt),
            "temperature": 0.2,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                r = client.post(
                    PERPLEXITY_URL,
                    json=body,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                )
        except httpx.HTTPError as exc:
            raise PerplexityError(f"network error contacting Perplexity: {exc}")

        if r.status_code != 200:
            raise PerplexityError(
                f"Perplexity returned {r.status_code}: {r.text[:300]}"
            )

        data = r.json()
        try:
            answer = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            raise PerplexityError(f"unexpected Perplexity response shape: {data!r}")

        citations = data.get("citations") or []
        if not isinstance(citations, list):
            citations = []

        return ResearchAnswer(answer=answer, citations=citations,
                              model=self.model)


# ---------------------------------------------------------------------------
# High-level helpers used by the API layer
# ---------------------------------------------------------------------------

def research_recommendation(client: PerplexityClient, *,
                            query: str,
                            jurisdiction: str) -> ResearchAnswer:
    """Look up authoritative guidance for a tax-planning recommendation."""
    name = JURISDICTION_NAMES.get(jurisdiction.upper(), jurisdiction.upper())
    system = _RESEARCH_SYSTEM.format(jurisdiction_name=name)
    return client.ask(system, query)


def explain_flag(client: PerplexityClient, *,
                 flag: str,
                 jurisdiction: str) -> ResearchAnswer:
    """Explain a compliance flag like `post_tcja_casualty_loss_limited`."""
    name = JURISDICTION_NAMES.get(jurisdiction.upper(), jurisdiction.upper())
    system = _FLAG_EXPLAINER_SYSTEM.format(jurisdiction_name=name)
    user = (
        f"Compliance flag: {flag!r}\n\n"
        "Explain what this flag means in 2-3 sentences and the action the "
        "accountant should take. Cite the underlying statute or guidance."
    )
    return client.ask(system, user)
