"""Read the LOY SPACE program (slot) table from the device.

The app fetches the gallery on connect by reading slots 0..59 in blocks of 10
(`c10335`); the device answers with `8183 3581` record blocks of 21 bytes per
slot: `<slot> <4 flag bytes> <16-byte asset id>`. An all-zero asset id means the
slot is empty. Uploads pushed from this library carry a placeholder id, so they
appear here as occupied even though the official app does not list them.
"""

from __future__ import annotations

import struct

HEADER = bytes.fromhex("aa55ffff")
SLOT_COUNT = 60
RECORD_SIZE = 21
SLOT_BLOCK_PREFIX = bytes.fromhex("81833581")  # device->host slot record block


def _frame(sequence: int, body: bytes) -> bytes:
    payload = struct.pack("<H", sequence) + body
    framed = HEADER + struct.pack("<H", len(payload) + 2) + payload
    return framed + struct.pack("<H", sum(framed) & 0xFFFF)


def build_query_frames() -> list[bytes]:
    """Build the read-only handshake + slot-read frames the app sends on connect."""
    frames = [
        _frame(0x01, bytes.fromhex("c1030a001b0004000600")),  # info / name
        _frame(0x02, bytes.fromhex("c10205091a0006010f0527050143")),  # capability
        _frame(0x04, bytes.fromhex("c1033600")),  # list query
    ]
    sequence = 0x05
    for start in range(0, SLOT_COUNT, 10):
        body = bytes.fromhex("c103350a") + bytes(range(start, start + 10))
        frames.append(_frame(sequence, body))
        sequence += 1
    return frames


def _reassemble(blob: bytes) -> list[bytes]:
    frames = []
    i = 0
    while i + 6 <= len(blob):
        if blob[i : i + 4] != HEADER:
            i += 1
            continue
        length = struct.unpack("<H", blob[i + 4 : i + 6])[0]
        frames.append(blob[i : i + 6 + length])
        i += 6 + length
    return frames


def parse_slot_table(notifications: bytes) -> dict[int, str]:
    """Return ``{slot: asset_id_hex}`` for every occupied slot in the replies."""
    occupied: dict[int, str] = {}
    for frame in _reassemble(notifications):
        body = frame[8:-2]
        if not body.startswith(SLOT_BLOCK_PREFIX):
            continue
        data = body[5:]  # skip 8183 3581 d2
        for offset in range(0, len(data) - RECORD_SIZE + 1, RECORD_SIZE):
            record = data[offset : offset + RECORD_SIZE]
            asset = record[5:21]
            if any(asset):
                occupied[record[0]] = asset.hex()
    return occupied
