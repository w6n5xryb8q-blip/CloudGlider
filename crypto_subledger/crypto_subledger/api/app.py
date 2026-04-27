from __future__ import annotations

import os
import secrets
import sys
from typing import List, Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.security import APIKeyHeader
from pydantic import BaseModel

from ..adapters import available_sources, AdapterError
from ..compliance import available_jurisdictions, ComplianceEngine, get_jurisdiction
from ..cost_basis import available_methods, get_engine
from ..integrations import available_integrations, ExportFormat
from ..research import (
    PerplexityClient,
    PerplexityError,
    explain_flag as _explain_flag,
    research_recommendation as _research_recommendation,
)
from ..service import SubledgerService

# ---------------------------------------------------------------------------
# API key — reads CRYPTO_SUBLEDGER_API_KEY from env.
# If absent (dev-only), a random key is generated and printed to stderr so the
# developer can copy it into their .env. Never expose this in responses.
# ---------------------------------------------------------------------------

_EXPECTED_KEY: str = os.environ.get("CRYPTO_SUBLEDGER_API_KEY", "")
if not _EXPECTED_KEY:
    _EXPECTED_KEY = secrets.token_urlsafe(32)
    print(
        f"[crypto-subledger] CRYPTO_SUBLEDGER_API_KEY not set. "
        f"Generated for this process: {_EXPECTED_KEY}",
        file=sys.stderr,
    )

_API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


def _require_key(api_key: str | None = Depends(_API_KEY_HEADER)) -> None:
    if not api_key or not secrets.compare_digest(api_key, _EXPECTED_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


# ---------------------------------------------------------------------------
# App + CORS
# ---------------------------------------------------------------------------

_CORS_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CRYPTO_SUBLEDGER_CORS_ORIGINS", "http://localhost:5173"
    ).split(",")
    if o.strip()
]

app = FastAPI(
    title="Crypto Subledger API",
    description=(
        "Backend for accountants: ingest CSVs from tax tools and exchanges, "
        "normalize to a canonical model, apply jurisdictional compliance rules, "
        "and export to downstream subledger systems (Kryptos, Bitwave, etc.)."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["X-API-Key", "Content-Type"],
    allow_credentials=False,
)

_service = SubledgerService()

# Perplexity client — module-level singleton; cheap because it's stateless.
_perplexity = PerplexityClient()

# In-memory store keyed by client_id. Swap for SQLAlchemy when persisting.
_TX_STORE: dict[str, list] = {}


# ---------------------------------------------------------------------------
# Public endpoints (no auth required)
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/sources")
def list_sources(_: None = Depends(_require_key)):
    return {"sources": available_sources()}


@app.get("/jurisdictions")
def list_jurisdictions(_: None = Depends(_require_key)):
    return {"jurisdictions": available_jurisdictions()}


@app.get("/integrations")
def list_integrations(_: None = Depends(_require_key)):
    return {"integrations": available_integrations()}


@app.get("/cost-basis-methods")
def list_cost_basis_methods(_: None = Depends(_require_key)):
    return {"methods": available_methods()}


# ---------------------------------------------------------------------------
# Protected endpoints
# ---------------------------------------------------------------------------

@app.post("/ingest", dependencies=[Depends(_require_key)])
async def ingest(
    source: Optional[str] = Form(None),
    reporting_currency: str = Form("USD"),
    file: UploadFile = File(...),
):
    """Ingest a CSV export. Returns a server-generated client_id that the
    caller must pass to all subsequent requests for this session."""
    client_id = secrets.token_urlsafe(16)
    try:
        result = _service.ingest(
            await file.read(),
            source=source,
            client_id=client_id,
            reporting_currency=reporting_currency,
        )
    except AdapterError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    _TX_STORE[client_id] = result.transactions

    return {
        "client_id": client_id,
        "source": result.source,
        "count": len(result.transactions),
        "transactions": [t.model_dump(mode="json") for t in result.transactions],
        "errors": result.warnings[:50],
    }


@app.post("/cost-basis/{method}", dependencies=[Depends(_require_key)])
def compute_cost_basis(method: str, client_id: str,
                       reporting_currency: str = "USD"):
    """Compute realized gain/loss using the requested cost-basis method.

    Methods: fifo, lifo, hifo, section_104 (UK).
    """
    txs = _TX_STORE.get(client_id, [])
    if not txs:
        raise HTTPException(status_code=404,
                            detail=f"no transactions for client {client_id!r}")
    try:
        engine = get_engine(method, reporting_currency=reporting_currency)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    disposals = engine.process(txs)

    return {
        "method": method,
        "client_id": client_id,
        "reporting_currency": reporting_currency,
        "disposals": [
            {
                "transaction_id": d.transaction_id,
                "asset": d.asset,
                "quantity": str(d.quantity),
                "proceeds": str(d.proceeds),
                "cost_basis": str(d.cost_basis),
                "gain_loss": str(d.gain_loss),
                "disposed_at": d.disposed_at.isoformat(),
                "matches": [
                    {
                        "quantity": str(m.quantity),
                        "cost_basis_consumed": str(m.cost_basis_consumed),
                        "rule": m.rule,
                        "lot_acquired_at": m.lot.acquired_at.isoformat(),
                    }
                    for m in d.matches
                ],
                "notes": d.notes,
            }
            for d in disposals
        ],
        "totals": {
            "proceeds": str(sum((d.proceeds for d in disposals),
                                start=__import__("decimal").Decimal("0"))),
            "cost_basis": str(sum((d.cost_basis for d in disposals),
                                  start=__import__("decimal").Decimal("0"))),
            "gain_loss": str(sum((d.gain_loss for d in disposals),
                                 start=__import__("decimal").Decimal("0"))),
            "disposal_count": len(disposals),
        },
    }


@app.post("/compliance/{country_code}/with-cost-basis/{method}",
          dependencies=[Depends(_require_key)])
def apply_compliance_with_cost_basis(country_code: str, method: str,
                                      client_id: str,
                                      reporting_currency: str = "USD"):
    """Apply jurisdictional compliance using a real cost-basis pass."""
    txs = _TX_STORE.get(client_id, [])
    if not txs:
        raise HTTPException(status_code=404,
                            detail=f"no transactions for client {client_id!r}")
    try:
        rules = get_jurisdiction(country_code)
        engine = get_engine(method, reporting_currency=reporting_currency)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    ComplianceEngine(rules, cost_basis=engine).apply(txs)

    return {
        "country": country_code.upper(),
        "method": method,
        "evaluated": len(txs),
        "needs_review": sum(
            1 for t in txs
            if any(tt.value == "needs_review" for tt in t.tax_treatments)
        ),
        "flagged": sum(1 for t in txs if t.compliance_flags),
    }


@app.post("/compliance/{country_code}", dependencies=[Depends(_require_key)])
def apply_compliance(country_code: str, client_id: str):
    txs = _TX_STORE.get(client_id, [])
    if not txs:
        raise HTTPException(status_code=404,
                            detail=f"no transactions for client {client_id!r}")
    try:
        _service.apply_compliance(txs, country_code=country_code)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "country": country_code.upper(),
        "evaluated": len(txs),
        "needs_review": sum(
            1 for t in txs
            if any(tt.value == "needs_review" for tt in t.tax_treatments)
        ),
        "flagged": sum(1 for t in txs if t.compliance_flags),
    }


@app.get("/transactions/{client_id}", dependencies=[Depends(_require_key)])
def get_transactions(client_id: str):
    txs = _TX_STORE.get(client_id, [])
    return {"count": len(txs),
            "transactions": [t.model_dump(mode="json") for t in txs]}


@app.post("/export/{integration}", dependencies=[Depends(_require_key)])
def export(integration: str, client_id: str,
           format: ExportFormat = ExportFormat.CSV):
    txs = _TX_STORE.get(client_id, [])
    if not txs:
        raise HTTPException(status_code=404,
                            detail=f"no transactions for client {client_id!r}")
    try:
        artifact = _service.export(txs, integration=integration, format=format)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return Response(
        content=artifact.payload,
        media_type=artifact.content_type,
        headers={"Content-Disposition":
                 f'attachment; filename="{artifact.filename}"'},
    )


# ---------------------------------------------------------------------------
# Perplexity-backed research endpoints
# ---------------------------------------------------------------------------

class _ResearchQuery(BaseModel):
    query: str
    jurisdiction: str = "US"


class _FlagExplainerQuery(BaseModel):
    flag: str
    jurisdiction: str = "US"


@app.post("/research/recommendation", dependencies=[Depends(_require_key)])
def research_recommendation(body: _ResearchQuery):
    """Live tax-law lookup for a recommendation card. Returns an answer plus
    a list of citation URLs from authoritative sources."""
    if not _perplexity.is_configured():
        raise HTTPException(
            status_code=503,
            detail="research backend not configured (PERPLEXITY_API_KEY)",
        )
    try:
        answer = _research_recommendation(
            _perplexity,
            query=body.query,
            jurisdiction=body.jurisdiction,
        )
    except PerplexityError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return answer.to_json()


@app.post("/research/flag-explainer", dependencies=[Depends(_require_key)])
def research_flag_explainer(body: _FlagExplainerQuery):
    """Plain-English explanation for a compliance flag like
    `post_tcja_casualty_loss_limited`, with statute citations."""
    if not _perplexity.is_configured():
        raise HTTPException(
            status_code=503,
            detail="research backend not configured (PERPLEXITY_API_KEY)",
        )
    try:
        answer = _explain_flag(
            _perplexity,
            flag=body.flag,
            jurisdiction=body.jurisdiction,
        )
    except PerplexityError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return answer.to_json()
