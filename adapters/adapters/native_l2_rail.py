import secrets
from .base_rail import PickupTransfer, TransferRailAdapter


class NativeL2RailAdapter(TransferRailAdapter):
    rail_name = "native_l2_asset"

    def __init__(self, sponsor_gas_externally: bool = True):
        self.sponsor_gas_externally = sponsor_gas_externally
        self._escrow: dict[str, PickupTransfer] = {}

    def lock_transfer(self, sender: str, receiver: str, amount: float) -> tuple[PickupTransfer, str]:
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
        import hashlib

        stored = self._escrow.pop(transfer.tx_id, None)
        if not stored or stored.receiver != receiver:
            raise PermissionError("Invalid transfer or recipient.")
        if hashlib.sha256(raw_pickup_code.encode()).hexdigest() != stored.pickup_code_hash:
            raise ValueError("Invalid pickup code.")
        # Network gas (if any) is handled by an external paymaster, never deducted here.
        return stored.amount
