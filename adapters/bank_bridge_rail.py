import hashlib
import secrets
from .base_rail import PickupTransfer, TransferRailAdapter


class BankBridgeRailAdapter(TransferRailAdapter):
    """Isolated fiat on/off-ramp adapter; requires licensed entity, KYC/AML, and GDPR controls."""

    rail_name = "regulated_bank_bridge"

    def __init__(self, licensed_partner_id: str, kyc_verified: bool = False):
        self.licensed_partner_id = licensed_partner_id
        self.kyc_verified = kyc_verified
        self._escrow: dict[str, PickupTransfer] = {}

    def lock_transfer(self, sender: str, receiver: str, amount: float) -> tuple[PickupTransfer, str]:
        if not self.kyc_verified:
            raise PermissionError("Bank bridge requires verified partner KYC/AML before funding.")
        raw_code, code_hash = self.issue_pickup_code()
        tx = PickupTransfer(
            rail_name=self.rail_name,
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
