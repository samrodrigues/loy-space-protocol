"""Captured BLE write sequence that renders a scrolling HI animation."""

from __future__ import annotations


def _build_hi_animation_frame() -> bytes:
    # Zero-filled regions are part of the captured scrolling canvas. They clear
    # pixels before and after the glyphs as HI moves across the display.
    frame = bytearray(997)
    nonzero_runs = {
        0: "aa55ffffdf0311",
        8: "c1020901010c01010d01",
        19: "0e01",
        22: "120702",
        28: "c003",
        31: "1382c00359535450303140",
        43: "40",
        45: "02",
        47: "0f",
        49: "01",
        53: "fefefe",
        264: "0632",
        272: "0632",
        280: "0632",
        288: "0632",
        296: "0632",
        304: "fe33",
        312: "0633",
        320: "0632",
        328: "0632",
        336: "0632",
        344: "0632",
        352: "0632",
        995: "f60f",
    }
    for offset, hex_value in nonzero_runs.items():
        value = bytes.fromhex(hex_value)
        frame[offset : offset + len(value)] = value
    return bytes(frame)


HI_ANIMATION_FRAME = _build_hi_animation_frame()
HI_ANIMATION_CHUNKS = tuple(
    HI_ANIMATION_FRAME[offset : offset + 180]
    for offset in range(0, len(HI_ANIMATION_FRAME), 180)
)

HI_WRITE_CHUNKS = (
    bytes.fromhex(
        "aa55ffff26000f00c102080200010901010c01011c060000010003000d01001d09000000004000400000f304"
    ),
    bytes.fromhex(
        "aa55ffff1d001000c1020901010c01010d01000e0100140300090311040001000a6604"
    ),
    *HI_ANIMATION_CHUNKS,
    bytes.fromhex(
        "aa55ffff72001200c1020901010c01010d01000e0100120702000100c00300135500000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000c105"
    ),
    bytes.fromhex("aa55ffff0e001300c10218060201000001000304"),
    # FINALIZE: the 20-byte asset id is device-ignored, so it is zeroed here
    # (checksum recomputed accordingly).
    bytes.fromhex(
        "aa55ffff21001400c1023519012000000000000000000000000000000000000000000000006404"
    ),
)

HI_REPLAY_TAIL_CHUNKS = HI_WRITE_CHUNKS[-3:]
