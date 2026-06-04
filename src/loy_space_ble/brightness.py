"""Generate LOY SPACE brightness control packets."""

from __future__ import annotations

import argparse

HEADER = bytes.fromhex("aa55ffff0a00")
BRIGHTNESS_COMMAND = bytes.fromhex("c102060200")


def build_brightness_packet(level: int, sequence: int) -> bytes:
    """Build a brightness command for a level from 1 to 15."""
    if not 1 <= level <= 15:
        raise ValueError("level must be between 1 and 15")
    if not 0 <= sequence <= 0xFFFF:
        raise ValueError("sequence must be between 0 and 65535")

    payload = (
        HEADER
        + sequence.to_bytes(2, byteorder="little")
        + BRIGHTNESS_COMMAND
        + bytes([level])
    )
    checksum = sum(payload) & 0xFFFF
    return payload + checksum.to_bytes(2, byteorder="little")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("level", type=int, help="brightness level from 1 to 15")
    parser.add_argument(
        "--sequence",
        type=int,
        required=True,
        help="unsigned 16-bit packet sequence number",
    )
    args = parser.parse_args()
    print(build_brightness_packet(args.level, args.sequence).hex())


if __name__ == "__main__":
    main()
