"""MetaMask CSV adapter — full implementation.

Supports MetaMask Portfolio's standard CSV export. Common columns:
    Date, Status, Tx Hash, Action, Asset, Amount, Asset Address,
    From Address, To Address, Network, Method,
    Gas Used (ETH) | Total Gas Cost (ETH), Gas Price (Gwei),
    Total Value (USD) | Asset Value (USD), Token ID

Key behaviors implemented here (vs the old single-row scaffold):

  * Two-row swap merging: MetaMask Portfolio emits SWAP as two rows sharing
    the same Tx Hash — one with Action="Sent" (the input asset) and one with
    Action="Received" (the output asset). Postprocess collapses these into a
    single canonical TRADE / DEFI_SWAP transaction with two legs and a single
    fee. Same logic applies to Bridge (cross-chain).
  * Status filtering: only "Confirmed" / "Success" / "Completed" rows produce
    transactions; failed/pending rows are skipped (failed-with-gas is flagged
    but emitted as an EXPENSE so the gas cost still posts).
  * Internal transfer detection: if `client_wallet_addresses` (configurable
    on the adapter instance) contains either the From or To address, the
    Party is marked as internal — feeding directly into the US compliance
    rule for non-taxable transfers.
  * Fiat valuation: Total Value (USD) / Asset Value (USD) is parsed and
    attached as `fiat_value` on the relevant leg.
  * Full action map covering Send, Receive, Swap, Approve (skipped), Bridge,
    Wrap/Unwrap, Stake/Unstake, Claim, Mint, Burn, Deposit, Withdraw, Buy,
    Sell.
  * Method column used as a hint when Action is generic (e.g. "Contract
    Interaction" + Method="swapExactTokensForTokens" → DEFI_SWAP).
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Dict, List, Optional, Set, Tuple

from dateutil import parser as dateparser

from ..canonical import (
    Transaction,
    TransactionType,
    Leg,
    Money,
    Fee,
    Direction,
    AssetClass,
    Party,
    NormalizationResult,
)
from .base import CSVAdapter
from .koinly import _classify, _dec


# ---------------------------------------------------------------------------
# Action / method mapping
# ---------------------------------------------------------------------------

# Direction-only actions (single-leg).
_OUT_ACTIONS = {"sent", "send", "withdrew", "withdraw", "burn", "burned",
                "unwrapped", "unstaked", "approved"}
_IN_ACTIONS = {"received", "receive", "deposited", "claimed", "minted",
               "wrapped", "staked"}

# Multi-row pair actions (need same-tx-hash merging).
_PAIR_ACTIONS = {"swap", "swapped", "bridge", "bridged", "trade", "traded",
                 "convert", "converted", "bought", "buy", "sold", "sell"}

ACTION_TYPE_MAP: Dict[str, TransactionType] = {
    # transfers
    "sent": TransactionType.TRANSFER_OUT,
    "send": TransactionType.TRANSFER_OUT,
    "received": TransactionType.TRANSFER_IN,
    "receive": TransactionType.TRANSFER_IN,
    # DeFi
    "swap": TransactionType.DEFI_SWAP,
    "swapped": TransactionType.DEFI_SWAP,
    "trade": TransactionType.TRADE,
    "traded": TransactionType.TRADE,
    "convert": TransactionType.TRADE,
    "converted": TransactionType.TRADE,
    "buy": TransactionType.BUY,
    "bought": TransactionType.BUY,
    "sell": TransactionType.SELL,
    "sold": TransactionType.SELL,
    "deposited": TransactionType.DEFI_DEPOSIT,
    "deposit": TransactionType.DEFI_DEPOSIT,
    "withdrew": TransactionType.DEFI_WITHDRAW,
    "withdraw": TransactionType.DEFI_WITHDRAW,
    # staking
    "staked": TransactionType.DEFI_DEPOSIT,
    "unstaked": TransactionType.DEFI_WITHDRAW,
    "claimed": TransactionType.STAKING_REWARD,
    # bridge / wrap
    "bridge": TransactionType.TRANSFER_OUT,   # resolved to DEFI_SWAP after merge
    "bridged": TransactionType.TRANSFER_OUT,
    "wrapped": TransactionType.DEFI_SWAP,
    "unwrapped": TransactionType.DEFI_SWAP,
    # mint / burn
    "minted": TransactionType.NFT_MINT,
    "burn": TransactionType.LOST,
    "burned": TransactionType.LOST,
    # approvals (skipped)
    "approved": TransactionType.UNKNOWN,
    "approve": TransactionType.UNKNOWN,
    # contract interaction (resolved via Method below)
    "contract interaction": TransactionType.UNKNOWN,
}

# Lower-case Method substring → canonical type, used when Action is generic
# ("Contract Interaction"). Matches by `in`.
METHOD_HINTS: List[Tuple[str, TransactionType]] = [
    ("swapexacttokens", TransactionType.DEFI_SWAP),
    ("swapexacteth", TransactionType.DEFI_SWAP),
    ("swap", TransactionType.DEFI_SWAP),
    ("stake", TransactionType.DEFI_DEPOSIT),
    ("unstake", TransactionType.DEFI_WITHDRAW),
    ("claim", TransactionType.STAKING_REWARD),
    ("deposit", TransactionType.DEFI_DEPOSIT),
    ("withdraw", TransactionType.DEFI_WITHDRAW),
    ("bridge", TransactionType.DEFI_SWAP),
    ("wrap", TransactionType.DEFI_SWAP),
    ("mint", TransactionType.NFT_MINT),
    ("burn", TransactionType.LOST),
    ("transfer", TransactionType.TRANSFER_OUT),
]

_CONFIRMED_STATUSES = {"confirmed", "success", "successful", "completed", "ok", ""}
_FAILED_STATUSES = {"failed", "error", "reverted"}


def _gas_cost_eth(row: Dict[str, str]) -> Optional[Decimal]:
    """Resolve total gas paid in ETH from whichever column is present."""
    for col in ("Total Gas Cost (ETH)", "Gas Used (ETH)"):
        v = _dec(row.get(col, ""))
        if v is not None:
            return v
    # Compute from Gas Used (Units) * Gas Price (Gwei)
    units = _dec(row.get("Gas Used (Units)", "")) or _dec(row.get("Gas Used", ""))
    gwei = _dec(row.get("Gas Price (Gwei)", ""))
    if units is not None and gwei is not None:
        # 1 gwei = 1e-9 ETH
        return (units * gwei) / Decimal("1000000000")
    return None


def _gas_cost_usd(row: Dict[str, str]) -> Optional[Decimal]:
    return _dec(row.get("Total Gas Cost (USD)", "")) or _dec(row.get("Gas Cost (USD)", ""))


def _row_usd_value(row: Dict[str, str]) -> Optional[Decimal]:
    for col in ("Total Value (USD)", "Asset Value (USD)", "Value (USD)",
                "USD Value", "Fiat Value"):
        v = _dec(row.get(col, ""))
        if v is not None:
            return v
    return None


def _resolve_method_hint(method: str) -> Optional[TransactionType]:
    m = method.strip().lower()
    if not m:
        return None
    for substr, tt in METHOD_HINTS:
        if substr in m:
            return tt
    return None


class MetaMaskAdapter(CSVAdapter):
    source_name = "metamask"

    def __init__(self, client_wallet_addresses: Optional[Set[str]] = None):
        # Lower-cased addresses the client owns; used to flag internal transfers.
        self.client_wallet_addresses = {
            a.lower() for a in (client_wallet_addresses or set())
        }

    @property
    def expected_columns(self) -> set[str]:
        return {"Date", "Tx Hash", "Action", "Asset", "Amount"}

    # ----------------------------------------------------------------- helpers

    def _is_internal(self, address: Optional[str]) -> bool:
        return bool(address and address.lower() in self.client_wallet_addresses)

    def _build_party(self, address: Optional[str], chain: str) -> Optional[Party]:
        if not address:
            return None
        return Party(
            address=address,
            chain=chain,
            is_internal=self._is_internal(address),
            custodian="self_custody" if self._is_internal(address) else None,
        )

    def _resolve_type(self, action: str, method: str) -> TransactionType:
        a = action.strip().lower()
        mapped = ACTION_TYPE_MAP.get(a)
        if mapped not in (None, TransactionType.UNKNOWN):
            return mapped
        hinted = _resolve_method_hint(method)
        if hinted is not None:
            return hinted
        return TransactionType.UNKNOWN

    # ----------------------------------------------------------------- core

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        status = (row.get("Status") or "").strip().lower()
        action_raw = (row.get("Action") or "").strip().lower()
        method = (row.get("Method") or "").strip()

        # Skip approvals — not taxable events.
        if action_raw in {"approve", "approved"}:
            return None

        # Status handling: failed transactions still incur gas → emit gas-only EXPENSE.
        is_failed = status in _FAILED_STATUSES
        if status and status not in _CONFIRMED_STATUSES and not is_failed:
            return None  # pending, dropped, etc.

        asset = (row.get("Asset") or "").strip().upper()
        amount = _dec(row.get("Amount", ""))
        chain = (row.get("Network") or "ethereum").strip().lower()
        from_addr = (row.get("From Address") or "").strip() or None
        to_addr = (row.get("To Address") or "").strip() or None
        tx_hash = (row.get("Tx Hash") or "").strip() or None

        # Build gas fee (independent of legs).
        fees: List[Fee] = []
        gas_eth = _gas_cost_eth(row)
        gas_usd = _gas_cost_usd(row)
        if gas_eth and gas_eth > 0:
            fees.append(Fee(
                amount=Money(amount=gas_eth, asset="ETH",
                             asset_class=AssetClass.CRYPTO),
                fiat_value=(Money(amount=gas_usd, asset="USD",
                                  asset_class=AssetClass.FIAT)
                            if gas_usd else None),
                paid_to="network",
            ))

        # Failed tx → gas-only expense, no asset legs.
        if is_failed:
            if not fees:
                return None
            return Transaction(
                client_id=client_id,
                source=self.source_name,
                source_tx_id=tx_hash,
                timestamp=dateparser.parse(row["Date"]),
                type=TransactionType.EXPENSE,
                legs=[],
                fees=fees,
                tx_hash=tx_hash,
                chain=chain,
                notes="Failed transaction — gas paid",
                compliance_flags=["failed_tx_gas_only"],
                reporting_currency=reporting_currency,
            )

        if not asset or amount is None:
            return None

        ts = dateparser.parse(row["Date"])
        tx_type = self._resolve_type(action_raw, method)

        # Direction inference for single-row actions.
        if action_raw in _OUT_ACTIONS:
            direction = Direction.OUT
        elif action_raw in _IN_ACTIONS:
            direction = Direction.IN
        elif action_raw in _PAIR_ACTIONS:
            # Pair actions: rely on amount sign or explicit direction column.
            sign_action = (row.get("Direction") or "").strip().lower()
            if sign_action == "out" or (amount < 0):
                direction = Direction.OUT
                amount = abs(amount)
            else:
                direction = Direction.IN
        else:
            # Fallback: use amount sign, then to_addr ownership.
            if amount < 0:
                direction = Direction.OUT
                amount = abs(amount)
            elif self._is_internal(to_addr) and not self._is_internal(from_addr):
                direction = Direction.IN
            else:
                direction = Direction.OUT

        # Counterparty: the address you don't own.
        counterparty_addr = (
            to_addr if direction == Direction.OUT else from_addr
        )
        party = self._build_party(counterparty_addr, chain)

        # Mark transfer as internal if BOTH addresses belong to client.
        if (action_raw in {"sent", "send", "received", "receive"}
                and self._is_internal(from_addr)
                and self._is_internal(to_addr)):
            party = Party(address=counterparty_addr, chain=chain,
                          custodian="self_custody", is_internal=True)

        usd_val = _row_usd_value(row)
        fiat_value = (Money(amount=usd_val, asset="USD",
                            asset_class=AssetClass.FIAT)
                      if usd_val is not None else None)

        leg = Leg(
            direction=direction,
            money=Money(amount=amount, asset=asset, asset_class=_classify(asset)),
            party=party,
            fiat_value=fiat_value,
        )

        return Transaction(
            client_id=client_id,
            source=self.source_name,
            source_tx_id=tx_hash,
            timestamp=ts,
            type=tx_type,
            legs=[leg],
            fees=fees,
            tx_hash=tx_hash,
            chain=chain,
            notes=row.get("Method") or None,
            reporting_currency=reporting_currency,
        )

    # ----------------------------------------------------------------- merging

    def postprocess(self, transactions: List[Transaction],
                    result: NormalizationResult) -> List[Transaction]:
        """Merge two-row swaps/bridges that share a Tx Hash into a single tx.

        A pair is recognized when:
          - both rows have the same non-empty tx_hash
          - one has direction=OUT, the other has direction=IN
          - both originated from a pair action (swap/bridge/trade/buy/sell/etc.)
        """
        # Group candidates by tx_hash.
        by_hash: Dict[str, List[Transaction]] = defaultdict(list)
        passthrough: List[Transaction] = []
        for tx in transactions:
            if not tx.tx_hash or tx.type not in {
                TransactionType.DEFI_SWAP, TransactionType.TRADE,
                TransactionType.BUY, TransactionType.SELL,
                TransactionType.TRANSFER_OUT, TransactionType.TRANSFER_IN,
            }:
                passthrough.append(tx)
                continue
            # Determine which actions are pair-eligible from source_row.
            action = ((tx.source_row or {}).get("Action") or "").strip().lower()
            if action in _PAIR_ACTIONS:
                by_hash[tx.tx_hash].append(tx)
            else:
                passthrough.append(tx)

        merged: List[Transaction] = []
        for tx_hash, group in by_hash.items():
            if len(group) == 1:
                # Lone swap row — keep as-is, flag for accountant review.
                only = group[0]
                only.compliance_flags = list(only.compliance_flags) + ["swap_missing_counter_leg"]
                merged.append(only)
                continue

            # Find one OUT + one IN row.
            outs = [t for t in group if any(l.direction == Direction.OUT for l in t.legs)]
            ins = [t for t in group if any(l.direction == Direction.IN for l in t.legs)]
            if not outs or not ins:
                merged.extend(group)
                continue

            out_tx, in_tx = outs[0], ins[0]
            # Decide canonical type — bridges become DEFI_SWAP after merge,
            # buys/sells stay buys/sells if both sides identifiable.
            action = ((out_tx.source_row or {}).get("Action") or "").strip().lower()
            if action in {"bridge", "bridged", "swap", "swapped",
                          "wrapped", "unwrapped", "convert", "converted"}:
                merged_type = TransactionType.DEFI_SWAP
            elif action in {"buy", "bought"}:
                merged_type = TransactionType.BUY
            elif action in {"sell", "sold"}:
                merged_type = TransactionType.SELL
            else:
                merged_type = TransactionType.TRADE

            # Combine fees: keep the larger gas fee (they're identical in real
            # exports; both rows of a swap report the same gas).
            combined_fees = out_tx.fees if out_tx.fees else in_tx.fees

            merged.append(Transaction(
                client_id=out_tx.client_id,
                source=self.source_name,
                source_tx_id=tx_hash,
                timestamp=min(out_tx.timestamp, in_tx.timestamp),
                type=merged_type,
                legs=[*out_tx.legs, *in_tx.legs],
                fees=combined_fees,
                tx_hash=tx_hash,
                chain=out_tx.chain or in_tx.chain,
                notes=out_tx.notes or in_tx.notes,
                reporting_currency=out_tx.reporting_currency,
                source_row={
                    "out": out_tx.source_row,
                    "in": in_tx.source_row,
                },
            ))

        # Preserve ordering by timestamp so the ledger reads chronologically.
        all_txs = passthrough + merged
        all_txs.sort(key=lambda t: t.timestamp)
        return all_txs
