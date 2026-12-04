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
- **Music (`src/colin_music.py`):** full 4-channel (SQ1, SQ2, TRI, NOISE) looping
  arrangements compiled for the existing Sunsoft driver in PRG bank 3, placed strictly
  in verified safe regions owned only by tracks 00–02 (`$AC01–$B33F`, `$A198–$A8F0`,
  `$8D45–$9451`, `$89B3–$8D33`; 3,723 bytes used), with DPCM cleanly silenced via
  `$946D` (`0xFF`) so no original Fester's Quest DPCM bassline clashes:
  - **Track 00 (`$8998`, Title) & Track 01 (`$9452`, Intro):** 16-bar seamless loop
    (2,048 frames, G minor, 112.5 BPM) NES chiptune arrangement of *"You're Dead"*
    (vocal lead + vibrato, plucked 12.5%-duty acoustic guitar, true-octave Triangle
    bass vamp, and brushed noise percussion).
  - **Track 02 (`$A17D`, Overworld):** 16-bar seamless loop (1,792 frames, D harmonic
    minor, 128.6 BPM) original WWDITS-inspired *"Staten Island Nocturne"* (Sunsoft
    50%-duty echo lead, 25%-duty baroque harpsichord arpeggios, octave-bounce Triangle
    bass, and driving noise percussion).
  - Verify real hardware APU output from Mesen2 (`emu-qa`) and render 2A03 WAV/MP3:
    `python3 src/verify_audio.py both`.

## Verification

Requires a headless Mesen2 `emu-qa` HTTP runner (`EMU_QA_URL`, default `http://127.0.0.1:8095`):

```bash
python3 src/verify_sprites.py      # title + 4-direction gameplay & firing + PPU $3F00-$3F1F
python3 src/verify_audio.py both   # per-frame $4000-$4015 APU trace + 2A03 WAV/MP3 render
```

Latest runs: `ok=True`, `exit_code=0`, IPS byte-exact round-trip verified (319 records,
11,102 bytes), title palette `0F061630 0F263637 0F071727 0F163730`, gameplay SPR0
`0F 0F 37 36`, zero unintended DPCM triggers (`dpcm_triggers=0`), and full seamless
loop wrap on both tracks.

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
