"""UK HMRC Section 104 pooling engine.

HMRC matching order on a disposal (same asset only):

  1. **Same-day rule**: any acquisitions on the same calendar day are
     matched first, FIFO within that day.
  2. **Bed-and-breakfast / 30-day rule**: acquisitions in the 30 days
     *after* the disposal (calendar days, inclusive of day +30 per HMRC
     guidance) are matched next, FIFO.
  3. **Section 104 pool**: the residual quantity is matched against the
     pooled-average-cost lot for that asset.

To support the 30-day rule, this engine uses a two-pass design:

  * Pass 1: walk all transactions in order; record raw acquisition events
    and disposal events without matching.
  * Pass 2: replay events. For each disposal, look ahead in the recorded
    event list for same-day and 30-day acquisitions before falling back
    to the §104 pool.

This means the engine is NOT incremental — you give it the full transaction
list and get back disposals. That mirrors how HMRC computations work in
practice (you compute a tax year at a time, not transaction by transaction).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, Iterable, List, Optional

from ..canonical import Transaction, TransactionType, Direction, AssetClass
from .engine import (
    CostBasisEngine,
    ACQUISITION_TYPES,
    DISPOSAL_TYPES,
    TRADE_TYPES,
)
from .models import Lot, LotMatch, Disposal


@dataclass
class _AcqEvent:
    """A pending acquisition that may be consumed by same-day or 30-day rules
    before being added to the §104 pool."""
    asset: str
    quantity: Decimal
    cost_basis: Decimal
    at: datetime
    source_tx_id: str


@dataclass
class _Section104:
    quantity: Decimal = Decimal("0")
    cost_basis: Decimal = Decimal("0")

    @property
    def average_cost(self) -> Decimal:
        if self.quantity == 0:
            return Decimal("0")
        return self.cost_basis / self.quantity

    def add(self, qty: Decimal, cost: Decimal) -> None:
        self.quantity += qty
        self.cost_basis += cost

    def remove(self, qty: Decimal) -> Decimal:
        """Remove `qty` from the pool at average cost. Returns cost consumed."""
        if self.quantity == 0:
            return Decimal("0")
        avg = self.average_cost
        take = min(qty, self.quantity)
        cost = avg * take
        self.quantity -= take
        self.cost_basis -= cost
        if self.quantity == 0:
            self.cost_basis = Decimal("0")  # avoid float drift
        return cost


class UKPoolEngine(CostBasisEngine):
    method_name = "section_104"

    BNB_DAYS = 30  # 30 calendar days after disposal

    def __init__(self, reporting_currency: str = "GBP"):
        super().__init__(reporting_currency=reporting_currency)
        # asset → §104 pool
        self._pools: Dict[str, _Section104] = defaultdict(_Section104)
        # Pool acquisition timestamp tracker for holding-period hints (UK
        # doesn't use long/short, but we still expose the oldest acquisition
        # for callers that ask).
        self._pool_first_acq: Dict[str, datetime] = {}

    # match_disposal isn't used in the standard incremental path; UKPool
    # uses its own process() override. Provide a no-op implementation to
    # satisfy the abstract base.
    def match_disposal(self, asset, quantity, disposed_at):
        return []

    # ------------------------------------------------------------ public

    def process(self, transactions: Iterable[Transaction]) -> List[Disposal]:
        ordered = sorted(transactions, key=lambda t: t.timestamp)
        # Build the event list. Each acquisition gets a stable _AcqEvent
        # object that the matcher can look up by identity later.
        events: List[tuple] = []
        for tx in ordered:
            if (tx.type in (TransactionType.TRANSFER_IN,
                            TransactionType.TRANSFER_OUT,
                            TransactionType.DEPOSIT,
                            TransactionType.WITHDRAWAL)
                    and tx.is_internal_transfer()):
                continue

            if tx.type in TRADE_TYPES:
                out_leg = next((l for l in tx.legs
                                if l.direction == Direction.OUT), None)
                in_leg = next((l for l in tx.legs
                               if l.direction == Direction.IN), None)
                if out_leg and out_leg.money.asset_class != AssetClass.FIAT:
                    proceeds = (self._fiat_amount(out_leg)
                                or self._fiat_amount(in_leg)
                                or Decimal("0"))
                    events.append(("dis", tx, out_leg, proceeds, None))
                if in_leg and in_leg.money.asset_class != AssetClass.FIAT:
                    basis = (self._fiat_amount(in_leg)
                             or self._fiat_amount(out_leg)
                             or Decimal("0"))
                    acq = _AcqEvent(asset=in_leg.money.asset,
                                    quantity=in_leg.money.amount,
                                    cost_basis=basis,
                                    at=tx.timestamp,
                                    source_tx_id=tx.id)
                    events.append(("acq", tx, in_leg, basis, acq))
                continue

            if tx.type in DISPOSAL_TYPES:
                for leg in tx.legs:
                    if (leg.direction == Direction.OUT
                            and leg.money.asset_class != AssetClass.FIAT):
                        proceeds = self._fiat_amount(leg) or Decimal("0")
                        events.append(("dis", tx, leg, proceeds, None))
                continue

            if tx.type in ACQUISITION_TYPES:
                for leg in tx.legs:
                    if (leg.direction == Direction.IN
                            and leg.money.asset_class != AssetClass.FIAT):
                        basis = self._fiat_amount(leg) or Decimal("0")
                        acq = _AcqEvent(asset=leg.money.asset,
                                        quantity=leg.money.amount,
                                        cost_basis=basis,
                                        at=tx.timestamp,
                                        source_tx_id=tx.id)
                        events.append(("acq", tx, leg, basis, acq))
                continue

        return self._match(events)

    def holding_periods_at(self, when: datetime) -> Dict[str, int]:
        """For UK we expose the oldest pool-acquisition age per asset."""
        return {
            asset: (when - first).days
            for asset, first in self._pool_first_acq.items()
        }

    # ------------------------------------------------------------ internals

    def _match(self, events: List[tuple]) -> List[Disposal]:
        # Build the per-asset index of acquisition events (same _AcqEvent
        # objects referenced by the events list — mutating one mutates both).
        acqs_by_asset: Dict[str, List[_AcqEvent]] = defaultdict(list)
        for ev in events:
            if ev[0] == "acq":
                acqs_by_asset[ev[4].asset].append(ev[4])

        disposals: List[Disposal] = []
        # We process events in order. Acquisitions that haven't yet been
        # matched against a same-day/30-day disposal flow into the §104 pool
        # in chronological order, but only AFTER any later disposal that
        # might pull them in. We handle this by:
        #   - tracking each acq's remaining quantity in acqs_by_asset
        #   - when a disposal arrives, first consume same-day acqs (any
        #     remaining qty regardless of order in the day, FIFO within day),
        #     then consume 30-day-window acqs in time order, then pool.
        #   - acqs that haven't been pulled by any disposal (after the full
        #     forward-window check) go into the §104 pool when their 30-day
        #     window from the earliest later disposal expires. Simpler:
        #     after computing all disposals, sweep remaining acq qty into
        #     the pool keyed by the moment they would have been finalized.
        # In practice, since we have the full event list, we do the matching
        # greedily forward and add unused acquisition quantity to the pool
        # *after* confirming no disposal claimed it via same-day/30-day rules.

        # Sweep order: walk events; at each disposal, do matching.
        # Acquisitions have a 'finalize_at' = max(at, latest disposal that
        # could have pulled it via 30-day rule). For correctness we instead
        # do a two-pass:
        #   Pass A: for each disposal, consume same-day + 30-day acqs (mutating
        #           their remaining qty). Compute matched lot quantity from §104
        #           snapshot at disposal time (which only sees acqs that
        #           occurred before the disposal AND whose remaining qty wasn't
        #           pulled by an earlier disposal's 30-day window).
        # The pool snapshot is built incrementally: any acq qty that is older
        # than `disposal_time` AND wasn't pulled by an earlier same-day or
        # 30-day match is in the pool.

        # Implement: walk events in order; maintain pool; whenever we reach
        # a disposal, attempt same-day and 30-day matches (which may consume
        # acqs that have NOT yet been added to the pool, including future
        # acqs); deduct same-day/30-day matched qty from the corresponding
        # _AcqEvent.

        for ev in events:
            kind = ev[0]
            tx = ev[1]
            leg = ev[2]
            asset = leg.money.asset
            payload = ev[3]

            if kind == "acq":
                acq_event = ev[4]
                # Only the remaining (unconsumed) quantity goes into the pool.
                # Earlier disposals that used the 30-day rule have already
                # decremented this acq_event's quantity/cost_basis in place.
                if acq_event.quantity > 0:
                    self._pools[asset].add(acq_event.quantity,
                                           acq_event.cost_basis)
                    self._pool_first_acq.setdefault(asset, tx.timestamp)
                acq_event._added_to_pool = True
                continue

            # Disposal
            qty = leg.money.amount
            proceeds = payload
            matches: List[LotMatch] = []
            remaining = qty

            # 1. Same-day acqs (regardless of provisional pool state).
            #    Note: same-day acqs may have been processed BEFORE this
            #    disposal in the event list (already in pool) OR AFTER
            #    (not yet in pool) — both are valid matches under the
            #    same-day rule. We reverse the pool addition only if it
            #    actually happened.
            same_day = [
                a for a in acqs_by_asset[asset]
                if a.at.date() == tx.timestamp.date()
                and a.quantity > 0
            ]
            same_day.sort(key=lambda a: a.at)
            for acq in same_day:
                if remaining <= 0:
                    break
                take = min(acq.quantity, remaining)
                cost = acq.cost_basis * take / acq.quantity
                if getattr(acq, "_added_to_pool", False):
                    self._pools[asset].quantity -= take
                    self._pools[asset].cost_basis -= cost
                acq.quantity -= take
                acq.cost_basis -= cost
                remaining -= take
                matches.append(LotMatch(
                    lot=Lot(asset=asset, quantity=take, cost_basis=cost,
                            acquired_at=acq.at,
                            source_tx_id=acq.source_tx_id),
                    quantity=take,
                    cost_basis_consumed=cost,
                    rule="same_day",
                ))

            # 2. 30-day window acqs (after the disposal).
            window_end = tx.timestamp + timedelta(days=self.BNB_DAYS)
            bnb = [
                a for a in acqs_by_asset[asset]
                if a.at > tx.timestamp
                and a.at <= window_end
                and a.quantity > 0
            ]
            bnb.sort(key=lambda a: a.at)
            for acq in bnb:
                if remaining <= 0:
                    break
                take = min(acq.quantity, remaining)
                cost = acq.cost_basis * take / acq.quantity
                # 30-day acqs haven't been added to the pool yet (they're
                # in the future relative to this disposal). But if our walk
                # order has them flagged as future-pool-additions, we need to
                # remember to subtract them when they arrive.
                acq.quantity -= take
                acq.cost_basis -= cost
                remaining -= take
                matches.append(LotMatch(
                    lot=Lot(asset=asset, quantity=take, cost_basis=cost,
                            acquired_at=acq.at,
                            source_tx_id=acq.source_tx_id),
                    quantity=take,
                    cost_basis_consumed=cost,
                    rule="bnb_30day",
                ))

            # 3. Section 104 pool.
            if remaining > 0:
                pool = self._pools[asset]
                if pool.quantity > 0:
                    take = min(pool.quantity, remaining)
                    avg_at_disposal = pool.average_cost
                    cost = pool.remove(take)
                    remaining -= take
                    pool_lot = Lot(
                        asset=asset, quantity=take, cost_basis=cost,
                        acquired_at=self._pool_first_acq.get(
                            asset, tx.timestamp),
                        source_tx_id=f"§104-pool-{asset}",
                        is_pool=True,
                    )
                    matches.append(LotMatch(
                        lot=pool_lot,
                        quantity=take,
                        cost_basis_consumed=cost,
                        rule="section_104",
                    ))

            cost_total = sum((m.cost_basis_consumed for m in matches),
                             Decimal("0"))
            disposal = Disposal(
                transaction_id=tx.id,
                asset=asset,
                quantity=qty,
                proceeds=proceeds,
                cost_basis=cost_total,
                gain_loss=proceeds - cost_total,
                disposed_at=tx.timestamp,
                matches=matches,
                reporting_currency=self.reporting_currency,
            )
            if remaining > 0:
                disposal.notes.append(
                    f"shortfall:{remaining} {asset} disposed without basis"
                )
            disposals.append(disposal)
            self._all_disposals.append(disposal)

        return disposals
