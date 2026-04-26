from datetime import datetime, timezone
from decimal import Decimal

from crypto_subledger.canonical import (
    Transaction, Leg, Money, Direction, TransactionType, AssetClass, Party,
)


def test_money_normalizes_ticker_and_decimal():
    m = Money(amount="0.5", asset="btc")
    assert m.asset == "BTC"
    assert m.amount == Decimal("0.5")


def test_transaction_timestamp_defaults_to_utc():
    naive = datetime(2024, 1, 1, 12, 0, 0)
    tx = Transaction(client_id="c1", source="koinly", timestamp=naive,
                     type=TransactionType.BUY)
    assert tx.timestamp.tzinfo == timezone.utc


def test_amount_in_out():
    tx = Transaction(
        client_id="c1", source="koinly",
        timestamp=datetime.now(timezone.utc),
        type=TransactionType.TRADE,
        legs=[
            Leg(direction=Direction.OUT,
                money=Money(amount="100", asset="USD",
                            asset_class=AssetClass.FIAT)),
            Leg(direction=Direction.IN,
                money=Money(amount="0.002", asset="BTC")),
        ],
    )
    assert tx.amount_in("BTC") == Decimal("0.002")
    assert tx.amount_out("USD") == Decimal("100")


def test_internal_transfer_detection():
    tx = Transaction(
        client_id="c1", source="metamask",
        timestamp=datetime.now(timezone.utc),
        type=TransactionType.TRANSFER_OUT,
        legs=[
            Leg(direction=Direction.OUT,
                money=Money(amount="1", asset="ETH"),
                party=Party(custodian="self_custody", is_internal=True)),
        ],
    )
    assert tx.is_internal_transfer() is True
