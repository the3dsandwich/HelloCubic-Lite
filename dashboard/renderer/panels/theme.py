from __future__ import annotations

import functools
import os
from PIL import ImageFont

BG = (10, 12, 20)
FG = (235, 238, 245)
DIM = (140, 148, 165)
LINE = (40, 44, 56)
WARM = (255, 176, 70)
COOL = (110, 200, 255)
WARN = (255, 140, 110)
GOOD = (120, 210, 140)

# macOS (dev machine) fonts first, then the DejaVu fonts installed in the
# container image (see Containerfile) as a fallback. Both are checked at
# call time, not import time, so tests can run on either platform.
_FONT_CANDIDATES = {
    True: [  # bold
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    False: [  # regular
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ],
}


@functools.lru_cache(maxsize=None)
def load_font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    # Cached because render functions call this 4-6 times per panel, every
    # render cycle, forever — without caching this re-reads the font file
    # from disk on every single call. bool and int args are both hashable,
    # so lru_cache works with no other changes.
    for path in _FONT_CANDIDATES[bold]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    raise FileNotFoundError(
        f"No usable {'bold' if bold else 'regular'} font found. Tried: "
        f"{_FONT_CANDIDATES[bold]}"
    )
