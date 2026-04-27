"""United States — IRS-aligned rules.

Source guidance (paraphrased, not legal advice):
  * Notice 2014-21: virtual currency is property, not currency.
  * Capital gain treatment for sales/exchanges; >365 days held = long-term.
  * Mining, staking, airdrops, hard-fork receipts: ordinary income at FMV at receipt.
  * Wallet-to-wallet transfers between own accounts: non-taxable.
  * Gifts: not taxable to recipient at receipt; donor uses carryover basis (subject to
    annual gift exclusion limits — flagged for review).
  * Donations to qualified charities: deductible at FMV if held >1yr, else cost basis.
  * Lost/stolen crypto: Tax Cuts and Jobs Act (2017) limits casualty loss deduction
    to federally declared disasters → flag for review, do NOT auto-deduct.
  * 2025+: 1099-DA broker reporting — flag for cross-check.
"""
from __future__ import annotations

from typing import Dict, Optional, TYPE_CHECKING

from ...canonical import Transaction, TransactionType, TaxTreatment, CostBasisMethod, Direction
from ..engine import JurisdictionRules, ComplianceResult

if TYPE_CHECKING:
    from ...cost_basis import Disposal


ORDINARY_INCOME_TYPES = {
    TransactionType.STAKING_REWARD,
    TransactionType.MINING_REWARD,
    TransactionType.AIRDROP,
    TransactionType.FORK,
    TransactionType.INTEREST,
    TransactionType.LENDING_INTEREST,
    TransactionType.INCOME,
}

DISPOSITION_TYPES = {
    TransactionType.SELL,
    TransactionType.TRADE,
    TransactionType.NFT_SELL,
    TransactionType.DEFI_SWAP,
    TransactionType.GIFT_SENT,  # not taxable per se but disposition for tracking
    TransactionType.DONATION,
}

ACQUISITION_TYPES = {
    TransactionType.BUY,
    TransactionType.NFT_BUY,
}

NON_TAXABLE_TRANSFER_TYPES = {
    TransactionType.TRANSFER_IN,
    TransactionType.TRANSFER_OUT,
    TransactionType.DEPOSIT,
    TransactionType.WITHDRAWAL,
}


class USRules(JurisdictionRules):
    country_code = "US"
    display_name = "United States (IRS)"
    default_cost_basis = CostBasisMethod.FIFO
    long_term_threshold_days = 365
    reporting_currency = "USD"

    def evaluate(self, tx: Transaction,
                 holding_periods: Dict[str, int] | None = None,
                 disposal: Optional["Disposal"] = None,
                 ) -> ComplianceResult:
        result = ComplianceResult(transaction_id=tx.id)
        holding_periods = holding_periods or {}

        if tx.type in ORDINARY_INCOME_TYPES:
            result.treatments.append(TaxTreatment.ORDINARY_INCOME)
            # Income recognized at FMV at receipt — flag if missing.
            received = [leg for leg in tx.legs if leg.direction == Direction.IN]
            if not any(leg.fiat_value for leg in received):
                result.flags.append("missing_fmv_at_receipt")

        elif tx.type in DISPOSITION_TYPES:
            # Prefer per-disposal lot info from the cost-basis engine.
            if disposal is not None and disposal.matches:
                # Each matched lot is independently long/short.
                long_qty = sum(
                    (m.quantity for m in disposal.matches
                     if (disposal.disposed_at - m.lot.acquired_at).days
                        > self.long_term_threshold_days),
                    start=type(disposal.quantity)(0),
                )
                short_qty = disposal.quantity - long_qty
                if long_qty > 0 and short_qty > 0:
                    result.treatments.append(TaxTreatment.CAPITAL_GAIN_LONG)
                    result.treatments.append(TaxTreatment.CAPITAL_GAIN_SHORT)
                    result.flags.append("split_long_and_short_term_lots")
                elif long_qty > 0:
                    result.treatments.append(TaxTreatment.CAPITAL_GAIN_LONG)
                else:
                    result.treatments.append(TaxTreatment.CAPITAL_GAIN_SHORT)
                if any("shortfall" in n for n in disposal.notes):
                    result.flags.append("disposal_shortfall_no_basis")
            else:
                # Fall back to coarse holding-period hint. Skip fiat OUT
                # legs — disposing fiat isn't a taxable event.
                from ...canonical.enums import AssetClass
                disposed = [leg for leg in tx.legs
                            if leg.direction == Direction.OUT
                            and leg.money.asset_class != AssetClass.FIAT]
                for leg in disposed:
                    days = holding_periods.get(leg.money.asset)
                    if days is None:
                        result.treatments.append(TaxTreatment.NEEDS_REVIEW)
                        result.flags.append(
                            f"holding_period_unknown:{leg.money.asset}")
                    elif days > self.long_term_threshold_days:
                        result.treatments.append(TaxTreatment.CAPITAL_GAIN_LONG)
                    else:
                        result.treatments.append(TaxTreatment.CAPITAL_GAIN_SHORT)

            if tx.type == TransactionType.GIFT_SENT:
                result.treatments = [TaxTreatment.GIFT]
                result.flags.append("verify_annual_gift_exclusion")
            if tx.type == TransactionType.DONATION:
                result.treatments = [TaxTreatment.DONATION_DEDUCTIBLE]
                result.flags.append("verify_qualified_charity_and_holding_period")

        elif tx.type in ACQUISITION_TYPES:
            # Acquisition itself is not a taxable event — establishes basis.
            pass

        elif tx.type in NON_TAXABLE_TRANSFER_TYPES:
            if tx.is_internal_transfer():
                result.treatments.append(TaxTreatment.NON_TAXABLE_TRANSFER)
            else:
                result.treatments.append(TaxTreatment.NEEDS_REVIEW)
                result.flags.append("transfer_counterparty_unknown")

        elif tx.type in (TransactionType.LOST, TransactionType.STOLEN):
            result.treatments.append(TaxTreatment.NEEDS_REVIEW)
            result.flags.append("post_tcja_casualty_loss_limited")

        elif tx.type == TransactionType.GIFT_RECEIVED:
            # Receipt of gift is non-taxable; basis carries over from donor.
            result.flags.append("carryover_basis_from_donor_required")

        else:
            result.treatments.append(TaxTreatment.NEEDS_REVIEW)
            result.flags.append(f"unhandled_type:{tx.type.value}")

        # 2025+ broker reporting nudge.
        if tx.timestamp.year >= 2025 and tx.source in {"coinbase", "binance"}:
            result.flags.append("crosscheck_1099_da")

        return result
