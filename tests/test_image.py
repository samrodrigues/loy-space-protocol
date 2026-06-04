import struct
import unittest

from loy_space_ble.image import (
    CHUNK_SIZE,
    DIGEST_LENGTH,
    build_upload_frames,
    frames_to_writes,
)


def _fake_gif(size: int) -> bytes:
    body = bytes((i % 256 for i in range(size - 7)))
    return b"GIF89a" + body + b"\x3b"


def _valid_frame(frame: bytes) -> bool:
    if frame[:4] != bytes.fromhex("aa55ffff"):
        return False
    declared = struct.unpack("<H", frame[4:6])[0]
    if len(frame) != 6 + declared:
        return False
    checksum = struct.unpack("<H", frame[-2:])[0]
    return checksum == sum(frame[:-2]) & 0xFFFF


class BuildUploadFramesTest(unittest.TestCase):
    def test_init_frame_matches_captured_program_2(self) -> None:
        # Program 2 (zero-based slot 1) is the original captured "monster eye" upload.
        frames = build_upload_frames(_fake_gif(1000), program=2)
        self.assertEqual(
            frames[0].hex(),
            "aa55ffff1d001800c102090101"
            "0c0101"
            "0d01000e01001403010d0311040001000a"
            "7304",
        )

    def test_chunk_header_matches_capture(self) -> None:
        # The captured "monster eye" upload was 3168 bytes = exactly 4 chunks, so
        # the chunk-count field reads 0x0004.
        frames = build_upload_frames(_fake_gif(3168), program=2)
        first_chunk_body = frames[1][8:-2]
        self.assertEqual(
            first_chunk_body[:27].hex(),
            "c102090101" "0c0101" "0d01000e0100" "1207" "04000000" "c0030013" "82" "c003",
        )

    def test_chunk_count_field_tracks_actual_chunk_count(self) -> None:
        # Regression: the count after 1207 must equal the real chunk count, not a
        # hardcoded 4 (which silently broke uploads that were not 4 chunks).
        gif = _fake_gif(1438)  # 2 chunks (960 + 478)
        frames = build_upload_frames(gif, program=2)
        self.assertEqual(len(frames), 1 + 2 + 1)
        for chunk in frames[1:-1]:
            body = chunk[8:-2]
            self.assertEqual(body[16:18].hex(), "0200")  # chunk_count = 2, LE

    def test_chunks_reassemble_to_original_gif(self) -> None:
        gif = _fake_gif(2500)
        frames = build_upload_frames(gif, program=3)
        chunks = frames[1:-1]
        reassembled = b"".join(frame[8:-2][27:] for frame in chunks)
        self.assertEqual(reassembled, gif)

    def test_frame_count_and_sequences(self) -> None:
        gif = _fake_gif(2500)  # 3 chunks (960 + 960 + 580)
        frames = build_upload_frames(gif, program=1)
        self.assertEqual(len(frames), 1 + 3 + 1)  # INIT + chunks + FINALIZE
        sequences = [struct.unpack("<H", f[6:8])[0] for f in frames]
        self.assertEqual(sequences, [0x18, 0x19, 0x1A, 0x1B, 0x1C])

    def test_all_frames_have_valid_framing(self) -> None:
        for frame in build_upload_frames(_fake_gif(2500), program=5):
            self.assertTrue(_valid_frame(frame))

    def test_finalize_defaults_to_zero_digest(self) -> None:
        frame = build_upload_frames(_fake_gif(1000), program=2)[-1]
        body = frame[8:-2]
        self.assertEqual(body[:5].hex(), "c102351901")
        self.assertEqual(body[-DIGEST_LENGTH:], bytes(DIGEST_LENGTH))

    def test_marker_encodes_zero_based_slot(self) -> None:
        frame = build_upload_frames(_fake_gif(1000), program=7)[0]
        self.assertEqual(frame[8:13].hex(), "c102090101")
        self.assertEqual(frame[13:16].hex(), "0c0106")  # program 7 -> slot 6

    def test_rejects_non_gif_payload(self) -> None:
        with self.assertRaises(ValueError):
            build_upload_frames(b"\x89PNG\r\n", program=1)

    def test_rejects_out_of_range_program(self) -> None:
        for program in (0, 61):
            with self.subTest(program=program):
                with self.assertRaises(ValueError):
                    build_upload_frames(_fake_gif(1000), program=program)

    def test_rejects_wrong_digest_length(self) -> None:
        with self.assertRaises(ValueError):
            build_upload_frames(_fake_gif(1000), program=1, finalize=b"\x00")


class FramesToWritesTest(unittest.TestCase):
    def test_fragments_to_mtu(self) -> None:
        frames = build_upload_frames(_fake_gif(2500), program=2)
        writes = frames_to_writes(frames, mtu=180)
        self.assertTrue(all(len(w) <= 180 for w in writes))
        self.assertEqual(b"".join(writes), b"".join(frames))

    def test_full_chunk_is_larger_than_mtu(self) -> None:
        # Sanity: a 960-byte data chunk must actually require fragmentation.
        self.assertGreater(CHUNK_SIZE, 180)


if __name__ == "__main__":
    unittest.main()
