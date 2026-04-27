"""Perplexity client + prompt templates for live tax-law research.

Two use cases:
  * Live recommendation enrichment — accountant clicks "get latest guidance"
    on a tax-planning card and Perplexity returns the current rate / threshold
    with citations to authoritative sources (IRS, HMRC, BMF).
  * Compliance flag explainer — accountant clicks a flag like
    `post_tcja_casualty_loss_limited` and gets a plain-English explanation
    plus the underlying statute citation.

The API key lives server-side only (`PERPLEXITY_API_KEY` env var) so it is
never shipped to the browser.
"""
from .perplexity import (
    PerplexityClient,
    PerplexityError,
    ResearchAnswer,
    research_recommendation,
    explain_flag,
)

__all__ = [
    "PerplexityClient",
    "PerplexityError",
    "ResearchAnswer",
    "research_recommendation",
    "explain_flag",
]
