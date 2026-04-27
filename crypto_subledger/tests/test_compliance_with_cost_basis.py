"""End-to-end: cost-basis pass + compliance pass together."""
from datetime import datetime, timezone
from decimal import Decimal

from crypto_subledger.canonical import (
    Transaction, Leg, Money, Direction, TransactionType, AssetClass, TaxTreatment,
)
from crypto_subledger.compliance import ComplianceEngine, get_jurisdiction
from crypto_subledger.cost_basis import (
    FIFOEngine, UKPoolEngine, get_engine, available_methods,
)


def _utc(y, m, d):
    return datetime(y, m, d, tzinfo=timezone.utc)


def _buy(asset, qty, fiat, at, fiat_ccy="USD"):
    return Transaction(
        client_id="acme", source="test",
        timestamp=at, type=TransactionType.BUY,
        legs=[
            Leg(direction=Direction.IN,
                money=Money(amount=str(qty), asset=asset),
                fiat_value=Money(amount=str(fiat), asset=fiat_ccy,
                                 asset_class=AssetClass.FIAT)),
            Leg(direction=Direction.OUT,
                money=Money(amount=str(fiat), asset=fiat_ccy,
                            asset_class=AssetClass.FIAT)),
        ],
        reporting_currency=fiat_ccy,
    )


def _sell(asset, qty, fiat, at, fiat_ccy="USD"):
    return Transaction(
        client_id="acme", source="test",
        timestamp=at, type=TransactionType.SELL,
        legs=[
            Leg(direction=Direction.OUT,
                money=Money(amount=str(qty), asset=asset),
                fiat_value=Money(amount=str(fiat), asset=fiat_ccy,
                                 asset_class=AssetClass.FIAT)),
            Leg(direction=Direction.IN,
                money=Money(amount=str(fiat), asset=fiat_ccy,
                            asset_class=AssetClass.FIAT)),
        ],
        reporting_currency=fiat_ccy,
    )


# ---------------------------------------------------------------------------
# US: long/short classification driven by real lot ages
# ---------------------------------------------------------------------------

def test_us_disposal_long_term_via_cost_basis():
    txs = [
        _buy("BTC", 1, 30000, _utc(2022, 1, 1)),
        _sell("BTC", 1, 50000, _utc(2024, 1, 1)),
    ]
    engine = ComplianceEngine(get_jurisdiction("US"), cost_basis=FIFOEngine())
    engine.apply(txs)
    sell_tx = txs[1]
    assert TaxTreatment.CAPITAL_GAIN_LONG in sell_tx.tax_treatments
    assert TaxTreatment.NEEDS_REVIEW not in sell_tx.tax_treatments


def test_us_disposal_short_term_via_cost_basis():
    txs = [
        _buy("ETH", 1, 3000, _utc(2024, 1, 1)),
        _sell("ETH", 1, 4000, _utc(2024, 6, 1)),
    ]
    engine = ComplianceEngine(get_jurisdiction("US"), cost_basis=FIFOEngine())
    engine.apply(txs)
    sell_tx = txs[1]
    assert TaxTreatment.CAPITAL_GAIN_SHORT in sell_tx.tax_treatments


def test_us_disposal_split_long_and_short():
    """Sell crosses two lots — one long-term one short-term."""
    txs = [
        _buy("ETH", 5, 5000, _utc(2022, 1, 1)),
        _buy("ETH", 5, 8000, _utc(2024, 1, 1)),
        _sell("ETH", 7, 14000, _utc(2024, 3, 1)),
    ]
    engine = ComplianceEngine(get_jurisdiction("US"), cost_basis=FIFOEngine())
    engine.apply(txs)
    sell_tx = txs[2]
    assert TaxTreatment.CAPITAL_GAIN_LONG in sell_tx.tax_treatments
    assert TaxTreatment.CAPITAL_GAIN_SHORT in sell_tx.tax_treatments
    assert "split_long_and_short_term_lots" in sell_tx.compliance_flags


def test_us_disposal_shortfall_flagged():
    txs = [
        _buy("BTC", "0.5", 5000, _utc(2024, 1, 1)),
        _sell("BTC", 1, 50000, _utc(2024, 6, 1)),
    ]
    engine = ComplianceEngine(get_jurisdiction("US"), cost_basis=FIFOEngine())
    engine.apply(txs)
    sell_tx = txs[1]
    assert "disposal_shortfall_no_basis" in sell_tx.compliance_flags


def test_us_without_cost_basis_falls_back_to_review():
    """When ComplianceEngine has no cost_basis engine, US disposal still
    flags the holding period as unknown (the old behavior)."""
    txs = [
        _buy("BTC", 1, 30000, _utc(2022, 1, 1)),
        _sell("BTC", 1, 50000, _utc(2024, 1, 1)),
    ]
    ComplianceEngine(get_jurisdiction("US")).apply(txs)
    sell_tx = txs[1]
    assert TaxTreatment.NEEDS_REVIEW in sell_tx.tax_treatments


# ---------------------------------------------------------------------------
# UK: pooled cost basis flows through compliance
# ---------------------------------------------------------------------------

def test_uk_disposal_with_pool_no_longer_needs_review():
    txs = [
        _buy("BTC", 100, 1000, _utc(2023, 1, 1), fiat_ccy="GBP"),
        _buy("BTC", 100, 2000, _utc(2023, 6, 1), fiat_ccy="GBP"),
        _sell("BTC", 50, 1500, _utc(2024, 1, 1), fiat_ccy="GBP"),
    ]
    engine = ComplianceEngine(
        get_jurisdiction("UK"),
        cost_basis=UKPoolEngine(reporting_currency="GBP"),
    )
    engine.apply(txs)
    sell_tx = txs[2]
    assert TaxTreatment.NEEDS_REVIEW not in sell_tx.tax_treatments
    assert TaxTreatment.CAPITAL_GAIN_SHORT in sell_tx.tax_treatments
    # Flag tells the accountant which rule was applied.
    assert "matched:section_104" in sell_tx.compliance_flags
    # Annual exemption reminder still fires.
    assert "subtract_annual_cgt_exemption" in sell_tx.compliance_flags


def test_uk_same_day_rule_flag():
    txs = [
        _buy("BTC", 100, 1000, _utc(2023, 1, 1), fiat_ccy="GBP"),
        _buy("BTC", 50, 1500, _utc(2024, 6, 1), fiat_ccy="GBP"),
        _sell("BTC", 50, 1750, _utc(2024, 6, 1), fiat_ccy="GBP"),
    ]
    engine = ComplianceEngine(
        get_jurisdiction("UK"),
        cost_basis=UKPoolEngine(reporting_currency="GBP"),
    )
    engine.apply(txs)
    sell_tx = txs[2]
    assert "matched:same_day" in sell_tx.compliance_flags


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

def test_registry_lists_all_methods():
    methods = available_methods()
    assert set(methods) >= {"fifo", "lifo", "hifo", "section_104"}


def test_registry_returns_correct_engine():
    eng = get_engine("section_104", reporting_currency="GBP")
    assert eng.method_name == "section_104"
    assert eng.reporting_currency == "GBP"
