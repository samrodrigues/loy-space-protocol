import unittest

from loy_space_ble.brightness import build_brightness_packet


class BuildBrightnessPacketTest(unittest.TestCase):
    def test_matches_captured_level_15_packet(self) -> None:
        packet = build_brightness_packet(level=15, sequence=0x002C)

        self.assertEqual(
            packet.hex(),
            "aa55ffff0a002c00c1020602000f0d04",
        )

    def test_matches_captured_level_1_packet(self) -> None:
        packet = build_brightness_packet(level=1, sequence=0x002D)

        self.assertEqual(
            packet.hex(),
            "aa55ffff0a002d00c102060200010004",
        )

    def test_rejects_out_of_range_level(self) -> None:
        for level in (0, 16):
            with self.subTest(level=level):
                with self.assertRaises(ValueError):
                    build_brightness_packet(level=level, sequence=0)

    def test_rejects_out_of_range_sequence(self) -> None:
        for sequence in (-1, 0x10000):
            with self.subTest(sequence=sequence):
                with self.assertRaises(ValueError):
                    build_brightness_packet(level=1, sequence=sequence)


if __name__ == "__main__":
    unittest.main()
