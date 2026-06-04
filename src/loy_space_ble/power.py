"""Generate LOY SPACE display power-state packets."""

from __future__ import annotations

HEADER = bytes.fromhex("aa55ffff0a00")
POWER_COMMAND = bytes.fromhex("c102040200")


def build_power_packet(enabled: bool, sequence: int) -> bytes:
    """Build a packet that powers the display on or off."""
    if not 0 <= sequence <= 0xFFFF:
        raise ValueError("sequence must be between 0 and 65535")

    payload = (
        HEADER
        + sequence.to_bytes(2, byteorder="little")
        + POWER_COMMAND
        + bytes((enabled,))
    )
    checksum = sum(payload) & 0xFFFF
    return payload + checksum.to_bytes(2, byteorder="little")
