# LOY SPACE BLE Protocol Reference

Complete reverse-engineered protocol for the LOY SPACE LED pixel-matrix display.
Everything here is derived from full-payload HCI snoop captures of the official
Android app and verified on hardware. Where a fact is inferred rather than
confirmed on hardware it is marked **(inferred)**.

- Device family: 64x64 RGB matrix, BanlanX-family BLE module running custom YSKD
  firmware. It advertises the BanlanX `5833ff01-…` service. The same wire protocol
  appears on other panels — see [Prior art](#prior-art).
- App: **LOY SPACE** (`com.yskd.loywf`), installed from the panel's QR-code APK.

## 1. BLE / GATT layer

The app communicates over the **legacy** service, not the custom BanlanX one:

```text
Service: 0000fff0-0000-1000-8000-00805f9b34fb
Write:   0000fff2-0000-1000-8000-00805f9b34fb   handle 0x000e   (Write Without Response)
Notify:  0000fff1-0000-1000-8000-00805f9b34fb   handle 0x0011
```

The device also advertises (but the app does not use):

```text
Service: 5833ff01-9b8b-5191-6142-22a4536ef123   (BanlanX SP6xxE family)
Write:   5833ff02-9b8b-5191-6142-22a4536ef123
Notify:  5833ff03-9b8b-5191-6142-22a4536ef123
```

- **MTU:** 247 negotiated. Application frames larger than the ATT payload are sent
  as multiple Write-Without-Response PDUs of <= 180 bytes each (the app's fragment
  size; any size <= MTU-3 works).
- **Single connection:** the display accepts exactly one active controller. Close
  the app / disconnect other clients before connecting another, and vice-versa.
- **Disconnect quirk:** BlueZ may raise `EOFError` on disconnect after a successful
  write — the command has already been accepted; ignore it.

## 2. Frame format

Every application message (both directions) is framed:

```text
AA 55 FF FF | LEN(2, LE) | SEQ(2, LE) | BODY(n) | CKSUM(2, LE)
```

- **Header:** constant `aa55ffff`.
- **LEN:** little-endian uint16 = number of bytes after the LEN field =
  `2 (SEQ) + len(BODY) + 2 (CKSUM)`. Equivalently, total frame size = `6 + LEN`.
- **SEQ:** little-endian uint16. The host increments it across a session. Device
  notifications echo the SEQ of the command they answer (event-style notifications
  carry an unrelated value in this field — see slot enumeration).
- **BODY:** command bytes (see command reference).
- **CKSUM:** little-endian uint16 = `sum(all bytes from AA through end of BODY) & 0xFFFF`.
  (Equivalently: low byte = `sum % 256`, high byte = `(sum // 256) & 0xFF`.)

Role byte: BODY typically begins `c1 …` for host->device commands and `81 82`
(simple ACK) or `81 83` (data response) for device->host replies.

## 3. Command reference

All examples are real captured bytes. `SS SS` = SEQ (LE), varies per session.

### Display control

| Function | BODY | Example frame |
|---|---|---|
| Brightness (1–15) | `c1020602 00 <level>` | `aa55ffff 0a00 0100 c1020602000f e203` (level 15) |
| Power off / on | `c1020402 00 <00\|01>` | `aa55ffff 0a00 SSSS c10204020001 …` |

### Programs (persistent slots)

Programs live in fixed slots `0..59`, addressed by **zero-based** index. The
display is the source of truth; the app mirrors the slot list.

| Function | BODY | Example |
|---|---|---|
| Select program (slot `P-1`) | `c102363e01 <slot> <bytes 0x00..0x3b>` | `aa55ffff 4600 0b00 c102363e01 00 000102…3b 700b` (program 1) |
| Delete program (slot `P-1`) | `c1020802 00 <slot>` | `aa55ffff 0a00 4d00 c102080200 03 2404` (delete program 4) |

- Program select is a fixed 76-byte packet: the slot byte followed by the constant
  60-byte sequence `00 01 02 … 3b`.
- `c1020802` is the generic clear/prepare-slot opcode. The official upload flow
  sends it before an upload to clear the target slot. On sibling panels it is used
  as `…00 ff` (clear all) and `…00 00` (ready for upload).
- **Slot model is sparse:** deleting a middle slot does NOT renumber the others.
  Deleting slot 1 leaves slots 0 and 2 in place (verified on the wire).

### Transient canvas (live overlay; reverts to the active program on exit)

The matrix is 64x64; coordinates are `0..63`.

| Function | BODY |
|---|---|
| Enter canvas mode | `c1023001 90` (frame `aa55ffff 0900 SSSS c1023001 90 …`) |
| Exit canvas mode | `c1023001 65` |
| Draw one pixel (submode `00`) | `c102320d00 <R><G><B> <X_le16><Y_le16> <X_le16><Y_le16> 80` |
| **Fill rectangle (submode `01`)** | `c102320d01 <R><G><B><00> <X1_le16><Y1_le16> <X2_le16><Y2_le16>` |
| Clear canvas | `c102320d01 00000000 00000000 3f00 3f00` (= fill rect 0,0–63,63 black) |

There are two canvas draw submodes, distinguished by the byte after `c102320d`:

- **`00` = single pixel.** The two coordinate pairs are start/end of a rectangle but the
  pixel form does **not** fill — only the single start pixel renders (trailing flag `80`).
- **`01` = FILL RECTANGLE** (verified on hardware over NimBLE). Fills `(X1,Y1)–(X2,Y2)`
  with a 4-byte color `<R><G><B><00>` (plain RGB + a 4th byte=00) in **one 27-B frame,
  instantly** — up to the full 4096 px. `clear` is just this command with black over
  `0,0–63,63`. A **line** is a 1-px-thin rect; an **image** is run-length-encoded into
  same-color rects; ~9 rects pack into one BLE write. **So filled/blocky content needs NO
  per-pixel writes** — the per-pixel ~140 px/s rate (NimBLE; see below) only governs text
  glyphs and sparse art.

RAM canvas drawing modes are **only** these three (per-pixel, fill-rect, clear): the app
draws the live canvas pixel-by-pixel, and all bulk content (images, native text,
animation) goes through **flash programs** (GIF/scene), never the RAM canvas. There is no
bulk-bitmap-to-RAM and no native-text-to-RAM command.

#### Canvas throughput & flow control (verified on hardware)

The canvas is a **fully general** wear-free channel: it can paint anything up to the full
64×64 (4096 px) reliably, **provided the BLE write backlog stays bounded.** The earlier
impression that it was "sparse / single-pixel only" was a measurement artifact of
*overrunning* the panel with unacknowledged writes — not a panel limit. The numbers below
were measured over a Linux BlueZ stack; the **reliability** behaviour is a property of the
panel (it transfers to other BLE stacks), but the **absolute speed** is stack-specific and
must be re-measured per stack.

- **Frame packing:** up to **8** pixel frames (each 27 B) can be concatenated into one
  Write-Without-Response PDU (MTU 247); the panel parses multiple `aa55ffff` frames per
  PDU.
- **Cold buffer:** a single *unacknowledged* burst of **~1000–1450 px** renders cleanly,
  then hits a hard wall. (The first ~5 rows are *always* clean — the buffer absorbs the
  initial burst regardless of rate.)
- **Steady-state absorb:** **~22 px** per flow-control (ACK) cycle.
- **Flow control = reliability.** Using **Write-With-Response** (ACK per write) the full
  4096 paints **flawlessly**. ACK-every-2 writes (≤16-px backlog) is also flawless;
  ACK-every-8 (64-px backlog) reintroduces gaps. So the rule is: **keep inter-ACK backlog
  ≲ ~22 px**, or keep a whole unacked paint under the ~1k cold buffer.
- **Two failure modes when over-driven:**
  - *Gaps* = instantaneous overflow. The panel takes the front of a PDU and drops the
    tail on a *subset* of PDUs (pack-8 → ~4-px dashes; pack-4 → ~2-px), proportional to
    PDU size — i.e. it drops roughly the back half of an over-long write under load.
  - *Wedge* = after too much *sustained* activity the panel stops draining entirely
    (hard stop mid-paint). **Probabilistic** — no clean threshold. Recover by
    disconnecting/reconnecting.
- **Why a low-duty-cycle painter survives indefinitely:** a clock that writes a tiny diff
  (tens of px) every few seconds has a duty cycle near zero, so neither failure mode
  triggers.

**Practical guidance:** diff-update (draw only changed pixels), draw only lit pixels on a
cleared (black) canvas, blast unacked when a paint is under the cold buffer, and use ACK
flow control for larger paints. A wrong/unbounded fire-and-forget stream is what causes
gaps and wedges. (BlueZ note: it mishandles *mixed* acked/unacked writes — ACK-every-2 can
measure slower than ACK-every-1 — so do not trust BlueZ for speed tuning; control the
connection interval and write pipeline directly on the target MCU instead.)

#### Re-measured on ESP32 / NimBLE

Per-pixel canvas throughput re-measured directly on the target MCU (ESP32-WROOM-32, NimBLE
central), since the BlueZ numbers above don't transfer:

- **Max clean continuous full-frame fill ≈ 140 px/s** — ACK-per-write flow control
  (`ack`-every-1, 8-px backlog) at a **~14 ms (13.75) connection interval**. Full 64×64 ≈ 29 s,
  smooth, zero drops. This **beats BlueZ (~99 px/s) by ~40 %** — the ESP can use a short
  interval BlueZ couldn't reach.
- **The render rate (~140–150 px/s) is the panel's hard ceiling**, not the BLE link. Delivery
  scales with 1/interval (110→206→373→630 px/s at 45→22→11→7.5 ms) but the panel can't *draw*
  faster, so anything past ~150 px/s overflows the ~800-px cold buffer (at 45 ms) and gaps.
  `ACK-every-1` is the only clean pacing; `every≥2` (16-px backlog) overshoots on NimBLE.
- **ESP-side gotcha:** default NimBLE `MSYS_1_BLOCK_COUNT=12` / `ACL_BUF_COUNT=24` cap an
  unacked blast at ~144 px (18 PDUs); raise both (e.g. to 160) so the wall is the panel, not
  the host. Recover a wedge with a graceful disconnect/reconnect (`ble_gap_terminate`).
- **Bottom line:** for filled content use the **fill-rect** command above (instant, ignores
  this ceiling). The 140 px/s only matters for text glyphs / sparse art, which are tiny.

### Handshake / queries (device->host replies)

| Step | Host BODY | Device reply |
|---|---|---|
| Info / name | `c1030a00 1b 0004 0006 00` | `81 83 0a <ASCII name…>` (contains the device name) |
| Capability | `c10205091a 0006010f0527050143` | `81 82 00` (ACK) |
| Read slot block | `c10335 0a <slot range>` | `81 83 3581 …` ~219-byte record block |
| List query | `c10336 00` | `81 83 363e01 …` slot list |

Notifications:

- **ACK:** `81 82 <status>` — `status 00` = success. Frame e.g. `aa55ffff 0700 SSSS 818200 …`.
- **Data:** `81 83 …` — answer payload for a query.
- **Slot enumeration:** `c10636 0201 <slot>` — one per occupied slot, emitted during
  a list fetch. Before deleting program 2: slots `00,01,02`; after: `00,02`.

## 4. Image upload (the display is a GIF player)

A program is a raw **GIF89a** (64x64) streamed in chunks. There is no custom pixel
format — the panel decodes the GIF, so **animated GIFs play natively** (the frame
count lives in the GIF, not the protocol). Transfer = INIT -> CHUNK* -> FINALIZE,
all on the write characteristic, each frame ACKed `81 82 00`.

`MARK` = `0c 01 <slot>` where `slot = program - 1` (zero-based target slot).

```text
INIT     : c102090101  MARK  0d0100 0e0100 1403 010d03 11 040001000a
CHUNK[i] : c102090101  MARK  0d0100 0e0100 1207 <N_le16> <i_le16> c0030013 82 <datalen_le16> <GIF bytes>
FINALIZE : c102351901  20000000  <20-byte asset-id>
```

- **Chunk size:** 960 GIF bytes per chunk (last chunk = remainder). Concatenating
  all chunk data in order reproduces the verbatim GIF (ends in the `0x3b` trailer).
- **`<N_le16>` = total chunk count.** The device waits for exactly N chunks before
  committing the upload to a slot. **A wrong N uploads and renders live but never
  persists** — this was a real bug (the count was mistaken for a constant `0400`
  because the first captures were all coincidentally 4 chunks). `<i_le16>` = chunk
  index 0..N-1.
- **`c0030013 82`:** `c003` = max chunk size (0x03c0 = 960); `0013` constant; `82`
  is a payload-length flag; `<datalen_le16>` = bytes in this chunk.
- **`1403 010d03 11 040001000a`:** per-device constant (NOT the image dimensions).
- **FINALIZE 20-byte field:** deterministic on content but the firmware does **NOT**
  validate it — uploading with all zeros renders and persists correctly. It is an
  app-side asset ID: the official app keys its gallery on it, so **uploads with a
  placeholder ID store and render fine but do NOT appear in the official app's
  program list** (confirmed: third-party uploads are invisible to the app while
  fully usable from a custom controller). Not an integrity check; absent entirely on
  sibling panels. It is NOT md5/sha1/sha256/crc of the GIF, chunk stream, or decoded
  bitmap.
- **Animation works:** multi-frame GIFs play natively (verified on hardware), since
  the panel decodes the GIF; the GIF's own frame count is irrelevant to the protocol.
- Uploading does **not** switch the display to the new program — send a program
  select afterward.

### Combination / native-text programs (multi-region scenes)

A program slot can hold a **scene** of one or more **regions**, each a rectangle
with its own content (native text or a GIF). This is the app's "combination" mode.
It writes to a flash slot like any program (so it persists, but frequent rewrites
wear flash — avoid for a clock; use the transient canvas instead).

Frame (decoded from controlled captures of single full-screen `AB` text):

```text
c102080200 <slot>
  0901010c01<slot> 1c06 0000 <RR> 0000          # scene header (RR grows with region count)
  0d01<r> 1d09 <x_le16><y_le16><w_le16><h_le16>  # region r rectangle (e.g. 0,0,64,64)
  0901010c01<slot> 0d01<r> 0e0100 1403 <mode> 03 11 0a00 0100 06 01 0010 0040 00
  0901010c01<slot> 0d01<r> 0e0100 1207 01000000 c0030013 <17+len> 03 <s> <RGB:3> 00000001 0100 <size> <ASCII text>
  ... (repeat region+content blocks per region) ...
c102351901 <slot> <seq> 000000 <20-byte asset-id, ignored>
```

Confirmed fields:
- **Content-type selector** `1403 <mode>`: `01 0d` = GIF, `01 08` = static text,
  `00 09` = scrolling text.
- **Region rectangle** `1d09 x y w h` (LE16). Full screen = `0,0,64,64`.
- **Color**: 3 RGB bytes in the content block (white `ffffff`; a wheel "red" came
  out `ff0c1a`).
- **Font size**: 1 byte before the text. App exposes 16 / 24 / 32 px (`10`/`18`/`20`).
- **Text length**: the byte after `c0030013` = `17 + len(text)` (AB→`13`, Hello→`16`).
- **Text**: ASCII, inline, right after the size byte.
- **Scroll**: the `1403` mode bytes plus a mirrored flag in the content block.

App exposes more options whose exact bytes are NOT yet decoded: text vs graphic
mode, horizontal/vertical alignment, text rotation, animation style, "staying time"
(per-region dwell before cycling), and graphic-mode extras (font family, sharpening,
"colorful colors", bold, background). Decode by one-variable-at-a-time captures.

### Slot numbering: absolute vs displayed

The protocol addresses **absolute** slots `0..59` (`program N` = slot `N-1`). The
panel/app present a **compacted** list of only the occupied slots, so a program's
displayed position differs from its absolute slot when there are gaps (from deletions
or failed uploads). Always reason in absolute slots; read the device's slot table to
see the true layout.

Example (captured) FINALIZE for a GIF in slot 1 (the 20-byte asset-id, which the
firmware ignores, is shown zeroed):
`aa55ffff 2100 1d00 c102351901 20000000 0000000000000000000000000000000000000000 <cksum>`

## 5. Capture methodology (to decode new commands)

1. One controller at a time — disconnect any other client before capturing from the phone.
2. Android ships `bluetooth_btsnoop_default_mode=empty` (no ATT payload). Set it to
   `full` AND cycle Bluetooth so the running stack comes up FULL — verify with
   `adb shell dumpsys bluetooth_manager | grep sSnoopLogSettingAtEnable` (must say
   `FULL`). On Samsung the persisted setting reverts to `empty`; don't re-toggle BT
   after arming or it reverts. (Reset: `adb shell settings put global
   bluetooth_btsnoop_default_mode full`.)
3. Drive the app to exercise the feature.
4. Pull the log via `adb bugreport` (the raw file isn't directly pullable; the zip
   contains `FS/data/log/bt/btsnoop_hci.log`).
5. Parse the BTSnoop (H4/UART link type) and filter ATT writes to handle `0x0e` /
   notifications on `0x11`. Reassemble app frames with `total = 6 + LEN`.

## 6. Capabilities implemented in this repo

CLI (`loy-space …`): `scan`, `brightness`, `power on|off`, `program <1..60>`,
`delete-program`, `list-programs`, `canvas pixel|clear|enter|exit|preview-pixel`,
`clock`, `upload-gif <file> <program>` (converts any image to a 64x64 GIF via Pillow
and optionally auto-selects the slot). Packet builders live in `src/loy_space_ble/*.py`,
each with captured-packet tests in `tests/`.

## Prior art

Same vendor protocol, different panels:

- **github.com/mtpiercey/ble-led-matrix-controller** + blog `overscore.media`
  (96x20 ATOTOZONE): byte-identical framing, brightness `c1020602`, power
  `c1020402`, GIF chunk `c1020901`, clear `c1020802`, ACK `8182`, same checksum.
  Differences: 196-byte chunks, finalize is a bare `c1023603` with **no** digest,
  no program-slot system.
- **github.com/Pupariaa/Bk-Light-AppBypass** (BK-Light ACT1025/1026): app-bypass
  image/text uploaders.
- **github.com/monty68/uniled** (BanlanX SP6xxE): drives the `5833ff01-…` service.

## Open questions

- Exact meaning of the per-device constant `1403 01 XX YY` in INIT.
- The FINALIZE 20-byte asset-ID algorithm (deterministic, device-ignored; not worth
  cracking — only one content->digest pair was captured).
- Whether `c10335`/`c10336` responses expose per-slot thumbnails/names that could be
  read back to enumerate the gallery without the app.
- Draw/free-draw app mode beyond single transient pixels.
