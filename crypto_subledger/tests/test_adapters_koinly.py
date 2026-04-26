from decimal import Decimal

import pytest

from crypto_subledger.adapters.koinly import KoinlyAdapter
from crypto_subledger.canonical import (
    TransactionType, Direction, AssetClass,
)


# ---------------------------------------------------------------------------
# Original smoke tests (preserved)
# ---------------------------------------------------------------------------

KOINLY_CSV = b"""Date,Sent Amount,Sent Currency,Received Amount,Received Currency,Fee Amount,Fee Currency,Net Worth Amount,Net Worth Currency,Label,Description,TxHash
2024-03-15 10:00:00,1000,USD,0.025,BTC,5,USD,1000,USD,,buy on coinbase,0xabc
2024-04-20 09:30:00,,,0.05,ETH,,,150,USD,reward,staking reward,0xdef
2024-05-10 14:00:00,0.5,ETH,,,,,,USD,gift sent,birthday gift,0xghi
"""


def test_koinly_parses_buy_reward_and_gift():
    adapter = KoinlyAdapter()
    result = adapter.parse(KOINLY_CSV, client_id="acme")
    assert result.skipped_rows == 0
    assert len(result.transactions) == 3

    buy, reward, gift = result.transactions

    assert buy.type == TransactionType.TRADE
    assert buy.amount_out("USD") == Decimal("1000")
    assert buy.amount_in("BTC") == Decimal("0.025")
    assert len(buy.fees) == 1
    assert buy.fees[0].amount.amount == Decimal("5")

    assert reward.type == TransactionType.STAKING_REWARD
    assert reward.amount_in("ETH") == Decimal("0.05")

    assert gift.type == TransactionType.GIFT_SENT
    assert gift.amount_out("ETH") == Decimal("0.5")


def test_koinly_rejects_wrong_schema():
    bad = b"foo,bar\n1,2\n"
    with pytest.raises(Exception, match="missing required columns"):
        KoinlyAdapter().parse(bad, client_id="acme")


# ---------------------------------------------------------------------------
# New tests — extended label coverage
# ---------------------------------------------------------------------------

def _csv_with_extra_cols(rows: list[str], extra_cols: list[str] = None) -> bytes:
    base_cols = ["Date", "Sent Amount", "Sent Currency",
                 "Received Amount", "Received Currency",
                 "Fee Amount", "Fee Currency",
                 "Net Worth Amount", "Net Worth Currency",
                 "Label", "Description", "TxHash"]
    if extra_cols:
        base_cols = base_cols + extra_cols
    header = ",".join(base_cols) + "\n"
    return (header + "\n".join(rows) + "\n").encode()


@pytest.mark.parametrize("label,expected", [
    ("airdrop", TransactionType.AIRDROP),
    ("fork", TransactionType.FORK),
    ("interest", TransactionType.INTEREST),
    ("lending", TransactionType.LENDING_INTEREST),
    ("salary", TransactionType.INCOME),
    ("realized gain", TransactionType.INCOME),
    ("donation", TransactionType.DONATION),
    ("lost", TransactionType.LOST),
    ("stolen", TransactionType.STOLEN),
])
def test_extended_income_and_loss_labels(label, expected):
    csv = _csv_with_extra_cols([
        f"2024-06-01,,,1.0,ETH,,,3000,USD,{label},,0x1",
    ])
    txs = KoinlyAdapter().parse(csv, client_id="acme").transactions
    assert txs[0].type == expected


@pytest.mark.parametrize("label,expected", [
    ("liquidity in", TransactionType.DEFI_DEPOSIT),
    ("liquidity out", TransactionType.DEFI_WITHDRAW),
    ("add liquidity", TransactionType.DEFI_DEPOSIT),
    ("remove liquidity", TransactionType.DEFI_WITHDRAW),
    ("loan", TransactionType.BORROW),
    ("loan repayment", TransactionType.REPAY),
    ("borrow", TransactionType.BORROW),
    ("repay", TransactionType.REPAY),
    ("liquidation", TransactionType.LIQUIDATION),
    ("margin trade", TransactionType.TRADE),
    ("margin fee", TransactionType.FEE),
])
def test_defi_labels(label, expected):
    csv = _csv_with_extra_cols([
        f"2024-06-01,1.0,ETH,,,,,3000,USD,{label},,0x2",
    ])
    txs = KoinlyAdapter().parse(csv, client_id="acme").transactions
    assert txs[0].type == expected


@pytest.mark.parametrize("label,expected", [
    ("nft buy", TransactionType.NFT_BUY),
    ("nft sell", TransactionType.NFT_SELL),
    ("nft mint", TransactionType.NFT_MINT),
])
def test_nft_labels(label, expected):
    csv = _csv_with_extra_cols([
        f"2024-06-01,0.05,ETH,1,NFT,,,150,USD,{label},,0x3",
    ])
    txs = KoinlyAdapter().parse(csv, client_id="acme").transactions
    assert txs[0].type == expected


def test_swap_label_maps_to_defi_swap():
    """Previously swap mapped to TRADE; on-chain swaps belong in DEFI_SWAP."""
    csv = _csv_with_extra_cols([
        "2024-06-01,1,ETH,3000,USDC,0.01,ETH,3000,USD,swap,,0x4",
    ])
    txs = KoinlyAdapter().parse(csv, client_id="acme").transactions
    assert txs[0].type == TransactionType.DEFI_SWAP


def test_cost_label_is_expense():
    csv = _csv_with_extra_cols([
        "2024-06-01,10,USD,,,,,,USD,cost,,0x5",
    ])
    txs = KoinlyAdapter().parse(csv, client_id="acme").transactions
    assert txs[0].type == TransactionType.EXPENSE


# ---------------------------------------------------------------------------
# Ignored label
# ---------------------------------------------------------------------------

def test_ignored_label_skips_row():
    csv = _csv_with_extra_cols([
        "2024-06-01,,,1000,SCAM,,,0,USD,ignored,spam airdrop,0x6",
        "2024-06-02,,,0.1,ETH,,,300,USD,reward,real reward,0x7",
    ])
    result = KoinlyAdapter().parse(csv, client_id="acme")
    assert len(result.transactions) == 1
    assert result.skipped_rows == 1
    assert result.transactions[0].type == TransactionType.STAKING_REWARD


# ---------------------------------------------------------------------------
# Internal transfer detection via Sending/Receiving Wallet
# ---------------------------------------------------------------------------

def test_internal_transfer_when_both_wallets_owned():
    csv = _csv_with_extra_cols(
        ["2024-06-01,1.0,ETH,1.0,ETH,,,3000,USD,transfer,,0x8,Ledger,Trezor"],
        extra_cols=["Sending Wallet", "Receiving Wallet"],
    )
    adapter = KoinlyAdapter(client_wallets={"Ledger", "Trezor"})
    tx = adapter.parse(csv, client_id="acme").transactions[0]
    assert tx.type == TransactionType.TRANSFER_OUT
    assert all(leg.party.is_internal for leg in tx.legs)
    assert tx.is_internal_transfer() is True


def test_external_transfer_legs_not_marked_internal():
    csv = _csv_with_extra_cols(
        ["2024-06-01,1.0,ETH,,,,,3000,USD,,,0x9,Ledger,Binance"],
        extra_cols=["Sending Wallet", "Receiving Wallet"],
    )
    adapter = KoinlyAdapter(client_wallets={"Ledger"})  # only Ledger is owned
    tx = adapter.parse(csv, client_id="acme").transactions[0]
    out_leg = next(l for l in tx.legs if l.direction == Direction.OUT)
    assert out_leg.party.name == "Ledger"
    assert out_leg.party.is_internal is True
    # No receiving wallet leg → can't determine internal status overall


def test_no_wallet_columns_does_not_crash():
    """Original Koinly export lacks Sending/Receiving Wallet — must still work."""
    csv = _csv_with_extra_cols([
        "2024-06-01,1.0,ETH,,,,,3000,USD,,,0xa",
    ])
    adapter = KoinlyAdapter(client_wallets={"Ledger"})
    tx = adapter.parse(csv, client_id="acme").transactions[0]
    assert tx is not None


# ---------------------------------------------------------------------------
# Fee fiat valuation
# ---------------------------------------------------------------------------

def test_fee_in_fiat_gets_fiat_value():
    csv = _csv_with_extra_cols([
        "2024-06-01,1.0,BTC,40000,USD,15.99,USD,40000,USD,,sale,0xb",
    ])
    tx = KoinlyAdapter().parse(csv, client_id="acme").transactions[0]
    fee = tx.fees[0]
    assert fee.amount.asset == "USD"
    assert fee.amount.asset_class == AssetClass.FIAT
    assert fee.fiat_value is not None
    assert fee.fiat_value.amount == Decimal("15.99")


def test_fee_worth_column_attaches_to_fee():
    csv = _csv_with_extra_cols(
        ["2024-06-01,1.0,ETH,3000,USDC,0.005,ETH,3000,USD,swap,,0xc,15"],
        extra_cols=["Fee Worth Amount"],
    )
    # Note: Fee Worth Currency defaults to empty → will fall back to None.
    # Use both columns:
    csv = _csv_with_extra_cols(
        ["2024-06-01,1.0,ETH,3000,USDC,0.005,ETH,3000,USD,swap,,0xc,15,USD"],
        extra_cols=["Fee Worth Amount", "Fee Worth Currency"],
    )
    tx = KoinlyAdapter().parse(csv, client_id="acme").transactions[0]
    fee = tx.fees[0]
    assert fee.amount.asset == "ETH"
    assert fee.fiat_value.amount == Decimal("15")
    assert fee.fiat_value.asset == "USD"


def test_crypto_fee_without_worth_has_no_fiat_value():
    csv = _csv_with_extra_cols([
        "2024-06-01,1.0,BTC,40000,USD,0.0001,BTC,40000,USD,,sale,0xd",
    ])
    tx = KoinlyAdapter().parse(csv, client_id="acme").transactions[0]
    fee = tx.fees[0]
    assert fee.amount.asset == "BTC"
    assert fee.fiat_value is None  # no Fee Worth column → unknown FMV


# ---------------------------------------------------------------------------
# Asset classification
# ---------------------------------------------------------------------------

def test_stablecoin_classified():
    csv = _csv_with_extra_cols([
        "2024-06-01,,,1000,USDC,,,1000,USD,,,0xe",
    ])
    tx = KoinlyAdapter().parse(csv, client_id="acme").transactions[0]
    leg = next(l for l in tx.legs if l.direction == Direction.IN)
    assert leg.money.asset_class == AssetClass.STABLECOIN


def test_extended_fiat_tickers():
    csv = _csv_with_extra_cols([
        "2024-06-01,500,SEK,,,,,500,SEK,,,0xf",
    ])
    tx = KoinlyAdapter().parse(csv, client_id="acme").transactions[0]
    leg = next(l for l in tx.legs if l.direction == Direction.OUT)
    assert leg.money.asset_class == AssetClass.FIAT


# ---------------------------------------------------------------------------
# Misc
# ---------------------------------------------------------------------------

def test_source_tx_id_populated_from_txhash():
    csv = _csv_with_extra_cols([
        "2024-06-01,,,1.0,ETH,,,3000,USD,reward,,0xdeadbeef",
    ])
    tx = KoinlyAdapter().parse(csv, client_id="acme").transactions[0]
    assert tx.tx_hash == "0xdeadbeef"
    assert tx.source_tx_id == "0xdeadbeef"


def test_description_with_commas_handled_via_quoting():
    csv = (
        "Date,Sent Amount,Sent Currency,Received Amount,Received Currency,"
        "Fee Amount,Fee Currency,Net Worth Amount,Net Worth Currency,"
        "Label,Description,TxHash\n"
        '2024-06-01,,,1.0,ETH,,,3000,USD,,"big, bold, comma desc",0x10\n'
    ).encode()
    tx = KoinlyAdapter().parse(csv, client_id="acme").transactions[0]
    assert "comma" in tx.notes


def test_empty_row_skipped():
    csv = _csv_with_extra_cols([
        "2024-06-01,,,,,,,,USD,,,0x11",
    ])
    result = KoinlyAdapter().parse(csv, client_id="acme")
    assert len(result.transactions) == 0
    assert result.skipped_rows == 1
