"""Pure-Python PNG header inspector for Apple AppIcon ITMS-90717 compliance."""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class IconCheckResult:
    ok: bool
    width: int
    height: int
    has_alpha: bool
    reason: str


def inspect_app_icon_png(png_path: Path) -> IconCheckResult:
    """Validate 1024x1024 opaque RGB PNG without Pillow or external dependencies."""
    data = png_path.read_bytes()
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return IconCheckResult(False, 0, 0, False, "Not a valid PNG file")
    if data[12:16] != b"IHDR":
        return IconCheckResult(False, 0, 0, False, "Missing PNG IHDR header")

    width, height, _bit_depth, color_type = struct.unpack(">IIBB", data[16:26])
    # PNG color types: 4 = Grayscale+Alpha, 6 = RGBA; tRNS chunk adds indexed transparency
    has_trns = _has_chunk(data, b"tRNS")
    has_alpha = color_type in (4, 6) or has_trns

    if (width, height) != (1024, 1024):
        return IconCheckResult(
            False,
            width,
            height,
            has_alpha,
            f"AppIcon size is {width}x{height}; App Store requires 1024x1024",
        )
    if has_alpha:
        return IconCheckResult(
            False,
            width,
            height,
            True,
            f"AppIcon contains an alpha/transparency channel (color_type={color_type}, tRNS={has_trns}); triggers ITMS-90717 rejection",
        )
    return IconCheckResult(True, width, height, False, "1024x1024 opaque 8-bit RGB PNG")


def _has_chunk(data: bytes, target: bytes) -> bool:
    pos = 8
    n = len(data)
    while pos + 8 <= n:
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        if ctype == target:
            return True
        if ctype == b"IEND":
            break
        pos += 12 + length
    return False
