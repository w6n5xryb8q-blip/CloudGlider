from decimal import Decimal

import pytest

from crypto_subledger.adapters.cointracker import CoinTrackerAdapter
from crypto_subledger.canonical import (
    TransactionType, Direction, AssetClass,
)


CORE_HEADER = (
    "Date,Received Quantity,Received Currency,"
    "Sent Quantity,Sent Currency,"
    "Fee Amount,Fee Currency,Tag\n"
)

EXTENDED_HEADER = (
    "Date,Received Quantity,Received Currency,"
    "Sent Quantity,Sent Currency,"
    "Fee Amount,Fee Currency,Tag,"
    "USD Subtotal,USD Total,USD Spot Price,Tx Hash,Wallet,Notes\n"
)


def _core_row(**kw):
    defaults = {
        "Date": "2024-06-01 12:00:00",
        "Received Quantity": "",
        "Received Currency": "",
        "Sent Quantity": "",
        "Sent Currency": "",
        "Fee Amount": "",
        "Fee Currency": "",
        "Tag": "",
    }
    defaults.update(kw)
    return ",".join(defaults[k] for k in [
        "Date", "Received Quantity", "Received Currency",
        "Sent Quantity", "Sent Currency",
        "Fee Amount", "Fee Currency", "Tag",
    ]) + "\n"


def _ext_row(**kw):
    defaults = {
        "Date": "2024-06-01 12:00:00",
        "Received Quantity": "",
        "Received Currency": "",
        "Sent Quantity": "",
        "Sent Currency": "",
        "Fee Amount": "",
        "Fee Currency": "",
        "Tag": "",
        "USD Subtotal": "",
        "USD Total": "",
        "USD Spot Price": "",
        "Tx Hash": "",
        "Wallet": "",
        "Notes": "",
    }
    defaults.update(kw)
    return ",".join(defaults[k] for k in [
        "Date", "Received Quantity", "Received Currency",
        "Sent Quantity", "Sent Currency",
        "Fee Amount", "Fee Currency", "Tag",
        "USD Subtotal", "USD Total", "USD Spot Price",
        "Tx Hash", "Wallet", "Notes",
    ]) + "\n"


def _core_csv(*rows):
    return (CORE_HEADER + "".join(rows)).encode()


def _ext_csv(*rows):
    return (EXTENDED_HEADER + "".join(rows)).encode()


def _parse(csv_bytes, *, client_wallets=None, allow_skipped=False):
    adapter = CoinTrackerAdapter(client_wallets=client_wallets)
    result = adapter.parse(csv_bytes, client_id="acme")
    if not allow_skipped:
        assert result.skipped_rows == 0, f"unexpected skips: {result.warnings}"
    return result


# ---------------------------------------------------------------------------
# Core schema smoke
# ---------------------------------------------------------------------------

def test_core_schema_simple_buy():
    """fiat → crypto with no tag is a BUY."""
    r = _parse(_core_csv(_core_row(
        **{"Received Quantity": "0.025", "Received Currency": "BTC",
           "Sent Quantity": "1000", "Sent Currency": "USD",
           "Fee Amount": "5", "Fee Currency": "USD"},
    )))
    tx = r.transactions[0]
    assert tx.type == TransactionType.BUY
    assert tx.amount_in("BTC") == Decimal("0.025")
    assert tx.amount_out("USD") == Decimal("1000")
    assert tx.fees[0].amount.amount == Decimal("5")
    assert tx.fees[0].fiat_value.amount == Decimal("5")


def test_core_schema_sell():
    """crypto → fiat is a SELL."""
    r = _parse(_core_csv(_core_row(
        **{"Received Quantity": "1500", "Received Currency": "USD",
           "Sent Quantity": "0.5", "Sent Currency": "ETH"},
    )))
    assert r.transactions[0].type == TransactionType.SELL


def test_core_schema_crypto_to_crypto_is_trade():
    r = _parse(_core_csv(_core_row(
        **{"Received Quantity": "1000", "Received Currency": "USDC",
           "Sent Quantity": "0.3", "Sent Currency": "ETH"},
    )))
    assert r.transactions[0].type == TransactionType.TRADE


def test_one_sided_inferred_as_transfer():
    r = _parse(_core_csv(
        _core_row(**{"Received Quantity": "1", "Received Currency": "BTC"}),
        _core_row(**{"Sent Quantity": "0.5", "Sent Currency": "ETH"}),
    ))
    types = [t.type for t in r.transactions]
    assert TransactionType.TRANSFER_IN in types
    assert TransactionType.TRANSFER_OUT in types


# ---------------------------------------------------------------------------
# Tag map coverage
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tag,expected", [
    ("staked", TransactionType.STAKING_REWARD),
    ("staking", TransactionType.STAKING_REWARD),
    ("mined", TransactionType.MINING_REWARD),
    ("mining", TransactionType.MINING_REWARD),
    ("airdrop", TransactionType.AIRDROP),
    ("fork", TransactionType.FORK),
    ("interest", TransactionType.INTEREST),
    ("lending", TransactionType.LENDING_INTEREST),
    ("income", TransactionType.INCOME),
    ("payment", TransactionType.INCOME),
    ("gift", TransactionType.GIFT_RECEIVED),
    ("gift_sent", TransactionType.GIFT_SENT),
    ("donation", TransactionType.DONATION),
    ("lost", TransactionType.LOST),
    ("stolen", TransactionType.STOLEN),
])
def test_tag_resolution(tag, expected):
    r = _parse(_core_csv(_core_row(
        Tag=tag,
        **{"Received Quantity": "0.1", "Received Currency": "ETH"},
    )))
    assert r.transactions[0].type == expected


@pytest.mark.parametrize("tag,expected", [
    ("nft_buy", TransactionType.NFT_BUY),
    ("nft_sell", TransactionType.NFT_SELL),
    ("nft_mint", TransactionType.NFT_MINT),
])
def test_nft_tags(tag, expected):
    r = _parse(_core_csv(_core_row(
        Tag=tag,
        **{"Received Quantity": "1", "Received Currency": "NFT",
           "Sent Quantity": "0.05", "Sent Currency": "ETH"},
    )))
    assert r.transactions[0].type == expected


# ---------------------------------------------------------------------------
# Ignored tag
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ignore_tag", ["ignored", "ignore", "spam"])
def test_ignored_tag_skips_row(ignore_tag):
    r = _parse(_core_csv(
        _core_row(Tag=ignore_tag,
                  **{"Received Quantity": "9999", "Received Currency": "SCAM"}),
        _core_row(Tag="airdrop",
                  **{"Received Quantity": "0.1", "Received Currency": "ETH"}),
    ), allow_skipped=True)
    assert len(r.transactions) == 1
    assert r.skipped_rows == 1
    assert r.transactions[0].type == TransactionType.AIRDROP


# ---------------------------------------------------------------------------
# Extended export — fiat valuation
# ---------------------------------------------------------------------------

def test_usd_total_attached_to_buy_crypto_leg():
    r = _parse(_ext_csv(_ext_row(
        **{"Received Quantity": "0.025", "Received Currency": "BTC",
           "Sent Quantity": "1000", "Sent Currency": "USD",
           "USD Total": "1000"},
    )))
    tx = r.transactions[0]
    in_leg = next(l for l in tx.legs if l.direction == Direction.IN)
    assert in_leg.fiat_value.amount == Decimal("1000")
    assert in_leg.fiat_value.asset == "USD"


def test_usd_subtotal_used_when_total_absent():
    r = _parse(_ext_csv(_ext_row(
        **{"Received Quantity": "0.5", "Received Currency": "ETH",
           "Sent Quantity": "1495.99", "Sent Currency": "USD",
           "USD Subtotal": "1500"},
    )))
    in_leg = next(l for l in r.transactions[0].legs if l.direction == Direction.IN)
    assert in_leg.fiat_value.amount == Decimal("1500")


def test_spot_price_computes_when_only_price_given():
    r = _parse(_ext_csv(_ext_row(
        **{"Received Quantity": "2", "Received Currency": "ETH",
           "USD Spot Price": "3000"},
    )))
    in_leg = next(l for l in r.transactions[0].legs if l.direction == Direction.IN)
    assert in_leg.fiat_value.amount == Decimal("6000.00")


def test_sell_attaches_fiat_value_to_crypto_out_leg():
    r = _parse(_ext_csv(_ext_row(
        **{"Received Quantity": "3000", "Received Currency": "USD",
           "Sent Quantity": "1", "Sent Currency": "ETH",
           "USD Total": "3000"},
    )))
    out_leg = next(l for l in r.transactions[0].legs if l.direction == Direction.OUT)
    assert out_leg.fiat_value.amount == Decimal("3000")


# ---------------------------------------------------------------------------
# Internal transfer detection
# ---------------------------------------------------------------------------

def test_internal_wallet_transfer():
    r = _parse(_ext_csv(_ext_row(
        **{"Sent Quantity": "1", "Sent Currency": "ETH",
           "Wallet": "Ledger"},
    )), client_wallets={"Ledger"})
    tx = r.transactions[0]
    out_leg = next(l for l in tx.legs if l.direction == Direction.OUT)
    assert out_leg.party.is_internal is True


def test_external_wallet_transfer():
    r = _parse(_ext_csv(_ext_row(
        **{"Sent Quantity": "1", "Sent Currency": "ETH",
           "Wallet": "Binance"},
    )), client_wallets={"Ledger"})
    tx = r.transactions[0]
    out_leg = next(l for l in tx.legs if l.direction == Direction.OUT)
    assert out_leg.party.is_internal is False
    assert out_leg.party.name == "Binance"


def test_no_wallet_column_works_fine():
    r = _parse(_core_csv(_core_row(
        **{"Sent Quantity": "1", "Sent Currency": "ETH"},
    )), client_wallets={"Ledger"})
    tx = r.transactions[0]
    out_leg = next(l for l in tx.legs if l.direction == Direction.OUT)
    assert out_leg.party is None


# ---------------------------------------------------------------------------
# Tx hash + notes
# ---------------------------------------------------------------------------

def test_tx_hash_propagated():
    r = _parse(_ext_csv(_ext_row(
        **{"Received Quantity": "1", "Received Currency": "ETH",
           "Tx Hash": "0xdeadbeef"},
    )))
    assert r.transactions[0].tx_hash == "0xdeadbeef"
    assert r.transactions[0].source_tx_id == "0xdeadbeef"


def test_notes_propagated():
    r = _parse(_ext_csv(_ext_row(
        **{"Received Quantity": "1", "Received Currency": "ETH",
           "Notes": "test note"},
    )))
    assert r.transactions[0].notes == "test note"


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_quantity_with_commas_parses():
    """CoinTracker quotes large numbers — DictReader respects the quoting,
    then our adapter strips the comma."""
    csv_bytes = (
        CORE_HEADER
        + '2024-06-01 12:00:00,"1,500.50",USD,0.5,ETH,,,\n'
    ).encode()
    r = _parse(csv_bytes)
    assert r.transactions[0].amount_in("USD") == Decimal("1500.50")


def test_stablecoin_classified():
    r = _parse(_core_csv(_core_row(
        **{"Received Quantity": "1000", "Received Currency": "USDC"},
    )))
    leg = r.transactions[0].legs[0]
    assert leg.money.asset_class == AssetClass.STABLECOIN


def test_fiat_classified():
    r = _parse(_core_csv(_core_row(
        **{"Sent Quantity": "100", "Sent Currency": "EUR"},
    )))
    leg = r.transactions[0].legs[0]
    assert leg.money.asset_class == AssetClass.FIAT


def test_empty_row_skipped():
    r = _parse(_core_csv(_core_row()), allow_skipped=True)
    assert len(r.transactions) == 0
    assert r.skipped_rows == 1


def test_wrong_schema_raises():
    with pytest.raises(Exception, match="missing required columns"):
        CoinTrackerAdapter().parse(b"foo,bar\n1,2\n", client_id="acme")
