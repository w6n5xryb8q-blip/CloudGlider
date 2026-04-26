from decimal import Decimal

import pytest

from crypto_subledger.adapters.zenledger import ZenLedgerAdapter
from crypto_subledger.canonical import TransactionType, Direction, AssetClass

ADAPTER = ZenLedgerAdapter()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse(csv_bytes: bytes):
    result = ADAPTER.parse(csv_bytes, client_id="acme")
    assert result.skipped_rows == 0, f"unexpected skips: {result.warnings}"
    return result.transactions


HEADER = (
    "Timestamp,Type,IN Amount,IN Currency,"
    "OUT Amount,OUT Currency,"
    "Fee Amount,Fee Currency,"
    "Exchange,US Equivalent,Txid\n"
)


def _row(**kw):
    defaults = {
        "Timestamp": "2024-01-15 10:00:00",
        "Type": "Trade",
        "IN Amount": "",
        "IN Currency": "",
        "OUT Amount": "",
        "OUT Currency": "",
        "Fee Amount": "",
        "Fee Currency": "",
        "Exchange": "Coinbase",
        "US Equivalent": "",
        "Txid": "",
    }
    defaults.update(kw)
    return ",".join(defaults[k] for k in [
        "Timestamp", "Type", "IN Amount", "IN Currency",
        "OUT Amount", "OUT Currency",
        "Fee Amount", "Fee Currency",
        "Exchange", "US Equivalent", "Txid",
    ]) + "\n"


def _csv(*rows):
    return (HEADER + "".join(rows)).encode()


# ---------------------------------------------------------------------------
# BUY
# ---------------------------------------------------------------------------

def test_buy_crypto_in_fiat_out():
    txs = _parse(_csv(_row(
        Type="Buy",
        **{"IN Amount": "0.5", "IN Currency": "ETH",
           "OUT Amount": "1500", "OUT Currency": "USD",
           "Fee Amount": "2.99", "Fee Currency": "USD",
           "US Equivalent": "1500"},
    )))
    tx = txs[0]
    assert tx.type == TransactionType.BUY
    # crypto in
    assert tx.amount_in("ETH") == Decimal("0.5")
    # fiat_value on the crypto leg
    in_leg = next(l for l in tx.legs if l.direction == Direction.IN)
    assert in_leg.fiat_value is not None
    assert in_leg.fiat_value.amount == Decimal("1500")
    assert in_leg.fiat_value.asset == "USD"
    # fiat out leg preserved
    assert tx.amount_out("USD") == Decimal("1500")
    # fee
    assert tx.fees[0].amount.amount == Decimal("2.99")


def test_buy_without_fiat_leg_uses_us_equivalent():
    txs = _parse(_csv(_row(
        Type="Buy",
        **{"IN Amount": "0.01", "IN Currency": "BTC",
           "OUT Amount": "", "OUT Currency": "",
           "US Equivalent": "400"},
    )))
    in_leg = next(l for l in txs[0].legs if l.direction == Direction.IN)
    assert in_leg.fiat_value.amount == Decimal("400")


# ---------------------------------------------------------------------------
# SELL
# ---------------------------------------------------------------------------

def test_sell_crypto_out_fiat_in():
    txs = _parse(_csv(_row(
        Type="Sell",
        **{"OUT Amount": "1", "OUT Currency": "ETH",
           "IN Amount": "3200", "IN Currency": "USD",
           "US Equivalent": "3200"},
    )))
    tx = txs[0]
    assert tx.type == TransactionType.SELL
    assert tx.amount_out("ETH") == Decimal("1")
    assert tx.amount_in("USD") == Decimal("3200")
    out_leg = next(l for l in tx.legs if l.direction == Direction.OUT)
    assert out_leg.fiat_value.amount == Decimal("3200")


# ---------------------------------------------------------------------------
# TRADE (crypto-to-crypto)
# ---------------------------------------------------------------------------

def test_trade_has_both_crypto_legs():
    txs = _parse(_csv(_row(
        Type="Trade",
        **{"IN Amount": "0.05", "IN Currency": "ETH",
           "OUT Amount": "100", "OUT Currency": "USDC",
           "US Equivalent": "150"},
    )))
    tx = txs[0]
    assert tx.type == TransactionType.TRADE
    assert tx.amount_in("ETH") == Decimal("0.05")
    assert tx.amount_out("USDC") == Decimal("100")


# ---------------------------------------------------------------------------
# STAKING / MINING / AIRDROP / INCOME
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw_type,expected_type", [
    ("Staking", TransactionType.STAKING_REWARD),
    ("Staking Reward", TransactionType.STAKING_REWARD),
    ("Staking Rewards", TransactionType.STAKING_REWARD),
    ("Mining", TransactionType.MINING_REWARD),
    ("Airdrop", TransactionType.AIRDROP),
    ("Fork", TransactionType.FORK),
    ("Interest", TransactionType.INTEREST),
    ("Income", TransactionType.INCOME),
])
def test_income_types(raw_type, expected_type):
    txs = _parse(_csv(_row(
        Type=raw_type,
        **{"IN Amount": "0.1", "IN Currency": "ETH",
           "US Equivalent": "300"},
    )))
    assert txs[0].type == expected_type
    assert txs[0].amount_in("ETH") == Decimal("0.1")
    in_leg = next(l for l in txs[0].legs if l.direction == Direction.IN)
    assert in_leg.fiat_value.amount == Decimal("300")


# ---------------------------------------------------------------------------
# SEND / RECEIVE — internal vs external transfer
# ---------------------------------------------------------------------------

def test_send_internal_transfer():
    txs = _parse(_csv(_row(
        Type="Send",
        **{"OUT Amount": "2", "OUT Currency": "ETH",
           "Exchange": "Self Transfer",
           "US Equivalent": "6000"},
    )))
    tx = txs[0]
    assert tx.type == TransactionType.TRANSFER_OUT
    out_leg = next(l for l in tx.legs if l.direction == Direction.OUT)
    assert out_leg.party is not None
    assert out_leg.party.is_internal is True


def test_receive_external():
    txs = _parse(_csv(_row(
        Type="Receive",
        **{"IN Amount": "0.5", "IN Currency": "BTC",
           "Exchange": "Binance",
           "US Equivalent": "20000"},
    )))
    tx = txs[0]
    assert tx.type == TransactionType.TRANSFER_IN
    in_leg = next(l for l in tx.legs if l.direction == Direction.IN)
    assert in_leg.party.is_internal is False
    assert in_leg.party.name == "Binance"


# ---------------------------------------------------------------------------
# GIFT / DONATION / LOST / STOLEN
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw_type,expected_type", [
    ("Gift Received", TransactionType.GIFT_RECEIVED),
    ("Gift Sent", TransactionType.GIFT_SENT),
    ("Donation", TransactionType.DONATION),
    ("Lost", TransactionType.LOST),
    ("Stolen", TransactionType.STOLEN),
])
def test_gift_donation_lost(raw_type, expected_type):
    txs = _parse(_csv(_row(
        Type=raw_type,
        **{"IN Amount": "1", "IN Currency": "BTC",
           "US Equivalent": "40000"},
    )))
    assert txs[0].type == expected_type


# ---------------------------------------------------------------------------
# DeFi types
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw_type,expected_type", [
    ("DeFi Swap", TransactionType.DEFI_SWAP),
    ("DeFi Deposit", TransactionType.DEFI_DEPOSIT),
    ("DeFi Withdraw", TransactionType.DEFI_WITHDRAW),
    ("DeFi Stake", TransactionType.DEFI_DEPOSIT),
    ("DeFi Unstake", TransactionType.DEFI_WITHDRAW),
    ("DeFi Claim", TransactionType.STAKING_REWARD),
])
def test_defi_types(raw_type, expected_type):
    txs = _parse(_csv(_row(
        Type=raw_type,
        **{"IN Amount": "0.1", "IN Currency": "ETH",
           "US Equivalent": "300"},
    )))
    assert txs[0].type == expected_type


def test_defi_generic_resolves_via_description():
    """When Type='DEFI', sub-type comes from the Description column."""
    row = (
        "2024-01-15 10:00:00,DEFI,0.1,ETH,,,,,Uniswap,300,0xabc\n"
    )
    # Slip 'swap' into description — but our header has no Description col.
    # Verify UNKNOWN fallback when description is absent.
    txs = _parse((HEADER + row).encode())
    assert txs[0].type == TransactionType.UNKNOWN


# ---------------------------------------------------------------------------
# NFT types
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw_type,expected_type", [
    ("NFT Buy", TransactionType.NFT_BUY),
    ("NFT Sell", TransactionType.NFT_SELL),
    ("NFT Mint", TransactionType.NFT_MINT),
])
def test_nft_types(raw_type, expected_type):
    txs = _parse(_csv(_row(
        Type=raw_type,
        **{"IN Amount": "1", "IN Currency": "NFT",
           "OUT Amount": "0.05", "OUT Currency": "ETH"},
    )))
    assert txs[0].type == expected_type


# ---------------------------------------------------------------------------
# Fee handling
# ---------------------------------------------------------------------------

def test_fee_preserves_network_label_for_gas():
    txs = _parse(_csv(_row(
        Type="Send",
        **{"OUT Amount": "1", "OUT Currency": "ETH",
           "Fee Amount": "0.002", "Fee Currency": "ETH",
           "Exchange": ""},
    )))
    assert txs[0].fees[0].amount.asset == "ETH"
    assert txs[0].fees[0].paid_to == "network"


def test_fee_uses_exchange_label():
    txs = _parse(_csv(_row(
        Type="Sell",
        **{"OUT Amount": "1", "OUT Currency": "BTC",
           "IN Amount": "40000", "IN Currency": "USD",
           "Fee Amount": "40", "Fee Currency": "USD",
           "Exchange": "Coinbase"},
    )))
    assert txs[0].fees[0].paid_to == "coinbase"


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_empty_row_is_skipped():
    csv_bytes = (HEADER + _row(
        **{"IN Amount": "", "IN Currency": "",
           "OUT Amount": "", "OUT Currency": ""}
    )).encode()
    result = ADAPTER.parse(csv_bytes, client_id="acme")
    assert result.skipped_rows == 1
    assert len(result.transactions) == 0


def test_wrong_schema_raises():
    with pytest.raises(Exception, match="missing required columns"):
        ADAPTER.parse(b"foo,bar\n1,2\n", client_id="acme")


def test_txid_stored():
    txs = _parse(_csv(_row(
        Type="Receive",
        **{"IN Amount": "1", "IN Currency": "ETH",
           "Txid": "0xdeadbeef"},
    )))
    assert txs[0].tx_hash == "0xdeadbeef"
    assert txs[0].source_tx_id == "0xdeadbeef"


def test_multiple_rows_parsed():
    csv_bytes = _csv(
        _row(Type="Buy",
             **{"IN Amount": "0.1", "IN Currency": "BTC",
                "OUT Amount": "4000", "OUT Currency": "USD",
                "US Equivalent": "4000"}),
        _row(Type="Staking",
             **{"IN Amount": "0.05", "IN Currency": "ETH",
                "US Equivalent": "150"}),
        _row(Type="Sell",
             **{"OUT Amount": "0.1", "OUT Currency": "BTC",
                "IN Amount": "4500", "IN Currency": "USD",
                "US Equivalent": "4500"}),
    )
    txs = _parse(csv_bytes)
    assert len(txs) == 3
    assert txs[0].type == TransactionType.BUY
    assert txs[1].type == TransactionType.STAKING_REWARD
    assert txs[2].type == TransactionType.SELL
