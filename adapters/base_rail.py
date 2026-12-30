from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import secrets
import time


@dataclass
class PickupTransfer:
    rail_name: str
    tx_id: str
    pickup_code_hash: str
    sender: str
    receiver: str
    amount: float
    expires_at: float
    protocol_fee: float = 0.0
    status: str = "PENDING"


class TransferRailAdapter(ABC):
    rail_name: str = "base"

    def __init__(self, default_ttl_seconds: int = 86400, default_daily_limit: float = 100.0):
        self.default_ttl_seconds = default_ttl_seconds
        self.default_daily_limit = default_daily_limit
        self._daily_limits: dict[str, float] = {}
        self._daily_spent: dict[tuple[str, str], float] = defaultdict(float)
        self._escrow: dict[str, PickupTransfer] = {}

    @staticmethod
    def _day_bucket(ts: float | None = None) -> str:
        t = ts if ts is not None else time.time()
        return time.strftime("%Y-%m-%d", time.gmtime(t))

    def set_daily_limit(self, sender: str, limit_amount: float) -> None:
        if limit_amount <= 0:
            raise ValueError("Daily limit must be positive.")
        self._daily_limits[sender] = limit_amount

    def get_daily_limit(self, sender: str) -> float:
        return self._daily_limits.get(sender, self.default_daily_limit)

    def _check_and_record_daily_limit(self, sender: str, amount: float, now: float) -> None:
        bucket = self._day_bucket(now)
        limit = self.get_daily_limit(sender)
        spent = self._daily_spent[(sender, bucket)]
        if spent + amount > limit:
            raise ValueError(f"Daily limit exceeded ({spent + amount:.2f} > {limit:.2f}).")
        self._daily_spent[(sender, bucket)] = spent + amount

    @staticmethod
    def issue_pickup_code() -> tuple[str, str]:
        code = f"PK-{secrets.randbelow(900000) + 100000}"
        code_hash = hashlib.sha256(code.encode()).hexdigest()
        return code, code_hash

    def refund_expired_transfers(self, now: float | None = None) -> list[dict]:
        """Automatically expire unclaimed transfers and return 100% of principal to sender."""
        ts = now if now is not None else time.time()
        refunded: list[dict] = []
        for tx_id, tx in list(self._escrow.items()):
            if tx.status == "PENDING" and ts >= tx.expires_at:
                tx.status = "REFUNDED"
                del self._escrow[tx_id]
                refunded.append(
                    {
                        "tx_id": tx.tx_id,
                        "sender": tx.sender,
                        "refunded_amount": tx.amount,
                        "protocol_fee": 0.0,
                    }
                )
        return refunded

    @abstractmethod
    def lock_transfer(
        self,
        sender: str,
        receiver: str,
        amount: float,
        ttl_seconds: int | None = None,
        now: float | None = None,
    ) -> tuple[PickupTransfer, str]:
        """Lock exact amount with 0.0 protocol fee and enforce per-sender daily limit."""

    @abstractmethod
    def claim_transfer(
        self,
        transfer: PickupTransfer,
        raw_pickup_code: str,
        receiver: str,
        now: float | None = None,
    ) -> float:
        """Unlock exact principal if not expired; otherwise trigger auto-refund."""
