from decimal import Decimal

from crypto_subledger.adapters.coinbase import CoinbaseAdapter
from crypto_subledger.canonical import TransactionType


COINBASE_CSV = b"""Timestamp,Transaction Type,Asset,Quantity Transacted,Spot Price Currency,Spot Price at Transaction,Subtotal,Total (inclusive of fees and/or spread),Fees,Notes
2024-02-01T10:00:00Z,Buy,BTC,0.01,USD,40000,400,402.99,2.99,Bought 0.01 BTC
2024-03-05T08:30:00Z,Sell,ETH,0.5,USD,3000,1500,1497.01,2.99,Sold 0.5 ETH
2024-04-10T12:00:00Z,Rewards Income,ETH,0.001,USD,3500,3.50,3.50,0,Staking
"""


def test_coinbase_parses_buy_sell_rewards():
    adapter = CoinbaseAdapter()
    result = adapter.parse(COINBASE_CSV, client_id="acme")
    assert result.skipped_rows == 0
    assert len(result.transactions) == 3

    buy, sell, rewards = result.transactions

    assert buy.type == TransactionType.BUY
    assert buy.amount_in("BTC") == Decimal("0.01")
    assert buy.amount_out("USD") == Decimal("402.99")
    assert buy.fees[0].amount.amount == Decimal("2.99")

    assert sell.type == TransactionType.SELL
    assert sell.amount_out("ETH") == Decimal("0.5")
    assert sell.amount_in("USD") == Decimal("1497.01")

    assert rewards.type == TransactionType.STAKING_REWARD
    assert rewards.amount_in("ETH") == Decimal("0.001")
