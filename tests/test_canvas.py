import unittest

from loy_space_ble.canvas import build_clear_packet, build_mode_packet, build_pixel_packet


class CanvasPacketTest(unittest.TestCase):
    def test_matches_captured_top_left_red_pixel(self) -> None:
        self.assertEqual(
            build_pixel_packet(0, 0, 255, 0, 0).hex(),
            "aa55ffff15002f00c102320d00ff0000000000000000000080c205",
        )

    def test_matches_captured_bottom_right_white_pixel(self) -> None:
        self.assertEqual(
            build_pixel_packet(63, 63, 255, 255, 255).hex(),
            "aa55ffff15002f00c102320d00ffffff3f003f003f003f0080bc08",
        )

    def test_matches_captured_clear_packet(self) -> None:
        self.assertEqual(
            build_clear_packet().hex(),
            "aa55ffff15003000c102320d0100000000000000003f003f00c304",
        )

    def test_matches_captured_canvas_entry_packet(self) -> None:
        self.assertEqual(
            build_mode_packet(enabled=True, sequence=0x002E).hex(),
            "aa55ffff09002e00c102300190b804",
        )

    def test_matches_captured_canvas_exit_packet(self) -> None:
        self.assertEqual(
            build_mode_packet(enabled=False, sequence=0x003D).hex(),
            "aa55ffff09003d00c1023001659c04",
        )

    def test_rejects_out_of_range_coordinates(self) -> None:
        for x, y in ((-1, 0), (0, -1), (64, 0), (0, 64)):
            with self.subTest(x=x, y=y):
                with self.assertRaises(ValueError):
                    build_pixel_packet(x, y, 0, 0, 0)
