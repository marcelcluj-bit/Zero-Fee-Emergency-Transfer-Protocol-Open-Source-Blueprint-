import hashlib
import secrets
from .base_rail import PickupTransfer, TransferRailAdapter


class ExternalERC20RailAdapter(TransferRailAdapter):
    rail_name = "external_erc20_reward"

    def __init__(self, token_contract: str, external_reward_pool: float = 0.0):
        self.token_contract = token_contract
        self.external_reward_pool = external_reward_pool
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
        stored = self._escrow.pop(transfer.tx_id, None)
        if not stored or stored.receiver != receiver:
            raise PermissionError("Invalid transfer or recipient.")
        if hashlib.sha256(raw_pickup_code.encode()).hexdigest() != stored.pickup_code_hash:
            raise ValueError("Invalid pickup code.")
        # Optional external reward comes strictly from external_reward_pool, never from principal.
        return stored.amount
