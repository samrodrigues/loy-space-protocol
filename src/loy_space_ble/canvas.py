"""Generate LOY SPACE transient canvas control packets."""

from __future__ import annotations

HEADER = bytes.fromhex("aa55ffff")
DRAW_PREFIX = bytes.fromhex("15002f00c102320d00")
CLEAR_PREFIX = bytes.fromhex("15003000c102320d01")
MODE_HEADER = bytes.fromhex("aa55ffff0900")
MODE_COMMAND = bytes.fromhex("c1023001")
CANVAS_SIZE = 64


def _append_checksum(payload: bytes) -> bytes:
    checksum = sum(payload) & 0xFFFF
    return payload + checksum.to_bytes(2, byteorder="little")


def _validate_coordinate(value: int, name: str) -> None:
    if not 0 <= value < CANVAS_SIZE:
        raise ValueError(f"{name} must be between 0 and {CANVAS_SIZE - 1}")


def build_pixel_packet(x: int, y: int, red: int, green: int, blue: int) -> bytes:
    """Build a one-pixel transient canvas draw command."""
    _validate_coordinate(x, "x")
    _validate_coordinate(y, "y")
    for value, name in ((red, "red"), (green, "green"), (blue, "blue")):
        if not 0 <= value <= 0xFF:
            raise ValueError(f"{name} must be between 0 and 255")

    coordinate = x.to_bytes(2, "little") + y.to_bytes(2, "little")
    payload = (
        HEADER
        + DRAW_PREFIX
        + bytes((red, green, blue))
        + coordinate
        + coordinate
        + bytes.fromhex("80")
    )
    return _append_checksum(payload)


def build_clear_packet() -> bytes:
    """Build the captured command that clears the transient canvas."""
    payload = HEADER + CLEAR_PREFIX + bytes.fromhex("00000000000000003f003f00")
    return _append_checksum(payload)


def build_mode_packet(enabled: bool, sequence: int) -> bytes:
    """Build a packet that enters or exits transient canvas mode."""
    if not 0 <= sequence <= 0xFFFF:
        raise ValueError("sequence must be between 0 and 65535")

    mode = 0x90 if enabled else 0x65
    payload = (
        MODE_HEADER
        + sequence.to_bytes(2, byteorder="little")
        + MODE_COMMAND
        + bytes((mode,))
    )
    return _append_checksum(payload)
