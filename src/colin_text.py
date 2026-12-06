"""What We Do in the Shadows parody dialogue and house-gift text for Colin's Quest.

Replaces all 7 Addams Family house-gift messages in PRG bank 5 ($888E-$8973) with
Staten Island roommate gifts (Nadja, Guillermo, Laszlo, Nandor, The Guide,
Nadja Doll, and Sean).

Verified CHR font (pages 19 & 27): A-Z = 0x41-0x5A, space = 0x20, period '.' = 0x5B.
String format: [<ppu_hi> <ppu_lo> <chars...> 0xFF]+ followed by terminal 0xFF.
"""
from __future__ import annotations

BANK5_ROM_OFF = 16 + 5 * 16384
PTR_TABLE_ADDR = 0x888E   # 7 little-endian 16-bit pointers ($888E-$889B)
STR_POOL_START = 0x889C   # 216 bytes ($889C-$8973)
STR_POOL_END = 0x8974
STR_POOL_SIZE = STR_POOL_END - STR_POOL_START

# 7 house-gift entries (index matches $05A0 house ID in Bank 5 $834B)
# Houses 4-6 share one portrait (originally Thing ×3), now the Nadja doll ×3.
HOUSE_GIFTS: list[list[str]] = [
    ["NADJA GIVES YOU A WHIP."],                 # 0: Whip (was Morticia)
    ["GUILLERMO GIVES", "VICE GRIPS."],          # 1: Vice Grips (was Wednesday)
    ["LASZLO GIVES YOU TNT."],                   # 2: TNT (was Pugsly)
    ["NANDOR GIVES YOU NOOSES."],                # 3: Nooses (was Mama)
    ["NADJA DOLL GIVES POTIONS."],               # 4: Potions (was Thing)
    ["NADJA DOLL GIVES", "INVISIBLE POTIONS."],   # 5: Invisible Potions (was Thing)
    ["NADJA DOLL GIVES MISSILES."],              # 6: Missiles (was Thing)
]

ROW_BASES = (0x22C0, 0x2300)  # centered rows 22 and 24 in nametable $2000


def _encode_line(text: str, row_base: int) -> bytes:
    assert 1 <= len(text) <= 28, f"Line too wide for 32-col NES screen: {text!r}"
    col = (32 - len(text)) // 2
    ppu = row_base + col
    out = bytearray([ppu >> 8, ppu & 0xFF])
    for ch in text:
        if "A" <= ch <= "Z":
            out.append(ord(ch))
        elif ch == " ":
            out.append(0x20)
        elif ch == ".":
            out.append(0x5B)
        else:
            raise ValueError(f"Unsupported glyph {ch!r} in house-gift font (allowed: A-Z, space, '.')")
    out.append(0xFF)
    return bytes(out)


def _encode_message(lines: list[str]) -> bytes:
    assert 1 <= len(lines) <= 2, f"Expected 1-2 lines, got {len(lines)}"
    out = bytearray()
    for idx, line in enumerate(lines):
        out.extend(_encode_line(line, ROW_BASES[idx]))
    out.append(0xFF)  # message terminator
    return bytes(out)


def apply_text(rom: bytearray) -> dict[str, int]:
    """Patch all 7 Bank 5 house-gift dialogue strings and pointer table."""
    # Sanity-check base ROM before patching
    orig_check_off = BANK5_ROM_OFF + (0x889E - 0x8000)
    assert rom[orig_check_off:orig_check_off + 8] == b"MORTICIA", (
        f"Unexpected Bank 5 text signature at $889E: {rom[orig_check_off:orig_check_off + 8]!r}"
    )
    orig_ptrs_off = BANK5_ROM_OFF + (PTR_TABLE_ADDR - 0x8000)
    assert rom[orig_ptrs_off:orig_ptrs_off + 2] == bytes([0x9C, 0x88]), "Unexpected Bank 5 pointer table"

    ptrs = bytearray()
    pool = bytearray()
    cur_addr = STR_POOL_START
    for lines in HOUSE_GIFTS:
        ptrs.extend([cur_addr & 0xFF, cur_addr >> 8])
        blob = _encode_message(lines)
        pool.extend(blob)
        cur_addr += len(blob)

    used = len(pool)
    assert used <= STR_POOL_SIZE, f"House-gift text overflow: {used} > {STR_POOL_SIZE} bytes"
    pool.extend(bytes([0xFF]) * (STR_POOL_SIZE - used))
    assert len(ptrs) == 14 and len(pool) == STR_POOL_SIZE

    pool_off = BANK5_ROM_OFF + (STR_POOL_START - 0x8000)
    rom[orig_ptrs_off:orig_ptrs_off + 14] = ptrs
    rom[pool_off:pool_off + STR_POOL_SIZE] = pool

    return {"house_messages": len(HOUSE_GIFTS), "bytes_used": used, "bytes_budget": STR_POOL_SIZE}
