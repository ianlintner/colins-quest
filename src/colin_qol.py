"""Surgical gameplay quality-of-life patches for Colin's Quest.

Each patch verifies the exact original 6502 bytes from Fester's Quest (USA)
before applying an equal-length replacement:

1. Full 4 Starting Life Bars (PRG Bank 4 $A755):
   Vanilla starts with only 2 HP bars ($04EA = 2), causing brutal 2-hit resets.
   Starts Colin with all 4 life bars ($04EA = 4, $04E9 = 4). The Boss-1 check
   at Bank 5 $80BC (CMP #$02; BNE +) leaves 4-bar HP untouched.

2. Energy Vampire Weapon Immunity (PRG Bank 6 $98A6 & $98C4):
   Blue GUN/WHIP curse orbs normally decrement $04E7/$04E8 and play the buzz
   SFX. Redirects both handlers cleanly to $98DA (item despawn + return) so
   Colin's weapon upgrades can never be drained.

3. Bullet Wall-Pass (PRG Bank 7 $E871):
   Player gun bullets normally check tile solid-wall bit ($40) via $D1C3 and
   clink/vanish on curbs, hedges, and doorways. Jumps directly to $E899 (which
   immediately reloads X from $D6) so bullets pass cleanly over walls while
   retaining normal range expiry and enemy collision.
"""
from __future__ import annotations


def _prg_off(bank: int, addr: int) -> int:
    base = 0xC000 if bank == 7 else 0x8000
    assert base <= addr < base + 0x4000, f"Address ${addr:04X} out of range for bank {bank}"
    return 16 + bank * 16384 + (addr - base)


def _patch_bytes(rom: bytearray, bank: int, addr: int, expected: bytes, replacement: bytes, label: str) -> None:
    assert len(expected) == len(replacement), f"{label}: length mismatch"
    off = _prg_off(bank, addr)
    actual = bytes(rom[off:off + len(expected)])
    assert actual == expected, (
        f"{label} at Bank {bank} ${addr:04X}: expected {expected.hex()}, got {actual.hex()}"
    )
    rom[off:off + len(replacement)] = replacement


def apply_qol(rom: bytearray) -> dict[str, bool]:
    """Apply all verified gameplay QoL patches."""
    # 1. Start with 4 life bars instead of 2 (Bank 4 $A754: LDA #$02; STA $04EA)
    _patch_bytes(
        rom,
        bank=4,
        addr=0xA754,
        expected=bytes([0xA9, 0x02, 0x8D, 0xEA, 0x04]),
        replacement=bytes([0xA9, 0x04, 0x8D, 0xEA, 0x04]),
        label="starting_4_hp",
    )

    # 2a. Blue GUN pickup no longer downgrades $04E7 (Bank 6 $98A6 -> JMP $98DA)
    _patch_bytes(
        rom,
        bank=6,
        addr=0x98A6,
        expected=bytes([0xA9, 0x2E, 0x20, 0xC5, 0xC3, 0xCE, 0xE7, 0x04]),
        replacement=bytes([0x4C, 0xDA, 0x98, 0xEA, 0xEA, 0xEA, 0xEA, 0xEA]),
        label="no_gun_downgrade",
    )

    # 2b. Blue WHIP pickup no longer downgrades $04E8 (Bank 6 $98C4 -> JMP $98DA)
    _patch_bytes(
        rom,
        bank=6,
        addr=0x98C4,
        expected=bytes([0xA9, 0x2E, 0x20, 0xC5, 0xC3, 0xCE, 0xE8, 0x04]),
        replacement=bytes([0x4C, 0xDA, 0x98, 0xEA, 0xEA, 0xEA, 0xEA, 0xEA]),
        label="no_whip_downgrade",
    )

    # 3. Player gun bullets pass through walls (Bank 7 $E871: LDA $C9; BNE $E899 -> JMP $E899; NOP)
    _patch_bytes(
        rom,
        bank=7,
        addr=0xE871,
        expected=bytes([0xA5, 0xC9, 0xD0, 0x24]),
        replacement=bytes([0x4C, 0x99, 0xE8, 0xEA]),
        label="bullet_wall_pass",
    )

    return {
        "starting_4_hp": True,
        "no_weapon_downgrade": True,
        "bullet_wall_pass": True,
    }
