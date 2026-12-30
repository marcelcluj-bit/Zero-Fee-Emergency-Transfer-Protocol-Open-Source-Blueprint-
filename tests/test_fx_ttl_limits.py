import pytest

from adapters.fx_crypto_exchange_rail import FXCryptoExchangeRailAdapter


def test_fx_quote_keeps_protocol_fee_zero():
    rail = FXCryptoExchangeRailAdapter(
        base_currency="EUR",
        quote_currency="USDC",
        mid_market_rate=1.08,
        spread_bps=50,
    )
    quote = rail.quote_conversion(100.0)
    assert quote["protocol_fee_pct"] == 0.0
    assert quote["effective_rate"] == pytest.approx(1.0746)
    assert quote["converted_amount"] == pytest.approx(107.46)


def test_per_sender_daily_limit_is_enforced():
    rail = FXCryptoExchangeRailAdapter(default_daily_limit=100.0)
    rail.set_daily_limit("sender_a", 60.0)

    now = 1_700_000_000.0
    rail.lock_transfer("sender_a", "receiver_a", 60.0, now=now)

    with pytest.raises(ValueError, match="Daily limit exceeded"):
        rail.lock_transfer("sender_a", "receiver_a", 1.0, now=now + 10)

    # Another sender keeps the default or its own custom limit.
    tx, _ = rail.lock_transfer("sender_b", "receiver_b", 100.0, now=now)
    assert tx.protocol_fee == 0.0


def test_expired_transfer_auto_refunds_full_principal():
    rail = FXCryptoExchangeRailAdapter(default_ttl_seconds=600)
    t0 = 1_700_000_000.0

    tx, code = rail.lock_transfer("sender_a", "receiver_a", 75.0, now=t0)

    # After TTL expires, automatic refund returns 100% of principal to sender.
    refunds = rail.refund_expired_transfers(now=t0 + 601)
    assert len(refunds) == 1
    assert refunds[0]["sender"] == "sender_a"
    assert refunds[0]["refunded_amount"] == pytest.approx(75.0)
    assert refunds[0]["protocol_fee"] == 0.0

    with pytest.raises(ValueError, match="expired, refunded, or not found"):
        rail.claim_transfer(tx, code, "receiver_a", now=t0 + 602)
