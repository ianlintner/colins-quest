# Colin's Quest

A fun, non-commercial NES ROM hack / parody of **Fester's Quest (USA)**. Uncle Fester
is replaced by Colin Robinson, with a parody title screen, recolored/redrawn player
sprites, and new Sunsoft-engine music for the intro and overworld.

**Distribution is patch-only.** No base ROM is committed or shipped.

## Base

- `Fester's Quest (USA).nes` — CRC32 `4a269ab1`, SHA-256
  `0f06f047e6e7cf88d2f4963eee2df574c08e91b20ef019980268d9ba761ac889`
- 262,160 bytes, mapper 1 (MMC1), 8×16 KB PRG, 16×8 KB CHR, NTSC/US.
- Place your legally owned copy at `rom/base.nes` (gitignored).

## Build

Requires Python 3 and Pillow (`python3 -m pip install Pillow`).

```bash
python3 src/build_rom.py
```

Outputs:

- `build/colins-quest.nes` — reproducibly patched ROM (gitignored)
- `build/colins-quest.ips` — IPS patch (the distributable)
- `assets/audio/*.bin` — generated Sunsoft stream data

## What is patched

- **Title:** the WWDITS wordmark and illustrated Colin key art are composed into a
  4-palette 256×240 indexed master at `assets/title/master.png` on a pure black
  (`$0F`) universal background: crisp white **WHAT WE DO IN THE SHADOWS** lockup,
  white/crimson/maroon **COLIN'S QUEST** lettering, a centered 3-shade peach-flesh
  Colin bust with beige suit, white shirt, and crimson tie, and **ENERGY VAMPIRE** /
  **PRESS START** prompts in the preserved game font (rows 25/27). The build packs
  the artwork into CHR page 10, writes the nametable and attribute table at bank 6
  `$B6D4`, and patches title palettes at `$C848-$C867` (mirroring `$0F` across SPR0-3
  entry 0 so PPU `$3F10/$3F14/$3F18/$3F1C` stay black). Generation services are not
  needed to build.
- **Sprites (`src/colin_art.py`):** complete 16×32 Colin Robinson poses (DOWN/UP/LEFT
  + hardware H-flipped RIGHT, 3 walk frames per direction, plus whip-arm overrides
  `$32/$36/$37`) sliced into Fester's exact verified OAM metasprite layout (`$10–$2F`)
  across CHR 4K pages 16, 17, and 18. Weapon overlays (`$31`, `$41`, `$42` on SPR1)
  are preserved untouched. All 10 copies of gameplay sprite palette 0 (`$C4A8` etc.)
  are changed from `0F 0F 11 36` to `0F 0F 37 36` (black outlines/glasses/tie/shoes,
  warm cream/beige suit, pale peach bald head and hands).
- **Dialogue (`src/colin_text.py`):** replaces all 7 Bank 5 house-gift messages
  (`$888E–$8973`, 213/216 bytes) with Staten Island roommate gifts — **Nadja** (Whip),
  **Guillermo** (Vice Grips), **Laszlo** (TNT), **Nandor** (Nooses), and the
  **Nadja Doll** (Potions, Invisible Potions, Missiles) — centered for the 32-column
  NES screen using the verified CHR page 19/27 font (`A–Z`, space, `.` = `0x5B`).
- **House-gift portraits (`src/colin_portraits.py`, `assets/portraits/*.txt`):** the
  five 64×72 sprite portraits (Morticia, Wednesday, Pugsley, Grandmama, Thing) are
  redrawn as Nadja, Guillermo, Laszlo, Nandor, and the Nadja doll. The builder
  re-tiles them with de-duplication (243 tiles in CHR pages 20/28), rewrites the bank 5
  metasprite lists (`$8982–$8D9A`, 1,049/1,049 bytes, 261 sprites) and the 7-entry
  pointer table at `$8974`. Art files use `?` for pixels kept from the original room
  background, filled in from your base ROM at build time.
- **Gameplay QoL (`src/colin_qol.py`):**
  - **4 Starting Life Bars** (PRG Bank 4 `$A754`): starts Colin with full 4 HP bars
    instead of brutal 2-hit resets.
  - **Energy Vampire Weapon Immunity** (PRG Bank 6 `$98A6` & `$98C4`): blue GUN/WHIP
    curse orbs despawn cleanly without downgrading weapon levels.
  - **Bullet Wall-Pass** (PRG Bank 7 `$E871`): player shots pass cleanly over curbs,
    walls, and hedges while retaining normal range expiry and enemy collision.
- **Music (`src/colin_music.py`):** full 4-channel (SQ1, SQ2, TRI, NOISE) looping
  arrangements replacing **all 6 main gameplay BGM themes** in PRG bank 3, placed
  strictly inside verified safe regions owned exclusively by tracks `{0,1,2,3,4,6,7,8}`
  plus the unowned `$AC01–$B33F` gap (7,805 / 10,620 bytes used; tracks 5 and 9–72
  untouched), with DPCM silenced via `$946D` (`0xFF`):
  - **Track 00 (`$8998`, Title) & Track 01 (`$9452`, Intro):** *"You're Dead"* (G minor,
    112.5 BPM, 16 bars / 2,048 frames).
  - **Track 02 (`$A17D`, Overworld):** *"Staten Island Nocturne"* (D harmonic minor,
    128.6 BPM, 16 bars / 1,792 frames).
  - **Track 03 (`$9532`, Boss Battle):** *"Vampiric Council Showdown"* (E Phrygian/minor,
    150 BPM, 16 bars / 1,536 frames).
  - **Track 04 & 07 (`$9B57`, Underground / Sewer):** *"Sewer Stalker"* (A minor/Dorian,
    120 BPM, 12 bars / 1,440 frames).
  - **Track 06 (`$A8F1`, 3D Building Maze):** *"Hallway of Endless Small Talk"*
    (C harmonic minor, 3/4 haunted waltz, 12 bars / 1,080 frames).
  - **Track 08 (`$B340`, Game Over):** *"Emotionally Drained"* (G minor lament,
    100 BPM, 8 bars / 1,152 frames).

## Verification

Requires a headless Mesen2 `emu-qa` HTTP runner (`EMU_QA_URL`, default `http://127.0.0.1:8095`):

```bash
python3 src/verify_sprites.py      # title + 4-direction gameplay & firing + PPU $3F00-$3F1F
python3 src/verify_wave2.py        # 4-HP HUD, bullet wall-pass A/B vs base ROM, house dialogue
python3 src/verify_audio.py all    # per-frame $4000-$4015 APU trace + 2A03 WAV/MP3 for all 6 tracks
```

Latest runs: `ok=True`, `exit_code=0`, IPS byte-exact round-trip verified (968 records,
26,450 bytes), title palette `0F061630 0F263637 0F071727 0F163730`, gameplay SPR0
`0F 0F 37 36`, 4-block HEALTH HUD + bullet wall-pass A/B verified against base ROM,
all 7 house-gift cutscenes opened live (portraits pixel-exact against the authored art),
`dpcm_triggers=0` and full 4-channel loop wrap verified across all 6 tracks.

## Status / caveats

- The original FESTER'S QUEST logo is fully replaced; the title now reads
  **COLIN'S QUEST** above the illustrated Colin portrait.
- Sprite art is hand-authored tile art, not a palette-only remix, reusing Fester's
  metasprite tile IDs/positions so the movement code stays untouched.
- Music uses the original Sunsoft sound driver and note table; no copyrighted audio
  data is copied into the patch.

## License & Legal

Original source code, patch-builder scripts, and original pixel/music compositions
in this repository are released under the **MIT License** (see `LICENSE`).

Non-commercial fan parody / ROM hack. **No base ROM or copyrighted third-party media
is distributed in this repository** — supply your own legally owned NTSC copy of
*Fester's Quest (USA)* to apply `build/colins-quest.ips` or rebuild from source.
