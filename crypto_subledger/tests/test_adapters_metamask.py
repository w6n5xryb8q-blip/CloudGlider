from decimal import Decimal

import pytest

from crypto_subledger.adapters.metamask import MetaMaskAdapter
from crypto_subledger.canonical import TransactionType, Direction, AssetClass


HEADER = (
    "Date,Status,Tx Hash,Action,Asset,Amount,Asset Address,"
    "From Address,To Address,Network,Method,"
    "Total Gas Cost (ETH),Total Gas Cost (USD),"
    "Total Value (USD)\n"
)

CLIENT_WALLET = "0xCLIENT0000000000000000000000000000000001"
EXTERNAL_WALLET = "0xEXTERNAL00000000000000000000000000000099"
DEX_ROUTER = "0xDEX1111111111111111111111111111111111111"


def _row(**kw):
    defaults = {
        "Date": "2024-05-01 12:00:00",
        "Status": "Confirmed",
        "Tx Hash": "0xabc",
        "Action": "Sent",
        "Asset": "ETH",
        "Amount": "1",
        "Asset Address": "",
        "From Address": CLIENT_WALLET,
        "To Address": EXTERNAL_WALLET,
        "Network": "ethereum",
        "Method": "",
        "Total Gas Cost (ETH)": "",
        "Total Gas Cost (USD)": "",
        "Total Value (USD)": "",
    }
    defaults.update(kw)
    return ",".join(defaults[k] for k in [
        "Date", "Status", "Tx Hash", "Action", "Asset", "Amount",
        "Asset Address", "From Address", "To Address", "Network", "Method",
        "Total Gas Cost (ETH)", "Total Gas Cost (USD)", "Total Value (USD)",
    ]) + "\n"


def _csv(*rows):
    return (HEADER + "".join(rows)).encode()


def _parse(csv_bytes, *, client_wallets=None, allow_skipped=False):
    adapter = MetaMaskAdapter(client_wallet_addresses=client_wallets or {CLIENT_WALLET})
    result = adapter.parse(csv_bytes, client_id="acme")
    if not allow_skipped:
        assert result.skipped_rows == 0, f"unexpected skips: {result.warnings}"
    return result


# ---------------------------------------------------------------------------
# Single-leg actions
# ---------------------------------------------------------------------------

def test_send_external_is_transfer_out():
    r = _parse(_csv(_row(
        Action="Sent", Amount="0.5", Asset="ETH",
        **{"Total Value (USD)": "1750",
           "Total Gas Cost (ETH)": "0.002",
           "Total Gas Cost (USD)": "7"},
    )))
    tx = r.transactions[0]
    assert tx.type == TransactionType.TRANSFER_OUT
    assert tx.amount_out("ETH") == Decimal("0.5")
    out_leg = next(l for l in tx.legs if l.direction == Direction.OUT)
    assert out_leg.party.address == EXTERNAL_WALLET
    assert out_leg.party.is_internal is False
    assert out_leg.fiat_value.amount == Decimal("1750")
    # Gas fee with USD value
    assert tx.fees[0].amount.asset == "ETH"
    assert tx.fees[0].amount.amount == Decimal("0.002")
    assert tx.fees[0].fiat_value.amount == Decimal("7")


def test_receive_external_is_transfer_in():
    r = _parse(_csv(_row(
        Action="Received", Amount="0.1", Asset="ETH",
        **{"From Address": EXTERNAL_WALLET, "To Address": CLIENT_WALLET,
           "Total Value (USD)": "350"},
    )))
    tx = r.transactions[0]
    assert tx.type == TransactionType.TRANSFER_IN
    in_leg = next(l for l in tx.legs if l.direction == Direction.IN)
    assert in_leg.party.address == EXTERNAL_WALLET
    assert in_leg.party.is_internal is False


def test_internal_transfer_between_two_client_wallets():
    second = "0xCLIENT0000000000000000000000000000000002"
    r = _parse(_csv(_row(
        Action="Sent", Amount="2", Asset="ETH",
        **{"From Address": CLIENT_WALLET, "To Address": second}
    )), client_wallets={CLIENT_WALLET, second})
    tx = r.transactions[0]
    out_leg = next(l for l in tx.legs if l.direction == Direction.OUT)
    assert out_leg.party.is_internal is True
    assert out_leg.party.custodian == "self_custody"


# ---------------------------------------------------------------------------
# Approvals & status filtering
# ---------------------------------------------------------------------------

def test_approve_is_skipped_silently():
    r = _parse(_csv(_row(Action="Approved", Amount="0", Asset="USDC")),
               allow_skipped=True)
    assert len(r.transactions) == 0
    assert r.skipped_rows == 1


def test_pending_status_is_skipped():
    r = _parse(_csv(_row(Status="Pending")), allow_skipped=True)
    assert len(r.transactions) == 0
    assert r.skipped_rows == 1


def test_failed_tx_with_gas_emits_expense():
    r = _parse(_csv(_row(
        Status="Failed",
        Action="Swapped",
        **{"Total Gas Cost (ETH)": "0.005",
           "Total Gas Cost (USD)": "15"},
    )))
    tx = r.transactions[0]
    assert tx.type == TransactionType.EXPENSE
    assert tx.legs == []
    assert tx.fees[0].amount.amount == Decimal("0.005")
    assert "failed_tx_gas_only" in tx.compliance_flags


def test_failed_tx_without_gas_is_dropped():
    r = _parse(_csv(_row(Status="Failed")), allow_skipped=True)
    assert len(r.transactions) == 0


# ---------------------------------------------------------------------------
# Two-row swap merging
# ---------------------------------------------------------------------------

def test_swap_two_rows_merge_into_one_defi_swap():
    csv = _csv(
        _row(
            Action="Swapped", Asset="ETH", Amount="-1",
            **{"From Address": CLIENT_WALLET, "To Address": DEX_ROUTER,
               "Total Gas Cost (ETH)": "0.003",
               "Total Gas Cost (USD)": "10",
               "Total Value (USD)": "3500"},
            **{"Tx Hash": "0xswap"},
        ),
        _row(
            Action="Swapped", Asset="USDC", Amount="3500",
            **{"From Address": DEX_ROUTER, "To Address": CLIENT_WALLET,
               "Total Gas Cost (ETH)": "0.003",
               "Total Gas Cost (USD)": "10",
               "Total Value (USD)": "3500"},
            **{"Tx Hash": "0xswap"},
        ),
    )
    r = _parse(csv)
    assert len(r.transactions) == 1
    tx = r.transactions[0]
    assert tx.type == TransactionType.DEFI_SWAP
    assert tx.amount_out("ETH") == Decimal("1")
    assert tx.amount_in("USDC") == Decimal("3500")
    # gas appears once, not duplicated
    assert len(tx.fees) == 1
    assert tx.fees[0].amount.amount == Decimal("0.003")
    assert tx.tx_hash == "0xswap"


def test_lone_swap_row_is_flagged_for_review():
    """If only one side of a swap is in the file, flag it but emit it."""
    csv = _csv(_row(
        Action="Swapped", Asset="ETH", Amount="-1",
        **{"Tx Hash": "0xlonely",
           "From Address": CLIENT_WALLET, "To Address": DEX_ROUTER},
    ))
    r = _parse(csv)
    assert len(r.transactions) == 1
    assert "swap_missing_counter_leg" in r.transactions[0].compliance_flags


def test_bridge_two_rows_merge_to_defi_swap():
    csv = _csv(
        _row(
            Action="Bridged", Asset="ETH", Amount="-2", Network="ethereum",
            **{"From Address": CLIENT_WALLET, "To Address": "0xBRIDGE",
               "Tx Hash": "0xbridge1"},
        ),
        _row(
            Action="Bridged", Asset="ETH", Amount="2", Network="arbitrum",
            **{"From Address": "0xBRIDGE", "To Address": CLIENT_WALLET,
               "Tx Hash": "0xbridge1"},
        ),
    )
    r = _parse(csv)
    assert len(r.transactions) == 1
    tx = r.transactions[0]
    assert tx.type == TransactionType.DEFI_SWAP
    assert tx.amount_out("ETH") == Decimal("2")
    assert tx.amount_in("ETH") == Decimal("2")


# ---------------------------------------------------------------------------
# Method-driven type resolution
# ---------------------------------------------------------------------------

def test_contract_interaction_with_swap_method_resolves_to_defi_swap():
    """
    Lone 'Contract Interaction' row with no merge-able partner.
    The Method hint resolves it to DEFI_SWAP, but as a lone swap row with
    a tx_hash it still gets the missing-counter-leg flag.
    """
    r = _parse(_csv(_row(
        Action="Contract Interaction",
        Method="swapExactTokensForTokens",
        Asset="USDC", Amount="-100",
        **{"Tx Hash": "0xcontract"},
    )))
    tx = r.transactions[0]
    assert tx.type == TransactionType.DEFI_SWAP


def test_method_stake_resolves_to_defi_deposit():
    r = _parse(_csv(_row(
        Action="Contract Interaction", Method="stake",
        Asset="ETH", Amount="-32", **{"Tx Hash": "0xstake"},
    )))
    assert r.transactions[0].type == TransactionType.DEFI_DEPOSIT


def test_method_claim_resolves_to_staking_reward():
    r = _parse(_csv(_row(
        Action="Claimed", Method="claimRewards",
        Asset="UNI", Amount="50", **{"To Address": CLIENT_WALLET},
    )))
    assert r.transactions[0].type == TransactionType.STAKING_REWARD


# ---------------------------------------------------------------------------
# Gas computation fallback
# ---------------------------------------------------------------------------

def test_gas_computed_from_units_and_gwei():
    # 21000 units * 50 gwei = 1,050,000 gwei = 0.00105 ETH
    csv_bytes = (
        "Date,Status,Tx Hash,Action,Asset,Amount,Network,"
        "Gas Used (Units),Gas Price (Gwei)\n"
        "2024-05-01,Confirmed,0xgas,Sent,ETH,0.5,ethereum,21000,50\n"
    ).encode()
    r = MetaMaskAdapter().parse(csv_bytes, client_id="acme")
    fee = r.transactions[0].fees[0]
    assert fee.amount.amount == Decimal("0.00105")
    assert fee.amount.asset == "ETH"


# ---------------------------------------------------------------------------
# Asset classification
# ---------------------------------------------------------------------------

def test_stablecoin_classified_correctly():
    r = _parse(_csv(_row(Action="Received", Asset="USDC", Amount="1000",
                          **{"From Address": EXTERNAL_WALLET,
                             "To Address": CLIENT_WALLET})))
    leg = r.transactions[0].legs[0]
    assert leg.money.asset_class == AssetClass.STABLECOIN


# ---------------------------------------------------------------------------
# Schema enforcement
# ---------------------------------------------------------------------------

def test_wrong_schema_raises():
    with pytest.raises(Exception, match="missing required columns"):
        MetaMaskAdapter().parse(b"foo,bar\n1,2\n", client_id="acme")


# ---------------------------------------------------------------------------
# Chronological ordering after merge
# ---------------------------------------------------------------------------

def test_merged_swap_keeps_chronological_order():
    csv = _csv(
        _row(Date="2024-05-01 09:00:00", Action="Sent", Asset="ETH",
             Amount="1", **{"Tx Hash": "0xa"}),
        _row(Date="2024-05-01 10:00:00", Action="Swapped", Asset="ETH",
             Amount="-2", **{"Tx Hash": "0xb",
                              "From Address": CLIENT_WALLET,
                              "To Address": DEX_ROUTER}),
        _row(Date="2024-05-01 10:00:00", Action="Swapped", Asset="DAI",
             Amount="6000", **{"Tx Hash": "0xb",
                                "From Address": DEX_ROUTER,
                                "To Address": CLIENT_WALLET}),
        _row(Date="2024-05-01 11:00:00", Action="Received", Asset="ETH",
             Amount="0.1", **{"Tx Hash": "0xc",
                               "From Address": EXTERNAL_WALLET,
                               "To Address": CLIENT_WALLET}),
    )
    r = _parse(csv)
    types = [t.type for t in r.transactions]
    assert types == [
        TransactionType.TRANSFER_OUT,
        TransactionType.DEFI_SWAP,
        TransactionType.TRANSFER_IN,
    ]
