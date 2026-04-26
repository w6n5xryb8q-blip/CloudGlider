from enum import Enum


class TransactionType(str, Enum):
    """Canonical transaction types. Source-specific labels map to one of these."""

    BUY = "buy"
    SELL = "sell"
    TRADE = "trade"
    TRANSFER_IN = "transfer_in"
    TRANSFER_OUT = "transfer_out"
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    STAKING_REWARD = "staking_reward"
    MINING_REWARD = "mining_reward"
    AIRDROP = "airdrop"
    FORK = "fork"
    INTEREST = "interest"
    LENDING_INTEREST = "lending_interest"
    BORROW = "borrow"
    REPAY = "repay"
    LIQUIDATION = "liquidation"
    GIFT_SENT = "gift_sent"
    GIFT_RECEIVED = "gift_received"
    DONATION = "donation"
    LOST = "lost"
    STOLEN = "stolen"
    FEE = "fee"
    INCOME = "income"
    EXPENSE = "expense"
    NFT_MINT = "nft_mint"
    NFT_BUY = "nft_buy"
    NFT_SELL = "nft_sell"
    DEFI_DEPOSIT = "defi_deposit"
    DEFI_WITHDRAW = "defi_withdraw"
    DEFI_SWAP = "defi_swap"
    UNKNOWN = "unknown"


class AssetClass(str, Enum):
    FIAT = "fiat"
    CRYPTO = "crypto"
    STABLECOIN = "stablecoin"
    NFT = "nft"
    LP_TOKEN = "lp_token"
    DERIVATIVE = "derivative"


class TaxTreatment(str, Enum):
    """Output of compliance engine — how a tx should be treated for tax purposes."""

    CAPITAL_GAIN_SHORT = "capital_gain_short"
    CAPITAL_GAIN_LONG = "capital_gain_long"
    ORDINARY_INCOME = "ordinary_income"
    NON_TAXABLE_TRANSFER = "non_taxable_transfer"
    GIFT = "gift"
    DONATION_DEDUCTIBLE = "donation_deductible"
    CASUALTY_LOSS = "casualty_loss"
    NEEDS_REVIEW = "needs_review"


class CostBasisMethod(str, Enum):
    FIFO = "fifo"
    LIFO = "lifo"
    HIFO = "hifo"
    SPECIFIC_ID = "specific_id"
    AVERAGE_COST = "average_cost"
    SHARE_POOLING = "share_pooling"  # UK Section 104


class Direction(str, Enum):
    IN = "in"
    OUT = "out"
