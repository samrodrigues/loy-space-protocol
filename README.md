# LOY SPACE BLE

A reverse-engineered protocol reference and a minimal reference client for the
**LOY SPACE** LED pixel-matrix display (a BanlanX-family BLE module running YSKD
firmware, sold under several brands). The full wire protocol is documented in
[`PROTOCOL.md`](PROTOCOL.md); this package is a working implementation of it.

The same framing appears on sibling panels from the same vendor — see the
[Prior art](PROTOCOL.md#prior-art) section.

## What it does

The display speaks a framed protocol over a legacy BLE GATT service. This client
implements the commands that have been decoded and verified on hardware:

- Brightness and power
- Persistent program slots: select, delete, list
- Transient canvas (RAM overlay): single pixel, fill, clear, preview
- A canvas-drawn clock (diff-updates only changed pixels, so it never wears flash)
- Image upload: any image is converted to a 64×64 GIF89a and streamed to a slot
  (animated GIFs play natively — the panel is a GIF player)

## Install

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -e .          # add .[image] for PNG/JPG upload support
```

This requires a host with a BLE adapter (Linux/BlueZ or macOS), via
[`bleak`](https://github.com/hbldh/bleak).

## Usage

Find your display's BLE address:

```bash
loy-space scan
```

Every command that talks to a device takes `--address <addr>`:

```bash
loy-space brightness 15 --address AA:BB:CC:DD:EE:FF
loy-space power off --address AA:BB:CC:DD:EE:FF
loy-space program 1 --address AA:BB:CC:DD:EE:FF
```

Transient canvas (reverts to the active program on exit):

```bash
loy-space canvas enter   --address AA:BB:CC:DD:EE:FF
loy-space canvas pixel 0 0 255 0 0 --address AA:BB:CC:DD:EE:FF
loy-space canvas clear   --address AA:BB:CC:DD:EE:FF
loy-space canvas exit    --address AA:BB:CC:DD:EE:FF
```

Upload an image to a program slot (1–60) and display it:

```bash
loy-space upload-gif picture.png 8 --address AA:BB:CC:DD:EE:FF      # convert + upload + select
loy-space upload-gif animation.gif 8 --address AA:BB:CC:DD:EE:FF    # a GIF is sent as-is
loy-space upload-gif logo.png 8 --no-select --address AA:BB:CC:DD:EE:FF
```

A canvas-drawn clock (holds the connection; no flash wear):

```bash
loy-space clock --address AA:BB:CC:DD:EE:FF --tz Etc/UTC --seconds
```

The display accepts **one** active controller at a time — close the official app
(and any other client) before connecting.

## Tests

The packet builders are covered by tests that assert against captured bytes:

```bash
PYTHONPATH=src python3 -m pytest        # or: python3 -m unittest discover -s tests
```

## Generating a packet without a device

Every builder is a pure function. For example:

```bash
PYTHONPATH=src python3 -m loy_space_ble.brightness 15 --sequence 44
```

## About this project

This is an independent, clean-room-style reverse engineering of an undocumented
BLE protocol, produced for **interoperability** — to let owners of the hardware
control their own displays without the vendor app. It ships no vendor firmware,
keys, or proprietary assets; everything here was derived from observing the
device's own BLE traffic and verified against the hardware.

No affiliation with or endorsement by the device vendor is implied.

## License

GPL-3.0-or-later. See [`LICENSE`](LICENSE).
