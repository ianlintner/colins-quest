"""Hand-drawn Colin sprite and custom title screen art patches.

All art is original pixel art generated here; no copyrighted assets are copied.
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# In-game Colin Robinson 16x32 player sprites (sliced into Fester's exact OAM
# metasprite tile layout across CHR 4K pages 16, 17, and 18).
#
# Palette SPR0 ($C4A8 + 9 copies): 0F 0F 37 36
#   '.' (0) = transparent
#   'K' (1) = $0F black (outlines, square glasses frames, tie, shoes)
#   'C' (2) = $37 warm cream/beige (suit jacket, trousers, lens highlight)
#   'S' (3) = $36 pale peach (bald head, ears, face, hands)
#
# Verified OAM tile map (from Mesen2 capture of base ROM):
#   DOWN  (front): ($10,$20) / ($11,$21) / ($12,$22) + legs ($13,$23 | $14,$24 | $15,$25)
#   UP    (back):  ($16,$26) / ($17,$27) / ($18,$18H) + legs ($19,$29 | $1A,$2A | $2AH,$1AH)
#   LEFT  (side):  ($1B,$2B) / ($1C,$2C) / ($1D,$2D) + legs ($1E,$2E | $1F,$2F | $2FH,$1FH)
#   RIGHT (side):  exact H-flip of LEFT
#   Whip-arm overrides: $36 (DOWN left upper), $37 (DOWN right torso), $32 (LEFT front torso)
#   Weapon overlays ($31, $41, $42 on SPR1) are deliberately preserved untouched.
# ---------------------------------------------------------------------------

_DOWN_TOP = [
    "....KKKKKKKK....",  # 0  bald dome top
    "..KKSSSSSSSSKK..",  # 1
    ".KSSSSSSSSSSSSK.",  # 2  high bald forehead
    ".KSSSSSSSSSSSSK.",  # 3
    ".KSSSSSSSSSSSSK.",  # 4
    ".KKKKKKSSKKKKKK.",  # 5  square glasses top rims
    "KSKCKCKKKKCKCKSK",  # 6  ears + lenses + pupils + bridge
    "KSKCCCKSSKCCCKSK",  # 7  lower lenses + nose
    ".KKKKKKSSKKKKKK.",  # 8  glasses bottom rims
    "..KSSSSSSSSSSK..",  # 9  cheeks
    "..KSSSKKKKSSSK..",  # 10 deadpan mouth
    "...KSSSSSSSSK...",  # 11 clean chin (1px break before collar)
    "..KKCCKSSKCCKK..",  # 12 open collar & neck
    ".KCCCCKKKKCCCCK.",  # 13 sloped shoulders + tie knot
    ".KCCKCCKKCCKCCK.",  # 14 lapels + narrow tie
    "KCCKCCCKKCCCKCCK",  # 15 jacket + arms + tie
    "KCCKCCCKKCCCKCCK",  # 16
    "KCCKCCCKKCCCKCCK",  # 17
    "KCCKCCCCCCCCKCCK",  # 18 lower jacket
    "KCCKCCCCCCCCKCCK",  # 19 cuffs
    "KSSKCCCCCCCCKSSK",  # 20 hands
    ".KKKCCKKKKCCKKK.",  # 21 jacket hem
    "...KCCK..KCCK...",  # 22 trousers top
    "...KCCK..KCCK...",  # 23
]
_DOWN_LEG_STAND = [
    "...KCCK..KCCK...",  # 24
    "...KCCK..KCCK...",  # 25
    "...KCCK..KCCK...",  # 26
    "...KKKK..KKKK...",  # 27 dress shoes
    "..KKKKK..KKKKK..",  # 28
    "..KKKKK..KKKKK..",  # 29
    "...KKK....KKK...",  # 30
    "................",  # 31
]
_DOWN_LEG_STEP1 = [
    "...KCCK..KCCK...",  # 24
    "...KCCK..KCCK...",  # 25 right leg lifted
    "...KCCK..KKKK...",  # 26 cuff -> shoe
    "...KCCK..KKKK...",  # 27
    "..KKKKK...KK....",  # 28 left foot planted lower
    "..KKKKK.........",  # 29
    "...KKK..........",  # 30
    "................",  # 31
]
_DOWN_LEG_STEP2 = [r[::-1] for r in _DOWN_LEG_STEP1]

# UP (back-facing): rows 16..23 MUST be horizontally symmetric ($18 + $18H).
_UP_TOP = [
    "....KKKKKKKK....",  # 0
    "..KKSSSSSSSSKK..",  # 1
    ".KSSSSSSSSSSSSK.",  # 2  smooth bald back of head
    ".KSSSSSSSSSSSSK.",  # 3
    ".KSSSSSSSSSSSSK.",  # 4
    ".KSSSSSSSSSSSSK.",  # 5
    "KSSSSSSSSSSSSSSK",  # 6  ears from behind
    "KSSSSSSSSSSSSSSK",  # 7
    ".KSSSSSSSSSSSSK.",  # 8
    "..KSSSSSSSSSSK..",  # 9
    "...KSSSSSSSSK...",  # 10 nape
    "..KKCCCCCCCCKK..",  # 11 suit collar back
    ".KCCCCCCCCCCCCK.",  # 12 sloped shoulders
    ".KCCKCCCCCCKCCK.",  # 13 arm seams
    "KCCKCCCCCCCCKCCK",  # 14
    "KCCKCCCCCCCCKCCK",  # 15
    "KCCKCCCCCCCCKCCK",  # 16 symmetric ($18 / $18H)
    "KCCKCCCCCCCCKCCK",  # 17
    "KCCKCCCCCCCCKCCK",  # 18
    ".KCKCCCCCCCCKCK.",  # 19 tapered waist
    ".KSKCCCCCCCCKSK.",  # 20 hands
    ".KKKCCKKKKCCKKK.",  # 21 jacket hem
    "...KCCK..KCCK...",  # 22
    "...KCCK..KCCK...",  # 23
]
_UP_LEG_STAND = _DOWN_LEG_STAND
_UP_LEG_STEP1 = _DOWN_LEG_STEP1

# LEFT (side profile facing left; RIGHT is the exact hardware H-flip).
_LEFT_TOP = [
    "....KKKKKKKK....",  # 0  bald dome
    "..KKSSSSSSSSKK..",  # 1
    ".KSSSSSSSSSSSSK.",  # 2  high forehead
    ".KSSSSSSSSSSSSK.",  # 3
    "..KSSSSSSSSSSSK.",  # 4  brow
    "..KKKKKSSSSSSSK.",  # 5  glasses top rim
    ".KKCKCKKKKKKSSK.",  # 6  single square lens + temple arm
    ".KKCCCKSSSSKSKK.",  # 7  lens bottom + cheek + ear
    "KSSKKKKSSSSKSKK.",  # 8  projecting nose + bottom rim + ear
    ".KKSSSSSSSSSSK..",  # 9  upper lip / cheek
    "..KSSSSSSSSSSK..",  # 10 mouth / jaw
    "...KKSSSSSSSK...",  # 11 clean chin
    "...KKKCCCCCCK...",  # 12 crisp collar & front tie notch
    "..KCCKCCCCCCK...",  # 13 tailored shoulder + lapel line
    "..KCCCCCCCCCCK..",  # 14 slimmed torso profile
    ".KCCCCKCCCCCCK..",  # 15 open sleeve crease
    "KSSCCKCCCCCCCK..",  # 16 forward hand reaching for weapon + sleeve
    "KSSCCCCCCCCCCK..",  # 17 hand + forearm
    ".KKCCKCCCCCCCK..",  # 18 sleeve underside
    "..KCCCCCCCCCCK..",  # 19 waist
    "..KCCCCCCCCCCK..",  # 20 jacket skirt
    "..KCCCCCCCCCCK..",  # 21 jacket hem
    "...KCCCCCCCCK...",  # 22 centered hips (flip-safe stride)
    "...KCCCCCCCCK...",  # 23
]
_LEFT_LEG_STAND = [
    "....KCCKKCCK....",  # 24
    "....KCCKKCCK....",  # 25
    "....KCCKKCCK....",  # 26
    "...KKKK..KKKK...",  # 27 separated shoes
    "..KKKKK..KKKK...",  # 28
    "..KKKKK..KKKK...",  # 29
    "...KKK....KK....",  # 30
    "................",  # 31
]
_LEFT_LEG_STEP1 = [
    "...KCCK..KCCK...",  # 24 centered hip join for seamless H-flip
    "..KCCK....KCCK..",  # 25
    "..KCCK....KKKK..",  # 26 trailing foot lifts 1px
    ".KKKKK....KKKKK.",  # 27
    ".KKKKK.....KKK..",  # 28 leading foot planted 1px lower
    "..KKKK..........",  # 29
    "...KK...........",  # 30
    "................",  # 31
]

# Whip-arm / recoil alternates ($36 replaces $11, $37 replaces $22, $32 replaces $1D)
_WHIP_36 = [
    ".KKKKKKSS"[:8],  # y=8  matches $11 top
    "..KSSSSSS"[:8],  # y=9
    "..KSSSKKK"[:8],  # y=10
    ".KSSKSSSS"[:8],  # y=11 raised hand on left
    "KSSSKCKSS"[:8],  # y=12
    "KSSSKCCKK"[:8],  # y=13
    ".KKKCCKCC"[:8],  # y=14
    "KCCKCCCKK"[:8],  # y=15
]
_WHIP_37 = [
    "KKCCCKCCK"[1:],  # y=16 matches $22 with forward hand
    "KKCCCKSSK"[1:],  # y=17
    "CCCCCKSSK"[1:],  # y=18
    "CCCCCCKKK"[1:],  # y=19
    "CCCCCCCCK"[1:],  # y=20
    "KKKKCCKKK"[1:],  # y=21
    "..KCCK..."[1:],  # y=22
    "..KCCK..."[1:],  # y=23
]
_WHIP_32 = [
    "..KCCKCC",       # y=16 LEFT front torso with hand tucked at chest
    "..KSSKCC",       # y=17
    "..KSSKCC",       # y=18
    "..KKKKCC",       # y=19
    "..KCCCCC",       # y=20
    "..KCCCCC",       # y=21
    "...KCCCC",       # y=22
    "...KCCCC",       # y=23
]


def _slice_pair(rows_8: list[str]) -> tuple[list[str], list[str]]:
    assert len(rows_8) == 8 and all(len(r) == 16 for r in rows_8)
    return [r[:8] for r in rows_8], [r[8:] for r in rows_8]


def _build_sprite_art() -> dict[int, list[str]]:
    for y in range(16, 24):
        assert _UP_TOP[y] == _UP_TOP[y][::-1], f"UP row {y} must be symmetric for $18/$18H"
    art: dict[int, list[str]] = {}
    # DOWN
    art[0x10], art[0x20] = _slice_pair(_DOWN_TOP[0:8])
    art[0x11], art[0x21] = _slice_pair(_DOWN_TOP[8:16])
    art[0x12], art[0x22] = _slice_pair(_DOWN_TOP[16:24])
    art[0x13], art[0x23] = _slice_pair(_DOWN_LEG_STAND)
    art[0x14], art[0x24] = _slice_pair(_DOWN_LEG_STEP1)
    art[0x15], art[0x25] = _slice_pair(_DOWN_LEG_STEP2)
    # UP
    art[0x16], art[0x26] = _slice_pair(_UP_TOP[0:8])
    art[0x17], art[0x27] = _slice_pair(_UP_TOP[8:16])
    art[0x18], _ = _slice_pair(_UP_TOP[16:24])  # right half is $18 H-flipped
    art[0x19], art[0x29] = _slice_pair(_UP_LEG_STAND)
    art[0x1A], art[0x2A] = _slice_pair(_UP_LEG_STEP1)
    # LEFT (and H-flipped RIGHT)
    art[0x1B], art[0x2B] = _slice_pair(_LEFT_TOP[0:8])
    art[0x1C], art[0x2C] = _slice_pair(_LEFT_TOP[8:16])
    art[0x1D], art[0x2D] = _slice_pair(_LEFT_TOP[16:24])
    art[0x1E], art[0x2E] = _slice_pair(_LEFT_LEG_STAND)
    art[0x1F], art[0x2F] = _slice_pair(_LEFT_LEG_STEP1)
    # Whip / recoil variants
    art[0x36] = _WHIP_36
    art[0x37] = _WHIP_37
    art[0x32] = _WHIP_32
    return art


SPRITE_ART = _build_sprite_art()

CHAR_VALUES = {'.': 0, 'K': 1, 'C': 2, 'S': 3}


def tile_bytes(rows: list[str]) -> bytes:
    assert len(rows) == 8 and all(len(r) == 8 for r in rows)
    return bytes(
        [sum(1 << (7 - x) for x, ch in enumerate(row) if CHAR_VALUES[ch] & 1) for row in rows] +
        [sum(1 << (7 - x) for x, ch in enumerate(row) if CHAR_VALUES[ch] & 2) for row in rows]
    )


def apply_sprites(rom: bytearray) -> None:
    """Overwrite player tiles in CHR 4K pages 16/17/18 with original Colin art."""
    for page in (16, 17, 18):
        base = 16 + 8 * 16384 + page * 4096  # true 4K pages 16/17/18
        for tid, rows in SPRITE_ART.items():
            data = tile_bytes(rows)
            assert len(data) == 16
            rom[base + tid * 16:base + tid * 16 + 16] = data

    # Sprite palette 0 lives at $C4A8 (file 0x1C4A8) + 9 copies across bank 7.
    # Replace Fester's black/blue/peach (0F 0F 11 36) with Colin's black/beige-suit/peach (0F 0F 37 36).
    old = bytes.fromhex('0f0f1136')
    new = bytes.fromhex('0f0f3736')
    pos = 0
    patched = 0
    while True:
        pos = rom.find(old, pos)
        if pos < 0:
            break
        rom[pos:pos + 4] = new
        pos += 4
        patched += 1
    assert patched >= 10, f'Expected >=10 SPR0 palette copies, patched {patched}'

# ---------------------------------------------------------------------------
# Custom title screen
# ---------------------------------------------------------------------------

def apply_title(rom: bytearray) -> None:
    """Encode our indexed 4-palette master to CHR page 10; retain original font."""
    from collections import Counter
    from pathlib import Path
    from PIL import Image

    with Image.open(Path(__file__).resolve().parents[1] / 'assets/title/master.png') as im:
        assert im.mode == 'P' and im.size == (256, 240)
        pixels = im.tobytes()

    chr_base = 16 + 8 * 16384 + 10 * 4096
    nt = 16 + 6 * 16384 + (0xB6D4 - 0x8000)
    ids = [*range(0x60, 256), *range(0x40)]

    # Determine exact 2-bit palette ID (0..3) for every 16x16 attribute cell.
    pal_grid = [[0] * 16 for _ in range(15)]
    for ay in range(15):
        for ax in range(16):
            pals = set()
            for dy in range(16):
                row_off = (ay * 16 + dy) * 256 + ax * 16
                for v in pixels[row_off:row_off + 16]:
                    if v > 0:
                        pals.add((v - 1) // 3)
            assert len(pals) <= 1, f'Attribute clash at cell ({ax},{ay}): {pals}'
            if pals:
                pal_grid[ay][ax] = next(iter(pals))

    # Normalize each 8x8 tile into 2-bit pixel values (0..3) within its cell's palette.
    tiles = []
    for y in range(0, 240, 8):
        for x in range(0, 256, 8):
            raw = bytes(
                0 if (v := pixels[(y + j) * 256 + x + i]) == 0 else ((v - 1) % 3) + 1
                for j in range(8) for i in range(8)
            )
            tiles.append(raw)

    # Replace least-different patterns first, weighted by on-screen frequency.
    freq = Counter(tiles)
    live = list(freq)
    alias = {k: k for k in live}
    def distance(a: bytes, b: bytes) -> int:
        return sum(x != y for x, y in zip(a, b))
    if len(live) > len(ids):
        pairs = sorted(
            (distance(a, b) * freq[a], a, b)
            for a in live if any(a)
            for b in live if a != b and freq[b] >= freq[a]
        )
        kept = set(live)
        for _, a, b in pairs:
            if len(kept) <= len(ids):
                break
            if a in kept and b in kept:
                kept.remove(a)
                alias[a] = b
        live = [t for t in live if t in kept]
    assert len(live) <= len(ids)

    index = dict(zip(live, ids))
    ntdata = bytearray()
    for t in tiles:
        while alias[t] != t:
            t = alias[t]
        ntdata.append(index[t])
    for t, i in index.items():
        bits = bytes(
            sum(((t[y * 8 + x] >> plane) & 1) << (7 - x) for x in range(8))
            for plane in (0, 1) for y in range(8)
        )
        assert len(bits) == 16
        rom[chr_base + i * 16:chr_base + i * 16 + 16] = bits

    # Inject preserved-font prompts cleanly in their own dedicated attribute rows.
    for row, text, pal_id in [(25, 'ENERGY VAMPIRE', 2), (27, 'PRESS START', 3)]:
        start = row * 32 + (32 - len(text)) // 2
        ntdata[start:start + len(text)] = bytes(0x5D if c == ' ' else ord(c) for c in text)
        ay = row // 2
        for ax in range(16):
            pal_grid[ay][ax] = pal_id

    attrs = bytearray(64)
    for ay in range(15):
        for ax in range(16):
            shift = 4 * (ay % 2) + 2 * (ax % 2)
            attrs[(ay // 2) * 8 + (ax // 2)] |= (pal_grid[ay][ax] & 0x03) << shift

    assert len(ntdata) == 960 and len(attrs) == 64
    rom[nt:nt + 1024] = ntdata + attrs

    # Pure black ($0F) universal BG + 4 dedicated title palettes:
    #   Pal 0: 0F 06 16 30 (black, dark maroon, crimson, white — WWDITS + COLIN'S QUEST)
    #   Pal 1: 0F 26 36 37 (black, terracotta shadow, rosy peach, golden peach — Colin face)
    #   Pal 2: 0F 07 17 27 (black, dark brown, warm brown, amber-orange — ENERGY VAMPIRE)
    #   Pal 3: 0F 16 37 30 (black, crimson tie, beige suit, white shirt / PRESS START)
    pal = 16 + 7 * 16384 + (0xC848 - 0xC000)
    pal_bytes = bytes.fromhex('0f061630 0f263637 0f071727 0f163730')
    assert len(pal_bytes) == 16
    rom[pal:pal + 16] = pal_bytes
    # Keep entry 0 ($0F black) identical across title SPR0-3 ($C858-$C867) because
    # PPU $3F10/$3F14/$3F18/$3F1C mirror universal background $3F00/$3F04/$3F08/$3F0C.
    for spr_i in range(4):
        rom[pal + 16 + spr_i * 4] = 0x0F

def apply(rom: bytearray) -> None:
    apply_sprites(rom)
    apply_title(rom)
