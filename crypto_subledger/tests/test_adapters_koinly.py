from decimal import Decimal

from crypto_subledger.adapters.koinly import KoinlyAdapter
from crypto_subledger.canonical import TransactionType, Direction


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

    # Buy: USD out + BTC in, classified as TRADE (per Koinly's "two legs" inference).
    assert buy.type == TransactionType.TRADE
    assert buy.amount_out("USD") == Decimal("1000")
    assert buy.amount_in("BTC") == Decimal("0.025")
    assert len(buy.fees) == 1
    assert buy.fees[0].amount.amount == Decimal("5")

    # Reward: only IN leg, label-driven type.
    assert reward.type == TransactionType.STAKING_REWARD
    assert reward.amount_in("ETH") == Decimal("0.05")

    # Gift sent.
    assert gift.type == TransactionType.GIFT_SENT
    assert gift.amount_out("ETH") == Decimal("0.5")


def test_koinly_rejects_wrong_schema():
    bad = b"foo,bar\n1,2\n"
    adapter = KoinlyAdapter()
    try:
        adapter.parse(bad, client_id="acme")
    except Exception as exc:
        assert "missing required columns" in str(exc)
    else:
        raise AssertionError("expected AdapterError")
