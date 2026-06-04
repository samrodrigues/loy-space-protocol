import unittest

from loy_space_ble.power import build_power_packet


class PowerPacketTest(unittest.TestCase):
    def test_matches_captured_power_off_packet(self) -> None:
        self.assertEqual(
            build_power_packet(enabled=False, sequence=0x003D).hex(),
            "aa55ffff0a003d00c102040200000d04",
        )

    def test_matches_captured_power_on_packet(self) -> None:
        self.assertEqual(
            build_power_packet(enabled=True, sequence=0x003E).hex(),
            "aa55ffff0a003e00c102040200010f04",
        )
