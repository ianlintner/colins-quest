"""Compose Sunsoft-style tracks and build Colin's Quest patches.

Outputs:
  build/colins-quest.nes  (patched from local rom/base.nes; never committed)
  build/colins-quest.ips  (IPS patch, patch-only distribution)
  assets/audio/intro_*.bin, assets/audio/bgm_*.bin (stream artifacts)
"""
from __future__ import annotations
from pathlib import Path

import colin_art
import colin_music
import colin_portraits
import colin_qol
import colin_text

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / 'rom/base.nes'
OUT = ROOT / 'build'
AUDIO = ROOT / 'assets/audio'
OUT.mkdir(exist_ok=True)
AUDIO.mkdir(exist_ok=True, parents=True)

rom = bytearray(ROM.read_bytes())
music_stats = colin_music.apply_music(rom, AUDIO)
print('MUSIC:', music_stats)
colin_art.apply(rom)
text_stats = colin_text.apply_text(rom)
print('TEXT:', text_stats)
portrait_stats = colin_portraits.apply_portraits(rom)
print('PORTRAITS:', portrait_stats)
qol_stats = colin_qol.apply_qol(rom)
print('QOL:', qol_stats)

patched = bytes(rom)
base = ROM.read_bytes()
assert len(patched) == len(base), f'ROM size mismatch: {len(patched)} != {len(base)}'
(OUT / 'colins-quest.nes').write_bytes(patched)

# ---- IPS patch (no ROM shipped) ----
def apply_ips(src: bytes, patch_bytes: bytes) -> bytes:
    assert patch_bytes[:5] == b'PATCH'
    out = bytearray(src)
    pos = 5
    while patch_bytes[pos:pos + 3] != b'EOF':
        off = int.from_bytes(patch_bytes[pos:pos + 3], 'big')
        length = int.from_bytes(patch_bytes[pos + 3:pos + 5], 'big')
        pos += 5
        if length == 0:
            rle_len = int.from_bytes(patch_bytes[pos:pos + 2], 'big')
            val = patch_bytes[pos + 2]
            pos += 3
            out[off:off + rle_len] = bytes([val]) * rle_len
        else:
            out[off:off + length] = patch_bytes[pos:pos + length]
            pos += length
    return bytes(out)

def ips(data: bytes, out: Path) -> None:
    recs = []
    i = 0
    while i < len(data):
        if data[i] == base[i]: i += 1; continue
        j = i + 1
        while j < len(data) and data[j] != base[j] and j - i < 0x7FFF: j += 1
        if i == 0x454F46:  # avoid literal 'EOF' offset header
            i -= 1
        recs.append((i, data[i:j])); i = j
    blob = bytearray(b'PATCH')
    for off, payload in recs:
        for k in range(0, len(payload), 0x7FFF):
            part = payload[k:k + 0x7FFF]
            blob += bytes([off >> 16, (off >> 8) & 0xff, off & 0xff, len(part) >> 8, len(part) & 0xff]) + part
            off += len(part)
    blob += b'EOF'
    out.write_bytes(blob)
    assert apply_ips(base, bytes(blob)) == data, 'IPS round-trip verification failed!'
    print(f'IPS: {len(recs)} records, {len(blob)} bytes (round-trip verified)')

ips(patched, OUT / 'colins-quest.ips')
print('WROTE', OUT / 'colins-quest.nes', OUT / 'colins-quest.ips')
