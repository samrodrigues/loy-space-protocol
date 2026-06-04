import unittest

from loy_space_ble.text_hi import (
    HI_ANIMATION_CHUNKS,
    HI_ANIMATION_FRAME,
    HI_REPLAY_TAIL_CHUNKS,
    HI_WRITE_CHUNKS,
)


class TextHiReplayTest(unittest.TestCase):
    def test_large_frame_is_split_into_captured_ble_chunks(self) -> None:
        large_frame = b"".join(HI_ANIMATION_CHUNKS)

        self.assertEqual(large_frame, HI_ANIMATION_FRAME)
        self.assertEqual(len(large_frame), 997)
        self.assertEqual(int.from_bytes(large_frame[4:6], "little"), 991)
        self.assertEqual(sum(large_frame[:-2]) & 0xFFFF, 0x0FF6)
        self.assertEqual(large_frame[-2:], bytes.fromhex("f60f"))

    def test_replay_tail_contains_only_post_upload_chunks(self) -> None:
        self.assertEqual(HI_REPLAY_TAIL_CHUNKS, HI_WRITE_CHUNKS[-3:])
