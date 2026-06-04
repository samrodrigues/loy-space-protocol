"""Command-line interface for LOY SPACE BLE controls."""

from __future__ import annotations

import argparse
import asyncio

from .canvas import build_clear_packet, build_mode_packet, build_pixel_packet
from .controller import (
    query,
    scan_devices,
    set_brightness,
    write_chunks,
    write_packet,
)
from .gallery import build_query_frames, parse_slot_table
from .image import build_upload_frames, frames_to_writes, image_to_gif
from . import clock as clock_module
from .power import build_power_packet
from .program import build_delete_program_packet, build_program_packet
from .text_hi import HI_REPLAY_TAIL_CHUNKS, HI_WRITE_CHUNKS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan", help="scan for BLE devices")
    scan_parser.add_argument("--timeout", type=float, default=5.0)

    brightness_parser = subparsers.add_parser(
        "brightness",
        help="set the display brightness level",
    )
    brightness_parser.add_argument("level", type=int, help="level from 1 to 15")
    brightness_parser.add_argument(
        "--sequence",
        type=int,
        default=1,
        help="unsigned 16-bit packet sequence number",
    )
    brightness_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    text_hi_parser = subparsers.add_parser(
        "text-hi-replay",
        help="experimentally replay the captured HI text upload",
    )
    text_hi_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")
    text_hi_parser.add_argument(
        "--tail-only",
        action="store_true",
        help="send only the captured post-upload tail to test asset caching",
    )

    canvas_parser = subparsers.add_parser(
        "canvas",
        help="send transient canvas commands",
    )
    canvas_subparsers = canvas_parser.add_subparsers(dest="canvas_command", required=True)

    canvas_pixel_parser = canvas_subparsers.add_parser("pixel")
    canvas_pixel_parser.add_argument("x", type=int)
    canvas_pixel_parser.add_argument("y", type=int)
    canvas_pixel_parser.add_argument("red", type=int)
    canvas_pixel_parser.add_argument("green", type=int)
    canvas_pixel_parser.add_argument("blue", type=int)
    canvas_pixel_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    canvas_clear_parser = canvas_subparsers.add_parser("clear")
    canvas_clear_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    canvas_preview_parser = canvas_subparsers.add_parser(
        "preview-pixel",
        help="enter canvas mode, preview one pixel, then restore the program",
    )
    canvas_preview_parser.add_argument("x", type=int)
    canvas_preview_parser.add_argument("y", type=int)
    canvas_preview_parser.add_argument("red", type=int)
    canvas_preview_parser.add_argument("green", type=int)
    canvas_preview_parser.add_argument("blue", type=int)
    canvas_preview_parser.add_argument("--duration", type=float, default=3.0)
    canvas_preview_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    for canvas_mode in ("enter", "exit"):
        canvas_mode_parser = canvas_subparsers.add_parser(canvas_mode)
        canvas_mode_parser.add_argument(
            "--sequence",
            type=int,
            default=1,
            help="unsigned 16-bit packet sequence number",
        )
        canvas_mode_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    program_parser = subparsers.add_parser(
        "program",
        help="select a persistent program slot from 1 to 60",
    )
    program_parser.add_argument("program", type=int)
    program_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    upload_parser = subparsers.add_parser(
        "upload-gif",
        help="upload an image to a program slot (converts to a 64x64 GIF)",
    )
    upload_parser.add_argument("file", help="image file (gif sent as-is, else converted)")
    upload_parser.add_argument("program", type=int, help="target slot from 1 to 60")
    upload_parser.add_argument("--size", type=int, default=64, help="square pixel size")
    upload_parser.add_argument(
        "--no-select",
        action="store_true",
        help="upload without switching the display to the new program",
    )
    upload_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    delete_program_parser = subparsers.add_parser(
        "delete-program",
        help="delete a persistent program from the display",
    )
    delete_program_parser.add_argument("program", type=int)
    delete_program_parser.add_argument(
        "--sequence",
        type=int,
        default=1,
        help="unsigned 16-bit packet sequence number",
    )
    delete_program_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    list_parser = subparsers.add_parser(
        "list-programs",
        help="read the device's occupied program slots",
    )
    list_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    clock_parser = subparsers.add_parser(
        "clock",
        help="run a live clock on the transient canvas (no flash wear)",
    )
    clock_parser.add_argument("--scale", type=int, default=3, help="pixel scale of the 3x5 font")
    clock_parser.add_argument("--color", default="ffffff", help="hex RGB digit color")
    clock_parser.add_argument("--12h", dest="twelve_hour", action="store_true")
    clock_parser.add_argument("--seconds", action="store_true")
    clock_parser.add_argument(
        "--tz",
        default=None,
        help="IANA timezone for the displayed time (default: host local time)",
    )
    clock_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    power_parser = subparsers.add_parser("power", help="power the display on or off")
    power_parser.add_argument("state", choices=("on", "off"))
    power_parser.add_argument(
        "--sequence",
        type=int,
        default=1,
        help="unsigned 16-bit packet sequence number",
    )
    power_parser.add_argument("--address", required=True, help="device BLE address (run `scan` to find it)")

    return parser


async def run(args: argparse.Namespace) -> None:
    if args.command == "scan":
        for device in await scan_devices(timeout=args.timeout):
            print(f"{device.address}\t{device.name or '<unnamed>'}")
        return

    if args.command == "text-hi-replay":
        chunks = HI_REPLAY_TAIL_CHUNKS if args.tail_only else HI_WRITE_CHUNKS
        await write_chunks(chunks, address=args.address)
        print(f"sent {len(chunks)} captured chunks")
        return

    if args.command == "canvas":
        if args.canvas_command == "pixel":
            packet = build_pixel_packet(
                x=args.x,
                y=args.y,
                red=args.red,
                green=args.green,
                blue=args.blue,
            )
        elif args.canvas_command == "clear":
            packet = build_clear_packet()
        elif args.canvas_command == "preview-pixel":
            chunks = (
                build_mode_packet(enabled=True, sequence=1),
                build_clear_packet(),
                build_pixel_packet(
                    x=args.x,
                    y=args.y,
                    red=args.red,
                    green=args.green,
                    blue=args.blue,
                ),
            )
            await write_chunks(chunks, address=args.address, delay=0.1)
            await asyncio.sleep(args.duration)
            packet = build_mode_packet(enabled=False, sequence=2)
        else:
            packet = build_mode_packet(
                enabled=args.canvas_command == "enter",
                sequence=args.sequence,
            )
        await write_packet(packet, address=args.address)
        print(packet.hex())
        return

    if args.command == "program":
        packet = build_program_packet(program=args.program)
        await write_packet(packet, address=args.address)
        print(packet.hex())
        return

    if args.command == "upload-gif":
        gif = image_to_gif(args.file, size=args.size)
        frames = build_upload_frames(gif, program=args.program)
        if not args.no_select:
            frames.append(build_program_packet(program=args.program))
        await write_chunks(frames_to_writes(frames), address=args.address)
        action = "uploaded" if args.no_select else "uploaded and selected"
        print(f"{action} {len(gif)} bytes to program {args.program} ({len(frames)} frames)")
        return

    if args.command == "delete-program":
        packet = build_delete_program_packet(
            program=args.program,
            sequence=args.sequence,
        )
        await write_packet(packet, address=args.address)
        print(packet.hex())
        return

    if args.command == "list-programs":
        notifications = await query(
            frames_to_writes(build_query_frames()),
            address=args.address,
            delay=0.2,
            collect=3.5,
        )
        table = parse_slot_table(notifications)
        if not table:
            print("no occupied slots found (or no response)")
        for slot in sorted(table):
            print(f"program {slot + 1:2d} (slot {slot:2d})  asset={table[slot]}")
        return

    if args.command == "clock":
        color = tuple(int(args.color[i : i + 2], 16) for i in (0, 2, 4))
        await clock_module.run(
            address=args.address,
            color=color,
            scale=args.scale,
            twelve_hour=args.twelve_hour,
            seconds=args.seconds,
            tz=args.tz,
        )
        return

    if args.command == "power":
        packet = build_power_packet(
            enabled=args.state == "on",
            sequence=args.sequence,
        )
        await write_packet(packet, address=args.address)
        print(packet.hex())
        return

    packet = await set_brightness(
        level=args.level,
        sequence=args.sequence,
        address=args.address,
    )
    print(packet.hex())


def main() -> None:
    asyncio.run(run(build_parser().parse_args()))


if __name__ == "__main__":
    main()
