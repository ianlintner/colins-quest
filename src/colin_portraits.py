"""House-gift cutscene portraits for Colin's Quest.

Fester's Quest draws each house-gift portrait (Morticia, Wednesday, Pugsley,
Grandmama, and Thing-in-a-box for houses 4-6) as a 64x72 sprite metasprite:

  * PRG bank 5 $8974: 7 little-endian pointers, one per house ID ($05A0).
  * Each list is (dy, tile, attr, dx) OAM records relative to (88, 64),
    terminated by $FF. The five original lists occupy $8982-$8D9A.
  * Tiles come from CHR 4K page 20 (identical copy on page 28), which holds
    only portrait art. Sprite palette is 0F 16 26 36 (black/red/coral/peach).

The replacement art lives in assets/portraits/*.txt (64x72, one char per pixel):
' ' black/transparent, '.' red $16, 'o' coral $26, '#' peach $36, and '?' for
"same pixel as the original portrait", resolved from the user's base ROM at
build time so no original artwork is stored in this repository.

The builder re-tiles all portraits with global de-duplication, reassigns CHR
tile IDs in page 20/28, and rewrites the metasprite lists + pointer table.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART_DIR = ROOT / "assets/portraits"

BANK5_OFF = 16 + 5 * 16384
CHR_OFF = 16 + 8 * 16384
PORTRAIT_PAGES = (20, 28)
PTR_TABLE = 0x8974
LIST_START = 0x8982
LIST_END = 0x8D9B  # exclusive; original five lists end here
W, H = 64, 72

# (asset name, original list index whose room pixels '?' refers to)
PORTRAITS = [
    ("nadja", 0),        # house 0 (was Morticia)  -> Whip
    ("guillermo", 1),    # house 1 (was Wednesday) -> Vice Grips
    ("laszlo", 2),       # house 2 (was Pugsley)   -> TNT
    ("nandor", 3),       # house 3 (was Grandmama) -> Nooses
    ("nadja_doll", 4),   # houses 4-6 (was Thing)  -> Potions / Invisible / Missiles
]
HOUSE_TO_PORTRAIT = [0, 1, 2, 3, 4, 4, 4]
CHARS = {" ": 0, ".": 1, "o": 2, "#": 3}


def _b5(addr: int) -> int:
    return BANK5_OFF + (addr - 0x8000)


def _decode_tile(rom: bytes, page: int, tid: int) -> list[list[int]]:
    off = CHR_OFF + page * 4096 + tid * 16
    t = rom[off:off + 16]
    return [[((t[y] >> (7 - x)) & 1) | (((t[y + 8] >> (7 - x)) & 1) << 1) for x in range(8)] for y in range(8)]


def _encode_tile(px: tuple[tuple[int, ...], ...]) -> bytes:
    lo = bytearray(8)
    hi = bytearray(8)
    for y in range(8):
        for x in range(8):
            v = px[y][x]
            lo[y] |= (v & 1) << (7 - x)
            hi[y] |= ((v >> 1) & 1) << (7 - x)
    return bytes(lo + hi)


def _read_lists(rom: bytes) -> list[list[tuple[int, int, int, int]]]:
    ptrs = [rom[_b5(PTR_TABLE) + 2 * i] | (rom[_b5(PTR_TABLE) + 2 * i + 1] << 8) for i in range(7)]
    uniq = sorted(set(ptrs))
    assert uniq == [0x8982, 0x8A4F, 0x8B18, 0x8BF1, 0x8CC2], f"Unexpected portrait pointers {[hex(p) for p in ptrs]}"
    lists = []
    for p in uniq:
        recs = []
        a = p
        while rom[_b5(a)] != 0xFF:
            dy, tid, attr, dx = rom[_b5(a):_b5(a) + 4]
            recs.append((dy, tid, attr, dx))
            a += 4
        lists.append(recs)
    return lists


def _compose(rom: bytes, recs: list[tuple[int, int, int, int]]) -> list[list[int]]:
    img = [[0] * W for _ in range(H)]
    for dy, tid, attr, dx in recs:
        assert attr == 0
        tile = _decode_tile(rom, PORTRAIT_PAGES[0], tid)
        for y in range(8):
            for x in range(8):
                if tile[y][x]:
                    img[dy + y][dx + x] = tile[y][x]
    return img


def _load_art(name: str, original: list[list[int]]) -> list[list[int]]:
    lines = (ART_DIR / f"{name}.txt").read_text().rstrip("\n").split("\n")
    assert len(lines) == H, f"{name}: expected {H} rows, got {len(lines)}"
    img = []
    for y, line in enumerate(lines):
        assert len(line) == W, f"{name}: row {y} has {len(line)} px"
        img.append([original[y][x] if ch == "?" else CHARS[ch] for x, ch in enumerate(line)])
    return img


def apply_portraits(rom: bytearray) -> dict[str, int]:
    base = bytes(rom)
    for p in PORTRAIT_PAGES[1:]:
        a, b = CHR_OFF + PORTRAIT_PAGES[0] * 4096, CHR_OFF + p * 4096
        assert base[a:a + 4096] == base[b:b + 4096], f"CHR page {p} no longer mirrors page 20"

    orig_lists = _read_lists(base)
    originals = [_compose(base, recs) for recs in orig_lists]
    old_ids = sorted({tid for recs in orig_lists for _, tid, _, _ in recs})
    blank_ids = [t for t in range(1, 256) if t not in old_ids
                 and not any(base[CHR_OFF + 20 * 4096 + t * 16:CHR_OFF + 20 * 4096 + t * 16 + 16])]
    free_ids = old_ids + blank_ids
    assert 0 not in free_ids

    tile_ids: dict[tuple, int] = {}
    new_lists: list[list[tuple[int, int, int, int]]] = []
    for name, src in PORTRAITS:
        img = _load_art(name, originals[src])
        recs = []
        for tx in range(W // 8):
            for ty in range(H // 8):
                px = tuple(tuple(img[ty * 8 + y][tx * 8 + x] for x in range(8)) for y in range(8))
                if not any(any(r) for r in px):
                    continue
                if px not in tile_ids:
                    assert len(tile_ids) < len(free_ids), "Out of CHR tiles for portraits"
                    tile_ids[px] = free_ids[len(tile_ids)]
                recs.append((ty * 8, tile_ids[px], 0, tx * 8))
        assert len(recs) <= 64, f"{name}: {len(recs)} sprites > 64"
        new_lists.append(recs)

    # CHR: write every assigned tile into all mirrored portrait pages
    for px, tid in tile_ids.items():
        enc = _encode_tile(px)
        for page in PORTRAIT_PAGES:
            off = CHR_OFF + page * 4096 + tid * 16
            rom[off:off + 16] = enc

    # Metasprite lists + pointer table
    addr = LIST_START
    starts = []
    for recs in new_lists:
        starts.append(addr)
        blob = bytes(b for rec in recs for b in rec) + b"\xFF"
        rom[_b5(addr):_b5(addr) + len(blob)] = blob
        addr += len(blob)
    assert addr <= LIST_END, f"Portrait metasprites overflow: ${addr:04X} > ${LIST_END:04X}"
    rom[_b5(addr):_b5(LIST_END)] = b"\xFF" * (LIST_END - addr)
    for house, pidx in enumerate(HOUSE_TO_PORTRAIT):
        p = starts[pidx]
        rom[_b5(PTR_TABLE) + 2 * house] = p & 0xFF
        rom[_b5(PTR_TABLE) + 2 * house + 1] = p >> 8

    return {
        "portraits": len(new_lists),
        "unique_tiles": len(tile_ids),
        "sprites": sum(len(r) for r in new_lists),
        "list_bytes": addr - LIST_START,
        "list_budget": LIST_END - LIST_START,
    }
