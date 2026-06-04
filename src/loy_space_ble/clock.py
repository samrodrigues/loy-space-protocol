"""A canvas-drawn clock for the LOY SPACE display.

The display is driven through the transient canvas (RAM, no flash wear), drawing
the time as a small pixel font one pixel at a time (the canvas draw command only
lights single pixels reliably). The run loop holds one BLE connection, redrawing
only the pixels that change each tick.
"""

from __future__ import annotations

import asyncio
from datetime import datetime

from .canvas import build_clear_packet, build_mode_packet, build_pixel_packet
from .controller import NOTIFY_CHARACTERISTIC, WRITE_CHARACTERISTIC

CANVAS_SIZE = 64

# 3x5 pixel glyphs. Each string row is left-to-right; "1" is a lit cell.
GLYPHS = {
    "0": ["111", "101", "101", "101", "111"],
    "1": ["010", "110", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"],
    "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"],
    "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"],
    "7": ["111", "001", "010", "010", "010"],
    "8": ["111", "101", "111", "101", "111"],
    "9": ["111", "101", "111", "001", "111"],
    ":": ["0", "0", "1", "0", "1"],  # two dots, sits between digits
    " ": ["0", "0", "0", "0", "0"],
}
GLYPH_HEIGHT = 5


def text_width(text: str, scale: int) -> int:
    """Pixel width of ``text`` rendered at ``scale`` (1-cell gaps between glyphs)."""
    width = 0
    for i, ch in enumerate(text):
        width += len(GLYPHS[ch][0]) * scale
        if i != len(text) - 1:
            width += scale  # gap
    return width


def render(text: str, scale: int, ox: int, oy: int, color: tuple[int, int, int]) -> dict:
    """Return ``{(x, y): color}`` for every lit pixel of ``text``."""
    pixels: dict[tuple[int, int], tuple[int, int, int]] = {}
    cx = ox
    for ch in text:
        glyph = GLYPHS[ch]
        for ry, row in enumerate(glyph):
            for rx, cell in enumerate(row):
                if cell != "1":
                    continue
                for sy in range(scale):
                    for sx in range(scale):
                        pixels[(cx + rx * scale + sx, oy + ry * scale + sy)] = color
        cx += len(glyph[0]) * scale + scale
    return pixels


def render_time(now: datetime, *, scale: int, color, twelve_hour: bool, seconds: bool) -> dict:
    """Render the time centered on the canvas."""
    hour = now.hour
    if twelve_hour:
        hour = hour % 12 or 12
    text = f"{hour:02d}:{now.minute:02d}"
    if seconds:
        text += f":{now.second:02d}"
    width = text_width(text, scale)
    ox = max(0, (CANVAS_SIZE - width) // 2)
    oy = max(0, (CANVAS_SIZE - GLYPH_HEIGHT * scale) // 2)
    return render(text, scale, ox, oy, tuple(color))


async def run(
    *,
    address: str,
    color=(255, 255, 255),
    scale: int = 3,
    twelve_hour: bool = False,
    seconds: bool = False,
    tz: str | None = None,
    draw_delay: float = 0.006,
    now_fn=None,
) -> None:
    """Hold the connection and keep the canvas showing the current time.

    ``tz`` is an IANA name (e.g. ``Etc/UTC``); when set, time is taken in that zone
    rather than the host's local zone.
    """
    from bleak import BleakClient

    if now_fn is None:
        if tz:
            from zoneinfo import ZoneInfo

            zone = ZoneInfo(tz)
            now_fn = lambda: datetime.now(zone)  # noqa: E731
        else:
            now_fn = datetime.now

    black = (0, 0, 0)
    while True:  # reconnect loop
        client = BleakClient(address)
        try:
            await client.connect()
            try:
                await client.start_notify(NOTIFY_CHARACTERISTIC, lambda *_: None)
            except Exception:
                pass
            await client.write_gatt_char(WRITE_CHARACTERISTIC, build_mode_packet(True, 1), response=False)
            await asyncio.sleep(0.3)
            await client.write_gatt_char(WRITE_CHARACTERISTIC, build_clear_packet(), response=False)
            await asyncio.sleep(0.3)

            shown: dict[tuple[int, int], tuple[int, int, int]] = {}
            tick = 1.0 if seconds else 5.0
            while True:
                want = render_time(
                    now_fn(), scale=scale, color=color, twelve_hour=twelve_hour, seconds=seconds
                )
                # Turn off pixels no longer lit; draw new/changed pixels.
                changes = []
                for xy in shown:
                    if xy not in want:
                        changes.append((xy, black))
                for xy, c in want.items():
                    if shown.get(xy) != c:
                        changes.append((xy, c))
                for (x, y), (r, g, b) in changes:
                    await client.write_gatt_char(
                        WRITE_CHARACTERISTIC, build_pixel_packet(x, y, r, g, b), response=False
                    )
                    await asyncio.sleep(draw_delay)
                shown = want
                await asyncio.sleep(tick)
        except Exception as exc:  # connection dropped — reconnect
            print(f"clock: connection lost ({exc}); reconnecting in 3s")
            await asyncio.sleep(3.0)
        finally:
            try:
                await client.disconnect()
            except Exception:
                pass
