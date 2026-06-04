"""Generate LOY SPACE persistent-program packets."""

from __future__ import annotations

HEADER = bytes.fromhex("aa55ffff46000b00c102363e01")
PROGRAM_SUFFIX = bytes(range(60))
DELETE_HEADER = bytes.fromhex("aa55ffff0a00")
DELETE_COMMAND = bytes.fromhex("c102080200")
MAX_PROGRAMS = 60


def build_program_packet(program: int) -> bytes:
    """Build a packet selecting a persistent program slot from 1 to 60."""
    if not 1 <= program <= MAX_PROGRAMS:
        raise ValueError(f"program must be between 1 and {MAX_PROGRAMS}")

    payload = HEADER + bytes((program - 1,)) + PROGRAM_SUFFIX
    checksum = sum(payload) & 0xFFFF
    return payload + checksum.to_bytes(2, byteorder="little")


def build_delete_program_packet(program: int, sequence: int) -> bytes:
    """Build a packet deleting a persistent program from 1 to 60."""
    if not 1 <= program <= MAX_PROGRAMS:
        raise ValueError(f"program must be between 1 and {MAX_PROGRAMS}")
    if not 0 <= sequence <= 0xFFFF:
        raise ValueError("sequence must be between 0 and 65535")

    payload = (
        DELETE_HEADER
        + sequence.to_bytes(2, byteorder="little")
        + DELETE_COMMAND
        + bytes((program - 1,))
    )
    checksum = sum(payload) & 0xFFFF
    return payload + checksum.to_bytes(2, byteorder="little")
