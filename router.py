from adapters.base_rail import TransferRailAdapter


def execute_pickup_transfer(
    adapter: TransferRailAdapter,
    sender: str,
    receiver: str,
    amount: float,
) -> dict:
    transfer, pickup_code = adapter.lock_transfer(sender, receiver, amount)
    settled = adapter.claim_transfer(transfer, pickup_code, receiver)
    return {
        "rail": transfer.rail_name,
        "tx_id": transfer.tx_id,
        "sent": amount,
        "protocol_fee": transfer.protocol_fee,
        "received": settled,
    }
