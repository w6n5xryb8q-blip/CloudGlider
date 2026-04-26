from datetime import datetime, timezone
from decimal import Decimal

from crypto_subledger.canonical import (
    Transaction, Leg, Money, Direction, TransactionType, AssetClass, TaxTreatment, Party,
)
from crypto_subledger.compliance import ComplianceEngine, get_jurisdiction


def _tx(tx_type, legs, **kw):
    return Transaction(
        client_id="acme",
        source=kw.pop("source", "koinly"),
        timestamp=kw.pop("timestamp", datetime(2024, 6, 1, tzinfo=timezone.utc)),
        type=tx_type,
        legs=legs,
        **kw,
    )


def test_staking_reward_is_ordinary_income():
    tx = _tx(TransactionType.STAKING_REWARD, [
        Leg(direction=Direction.IN,
            money=Money(amount="0.1", asset="ETH"),
            fiat_value=Money(amount="350", asset="USD",
                             asset_class=AssetClass.FIAT)),
    ])
    ComplianceEngine(get_jurisdiction("US")).apply([tx])
    assert TaxTreatment.ORDINARY_INCOME in tx.tax_treatments
    assert "missing_fmv_at_receipt" not in tx.compliance_flags


def test_staking_reward_missing_fmv_is_flagged():
    tx = _tx(TransactionType.STAKING_REWARD, [
        Leg(direction=Direction.IN, money=Money(amount="0.1", asset="ETH")),
    ])
    ComplianceEngine(get_jurisdiction("US")).apply([tx])
    assert "missing_fmv_at_receipt" in tx.compliance_flags


def test_sell_long_term_vs_short_term():
    rules = get_jurisdiction("US")
    short_tx = _tx(TransactionType.SELL, [
        Leg(direction=Direction.OUT, money=Money(amount="1", asset="BTC")),
    ])
    long_tx = _tx(TransactionType.SELL, [
        Leg(direction=Direction.OUT, money=Money(amount="1", asset="BTC")),
    ])
    rules.evaluate(short_tx, holding_periods={"BTC": 100})
    rules.evaluate(long_tx, holding_periods={"BTC": 400})

    # evaluate() doesn't mutate; do it manually for the assertion.
    assert rules.evaluate(short_tx, {"BTC": 100}).treatments == [
        TaxTreatment.CAPITAL_GAIN_SHORT
    ]
    assert rules.evaluate(long_tx, {"BTC": 400}).treatments == [
        TaxTreatment.CAPITAL_GAIN_LONG
    ]


def test_internal_transfer_is_non_taxable():
    tx = _tx(TransactionType.TRANSFER_OUT, [
        Leg(direction=Direction.OUT,
            money=Money(amount="1", asset="ETH"),
            party=Party(custodian="self_custody", is_internal=True)),
    ])
    ComplianceEngine(get_jurisdiction("US")).apply([tx])
    assert TaxTreatment.NON_TAXABLE_TRANSFER in tx.tax_treatments


def test_external_transfer_needs_review():
    tx = _tx(TransactionType.TRANSFER_OUT, [
        Leg(direction=Direction.OUT, money=Money(amount="1", asset="ETH")),
    ])
    ComplianceEngine(get_jurisdiction("US")).apply([tx])
    assert TaxTreatment.NEEDS_REVIEW in tx.tax_treatments
    assert "transfer_counterparty_unknown" in tx.compliance_flags


def test_donation_treatment_and_flag():
    tx = _tx(TransactionType.DONATION, [
        Leg(direction=Direction.OUT, money=Money(amount="1", asset="BTC")),
    ])
    ComplianceEngine(get_jurisdiction("US")).apply([tx])
    assert tx.tax_treatments == [TaxTreatment.DONATION_DEDUCTIBLE]
    assert "verify_qualified_charity_and_holding_period" in tx.compliance_flags


def test_lost_or_stolen_is_flagged_post_tcja():
    tx = _tx(TransactionType.LOST, [
        Leg(direction=Direction.OUT, money=Money(amount="1", asset="ETH")),
    ])
    ComplianceEngine(get_jurisdiction("US")).apply([tx])
    assert TaxTreatment.NEEDS_REVIEW in tx.tax_treatments
    assert "post_tcja_casualty_loss_limited" in tx.compliance_flags


def test_2025_coinbase_tx_gets_1099_da_flag():
    tx = _tx(TransactionType.SELL,
             [Leg(direction=Direction.OUT,
                  money=Money(amount="1", asset="BTC"))],
             source="coinbase",
             timestamp=datetime(2025, 3, 1, tzinfo=timezone.utc))
    ComplianceEngine(get_jurisdiction("US")).apply([tx])
    assert "crosscheck_1099_da" in tx.compliance_flags
