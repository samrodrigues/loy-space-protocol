"""Upload images to a LOY SPACE display as chunked GIF transfers.

The display is a GIF player: an image "program" is a raw GIF89a streamed in
960-byte chunks. The transfer is INIT -> CHUNK* -> FINALIZE. The marker byte is
the zero-based target slot, i.e. ``program - 1``.

The FINALIZE carries a 20-byte field that the firmware does NOT validate (confirmed
by uploading with an all-zero value, which renders fine), so this client sends
zeros. It is
deterministic on content and appears to be an app-side asset ID (so the official
app can match its gallery to device slots), not an integrity check -- it is absent
entirely from the same protocol family on other panels. Uploads with a placeholder
ID still store and render fine, but the official app's gallery will not list them.

Animated GIFs play natively (the panel decodes the GIF, so the GIF's own frame
count is irrelevant to the protocol). However the chunk header MUST carry the
correct number of chunks: the device waits for exactly that many before committing
the upload to a slot. A wrong count uploads and renders live but never persists.
"""

from __future__ import annotations

import struct

HEADER = bytes.fromhex("aa55ffff")
TRANSFER_COMMAND = bytes.fromhex("c102090101")
FINALIZE_COMMAND = bytes.fromhex("c102351901")
# Constant header fields observed in every captured upload. Cross-referenced with
# the same protocol family documented at github.com/mtpiercey/ble-led-matrix-controller
# (a 96x20 panel): the `1403 01 XX YY` group is a per-device constant (not the image
# size), and `c0030013` encodes the max chunk size 0x03c0 = 960 (theirs is 0x00c4 = 196).
INIT_TAIL = bytes.fromhex("0d01000e01001403010d0311040001000a")
# After 1207 comes <chunk_count_le16><chunk_index_le16>. The count must equal the
# actual number of chunks: the device waits for that many before committing the
# upload to a slot. (On the mtpiercey 96x20 panel this same field is the packet
# count.) Earlier captures were all coincidentally 4 chunks, which hid this.
CHUNK_MID = bytes.fromhex("0d01000e01001207")
# c003 = max chunk size (960), 0013 constant, 82 = payload-length flag.
CHUNK_CONST = bytes.fromhex("c0030013") + b"\x82"
MAX_CHUNKS = 0xFFFF
FINALIZE_PREFIX = bytes.fromhex("20000000")
CHUNK_SIZE = 960
FIRST_SEQUENCE = 0x18
DIGEST_LENGTH = 20
MAX_PROGRAMS = 60


def _frame(sequence: int, body: bytes) -> bytes:
    """Wrap a command body in the aa55ffff frame with a trailing checksum."""
    payload = struct.pack("<H", sequence) + body
    framed = HEADER + struct.pack("<H", len(payload) + 2) + payload
    checksum = sum(framed) & 0xFFFF
    return framed + struct.pack("<H", checksum)


def build_upload_frames(
    gif: bytes,
    program: int,
    *,
    finalize: bytes | None = None,
    chunk_size: int = CHUNK_SIZE,
) -> list[bytes]:
    """Build the INIT, chunk, and FINALIZE frames for uploading ``gif``."""
    if not 1 <= program <= MAX_PROGRAMS:
        raise ValueError(f"program must be between 1 and {MAX_PROGRAMS}")
    if not gif.startswith(b"GIF8"):
        raise ValueError("payload is not a GIF")
    if finalize is None:
        finalize = bytes(DIGEST_LENGTH)
    if len(finalize) != DIGEST_LENGTH:
        raise ValueError(f"finalize digest must be {DIGEST_LENGTH} bytes")

    chunk_count = (len(gif) + chunk_size - 1) // chunk_size
    if chunk_count > MAX_CHUNKS:
        raise ValueError(f"image needs {chunk_count} chunks; max is {MAX_CHUNKS}")

    marker = bytes((0x0C, 0x01, program - 1))
    sequence = FIRST_SEQUENCE
    frames = [_frame(sequence, TRANSFER_COMMAND + marker + INIT_TAIL)]

    for index, offset in enumerate(range(0, len(gif), chunk_size)):
        data = gif[offset : offset + chunk_size]
        header = (
            TRANSFER_COMMAND
            + marker
            + CHUNK_MID
            + struct.pack("<H", chunk_count)
            + struct.pack("<H", index)
            + CHUNK_CONST
            + struct.pack("<H", len(data))
        )
        sequence += 1
        frames.append(_frame(sequence, header + data))

    sequence += 1
    frames.append(_frame(sequence, FINALIZE_COMMAND + FINALIZE_PREFIX + finalize))
    return frames


def frames_to_writes(frames: list[bytes], mtu: int = 180) -> list[bytes]:
    """Fragment frames into write-without-response sized pieces."""
    writes: list[bytes] = []
    for frame in frames:
        writes.extend(frame[i : i + mtu] for i in range(0, len(frame), mtu))
    return writes


def image_to_gif(path: str, size: int = 64) -> bytes:
    """Convert any Pillow-readable image to a square GIF89a for the display.

    Transparency is flattened onto black (the panel's background). Requires the
    optional Pillow dependency only when the input is not already a GIF.
    """
    if path.lower().endswith(".gif"):
        gif = bytearray(open(path, "rb").read())
        gif[:6] = b"GIF89a"  # firmware only ever saw 89a; 87a is a subset
        return bytes(gif)

    from io import BytesIO

    from PIL import Image

    image = Image.open(path).convert("RGBA")
    background = Image.new("RGBA", image.size, (0, 0, 0, 255))
    background.alpha_composite(image)
    flattened = background.convert("RGB").resize((size, size), Image.LANCZOS)
    buffer = BytesIO()
    flattened.save(buffer, "GIF")
    gif = bytearray(buffer.getvalue())
    gif[:6] = b"GIF89a"
    return bytes(gif)
