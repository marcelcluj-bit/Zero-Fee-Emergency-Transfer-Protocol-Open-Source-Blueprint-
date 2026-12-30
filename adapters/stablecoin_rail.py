import hashlib
import secrets
from .base_rail import PickupTransfer, TransferRailAdapter


class StablecoinRailAdapter(TransferRailAdapter):
    rail_name = "pegged_stablecoin"

    def __init__(self, symbol: str = "USD-PEG", issuer_approved: bool = True):
        self.symbol = symbol
        self.issuer_approved = issuer_approved
        self._escrow: dict[str, PickupTransfer] = {}

    def lock_transfer(self, sender: str, receiver: str, amount: float) -> tuple[PickupTransfer, str]:
        if not self.issuer_approved:
            raise RuntimeError("Issuer compliance check required for integrator.")
        raw_code, code_hash = self.issue_pickup_code()
        tx = PickupTransfer(
            rail_name=f"{self.rail_name}:{self.symbol}",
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
