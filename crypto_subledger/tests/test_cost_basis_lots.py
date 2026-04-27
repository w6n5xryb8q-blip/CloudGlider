"""FIFO/LIFO/HIFO unit tests."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal

import pytest

from crypto_subledger.canonical import (
    Transaction, Leg, Money, Direction, TransactionType, AssetClass, Party,
)
from crypto_subledger.cost_basis import (
    FIFOEngine, LIFOEngine, HIFOEngine,
)


def _utc(year, month, day):
    return datetime(year, month, day, tzinfo=timezone.utc)


def _buy(asset, qty, fiat, at):
    return Transaction(
        client_id="acme", source="test",
        timestamp=at, type=TransactionType.BUY,
        legs=[
            Leg(direction=Direction.IN,
                money=Money(amount=str(qty), asset=asset),
                fiat_value=Money(amount=str(fiat), asset="USD",
                                 asset_class=AssetClass.FIAT)),
            Leg(direction=Direction.OUT,
                money=Money(amount=str(fiat), asset="USD",
                            asset_class=AssetClass.FIAT)),
        ],
    )


def _sell(asset, qty, fiat, at):
    return Transaction(
        client_id="acme", source="test",
        timestamp=at, type=TransactionType.SELL,
        legs=[
            Leg(direction=Direction.OUT,
                money=Money(amount=str(qty), asset=asset),
                fiat_value=Money(amount=str(fiat), asset="USD",
                                 asset_class=AssetClass.FIAT)),
            Leg(direction=Direction.IN,
                money=Money(amount=str(fiat), asset="USD",
                            asset_class=AssetClass.FIAT)),
        ],
    )


# ---------------------------------------------------------------------------
# FIFO
# ---------------------------------------------------------------------------

def test_fifo_two_lots_partial_sell():
    """Buy 1 BTC @ 10k, buy 1 BTC @ 20k, sell 1 BTC @ 25k → FIFO matches the
    10k lot, gain = 15k."""
    txs = [
        _buy("BTC", 1, 10000, _utc(2023, 1, 1)),
        _buy("BTC", 1, 20000, _utc(2023, 6, 1)),
        _sell("BTC", 1, 25000, _utc(2024, 1, 1)),
    ]
    disposals = FIFOEngine().process(txs)
    assert len(disposals) == 1
    d = disposals[0]
    assert d.cost_basis == Decimal("10000")
    assert d.gain_loss == Decimal("15000")
    assert d.matches[0].rule == "fifo"
    assert d.matches[0].lot.acquired_at == _utc(2023, 1, 1)


def test_fifo_disposal_spans_multiple_lots():
    txs = [
        _buy("BTC", "0.5", 10000, _utc(2023, 1, 1)),
        _buy("BTC", "0.5", 20000, _utc(2023, 6, 1)),
        _sell("BTC", 1, 30000, _utc(2024, 1, 1)),
    ]
    d = FIFOEngine().process(txs)[0]
    assert d.cost_basis == Decimal("30000")  # 10000 + 20000
    assert d.gain_loss == Decimal("0")
    assert len(d.matches) == 2
    assert d.matches[0].lot.acquired_at == _utc(2023, 1, 1)
    assert d.matches[1].lot.acquired_at == _utc(2023, 6, 1)


# ---------------------------------------------------------------------------
# LIFO
# ---------------------------------------------------------------------------

def test_lifo_takes_newest_first():
    txs = [
        _buy("BTC", 1, 10000, _utc(2023, 1, 1)),
        _buy("BTC", 1, 20000, _utc(2023, 6, 1)),
        _sell("BTC", 1, 25000, _utc(2024, 1, 1)),
    ]
    d = LIFOEngine().process(txs)[0]
    assert d.cost_basis == Decimal("20000")
    assert d.gain_loss == Decimal("5000")


# ---------------------------------------------------------------------------
# HIFO
# ---------------------------------------------------------------------------

def test_hifo_takes_most_expensive_first():
    """HIFO minimizes gain by disposing of the highest-cost lot first."""
    txs = [
        _buy("BTC", 1, 10000, _utc(2023, 1, 1)),
        _buy("BTC", 1, 30000, _utc(2023, 3, 1)),  # highest unit cost
        _buy("BTC", 1, 20000, _utc(2023, 6, 1)),
        _sell("BTC", 1, 25000, _utc(2024, 1, 1)),
    ]
    d = HIFOEngine().process(txs)[0]
    assert d.cost_basis == Decimal("30000")
    assert d.gain_loss == Decimal("-5000")  # realized loss
    assert d.matches[0].lot.acquired_at == _utc(2023, 3, 1)


# ---------------------------------------------------------------------------
# Long/short detection on disposals
# ---------------------------------------------------------------------------

def test_long_term_holding_period():
    txs = [
        _buy("ETH", 10, 10000, _utc(2022, 1, 1)),
        _sell("ETH", 5, 7500, _utc(2024, 1, 1)),
    ]
    d = FIFOEngine().process(txs)[0]
    assert d.is_fully_long_term is True


def test_short_term_holding_period():
    txs = [
        _buy("ETH", 10, 10000, _utc(2024, 1, 1)),
        _sell("ETH", 5, 7500, _utc(2024, 6, 1)),
    ]
    d = FIFOEngine().process(txs)[0]
    assert d.is_fully_long_term is False
    assert d.has_long_term_portion is False


def test_split_long_and_short_term_lots():
    """Sell crosses two lots, one long one short."""
    txs = [
        _buy("ETH", 5, 5000, _utc(2022, 1, 1)),   # long-term lot
        _buy("ETH", 5, 8000, _utc(2024, 1, 1)),   # short-term lot
        _sell("ETH", 7, 14000, _utc(2024, 3, 1)),
    ]
    d = FIFOEngine().process(txs)[0]
    assert d.has_long_term_portion is True
    assert d.is_fully_long_term is False


# ---------------------------------------------------------------------------
# Trades — both disposal AND acquisition
# ---------------------------------------------------------------------------

def test_trade_disposes_out_and_acquires_in():
    """ETH→USDC trade: dispose ETH lot, create new USDC lot at FMV."""
    txs = [
        _buy("ETH", 1, 1000, _utc(2024, 1, 1)),
        Transaction(
            client_id="acme", source="test",
            timestamp=_utc(2024, 6, 1),
            type=TransactionType.TRADE,
            legs=[
                Leg(direction=Direction.OUT,
                    money=Money(amount="1", asset="ETH"),
                    fiat_value=Money(amount="3000", asset="USD",
                                     asset_class=AssetClass.FIAT)),
                Leg(direction=Direction.IN,
                    money=Money(amount="3000", asset="USDC",
                                asset_class=AssetClass.STABLECOIN),
                    fiat_value=Money(amount="3000", asset="USD",
                                     asset_class=AssetClass.FIAT)),
            ],
        ),
        # Now sell the USDC for actual USD — should match the trade-acquired lot.
        _sell("USDC", 3000, 3000, _utc(2024, 12, 1)),
    ]
    engine = FIFOEngine()
    disposals = engine.process(txs)
    assert len(disposals) == 2

    eth_disposal = disposals[0]
    assert eth_disposal.asset == "ETH"
    assert eth_disposal.cost_basis == Decimal("1000")
    assert eth_disposal.gain_loss == Decimal("2000")

    usdc_disposal = disposals[1]
    assert usdc_disposal.asset == "USDC"
    assert usdc_disposal.cost_basis == Decimal("3000")
    assert usdc_disposal.gain_loss == Decimal("0")


# ---------------------------------------------------------------------------
# Internal transfers — no-op
# ---------------------------------------------------------------------------

def test_internal_transfer_does_not_consume_lots():
    """Wallet → wallet transfer is a no-op for cost basis."""
    txs = [
        _buy("BTC", 1, 10000, _utc(2024, 1, 1)),
        Transaction(
            client_id="acme", source="metamask",
            timestamp=_utc(2024, 3, 1),
            type=TransactionType.TRANSFER_OUT,
            legs=[
                Leg(direction=Direction.OUT,
                    money=Money(amount="1", asset="BTC"),
                    party=Party(custodian="self_custody", is_internal=True)),
            ],
        ),
        _sell("BTC", 1, 50000, _utc(2024, 12, 1)),
    ]
    d = FIFOEngine().process(txs)
    # Should be exactly one disposal (the sell), not two.
    assert len(d) == 1
    assert d[0].cost_basis == Decimal("10000")


# ---------------------------------------------------------------------------
# Shortfall (sell more than you have)
# ---------------------------------------------------------------------------

def test_shortfall_flagged():
    txs = [
        _buy("BTC", "0.5", 5000, _utc(2024, 1, 1)),
        _sell("BTC", 1, 50000, _utc(2024, 6, 1)),
    ]
    d = FIFOEngine().process(txs)[0]
    assert any("shortfall" in n for n in d.notes)
    assert d.cost_basis == Decimal("5000")  # only the 0.5 we had
    # gain_loss is high because shortfall portion has zero basis
    assert d.gain_loss == Decimal("45000")


# ---------------------------------------------------------------------------
# Income lots — staking creates a basis-bearing lot
# ---------------------------------------------------------------------------

def test_staking_reward_creates_lot_at_fmv():
    txs = [
        Transaction(
            client_id="acme", source="test",
            timestamp=_utc(2024, 1, 1),
            type=TransactionType.STAKING_REWARD,
            legs=[
                Leg(direction=Direction.IN,
                    money=Money(amount="0.1", asset="ETH"),
                    fiat_value=Money(amount="300", asset="USD",
                                     asset_class=AssetClass.FIAT)),
            ],
        ),
        _sell("ETH", "0.1", 500, _utc(2024, 6, 1)),
    ]
    d = FIFOEngine().process(txs)[0]
    assert d.cost_basis == Decimal("300")
    assert d.gain_loss == Decimal("200")
