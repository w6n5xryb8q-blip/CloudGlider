from __future__ import annotations

from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from ..adapters import available_sources, AdapterError
from ..compliance import available_jurisdictions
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
