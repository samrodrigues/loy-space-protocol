import unittest

from loy_space_ble.gallery import (
    SLOT_COUNT,
    _frame,
    build_query_frames,
    parse_slot_table,
)


def _slot_record(slot: int, flags: bytes, asset: bytes) -> bytes:
    assert len(flags) == 4 and len(asset) == 16
    return bytes((slot,)) + flags + asset


def _slot_block(records: list[bytes]) -> bytes:
    """Build a captured-style 8183 3581 slot record block."""
    return bytes.fromhex("81833581d2") + b"".join(records)


# Example slot layout: slot 0 + slots 2-4 hold image programs (structured flags,
# asset ids); slots 6-9 are uploads with a placeholder 0x01 asset id; slots 1 and
# 5 are empty. Asset ids below are synthetic.
EMPTY = _slot_record(0, b"\x00" * 4, b"\x00" * 16)
BLOCK_0_9 = _slot_block(
    [
        _slot_record(0, bytes.fromhex("10000000"), bytes.fromhex("00112233445566778899aabbccddeeff")),
        _slot_record(1, b"\x00" * 4, b"\x00" * 16),
        _slot_record(2, bytes.fromhex("30000000"), bytes.fromhex("0102030405060708090a0b0c0d0e0f10")),
        _slot_record(3, bytes.fromhex("40000000"), bytes.fromhex("1112131415161718191a1b1c1d1e1f20")),
        _slot_record(4, bytes.fromhex("50000000"), bytes.fromhex("2122232425262728292a2b2c2d2e2f30")),
        _slot_record(5, b"\x00" * 4, b"\x00" * 16),
        _slot_record(6, bytes.fromhex("01010101"), b"\x01" * 16),
        _slot_record(7, bytes.fromhex("01010101"), b"\x01" * 16),
        _slot_record(8, bytes.fromhex("01010101"), b"\x01" * 16),
        _slot_record(9, bytes.fromhex("01010101"), b"\x01" * 16),
    ]
)


class BuildQueryFramesTest(unittest.TestCase):
    def test_covers_all_slots_in_blocks_of_ten(self) -> None:
        frames = build_query_frames()
        reads = [f for f in frames if f[8:12].hex() == "c103350a"]
        self.assertEqual(len(reads), SLOT_COUNT // 10)
        self.assertEqual(frames[3][12:22].hex(), "00010203040506070809")


class ParseSlotTableTest(unittest.TestCase):
    def _wrap(self, body: bytes) -> bytes:
        return _frame(0x000A, body)

    def test_parses_occupied_slots_and_assets(self) -> None:
        table = parse_slot_table(self._wrap(BLOCK_0_9))
        self.assertEqual(set(table), {0, 2, 3, 4, 6, 7, 8, 9})
        self.assertEqual(table[0], "00112233445566778899aabbccddeeff")
        self.assertNotIn(1, table)
        self.assertNotIn(5, table)
        self.assertEqual(table[6], "01" * 16)

    def test_ignores_unrelated_notifications(self) -> None:
        self.assertEqual(parse_slot_table(self._wrap(bytes.fromhex("818200"))), {})

    def test_handles_empty_input(self) -> None:
        self.assertEqual(parse_slot_table(b""), {})


if __name__ == "__main__":
    unittest.main()
