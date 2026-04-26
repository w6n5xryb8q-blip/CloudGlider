import json
from datetime import datetime, timezone
from decimal import Decimal

from crypto_subledger.canonical import (
    Transaction, Leg, Money, Direction, TransactionType, AssetClass,
)
from crypto_subledger.integrations import get_integration, ExportFormat


def _sample_tx():
    return Transaction(
        client_id="acme", source="coinbase",
        timestamp=datetime(2024, 6, 1, tzinfo=timezone.utc),
        type=TransactionType.STAKING_REWARD,
        legs=[
            Leg(direction=Direction.IN,
                money=Money(amount="0.1", asset="ETH"),
                fiat_value=Money(amount="350", asset="USD",
                                 asset_class=AssetClass.FIAT)),
        ],
    )


def test_generic_csv_round_trip():
    art = get_integration("generic_csv").export([_sample_tx()], ExportFormat.CSV)
    text = art.payload.decode()
    assert "tx_id,client_id,source" in text
    assert "ETH" in text


def test_kryptos_envelope_shape():
    art = get_integration("kryptos").export([_sample_tx()], ExportFormat.KRYPTOS)
    body = json.loads(art.payload)
    assert body["version"] == "v1"
    assert len(body["transactions"]) == 1
    assert body["transactions"][0]["movements"][0]["asset"] == "ETH"


def test_journal_entries_recognize_income():
    art = get_integration("journal_entries").export(
        [_sample_tx()], ExportFormat.JOURNAL_ENTRIES)
    body = json.loads(art.payload)
    lines = body[0]["lines"]
    accounts = {l["account"] for l in lines}
    assert any("Staking Income" in a for a in accounts)
    assert any("Digital Assets" in a for a in accounts)
