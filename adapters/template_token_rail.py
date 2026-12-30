import hashlib
import secrets
from .base_rail import PickupTransfer, TransferRailAdapter


class TemplateTokenRailAdapter(TransferRailAdapter):
    rail_name = "template_token_no_liquidity"

    def __init__(self, ticker: str = "TPL-ZFT"):
        self.ticker = ticker
        self.market_liquidity_usd = 0.0  # Left to market participants / liquidity providers
        self._escrow: dict[str, PickupTransfer] = {}

    def lock_transfer(self, sender: str, receiver: str, amount: float) -> tuple[PickupTransfer, str]:
        raw_code, code_hash = self.issue_pickup_code()
        tx = PickupTransfer(
            rail_name=f"{self.rail_name}:{self.ticker}",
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
