from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List, Dict, Any
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, ConfigDict

from .enums import TransactionType, AssetClass, TaxTreatment, Direction


class Money(BaseModel):
    """An amount in a specific asset. Decimal everywhere — never float for money."""

    model_config = ConfigDict(frozen=True)

    amount: Decimal
    asset: str  # ticker: BTC, ETH, USD, EUR, USDC, ...
    asset_class: AssetClass = AssetClass.CRYPTO

    @field_validator("amount")
    @classmethod
    def _coerce_decimal(cls, v):
        return v if isinstance(v, Decimal) else Decimal(str(v))

    @field_validator("asset")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()


class PriceQuote(BaseModel):
    """Spot price of `asset` in `quote_currency` at `at`."""

    asset: str
    quote_currency: str = "USD"
    price: Decimal
    at: datetime
    source: Optional[str] = None  # "coinbase", "coingecko", "source_csv", ...


class Fee(BaseModel):
    amount: Money
    fiat_value: Optional[Money] = None
    paid_to: Optional[str] = None  # "network", "exchange", "broker"


class Party(BaseModel):
    """Counterparty / address. Used for transfer tracking and travel-rule flags."""

    name: Optional[str] = None
    address: Optional[str] = None  # on-chain address
    chain: Optional[str] = None    # ethereum, bitcoin, solana, ...
    custodian: Optional[str] = None  # "coinbase", "binance", "self_custody"
    is_internal: bool = False  # belongs to the same client → non-taxable transfer


class Leg(BaseModel):
    """A single asset movement within a transaction. Trades have two legs (in + out)."""

    direction: Direction
    money: Money
    party: Optional[Party] = None
    fiat_value: Optional[Money] = None  # value at tx time, in client's reporting fiat


class Transaction(BaseModel):
    """The canonical transaction. Every adapter produces these."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    client_id: str
    source: str           # "koinly", "coinbase", "metamask", ...
    source_tx_id: Optional[str] = None  # original ID from source
    source_row: Optional[Dict[str, Any]] = None  # raw CSV row for audit

    timestamp: datetime
    type: TransactionType
    legs: List[Leg] = Field(default_factory=list)
    fees: List[Fee] = Field(default_factory=list)

    tx_hash: Optional[str] = None
    chain: Optional[str] = None
    notes: Optional[str] = None

    # Filled in later by the compliance engine.
    tax_treatments: List[TaxTreatment] = Field(default_factory=list)
    compliance_flags: List[str] = Field(default_factory=list)

    # The reporting fiat for this client. Each leg's `fiat_value` should match.
    reporting_currency: str = "USD"

    @field_validator("timestamp")
    @classmethod
    def _ensure_tz(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v

    # --- convenience accessors -------------------------------------------------

    def amount_in(self, asset: str) -> Decimal:
        return sum(
            (leg.money.amount for leg in self.legs
             if leg.direction == Direction.IN and leg.money.asset == asset.upper()),
            Decimal("0"),
        )

    def amount_out(self, asset: str) -> Decimal:
        return sum(
            (leg.money.amount for leg in self.legs
             if leg.direction == Direction.OUT and leg.money.asset == asset.upper()),
            Decimal("0"),
        )

    def is_internal_transfer(self) -> bool:
        """True if every leg's counterparty is internal (same client)."""
        if not self.legs:
            return False
        return all(leg.party is not None and leg.party.is_internal for leg in self.legs)


class NormalizationResult(BaseModel):
    """What an adapter returns: parsed transactions + per-row warnings."""

    transactions: List[Transaction] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    skipped_rows: int = 0
    source: str
