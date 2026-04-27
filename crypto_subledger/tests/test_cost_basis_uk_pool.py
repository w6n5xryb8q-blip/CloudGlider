"""UK Section 104 pool tests, including HMRC-style worked examples.

References:
  HMRC CG78320 (share pooling)
  HMRC CG13370 (same-day rule)
  HMRC CG78310 (30-day bed-and-breakfast rule)
  HMRC CRYPTO22250 (Section 104 pool for cryptoassets)

These reproduce the structure of HMRC's published examples adapted to crypto.
Numbers chosen for clean arithmetic.
"""
from datetime import datetime, timezone
from decimal import Decimal

from crypto_subledger.canonical import (
    Transaction, Leg, Money, Direction, TransactionType, AssetClass,
)
from crypto_subledger.cost_basis import UKPoolEngine


def _utc(y, m, d, hour=12):
    return datetime(y, m, d, hour, tzinfo=timezone.utc)


def _buy(qty, gbp, at, asset="BTC"):
    return Transaction(
        client_id="acme", source="test",
        timestamp=at, type=TransactionType.BUY,
        legs=[
            Leg(direction=Direction.IN,
                money=Money(amount=str(qty), asset=asset),
                fiat_value=Money(amount=str(gbp), asset="GBP",
                                 asset_class=AssetClass.FIAT)),
            Leg(direction=Direction.OUT,
                money=Money(amount=str(gbp), asset="GBP",
                            asset_class=AssetClass.FIAT)),
        ],
        reporting_currency="GBP",
    )


def _sell(qty, gbp, at, asset="BTC"):
    return Transaction(
        client_id="acme", source="test",
        timestamp=at, type=TransactionType.SELL,
        legs=[
            Leg(direction=Direction.OUT,
                money=Money(amount=str(qty), asset=asset),
                fiat_value=Money(amount=str(gbp), asset="GBP",
                                 asset_class=AssetClass.FIAT)),
            Leg(direction=Direction.IN,
                money=Money(amount=str(gbp), asset="GBP",
                            asset_class=AssetClass.FIAT)),
        ],
        reporting_currency="GBP",
    )


# ---------------------------------------------------------------------------
# Section 104 pool — average cost
# ---------------------------------------------------------------------------

def test_pool_two_acquisitions_then_partial_sale():
    """
    Buy 100 @ £10 = £1000
    Buy 100 @ £20 = £2000
    Pool: 200 @ avg £15
    Sell 50 @ £30 = £1500 proceeds
    Cost basis consumed = 50 * £15 = £750
    Gain = £750
    """
    txs = [
        _buy(100, 1000, _utc(2023, 1, 1)),
        _buy(100, 2000, _utc(2023, 6, 1)),
        _sell(50, 1500, _utc(2024, 1, 1)),
    ]
    d = UKPoolEngine(reporting_currency="GBP").process(txs)
    assert len(d) == 1
    assert d[0].cost_basis == Decimal("750")
    assert d[0].proceeds == Decimal("1500")
    assert d[0].gain_loss == Decimal("750")
    assert d[0].matches[0].rule == "section_104"


def test_pool_full_sale_consumes_all():
    """Selling everything in the pool consumes total cost."""
    txs = [
        _buy(100, 1000, _utc(2023, 1, 1)),
        _buy(100, 3000, _utc(2023, 6, 1)),
        _sell(200, 5000, _utc(2024, 1, 1)),
    ]
    d = UKPoolEngine().process(txs)[0]
    assert d.cost_basis == Decimal("4000")
    assert d.gain_loss == Decimal("1000")


# ---------------------------------------------------------------------------
# Same-day rule
# ---------------------------------------------------------------------------

def test_same_day_rule_takes_precedence_over_pool():
    """
    Pool: bought 100 @ £10 in Jan = £1000
    On 1 Jun: buy 50 @ £30 (= £1500) AND sell 50 @ £35 (= £1750)
    Same-day rule: the sale matches the same-day £1500 acquisition.
    Gain = £1750 - £1500 = £250 (NOT against the £10 pool basis).
    """
    txs = [
        _buy(100, 1000, _utc(2023, 1, 1)),
        _buy(50, 1500, _utc(2024, 6, 1, hour=10)),
        _sell(50, 1750, _utc(2024, 6, 1, hour=15)),
    ]
    d = UKPoolEngine().process(txs)[0]
    assert d.cost_basis == Decimal("1500")
    assert d.gain_loss == Decimal("250")
    assert d.matches[0].rule == "same_day"


def test_same_day_partial_then_pool():
    """Same-day acq covers part of the disposal; rest comes from pool."""
    txs = [
        _buy(100, 1000, _utc(2023, 1, 1)),       # pool @ £10/unit
        _buy(20, 600, _utc(2024, 6, 1, hour=10)),  # same-day @ £30/unit
        _sell(50, 2000, _utc(2024, 6, 1, hour=15)),
    ]
    d = UKPoolEngine().process(txs)[0]
    # 20 from same-day @ £30 = £600
    # 30 from pool @ £10 = £300
    assert d.cost_basis == Decimal("900")
    assert d.gain_loss == Decimal("1100")
    rules = [m.rule for m in d.matches]
    assert "same_day" in rules
    assert "section_104" in rules


# ---------------------------------------------------------------------------
# 30-day bed-and-breakfast rule
# ---------------------------------------------------------------------------

def test_30_day_rule_takes_precedence_over_pool():
    """
    Pool: bought 100 @ £10 in Jan = £1000.
    Sell 50 on 1 Jun for £2000.
    Buy 50 on 15 Jun for £1500. (within 30 days after the sale)
    The disposal matches the 30-day window acquisition, not the pool.
    Gain = £2000 - £1500 = £500.
    """
    txs = [
        _buy(100, 1000, _utc(2023, 1, 1)),
        _sell(50, 2000, _utc(2024, 6, 1)),
        _buy(50, 1500, _utc(2024, 6, 15)),  # within 30 days
    ]
    d = UKPoolEngine().process(txs)[0]
    assert d.cost_basis == Decimal("1500")
    assert d.gain_loss == Decimal("500")
    assert d.matches[0].rule == "bnb_30day"


def test_acquisition_outside_30_days_does_not_match():
    """A reacquisition 31+ days later goes to the pool, not B&B."""
    txs = [
        _buy(100, 1000, _utc(2023, 1, 1)),
        _sell(50, 2000, _utc(2024, 6, 1)),
        _buy(50, 1500, _utc(2024, 7, 5)),  # 34 days later — outside window
    ]
    d = UKPoolEngine().process(txs)[0]
    # Should match against the original pool @ £10/unit → cost = 50*10 = £500
    assert d.cost_basis == Decimal("500")
    assert d.gain_loss == Decimal("1500")
    assert d.matches[0].rule == "section_104"


def test_30_day_partial_then_pool():
    """30-day acq covers part; rest comes from pool."""
    txs = [
        _buy(100, 1000, _utc(2023, 1, 1)),  # pool @ £10/unit
        _sell(50, 2500, _utc(2024, 6, 1)),
        _buy(20, 800, _utc(2024, 6, 10)),  # 30-day acq @ £40/unit
    ]
    d = UKPoolEngine().process(txs)[0]
    # 20 from B&B @ £40 = £800
    # 30 from pool @ £10 = £300
    assert d.cost_basis == Decimal("1100")
    assert d.gain_loss == Decimal("1400")
    rules = [m.rule for m in d.matches]
    assert "bnb_30day" in rules
    assert "section_104" in rules


# ---------------------------------------------------------------------------
# Combined: same-day + 30-day + pool
# ---------------------------------------------------------------------------

def test_full_priority_order():
    """
    Scenario: large disposal hits all three matching rules in order.
      Pool: 100 @ £10 = £1000
      Sale day acq (same-day): 10 @ £50 = £500
      30-day acq: 10 @ £40 = £400
      Sale: 50 units for £3000
    Match order:
      same-day  10 @ £500 cost
      bnb_30day 10 @ £400 cost
      pool      30 @ £300 cost (avg £10)
    Total cost: £1200; gain = £1800
    """
    txs = [
        _buy(100, 1000, _utc(2023, 1, 1)),
        _buy(10, 500, _utc(2024, 6, 1, hour=10)),
        _sell(50, 3000, _utc(2024, 6, 1, hour=15)),
        _buy(10, 400, _utc(2024, 6, 20)),
    ]
    d = UKPoolEngine().process(txs)[0]
    rules = [m.rule for m in d.matches]
    assert rules == ["same_day", "bnb_30day", "section_104"]
    assert d.cost_basis == Decimal("1200")
    assert d.gain_loss == Decimal("1800")


# ---------------------------------------------------------------------------
# Pool stays correct after partial consumption
# ---------------------------------------------------------------------------

def test_pool_state_after_partial_disposal():
    """Make sure the pool's running cost is correct across multiple sales."""
    txs = [
        _buy(100, 1000, _utc(2023, 1, 1)),
        _buy(100, 3000, _utc(2023, 6, 1)),
        # Pool: 200 @ avg £20, total cost £4000
        _sell(50, 1500, _utc(2024, 1, 1)),
        # After: 150 @ avg £20, total cost £3000
        _sell(50, 1500, _utc(2024, 2, 1)),
        # Both sales should have £1000 cost basis (50 * £20)
    ]
    disposals = UKPoolEngine().process(txs)
    assert len(disposals) == 2
    for d in disposals:
        assert d.cost_basis == Decimal("1000")
        assert d.gain_loss == Decimal("500")


# ---------------------------------------------------------------------------
# Pool with crypto-to-crypto trade
# ---------------------------------------------------------------------------

def test_pool_handles_trade_as_dispose_then_acquire():
    """ETH → USDC trade should dispose ETH from pool and create USDC pool entry."""
    txs = [
        _buy(10, 30000, _utc(2023, 1, 1), asset="ETH"),
        # Trade 5 ETH for 15000 USDC
        Transaction(
            client_id="acme", source="test",
            timestamp=_utc(2024, 1, 1),
            type=TransactionType.TRADE,
            legs=[
                Leg(direction=Direction.OUT,
                    money=Money(amount="5", asset="ETH"),
                    fiat_value=Money(amount="15000", asset="GBP",
                                     asset_class=AssetClass.FIAT)),
                Leg(direction=Direction.IN,
                    money=Money(amount="15000", asset="USDC",
                                asset_class=AssetClass.STABLECOIN),
                    fiat_value=Money(amount="15000", asset="GBP",
                                     asset_class=AssetClass.FIAT)),
            ],
            reporting_currency="GBP",
        ),
    ]
    d = UKPoolEngine().process(txs)
    assert len(d) == 1  # ETH disposal only (USDC is just an acquisition)
    eth = d[0]
    assert eth.asset == "ETH"
    assert eth.cost_basis == Decimal("15000")  # 5 * £3000 avg
    assert eth.gain_loss == Decimal("0")
