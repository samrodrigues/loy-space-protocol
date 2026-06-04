import unittest

from loy_space_ble.program import build_delete_program_packet, build_program_packet


class ProgramPacketTest(unittest.TestCase):
    def test_matches_captured_program_1_packet(self) -> None:
        self.assertEqual(
            build_program_packet(1).hex(),
            "aa55ffff46000b00c102363e0100000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f202122232425262728292a2b2c2d2e2f303132333435363738393a3b700b",
        )

    def test_matches_captured_program_4_packet(self) -> None:
        self.assertEqual(
            build_program_packet(4).hex(),
            "aa55ffff46000b00c102363e0103000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f202122232425262728292a2b2c2d2e2f303132333435363738393a3b730b",
        )

    def test_rejects_out_of_range_program(self) -> None:
        for program in (0, 61):
            with self.subTest(program=program):
                with self.assertRaises(ValueError):
                    build_program_packet(program)


class DeleteProgramPacketTest(unittest.TestCase):
    def test_matches_captured_program_4_deletion_packet(self) -> None:
        self.assertEqual(
            build_delete_program_packet(program=4, sequence=0x004D).hex(),
            "aa55ffff0a004d00c102080200032404",
        )

    def test_rejects_out_of_range_program(self) -> None:
        for program in (0, 61):
            with self.subTest(program=program):
                with self.assertRaises(ValueError):
                    build_delete_program_packet(program=program, sequence=1)

    def test_rejects_out_of_range_sequence(self) -> None:
        for sequence in (-1, 0x10000):
            with self.subTest(sequence=sequence):
                with self.assertRaises(ValueError):
                    build_delete_program_packet(program=4, sequence=sequence)
