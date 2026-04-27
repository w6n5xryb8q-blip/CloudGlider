from __future__ import annotations

from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from ..adapters import available_sources, AdapterError
from ..compliance import available_jurisdictions, ComplianceEngine, get_jurisdiction
from ..cost_basis import available_methods, get_engine
from ..integrations import available_integrations, ExportFormat
from ..service import SubledgerService

app = FastAPI(
    title="Crypto Subledger API",
    description=(
        "Backend for accountants: ingest CSVs from tax tools and exchanges, "
        "normalize to a canonical model, apply jurisdictional compliance rules, "
        "and export to downstream subledger systems (Kryptos, Bitwave, etc.)."
    ),
    version="0.1.0",
)

_service = SubledgerService()

# In-memory store keyed by client_id. Swap for SQLAlchemy when persisting.
_TX_STORE: dict[str, list] = {}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/sources")
def list_sources():
    return {"sources": available_sources()}


@app.get("/jurisdictions")
def list_jurisdictions():
    return {"jurisdictions": available_jurisdictions()}


@app.get("/integrations")
def list_integrations():
    return {"integrations": available_integrations()}


@app.get("/cost-basis-methods")
def list_cost_basis_methods():
    return {"methods": available_methods()}


@app.post("/cost-basis/{method}")
def compute_cost_basis(method: str, client_id: str,
                       reporting_currency: str = "USD"):
    """Compute realized gain/loss using the requested cost-basis method.

    Methods: fifo, lifo, hifo, section_104 (UK).
    """
    txs = _TX_STORE.get(client_id, [])
    if not txs:
        raise HTTPException(status_code=404,
                            detail=f"no transactions for client {client_id}")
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


@app.post("/compliance/{country_code}/with-cost-basis/{method}")
def apply_compliance_with_cost_basis(country_code: str, method: str,
                                      client_id: str,
                                      reporting_currency: str = "USD"):
    """Apply jurisdictional compliance using a real cost-basis pass.

    This is the path that lets US disposals get accurate long/short
    classification (per matched lot) and UK disposals get their pooled
    cost from §104.
    """
    txs = _TX_STORE.get(client_id, [])
    if not txs:
        raise HTTPException(status_code=404,
                            detail=f"no transactions for client {client_id}")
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


@app.post("/ingest")
async def ingest(
    client_id: str = Form(...),
    source: Optional[str] = Form(None),
    reporting_currency: str = Form("USD"),
    file: UploadFile = File(...),
):
    try:
        result = _service.ingest(
            await file.read(),
            source=source,
            client_id=client_id,
            reporting_currency=reporting_currency,
        )
    except AdapterError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    _TX_STORE.setdefault(client_id, []).extend(result.transactions)

    return {
        "source": result.source,
        "imported": len(result.transactions),
        "skipped": result.skipped_rows,
        "warnings": result.warnings[:50],
    }


@app.post("/compliance/{country_code}")
def apply_compliance(country_code: str, client_id: str):
    txs = _TX_STORE.get(client_id, [])
    if not txs:
        raise HTTPException(status_code=404,
                            detail=f"no transactions for client {client_id}")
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


@app.get("/transactions/{client_id}")
def get_transactions(client_id: str):
    txs = _TX_STORE.get(client_id, [])
    return {"count": len(txs),
            "transactions": [t.model_dump(mode="json") for t in txs]}


@app.post("/export/{integration}")
def export(integration: str, client_id: str,
           format: ExportFormat = ExportFormat.CSV):
    txs = _TX_STORE.get(client_id, [])
    if not txs:
        raise HTTPException(status_code=404,
                            detail=f"no transactions for client {client_id}")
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
