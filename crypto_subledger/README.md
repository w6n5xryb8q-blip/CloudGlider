# Crypto Subledger Backend

A backend for accountants to compile crypto subledgers for bookkeeping and tax purposes.

## What it does

1. **Ingests** transaction CSVs from multiple sources:
   - Tax software: Koinly, ZenLedger, CoinTracker
   - Wallets / exchanges: Coinbase, Binance, MetaMask
2. **Normalizes** every row into a single canonical `Transaction` model.
3. **Applies jurisdictional compliance rules** (US, UK, DE scaffolded; US implemented).
4. **Exports** to outbound integrations: Kryptos, Bitwave-style connectors, plus generic CSV / journal-entry export.

## Architecture

```
crypto_subledger/
├── canonical/        # Canonical Transaction model + enums + cost-basis primitives
├── adapters/         # One module per ingest source; each maps source CSV → canonical
│   ├── base.py
│   ├── koinly.py
│   ├── coinbase.py
│   └── registry.py
├── compliance/       # Jurisdictional rules engine
│   ├── engine.py
│   ├── rules/us.py   # IRS-aligned rules (implemented for v1)
│   ├── rules/uk.py   # HMRC scaffold
│   └── rules/de.py   # BZSt scaffold
├── integrations/     # Outbound connectors (Kryptos, Bitwave, generic)
├── storage/          # SQLAlchemy models + session
├── service/          # Application services tying the pieces together
└── api/              # FastAPI app
```

## Run

```bash
pip install -e ".[dev]"
uvicorn crypto_subledger.api.app:app --reload
```

Then POST a CSV:

```bash
curl -F "file=@koinly_export.csv" -F "source=koinly" \
     -F "client_id=acme" http://localhost:8000/ingest
```

## Status

- Canonical model: complete (v1)
- Adapters: Koinly + Coinbase working, others scaffolded
- Compliance: US implemented; UK + DE scaffolded
- Integrations: generic CSV + Kryptos stub + Bitwave stub
- Frontend: out of scope for this iteration
