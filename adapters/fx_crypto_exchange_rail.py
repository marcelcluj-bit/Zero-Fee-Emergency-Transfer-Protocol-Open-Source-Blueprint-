import hashlib
import secrets
import time
from .base_rail import PickupTransfer, TransferRailAdapter


class FXCryptoExchangeRailAdapter(TransferRailAdapter):
    """Multi-currency FX & crypto exchange rail with 0.0% protocol fee and transparent quote math."""

    rail_name = "fx_crypto_exchange"

    def __init__(
        self,
        base_currency: str = "EUR",
        quote_currency: str = "USDC",
        mid_market_rate: float = 1.08,
        spread_bps: int = 0,
        default_ttl_seconds: int = 86400,
        default_daily_limit: float = 100.0,
    ):
        super().__init__(
            default_ttl_seconds=default_ttl_seconds,
            default_daily_limit=default_daily_limit,
        )
        self.base_currency = base_currency.upper()
        self.quote_currency = quote_currency.upper()
        self.mid_market_rate = mid_market_rate
        self.spread_bps = spread_bps

    def quote_conversion(self, amount_base: float) -> dict:
        effective_rate = self.mid_market_rate * (1.0 - self.spread_bps / 10_000.0)
        converted_quote = round(amount_base * effective_rate, 6)
        return {
            "pair": f"{self.base_currency}/{self.quote_currency}",
            "mid_market_rate": self.mid_market_rate,
            "spread_bps": self.spread_bps,
            "effective_rate": effective_rate,
            "protocol_fee_pct": 0.0,
            "converted_amount": converted_quote,
        }

    def lock_transfer(
        self,
        sender: str,
        receiver: str,
        amount: float,
        ttl_seconds: int | None = None,
        now: float | None = None,
    ) -> tuple[PickupTransfer, str]:
        if amount <= 0:
            raise ValueError("Transfer amount must be positive.")
        ts = now if now is not None else time.time()
        self._check_and_record_daily_limit(sender, amount, ts)

        ttl = ttl_seconds if ttl_seconds is not None else self.default_ttl_seconds
        raw_code, code_hash = self.issue_pickup_code()
        tx = PickupTransfer(
            rail_name=f"{self.rail_name}:{self.base_currency}->{self.quote_currency}",
            tx_id=secrets.token_hex(8).upper(),
            pickup_code_hash=code_hash,
            sender=sender,
            receiver=receiver,
            amount=amount,
            expires_at=ts + ttl,
            protocol_fee=0.0,
        )
        self._escrow[tx.tx_id] = tx
        return tx, raw_code

    def claim_transfer(
        self,
        transfer: PickupTransfer,
        raw_pickup_code: str,
        receiver: str,
        now: float | None = None,
    ) -> float:
        ts = now if now is not None else time.time()
        self.refund_expired_transfers(now=ts)

        stored = self._escrow.pop(transfer.tx_id, None)
        if not stored or stored.status != "PENDING":
            raise ValueError("Transfer expired, refunded, or not found.")
        if stored.receiver != receiver:
            raise PermissionError("Invalid recipient.")
        if hashlib.sha256(raw_pickup_code.encode()).hexdigest() != stored.pickup_code_hash:
            raise ValueError("Invalid pickup code.")

        stored.status = "CLAIMED"
        return stored.amount
