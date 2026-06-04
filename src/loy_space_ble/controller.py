"""BLE controller for LOY SPACE pixel matrix displays."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from collections.abc import Iterable
from typing import Any

from .brightness import build_brightness_packet

WRITE_CHARACTERISTIC = "0000fff2-0000-1000-8000-00805f9b34fb"
NOTIFY_CHARACTERISTIC = "0000fff1-0000-1000-8000-00805f9b34fb"


async def set_brightness(
    level: int,
    sequence: int,
    *,
    address: str,
    client_factory: Callable[[str], Any] | None = None,
) -> bytes:
    """Connect to the display and send one brightness packet."""
    if client_factory is None:
        from bleak import BleakClient

        client_factory = BleakClient

    packet = build_brightness_packet(level=level, sequence=sequence)
    client = client_factory(address)
    await client.connect()
    try:
        await client.write_gatt_char(
            WRITE_CHARACTERISTIC,
            packet,
            response=False,
        )
    finally:
        try:
            await client.disconnect()
        except EOFError:
            # BlueZ may lose the D-Bus transport after the write has succeeded.
            # The display has already accepted the command at this point.
            pass
    return packet


async def write_chunks(
    chunks: Iterable[bytes],
    *,
    address: str,
    delay: float = 0.05,
    client_factory: Callable[[str], Any] | None = None,
) -> None:
    """Connect to the display and send write-without-response chunks."""
    if client_factory is None:
        from bleak import BleakClient

        client_factory = BleakClient

    client = client_factory(address)
    await client.connect()
    try:
        for chunk in chunks:
            await client.write_gatt_char(
                WRITE_CHARACTERISTIC,
                chunk,
                response=False,
            )
            await asyncio.sleep(delay)
    finally:
        try:
            await client.disconnect()
        except EOFError:
            pass


async def write_packet(
    packet: bytes,
    *,
    address: str,
    client_factory: Callable[[str], Any] | None = None,
) -> None:
    """Connect to the display and send one write-without-response packet."""
    await write_chunks(
        (packet,),
        address=address,
        delay=0,
        client_factory=client_factory,
    )


async def query(
    writes: Iterable[bytes],
    *,
    address: str,
    collect: float = 2.5,
    delay: float = 0.04,
    client_factory: Callable[[str], Any] | None = None,
) -> bytes:
    """Send write-without-response frames and return the raw notification bytes."""
    if client_factory is None:
        from bleak import BleakClient

        client_factory = BleakClient

    received = bytearray()
    client = client_factory(address)
    await client.connect()
    try:
        await client.start_notify(
            NOTIFY_CHARACTERISTIC,
            lambda _, data: received.extend(bytes(data)),
        )
        for chunk in writes:
            await client.write_gatt_char(WRITE_CHARACTERISTIC, chunk, response=False)
            await asyncio.sleep(delay)
        await asyncio.sleep(collect)
    finally:
        try:
            await client.disconnect()
        except EOFError:
            pass
    return bytes(received)


async def scan_devices(timeout: float) -> list[Any]:
    """Return devices visible during a BLE scan."""
    from bleak import BleakScanner

    return await BleakScanner.discover(timeout=timeout)
