from decimal import Decimal

import pytest

from crypto_subledger.adapters.binance import BinanceAdapter
from crypto_subledger.canonical import (
    TransactionType, Direction, AssetClass,
)


HEADER = "User_ID,UTC_Time,Account,Operation,Coin,Change,Remark\n"


def _row(time="2024-01-01 12:00:00", account="Spot",
         op="Buy", coin="BTC", change="0.001", remark=""):
    return f"12345,{time},{account},{op},{coin},{change},{remark}\n"


def _csv(*rows):
    return (HEADER + "".join(rows)).encode()


def _parse(csv_bytes, *, allow_skipped=False):
    result = BinanceAdapter().parse(csv_bytes, client_id="acme")
    if not allow_skipped:
        assert result.skipped_rows == 0, f"unexpected skips: {result.warnings}"
    return result


# ---------------------------------------------------------------------------
# Multi-row trade merging — the headline behavior
# ---------------------------------------------------------------------------

def test_spot_buy_merges_three_rows_into_one_buy():
    """A Binance spot buy is 3 rows: -USDT, +BTC, -BNB fee."""
    csv = _csv(
        _row(op="Buy", coin="USDT", change="-100"),
        _row(op="Buy", coin="BTC",  change="0.0024"),
        _row(op="Fee", coin="BNB",  change="-0.001"),
    )
    r = _parse(csv)
    assert len(r.transactions) == 1
    tx = r.transactions[0]
    assert tx.type == TransactionType.BUY
    assert tx.amount_out("USDT") == Decimal("100")
    assert tx.amount_in("BTC") == Decimal("0.0024")
    assert len(tx.fees) == 1
    assert tx.fees[0].amount.asset == "BNB"
    assert tx.fees[0].amount.amount == Decimal("0.001")


def test_spot_sell_merges_into_sell():
    csv = _csv(
        _row(op="Sell", coin="ETH",  change="-1"),
        _row(op="Sell", coin="USDT", change="3000"),
        _row(op="Fee",  coin="USDT", change="-3"),
    )
    r = _parse(csv)
    assert len(r.transactions) == 1
    tx = r.transactions[0]
    assert tx.type == TransactionType.SELL
    assert tx.amount_out("ETH") == Decimal("1")
    assert tx.amount_in("USDT") == Decimal("3000")
    assert tx.fees[0].amount.asset == "USDT"


def test_crypto_to_crypto_trade():
    csv = _csv(
        _row(op="Buy", coin="ETH", change="-0.5"),
        _row(op="Buy", coin="SOL", change="20"),
        _row(op="Fee", coin="BNB", change="-0.0005"),
    )
    r = _parse(csv)
    tx = r.transactions[0]
    assert tx.type == TransactionType.TRADE
    assert tx.amount_out("ETH") == Decimal("0.5")
    assert tx.amount_in("SOL") == Decimal("20")


def test_convert_is_trade_even_when_one_side_fiat():
    csv = _csv(
        _row(op="Convert", coin="USDT", change="-100"),
        _row(op="Convert", coin="BTC",  change="0.0024"),
    )
    tx = _parse(csv).transactions[0]
    assert tx.type == TransactionType.TRADE


def test_small_assets_exchange_bnb_groups():
    """BNB dust conversion: many small OUTs + one consolidated BNB IN."""
    csv = _csv(
        _row(op="Small Assets Exchange BNB", coin="ALPHA", change="-0.5",
             time="2024-02-01 09:00:00"),
        _row(op="Small Assets Exchange BNB", coin="BNB", change="0.001",
             time="2024-02-01 09:00:00"),
    )
    r = _parse(csv)
    assert len(r.transactions) == 1
    assert r.transactions[0].type == TransactionType.TRADE


def test_two_separate_trades_at_different_timestamps_dont_merge():
    csv = _csv(
        _row(op="Buy", coin="USDT", change="-100",
             time="2024-01-01 12:00:00"),
        _row(op="Buy", coin="BTC", change="0.0024",
             time="2024-01-01 12:00:00"),
        _row(op="Buy", coin="USDT", change="-200",
             time="2024-01-02 12:00:00"),
        _row(op="Buy", coin="ETH", change="0.07",
             time="2024-01-02 12:00:00"),
    )
    r = _parse(csv)
    assert len(r.transactions) == 2
    assert r.transactions[0].amount_in("BTC") == Decimal("0.0024")
    assert r.transactions[1].amount_in("ETH") == Decimal("0.07")


def test_same_timestamp_different_accounts_dont_merge():
    csv = _csv(
        _row(op="Buy", coin="USDT", change="-100", account="Spot"),
        _row(op="Buy", coin="BTC", change="0.0024", account="Spot"),
        _row(op="Margin Trade", coin="USDT", change="-50",
             account="Margin"),
        _row(op="Margin Trade", coin="ETH", change="0.015",
             account="Margin"),
    )
    r = _parse(csv)
    assert len(r.transactions) == 2


def test_incomplete_trade_pair_flagged():
    """If only the OUT side appears (broken export), keep it but flag it."""
    csv = _csv(_row(op="Buy", coin="USDT", change="-100"))
    r = _parse(csv)
    assert len(r.transactions) == 1
    assert "binance_incomplete_trade_pair" in r.transactions[0].compliance_flags


def test_orphan_fee_row_emitted_as_fee_with_flag():
    csv = _csv(_row(op="Fee", coin="BNB", change="-0.001"))
    r = _parse(csv)
    assert len(r.transactions) == 1
    assert r.transactions[0].type == TransactionType.FEE
    assert "binance_orphan_fee_row" in r.transactions[0].compliance_flags


# ---------------------------------------------------------------------------
# Single-row income operations
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("op,expected", [
    ("Staking Rewards", TransactionType.STAKING_REWARD),
    ("POS Savings Interest", TransactionType.STAKING_REWARD),
    ("Savings Interest", TransactionType.INTEREST),
    ("Simple Earn Flexible Interest", TransactionType.INTEREST),
    ("Simple Earn Locked Rewards", TransactionType.STAKING_REWARD),
    ("ETH 2.0 Staking Rewards", TransactionType.STAKING_REWARD),
    ("BNB Vault Rewards", TransactionType.STAKING_REWARD),
    ("Launchpool Interest", TransactionType.STAKING_REWARD),
    ("Distribution", TransactionType.AIRDROP),
    ("Airdrop Assets", TransactionType.AIRDROP),
    ("Cashback Voucher", TransactionType.INCOME),
    ("Card Cashback", TransactionType.INCOME),
    ("Commission Rebate", TransactionType.INCOME),
    ("Referral Kickback", TransactionType.INCOME),
    ("Mining Reward", TransactionType.MINING_REWARD),
    ("Mission Reward Distribution", TransactionType.INCOME),
])
def test_income_operations(op, expected):
    csv = _csv(_row(op=op, coin="USDT", change="0.5"))
    r = _parse(csv)
    assert r.transactions[0].type == expected
    assert r.transactions[0].amount_in("USDT") == Decimal("0.5")


# ---------------------------------------------------------------------------
# DeFi-like ops (subscribe / redeem)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("op,expected,sign", [
    ("Simple Earn Flexible Subscription", TransactionType.DEFI_DEPOSIT, "-"),
    ("Simple Earn Flexible Redemption", TransactionType.DEFI_WITHDRAW, "+"),
    ("Simple Earn Locked Subscription", TransactionType.DEFI_DEPOSIT, "-"),
    ("Simple Earn Locked Redemption", TransactionType.DEFI_WITHDRAW, "+"),
    ("Staking Purchase", TransactionType.DEFI_DEPOSIT, "-"),
    ("Staking Redemption", TransactionType.DEFI_WITHDRAW, "+"),
    ("ETH 2.0 Staking", TransactionType.DEFI_DEPOSIT, "-"),
    ("Liquid Swap Add", TransactionType.DEFI_DEPOSIT, "-"),
    ("Liquid Swap Remove", TransactionType.DEFI_WITHDRAW, "+"),
])
def test_defi_subscribe_redeem(op, expected, sign):
    change = f"{sign}1.0"
    csv = _csv(_row(op=op, coin="USDT", change=change))
    r = _parse(csv)
    assert r.transactions[0].type == expected


# ---------------------------------------------------------------------------
# Margin / lending
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("op,expected", [
    ("Margin Loan", TransactionType.BORROW),
    ("Isolated Margin Loan", TransactionType.BORROW),
    ("Margin Repayment", TransactionType.REPAY),
    ("Isolated Margin Repayment", TransactionType.REPAY),
    ("Margin Liquidation", TransactionType.LIQUIDATION),
    ("Isolated Margin Liquidation", TransactionType.LIQUIDATION),
])
def test_margin_operations(op, expected):
    csv = _csv(_row(op=op, coin="USDT", change="100", account="Margin"))
    r = _parse(csv)
    assert r.transactions[0].type == expected


# ---------------------------------------------------------------------------
# Transfers / deposits / withdrawals
# ---------------------------------------------------------------------------

def test_deposit():
    csv = _csv(_row(op="Deposit", coin="BTC", change="0.5",
                    remark="successful"))
    r = _parse(csv)
    tx = r.transactions[0]
    assert tx.type == TransactionType.DEPOSIT
    assert tx.notes == "successful"
    assert tx.amount_in("BTC") == Decimal("0.5")


def test_withdraw():
    csv = _csv(_row(op="Withdraw", coin="ETH", change="-1.5"))
    tx = _parse(csv).transactions[0]
    assert tx.type == TransactionType.WITHDRAWAL
    assert tx.amount_out("ETH") == Decimal("1.5")


def test_fiat_deposit_classified_as_fiat_asset_class():
    csv = _csv(_row(op="Fiat Deposit", coin="USD", change="1000"))
    tx = _parse(csv).transactions[0]
    assert tx.type == TransactionType.DEPOSIT
    assert tx.legs[0].money.asset_class == AssetClass.FIAT


# ---------------------------------------------------------------------------
# Internal wallet shuffles
# ---------------------------------------------------------------------------

def test_main_to_funding_wallet_flagged_as_internal():
    csv = _csv(
        _row(op="Transfer Between Main and Funding Wallet",
             coin="USDT", change="-50"),
        _row(op="Transfer Between Main and Funding Wallet",
             coin="USDT", change="50",
             time="2024-01-01 12:00:01"),  # different sec, doesn't matter
    )
    r = _parse(csv)
    assert len(r.transactions) == 2
    for tx in r.transactions:
        assert "binance_internal_wallet_shuffle" in tx.compliance_flags


# ---------------------------------------------------------------------------
# Unknown op
# ---------------------------------------------------------------------------

def test_unknown_operation_kept_with_unknown_type():
    csv = _csv(_row(op="Mystery New Op", coin="DOGE", change="100"))
    r = _parse(csv)
    assert r.transactions[0].type == TransactionType.UNKNOWN
    assert r.transactions[0].amount_in("DOGE") == Decimal("100")


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_zero_change_skipped():
    csv = _csv(_row(op="Distribution", coin="USDT", change="0"))
    r = _parse(csv, allow_skipped=True)
    assert len(r.transactions) == 0
    assert r.skipped_rows == 1


def test_missing_coin_skipped():
    csv = _csv(_row(op="Distribution", coin="", change="1"))
    r = _parse(csv, allow_skipped=True)
    assert len(r.transactions) == 0


def test_wrong_schema_raises():
    with pytest.raises(Exception, match="missing required columns"):
        BinanceAdapter().parse(b"foo,bar\n1,2\n", client_id="acme")


def test_chronological_order_preserved_across_merge():
    csv = _csv(
        _row(time="2024-01-03 10:00:00", op="Distribution",
             coin="USDT", change="5"),
        _row(time="2024-01-01 12:00:00", op="Buy",
             coin="USDT", change="-100"),
        _row(time="2024-01-01 12:00:00", op="Buy",
             coin="BTC", change="0.0024"),
        _row(time="2024-01-02 09:00:00", op="Staking Rewards",
             coin="ETH", change="0.001"),
    )
    r = _parse(csv)
    types = [t.type for t in r.transactions]
    assert types == [
        TransactionType.BUY,
        TransactionType.STAKING_REWARD,
        TransactionType.AIRDROP,
    ]


def test_no_internal_state_leaks_in_source_row():
    """The internal _is_pair/_is_fee/_account scaffolding shouldn't leak."""
    csv = _csv(
        _row(op="Buy", coin="USDT", change="-100"),
        _row(op="Buy", coin="BTC", change="0.0024"),
    )
    r = _parse(csv)
    sr = r.transactions[0].source_row or {}
    leaked = [k for k in sr if str(k).startswith("_")]
    assert leaked == [], f"internal keys leaked: {leaked}"


# ---------------------------------------------------------------------------
# End-to-end multi-trade scenario
# ---------------------------------------------------------------------------

def test_realistic_export():
    """A small but realistic Binance export: 2 trades + staking + deposit."""
    csv = _csv(
        # Trade 1: buy BTC at noon
        _row(time="2024-03-01 12:00:00", op="Buy", coin="USDT", change="-1000"),
        _row(time="2024-03-01 12:00:00", op="Buy", coin="BTC", change="0.025"),
        _row(time="2024-03-01 12:00:00", op="Fee", coin="BNB", change="-0.002"),
        # Earlier: deposit
        _row(time="2024-02-28 09:00:00", op="Deposit", coin="USDT",
             change="2000"),
        # Staking reward
        _row(time="2024-03-02 00:00:00", op="Staking Rewards",
             coin="ETH", change="0.005"),
        # Trade 2: sell some BTC
        _row(time="2024-03-05 14:30:00", op="Sell", coin="BTC", change="-0.01"),
        _row(time="2024-03-05 14:30:00", op="Sell", coin="USDT", change="500"),
    )
    r = _parse(csv)
    types = [t.type for t in r.transactions]
    assert types == [
        TransactionType.DEPOSIT,
        TransactionType.BUY,
        TransactionType.STAKING_REWARD,
        TransactionType.SELL,
    ]
    buy_tx = r.transactions[1]
    assert buy_tx.amount_in("BTC") == Decimal("0.025")
    assert buy_tx.amount_out("USDT") == Decimal("1000")
    assert buy_tx.fees[0].amount.asset == "BNB"
