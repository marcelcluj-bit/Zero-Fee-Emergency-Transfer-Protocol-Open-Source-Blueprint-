import hashlib
import secrets
from .base_rail import PickupTransfer, TransferRailAdapter


class TelecomCarrierRailAdapter(TransferRailAdapter):
    """Generic carrier-backed micro-transfer adapter capped at 100 local currency units."""

    rail_name = "telecom_carrier_guarantor"

    def __init__(
        self,
        currency_code: str = "USD",
        max_amount_per_transfer: float = 100.0,
        carrier_guarantee_active: bool = True,
    ):
        self.currency_code = currency_code.upper()
        self.max_amount_per_transfer = max_amount_per_transfer
        self.carrier_guarantee_active = carrier_guarantee_active
        self._escrow: dict[str, PickupTransfer] = {}

    def lock_transfer(self, sender: str, receiver: str, amount: float) -> tuple[PickupTransfer, str]:
        if not self.carrier_guarantee_active:
            raise RuntimeError("Carrier guarantee is inactive.")
        if amount <= 0:
            raise ValueError("Transfer amount must be positive.")
        if amount > self.max_amount_per_transfer:
            raise ValueError(
                f"Amount exceeds carrier micro-transfer cap ({self.max_amount_per_transfer} {self.currency_code})."
            )

        raw_code, code_hash = self.issue_pickup_code()
        tx = PickupTransfer(
            rail_name=f"{self.rail_name}:{self.currency_code}",
            tx_id=secrets.token_hex(8).upper(),
            pickup_code_hash=code_hash,
            sender=sender,
            receiver=receiver,
            amount=amount,
            protocol_fee=0.0,
        )
        self._escrow[tx.tx_id] = tx
        return tx, raw_code

    def claim_transfer(self, transfer: PickupTransfer, raw_pickup_code: str, receiver: str) -> float:
        stored = self._escrow.pop(transfer.tx_id, None)
        if not stored or stored.receiver != receiver:
            raise PermissionError("Invalid transfer or recipient.")
        if hashlib.sha256(raw_pickup_code.encode()).hexdigest() != stored.pickup_code_hash:
            raise ValueError("Invalid pickup code.")
        return stored.amount
