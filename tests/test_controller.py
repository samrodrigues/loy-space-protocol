import unittest

from loy_space_ble.controller import WRITE_CHARACTERISTIC, set_brightness


class FakeBleakClient:
    def __init__(self, address: str) -> None:
        self.address = address
        self.connected = False
        self.disconnected = False
        self.writes = []

    async def connect(self) -> None:
        self.connected = True

    async def disconnect(self) -> None:
        self.disconnected = True

    async def write_gatt_char(
        self,
        characteristic: str,
        packet: bytes,
        *,
        response: bool,
    ) -> None:
        self.writes.append((characteristic, packet, response))


class SetBrightnessTest(unittest.IsolatedAsyncioTestCase):
    async def test_writes_captured_packet_without_response(self) -> None:
        clients = []

        def client_factory(address: str) -> FakeBleakClient:
            client = FakeBleakClient(address)
            clients.append(client)
            return client

        packet = await set_brightness(
            level=15,
            sequence=0x002C,
            address="AA:BB:CC:DD:EE:FF",
            client_factory=client_factory,
        )

        self.assertEqual(clients[0].address, "AA:BB:CC:DD:EE:FF")
        self.assertTrue(clients[0].connected)
        self.assertTrue(clients[0].disconnected)
        self.assertEqual(
            clients[0].writes,
            [(WRITE_CHARACTERISTIC, packet, False)],
        )
        self.assertEqual(
            packet.hex(),
            "aa55ffff0a002c00c1020602000f0d04",
        )

    async def test_ignores_disconnect_eof_after_successful_write(self) -> None:
        class DisconnectingClient(FakeBleakClient):
            async def disconnect(self) -> None:
                raise EOFError

        packet = await set_brightness(
            level=1,
            sequence=1,
            address="AA:BB:CC:DD:EE:FF",
            client_factory=DisconnectingClient,
        )

        self.assertEqual(packet.hex(), "aa55ffff0a000100c10206020001d403")
