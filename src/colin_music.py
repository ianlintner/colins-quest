"""Sunsoft NES sound-driver compiler and original chiptune scores for Colin's Quest.

Compiles 4-channel (SQ1, SQ2, TRI, NOISE) looping music streams for Fester's Quest's
Sunsoft sound engine (PRG bank 3, $8000-$BFFF), placing all envelopes and streams strictly
inside verified safe regions owned only by replaced BGM tracks {0,1,2,3,4,6,7,8} plus the
unowned bank-3 gap $AC01-$B33F (never touching tracks 5, 9..72 or any track header).

Tracks patched:
  - Track 00 ($8998, Title Screen) & Track 01 ($9452, Intro): "You're Dead" NES parody
    arrangement (G minor, 112.5 BPM, 16-bar seamless loop).
  - Track 02 ($A17D, Overworld BGM): "Staten Island Nocturne" (D harmonic minor,
    128.6 BPM, 16-bar seamless loop).
  - Track 03 ($9532, Boss Battle): "Vampiric Council Showdown" (E Phrygian/minor,
    150 BPM, 16-bar seamless loop).
  - Track 04 & 07 ($9B57, Underground / Sewer): "Sewer Stalker" (A minor/Dorian,
    120 BPM, 12-bar seamless loop).
  - Track 06 ($A8F1, 3D Building Maze): "Hallway of Endless Small Talk" (C harmonic
    minor, 3/4 haunted waltz, 12-bar seamless loop).
  - Track 08 ($B340, Game Over): "Emotionally Drained" (G minor lament, 100 BPM,
    8-bar seamless loop).
"""
from __future__ import annotations

from pathlib import Path

BANK3_ROM_OFF = 16 + 3 * 16384
SILENT_STREAM_ADDR = 0x946D  # verified 0xFF byte owned only by Track 01

# Verified safe bank-3 ranges (owned exclusively by {0,1,2,3,4,6,7,8} or unowned gap,
# strictly excluding all 27-byte track headers and $946D per src/sunsoft_walk.py).
SAFE_REGIONS: list[tuple[int, int]] = [
    (0xA90C, 0xB340),  # 2,612 bytes (Track 06 body + unowned gap before Track 08)
    (0xA198, 0xA894),  # 1,788 bytes (Track 02 body)
    (0x954D, 0x9B57),  # 1,546 bytes (Track 03 body)
    (0x9B72, 0xA0AC),  # 1,338 bytes (Track 04/07 body)
    (0x8E19, 0x9105),  #   748 bytes (Track 00 body)
    (0x912F, 0x939C),  #   621 bytes (Track 00 body)
    (0x8BD8, 0x8DFD),  #   549 bytes (Track 00 body)
    (0xB35B, 0xB569),  #   526 bytes (Track 08 body)
    (0x8A13, 0x8BBC),  #   425 bytes (Track 00 body)
    (0x946F, 0x9532),  #   195 bytes (Track 01 body)
    (0x93A4, 0x940B),  #   103 bytes (Track 00 DPCM)
    (0x9413, 0x9452),  #    63 bytes (Track 00 tail)
    (0xA89B, 0xA8D6),  #    59 bytes (Track 02 tail)
    (0x89CE, 0x89FD),  #    47 bytes (Track 00 head)
]

# Verified Sunsoft noise note indices (low byte of $86C3 table -> $400E noise period)
NOI_SHAKER = 0x5E  # $400E = 0x02 (tight metallic hi-hat / shaker)
NOI_HAT    = 0x5D  # $400E = 0x03 (crisp brushed hi-hat)
NOI_RIM    = 0x02  # $400E = 0x04 (snappy rim/clap)
NOI_SNARE  = 0x06  # $400E = 0x89 (punchy snare snap)
NOI_TOM    = 0x0E  # $400E = 0x8A (low snare/tom)
NOI_KICK   = 0x1F  # $400E = 0x0D (warm booming kick)

# Custom Sunsoft software volume/duty envelopes (terminated by 0x00, 0xFF, hold_idx)
ENVELOPES: dict[str, bytes] = {
    # 25% duty bright singing lead: crisp attack, strong warm sustain (vol 7) above bass
    'vocal': bytes([
        0x7E, 0x7D, 0x7C, 0x7B, 0x7A, 0x7A, 0x79, 0x79,
        0x78, 0x78, 0x77, 0x77, 0x00, 0xFF, 0x0B,
    ]),
    # 12.5% duty plucked acoustic folk guitar: snappy chop decaying cleanly to silence
    'pluck': bytes([
        0x3C, 0x39, 0x37, 0x35, 0x33, 0x32, 0x31, 0x30,
        0x00, 0xFF, 0x07,
    ]),
    # 50% duty classic Sunsoft echo lead: punchy hit, gentle echo swell, rich sustain (vol 6)
    'echo': bytes([
        0xBE, 0xBC, 0xBA, 0xB9, 0xB8, 0xB7, 0xB6, 0xB9,
        0xB8, 0xB7, 0xB6, 0xB6, 0x00, 0xFF, 0x0B,
    ]),
    # 25% duty baroque vampire harpsichord pluck
    'harp': bytes([
        0x7A, 0x77, 0x75, 0x73, 0x72, 0x71, 0x70,
        0x00, 0xFF, 0x06,
    ]),
    # Noise drum envelopes (decay cleanly to volume 0 = 0x30)
    'hat':   bytes([0x38, 0x34, 0x32, 0x30, 0x00, 0xFF, 0x03]),
    'snare': bytes([0x3D, 0x3A, 0x37, 0x34, 0x32, 0x31, 0x30, 0x00, 0xFF, 0x06]),
    'kick':  bytes([0x3E, 0x3B, 0x37, 0x33, 0x31, 0x30, 0x00, 0xFF, 0x05]),
}

NOTE_SEMITONES = {
    'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5,
    'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11,
}


def midi_of(token: str) -> int:
    """Parse pitch string like 'G4', 'Bb3', 'C#5' into MIDI note number."""
    if len(token) >= 2 and token[1] in ('#', 'b'):
        name, octv = token[:2], int(token[2:])
    else:
        name, octv = token[:1], int(token[1:])
    return (octv + 1) * 12 + NOTE_SEMITONES[name]


def note_idx(token: str, channel: str) -> int:
    """Convert pitch token into Sunsoft $86C3 note index.

    Pulse 1/2: index 0x00 = C2 (MIDI 36).
    Triangle:  APU triangle runs 1 octave below pulse for the same timer, so index = MIDI - 24.
    """
    m = midi_of(token)
    idx = m - (24 if channel == 'tri' else 36)
    assert 0 <= idx < 0x60, f'Note {token} (MIDI {m}) out of range for {channel}: {idx}'
    return idx


class Bank3Allocator:
    """Simple monotonic allocator over verified safe bank-3 regions."""

    def __init__(self, regions: list[tuple[int, int]]):
        self.regions = [(s, e) for s, e in regions]
        self.idx = 0
        self.cur = self.regions[0][0]
        self.used = 0

    def alloc(self, size: int) -> int:
        while self.idx < len(self.regions):
            _, end = self.regions[self.idx]
            if self.cur + size <= end:
                addr = self.cur
                self.cur += size
                self.used += size
                return addr
            self.idx += 1
            if self.idx < len(self.regions):
                self.cur = self.regions[self.idx][0]
        raise MemoryError(f'Out of bank-3 sound space allocating {size} bytes')


def _emit_dur(out: bytearray, op: int, frames: int) -> None:
    """Emit a note/rest opcode with frame duration, splitting >240f safely."""
    assert frames > 0
    rem = frames
    while rem > 240:
        out += bytes([op, 240])
        rem -= 240
    out += bytes([op, rem])


def compile_melodic_stream(
    events: list[tuple[str | None, int]],
    channel: str,
    start_addr: int,
    env_addr: int | None = None,
    direct_vol: int | None = None,
    vibrato: tuple[int, int, int] | None = None,
    staccato_gap: int = 0,
) -> tuple[bytes, int]:
    """Compile (pitch_or_None, frames) into a looping Sunsoft channel stream.

    Automatically re-arms software envelopes after any 0x80 rest because the Sunsoft
    driver clears $0787,x on rest (L84B6).
    """
    out = bytearray()
    # Configure vibrato once before loop header
    if vibrato is not None:
        delay, depth, speed = vibrato
        out += bytes([0xD2, delay, 0xD0, depth, speed])
    else:
        out += bytes([0xD0, 0x00, 0x00])

    loop_addr = start_addr + len(out)

    def arm_voice() -> None:
        if env_addr is not None:
            out.extend([0xC2, 0x00, env_addr & 0xFF, env_addr >> 8])
        elif direct_vol is not None:
            out.extend([0xA0, direct_vol])

    arm_voice()
    needs_rearm = False
    total_frames = 0

    for pitch, frames in events:
        assert frames > 0
        total_frames += frames
        if pitch is None or pitch == 'R':
            _emit_dur(out, 0x80, frames)
            if env_addr is not None:
                needs_rearm = True
            continue
        if needs_rearm:
            arm_voice()
            needs_rearm = False
        n = note_idx(pitch, channel)
        if staccato_gap > 0 and frames > staccato_gap + 2:
            _emit_dur(out, n, frames - staccato_gap)
            _emit_dur(out, 0x80, staccato_gap)
            if env_addr is not None:
                needs_rearm = True
        else:
            _emit_dur(out, n, frames)

    # Seamless infinite loop back to loop_addr (0xB0, cnt=0, lo, hi)
    out += bytes([0xB0, 0x00, loop_addr & 0xFF, loop_addr >> 8])
    return bytes(out), total_frames


def compile_noise_stream(
    events: list[tuple[str | None, int]],
    start_addr: int,
    env_addrs: dict[str, int],
) -> tuple[bytes, int]:
    """Compile (hit_kind_or_None, frames) into a looping Sunsoft noise stream."""
    hit_map = {
        'K': (NOI_KICK, env_addrs['kick']),
        'S': (NOI_SNARE, env_addrs['snare']),
        'R': (NOI_RIM, env_addrs['snare']),
        'T': (NOI_TOM, env_addrs['snare']),
        'H': (NOI_HAT, env_addrs['hat']),
        'h': (NOI_SHAKER, env_addrs['hat']),
    }
    out = bytearray()
    loop_addr = start_addr
    cur_env = None
    total_frames = 0
    for kind, frames in events:
        assert frames > 0
        total_frames += frames
        if kind is None or kind == '.':
            _emit_dur(out, 0x80, frames)
            cur_env = None  # L84B6 clears $0787,x on rest
            continue
        noi_note, env = hit_map[kind]
        if env != cur_env:
            out += bytes([0xC2, 0x00, env & 0xFF, env >> 8])
            cur_env = env
        _emit_dur(out, noi_note, frames)
    out += bytes([0xB0, 0x00, loop_addr & 0xFF, loop_addr >> 8])
    return bytes(out), total_frames


# ---------------------------------------------------------------------------
# Score 1: "You're Dead" NES Parody Arrangement (Title Screen & Intro)
# Key: G minor | Tempo: 112.5 BPM (Q=32f, E=16f, S=8f, dE=24f, Bar=128f)
# 16 bars = 2,048 frames (~34.13 seconds per seamless loop)
# ---------------------------------------------------------------------------

def build_title_score() -> dict[str, list[tuple[str | None, int]]]:
    S, E, dE, Q, H = 8, 16, 24, 32, 64

    # Signature 2-beat G-minor folk-vampire bass vamp: G2(24) G2(16) D2(8) F2(16) = 64f
    vamp_tri_half = [('G2', dE), ('G2', E), ('D2', S), ('F2', E)]
    vamp_tri_bar = vamp_tri_half * 2  # 128f

    # Acoustic guitar strum vamp on SQ2 (syncopated G-minor chord chops, 128f)
    vamp_sq2_bar = [
        ('G3', E), ('D4', S), ('Bb3', S), ('G3', E), ('D4', S), ('F3', S),
        ('G3', E), ('D4', S), ('Bb3', S), ('D3', S), ('F3', S), ('D4', E),
    ]

    # Folk-vampire brushed percussion groove (128f/bar)
    drum_basic = [
        ('K', E), ('h', E), ('S', E), ('h', S), ('H', S),
        ('K', E), ('h', E), ('S', E), ('h', E),
    ]
    drum_fill = [
        ('K', E), ('h', E), ('S', E), ('h', S), ('K', S),
        ('S', E), ('K', S), ('S', S), ('T', E), ('S', E),
    ]
    drum_intro = [
        ('K', dE), ('h', E), ('H', S), ('h', E),
        ('K', dE), ('h', E), ('S', S), ('h', E),
    ]

    sq1: list[tuple[str | None, int]] = []
    sq2: list[tuple[str | None, int]] = []
    tri: list[tuple[str | None, int]] = []
    noi: list[tuple[str | None, int]] = []

    # ---- Bars 1-2: Iconic Intro Vamp (bass + acoustic strum + pickup on beat 4.5) ----
    sq1 += [(None, 128)]
    sq1 += [(None, 112), ('G4', E)]
    sq2 += vamp_sq2_bar * 2
    tri += vamp_tri_bar * 2
    noi += drum_intro + drum_basic

    # ---- Bars 3-4: Verse 1A ("Don't sing if you want to live long / They have no use for your song") ----
    sq1 += [
        ('Bb4', dE), ('Bb4', dE), ('C5', E), ('C5', S), ('C5', dE), ('D5', Q),               # 128f
        ('C5', S), ('G4', E), ('Bb4', dE), ('Bb4', dE), ('C5', dE), ('C5', E), ('D5', E),    # 128f
    ]
    sq2 += [
        ('Bb3', E), ('F4', E), ('Bb3', E), ('C4', E), ('G4', E), ('C4', E), ('D4', E), ('A4', E),
        ('G3', E), ('D4', E), ('Bb3', E), ('F4', E), ('C4', E), ('G4', E), ('D4', E), ('A4', E),
    ]
    tri += [
        ('Bb2', dE), ('Bb2', E), ('F2', S), ('Bb2', E), ('C3', dE), ('C3', E), ('D3', S), ('A2', E),
        ('G2', E), ('G2', S), ('A2', S), ('Bb2', E), ('F2', E), ('C3', dE), ('C3', E), ('D3', S), ('D3', E),
    ]
    noi += drum_basic * 2

    # ---- Bars 5-6: Hook 1 ("You're dead, you're dead, you're dead / You're dead and out of this world!") ----
    sq1 += [
        ('D5', dE), ('G4', dE), ('D5', dE), ('G4', dE), ('D5', E), ('G4', E),               # 128f
        ('D5', E), ('G4', Q), ('Bb4', E), ('A4', S), ('G4', S), ('F4', E), ('G4', Q),       # 128f
    ]
    sq2 += [
        ('F4', dE), ('D4', dE), ('F4', dE), ('D4', dE), ('F4', E), ('D4', E),
        ('F4', E), ('D4', Q), ('Bb3', E), ('A3', S), ('G3', S), ('F3', E), ('D4', Q),
    ]
    tri += [
        ('D3', dE), ('G2', dE), ('D3', dE), ('G2', dE), ('D3', E), ('G2', E),
        ('D3', E), ('G2', Q), ('Bb2', E), ('A2', S), ('G2', S), ('F2', E), ('G2', Q),
    ]
    noi += drum_basic + drum_fill

    # ---- Bars 7-8: Vamp Turnaround + cheeky acoustic answer lick ----
    sq1 += [
        ('G4', dE), ('F4', S), ('D4', E), ('F4', E), ('G4', Q), ('D4', E), ('F4', E),       # 128f
        ('G4', E), ('Bb4', E), ('A4', E), ('G4', E), ('F4', E), ('D4', E), (None, E), ('G4', E),
    ]
    sq2 += vamp_sq2_bar * 2
    tri += vamp_tri_bar * 2
    noi += drum_basic * 2

    # ---- Bars 9-10: Verse 2 ("You'll never get a second chance / Plan all your moves in advance") ----
    sq1 += [
        ('D4', E), ('F4', E), ('F4', E), ('D4', E), ('F4', E), ('F4', E), ('G4', E), ('F4', E),
        ('Bb4', dE), ('Bb4', dE), ('C5', E), ('C5', E), ('D5', Q), ('G4', E),
    ]
    sq2 += [
        ('G3', E), ('D4', E), ('F3', E), ('C4', E), ('G3', E), ('D4', E), ('F3', E), ('C4', E),
        ('Bb3', E), ('F4', E), ('Bb3', E), ('C4', E), ('G4', E), ('D4', E), ('A4', E), ('D4', E),
    ]
    tri += [
        ('G2', dE), ('G2', E), ('D2', S), ('F2', E), ('G2', dE), ('G2', E), ('D2', S), ('F2', E),
        ('Bb2', dE), ('Bb2', E), ('F2', S), ('Bb2', E), ('C3', E), ('C3', E), ('D3', E), ('A2', E),
    ]
    noi += drum_basic * 2

    # ---- Bars 11-12: Hook 2 ("Stay dead, stay dead, stay dead / Stay dead and out of this world!") ----
    sq1 += [
        ('D5', dE), ('G4', dE), ('D5', dE), ('G4', dE), ('D5', E), ('G4', E),
        ('D5', E), ('G4', Q), ('Bb4', E), ('A4', S), ('G4', S), ('F4', E), ('G4', Q),
    ]
    sq2 += [
        ('Bb4', dE), ('D4', dE), ('Bb4', dE), ('D4', dE), ('Bb4', E), ('D4', E),
        ('Bb4', E), ('D4', Q), ('Bb3', E), ('A3', S), ('G3', S), ('F3', E), ('D4', Q),
    ]
    tri += [
        ('D3', dE), ('G2', dE), ('D3', dE), ('G2', dE), ('D3', E), ('G2', E),
        ('D3', E), ('G2', Q), ('Bb2', E), ('A2', S), ('G2', S), ('F2', E), ('G2', Q),
    ]
    noi += drum_basic + drum_fill

    # ---- Bars 13-16: Transylvanian Vampire Folk Bridge (loops cleanly back to Bar 1!) ----
    sq1 += [
        ('C#5', S), ('D5', E), ('C#5', S), ('D5', E), ('B4', E), ('G4', E), ('F4', E), ('G4', E), ('D4', E),
        ('C5', E), ('A4', E), ('B4', E), ('G4', E), ('C5', E), ('B4', E), ('C5', E), ('G4', E),
        ('D5', S), ('C#5', S), ('D5', E), ('F5', E), ('D5', E), ('C5', E), ('Bb4', E), ('A4', E), ('G4', E),
        ('Bb4', E), ('A4', S), ('G4', S), ('F4', E), ('D4', E), ('G4', Q), (None, Q),
    ]
    sq2 += [
        ('G3', E), ('D4', E), ('F3', E), ('D4', E), ('G3', E), ('D4', E), ('F3', E), ('C4', E),
        ('C4', E), ('G4', E), ('G3', E), ('D4', E), ('C4', E), ('G4', E), ('D4', E), ('G3', E),
        ('Bb3', E), ('F4', E), ('A3', E), ('E4', E), ('C4', E), ('G4', E), ('Bb3', E), ('F4', E),
        ('D4', E), ('C4', E), ('Bb3', E), ('A3', E), ('G3', Q), ('D4', E), ('F4', E),
    ]
    tri += [
        ('G2', dE), ('G2', E), ('D2', S), ('F2', E), ('G2', dE), ('G2', E), ('D2', S), ('F2', E),
        ('C3', dE), ('C3', E), ('G2', S), ('B2', E), ('C3', dE), ('C3', E), ('G2', S), ('D2', E),
        ('Bb2', dE), ('Bb2', E), ('A2', S), ('A2', E), ('C3', dE), ('C3', E), ('Bb2', S), ('A2', E),
        ('D3', E), ('C3', E), ('Bb2', E), ('A2', E), ('G2', Q), ('D2', E), ('F2', E),
    ]
    noi += drum_basic * 3 + drum_fill

    return {'sq1': sq1, 'sq2': sq2, 'tri': tri, 'noi': noi}


# ---------------------------------------------------------------------------
# Score 2: "Staten Island Nocturne" (Overworld Gameplay BGM — Track 02)
# Key: D harmonic minor | Tempo: 128.6 BPM (Q=28f, E=14f, S=7f, dE=21f, Bar=112f)
# 16 bars = 1,792 frames (~29.87 seconds per seamless loop)
# ---------------------------------------------------------------------------

def build_overworld_score() -> dict[str, list[tuple[str | None, int]]]:
    S, E, dE, Q, H = 7, 14, 21, 28, 56

    def arp_bar(a: str, b: str, c: str, d: str) -> list[tuple[str | None, int]]:
        return [(a, E), (b, E), (c, E), (d, E), (a, E), (b, E), (c, E), (d, E)]

    def bass_bar(r_lo: str, r_hi: str, fifth: str, lead: str) -> list[tuple[str | None, int]]:
        return [(r_lo, E), (r_hi, E), (r_lo, E), (fifth, E), (r_lo, E), (r_hi, E), (fifth, E), (lead, E)]

    beat_drive: list[tuple[str | None, int]] = [
        ('K', E), ('H', E), ('S', E), ('h', E),
        ('K', S), ('K', S), ('H', E), ('S', E), ('H', E),
    ]
    beat_fill: list[tuple[str | None, int]] = [
        ('K', E), ('H', E), ('S', E), ('T', E),
        ('K', S), ('S', S), ('T', S), ('S', S), ('K', E), ('S', E),
    ]

    sq1: list[tuple[str | None, int]] = [
        # ---- Section A (Bars 1-8): Midnight Prowl (Dm -> Dm -> Gm -> A7 -> Dm -> Bb -> Gm -> A7) ----
        ('D5', dE), ('F5', S), ('E5', E), ('D5', E), ('C#5', E), ('D5', E), ('A4', Q),           # Bar 1 (Dm)
        ('D5', E), ('E5', E), ('F5', E), ('E5', E), ('D5', dE), ('C#5', S), ('A4', Q),           # Bar 2 (Dm)
        ('G4', dE), ('Bb4', S), ('A4', E), ('G4', E), ('F4', E), ('G4', E), ('D5', Q),           # Bar 3 (Gm)
        ('C#5', dE), ('E5', S), ('D5', E), ('C#5', E), ('A4', Q), ('E4', E), ('A4', E),          # Bar 4 (A7)
        ('D5', dE), ('F5', S), ('A5', E), ('G5', E), ('F5', E), ('E5', E), ('D5', Q),            # Bar 5 (Dm)
        ('Bb4', dE), ('D5', S), ('C5', E), ('Bb4', E), ('A4', E), ('G4', E), ('F4', Q),          # Bar 6 (Bb)
        ('G4', E), ('A4', E), ('Bb4', E), ('D5', E), ('C#5', E), ('Bb4', E), ('A4', E), ('G4', E),  # Bar 7 (Gm)
        ('A4', E), ('C#5', E), ('E5', Q), ('G5', E), ('F5', E), ('E5', E), ('C#5', E),           # Bar 8 (A7)
        # ---- Section B (Bars 9-16): Energy Vampire Drain (Bb -> C -> Dm -> F -> Gm -> Dm -> E7 -> A7) ----
        ('Bb4', Q), ('D5', E), ('C5', E), ('Bb4', E), ('A4', E), ('G4', E), ('F4', E),           # Bar 9 (Bb)
        ('C5', Q), ('E5', E), ('D5', E), ('C5', E), ('Bb4', E), ('A4', E), ('G4', E),            # Bar 10 (C)
        ('D5', dE), ('A4', S), ('D5', E), ('F5', E), ('E5', E), ('D5', E), ('C#5', E), ('D5', E),  # Bar 11 (Dm)
        ('F5', Q), ('E5', E), ('D5', E), ('C5', Q), ('A4', E), ('C5', E),                        # Bar 12 (F)
        ('Bb4', dE), ('G4', S), ('Bb4', E), ('D5', E), ('C5', E), ('Bb4', E), ('A4', E), ('G4', E),  # Bar 13 (Gm)
        ('A4', dE), ('F4', S), ('A4', E), ('D5', E), ('F5', E), ('E5', E), ('D5', E), ('A4', E),  # Bar 14 (Dm)
        ('B4', E), ('E5', E), ('G#5', E), ('E5', E), ('F5', E), ('E5', E), ('D5', E), ('B4', E),  # Bar 15 (E7)
        ('C#5', E), ('E5', E), ('A5', Q), ('G5', S), ('F5', S), ('E5', E), ('C#5', E), ('A4', E),  # Bar 16 (A7)
    ]

    sq2: list[tuple[str | None, int]] = (
        arp_bar('D4', 'F4', 'A4', 'F4') +
        arp_bar('D4', 'F4', 'A4', 'E4') +
        arp_bar('G3', 'Bb3', 'D4', 'Bb3') +
        arp_bar('A3', 'C#4', 'E4', 'G4') +
        arp_bar('D4', 'F4', 'A4', 'F4') +
        arp_bar('Bb3', 'D4', 'F4', 'D4') +
        arp_bar('G3', 'Bb3', 'D4', 'Bb3') +
        arp_bar('A3', 'C#4', 'E4', 'C#4') +
        arp_bar('Bb3', 'D4', 'F4', 'D4') +
        arp_bar('C4', 'E4', 'G4', 'E4') +
        arp_bar('D4', 'F4', 'A4', 'F4') +
        arp_bar('F4', 'A4', 'C5', 'A4') +
        arp_bar('G3', 'Bb3', 'D4', 'Bb3') +
        arp_bar('D4', 'F4', 'A4', 'F4') +
        arp_bar('E4', 'G#4', 'B4', 'G#4') +
        arp_bar('A3', 'C#4', 'E4', 'G4')
    )

    tri: list[tuple[str | None, int]] = (
        bass_bar('D2', 'D3', 'A2', 'C#3') +
        bass_bar('D2', 'D3', 'A2', 'F2') +
        bass_bar('G2', 'G3', 'D3', 'F2') +
        bass_bar('A2', 'A3', 'E3', 'G2') +
        bass_bar('D2', 'D3', 'A2', 'C3') +
        bass_bar('Bb2', 'Bb3', 'F3', 'A2') +
        bass_bar('G2', 'G3', 'D3', 'Bb2') +
        bass_bar('A2', 'E3', 'G2', 'C#3') +
        bass_bar('Bb2', 'Bb3', 'F3', 'Bb2') +
        bass_bar('C3', 'C4', 'G3', 'C3') +
        bass_bar('D2', 'D3', 'A2', 'C3') +
        bass_bar('F2', 'F3', 'C3', 'A2') +
        bass_bar('G2', 'G3', 'D3', 'Bb2') +
        bass_bar('D2', 'D3', 'A2', 'F2') +
        bass_bar('E2', 'E3', 'B2', 'G#2') +
        bass_bar('A2', 'A3', 'E3', 'C#3')
    )

    noi: list[tuple[str | None, int]] = (
        beat_drive * 7 + beat_fill +
        beat_drive * 7 + beat_fill
    )

    return {'sq1': sq1, 'sq2': sq2, 'tri': tri, 'noi': noi}


# ---------------------------------------------------------------------------
# Score 3: "Vampiric Council Showdown" (Boss Battle BGM — Track 03)
# Key: E minor / Phrygian | Tempo: 150 BPM (Q=24f, E=12f, S=6f, dE=18f, Bar=96f)
# 16 bars = 1,536 frames (~25.56 seconds per seamless loop)
# ---------------------------------------------------------------------------

def build_boss_score() -> dict[str, list[tuple[str | None, int]]]:
    S, E, dE, Q, H = 6, 12, 18, 24, 48

    def ost(a: str, b: str, c: str, d: str) -> list[tuple[str | None, int]]:
        return [(a, E), (b, E), (c, E), (d, E), (a, E), (b, E), (c, E), (d, E)]

    def slap(lo: str, hi: str, fifth: str, walk: str) -> list[tuple[str | None, int]]:
        return [(lo, E), (hi, E), (lo, E), (fifth, E), (lo, E), (hi, E), (fifth, E), (walk, E)]

    beat_boss: list[tuple[str | None, int]] = [
        ('K', E), ('K', S), ('H', S), ('S', E), ('H', E),
        ('K', E), ('S', S), ('K', S), ('S', E), ('T', E),
    ]
    beat_fill: list[tuple[str | None, int]] = [
        ('K', E), ('S', E), ('K', S), ('S', S), ('T', E),
        ('S', S), ('S', S), ('T', S), ('T', S), ('K', E), ('S', E),
    ]

    sq1: list[tuple[str | None, int]] = [
        # Bars 1-4: Phrygian Assault (Em -> F -> Em -> B7)
        ('E5', dE), ('F5', S), ('E5', E), ('D5', E), ('E5', E), ('G5', E), ('B4', Q),
        ('F5', dE), ('G5', S), ('F5', E), ('E5', E), ('C5', Q), ('A4', E), ('C5', E),
        ('E5', E), ('G5', E), ('A5', E), ('G5', E), ('F5', E), ('E5', E), ('D5', E), ('C5', E),
        ('B4', Q), ('D#5', E), ('F#5', E), ('B5', Q), ('A5', E), ('F#5', E),
        # Bars 5-8: Council Retaliation (Em -> F -> G -> B7)
        ('G5', dE), ('A5', S), ('G5', E), ('F5', E), ('E5', E), ('D5', E), ('E5', Q),
        ('F5', E), ('A5', E), ('C6', Q), ('B5', E), ('A5', E), ('G5', E), ('F5', E),
        ('G5', dE), ('F5', S), ('E5', E), ('D5', E), ('G5', E), ('A5', E), ('B5', Q),
        ('F#5', E), ('D#5', E), ('B4', E), ('D#5', E), ('F#5', E), ('A5', E), ('G5', E), ('F#5', E),
        # Bars 9-12: Energy Drain Climax (C -> D -> Em -> G)
        ('C5', Q), ('E5', E), ('G5', E), ('A5', E), ('G5', E), ('F5', E), ('E5', E),
        ('D5', Q), ('F#5', E), ('A5', E), ('G5', E), ('F#5', E), ('E5', E), ('D5', E),
        ('E5', dE), ('B4', S), ('E5', E), ('G5', E), ('B5', Q), ('A5', E), ('G5', E),
        ('G5', E), ('F#5', E), ('E5', E), ('D5', E), ('C5', E), ('B4', E), ('A4', E), ('G4', E),
        # Bars 13-16: Final Rush (Am -> F -> Em -> B7)
        ('A4', dE), ('C5', S), ('E5', E), ('A5', E), ('G5', E), ('F5', E), ('E5', E), ('C5', E),
        ('F5', dE), ('E5', S), ('D5', E), ('C5', E), ('A4', Q), ('C5', E), ('F5', E),
        ('E5', E), ('G5', E), ('B5', Q), ('A5', E), ('G5', E), ('F#5', E), ('E5', E),
        ('D#5', Q), ('F#5', E), ('A5', E), ('B5', S), ('A5', S), ('G5', S), ('F#5', S), ('D#5', Q),
    ]

    sq2: list[tuple[str | None, int]] = (
        ost('E4', 'B4', 'G4', 'B4') +
        ost('F4', 'C5', 'A4', 'C5') +
        ost('E4', 'B4', 'G4', 'B4') +
        ost('B3', 'F#4', 'D#4', 'A4') +
        ost('E4', 'G4', 'B4', 'G4') +
        ost('F4', 'A4', 'C5', 'A4') +
        ost('G4', 'B4', 'D5', 'B4') +
        ost('B3', 'D#4', 'F#4', 'A4') +
        ost('C4', 'E4', 'G4', 'E4') +
        ost('D4', 'F#4', 'A4', 'F#4') +
        ost('E4', 'G4', 'B4', 'G4') +
        ost('G4', 'B4', 'D5', 'B4') +
        ost('A3', 'C4', 'E4', 'C4') +
        ost('F4', 'A4', 'C5', 'A4') +
        ost('E4', 'G4', 'B4', 'G4') +
        ost('B3', 'D#4', 'F#4', 'B4')
    )

    tri: list[tuple[str | None, int]] = (
        slap('E2', 'E3', 'B2', 'D3') +
        slap('F2', 'F3', 'C3', 'E2') +
        slap('E2', 'E3', 'B2', 'G2') +
        slap('B2', 'B3', 'F#3', 'A2') +
        slap('E2', 'E3', 'B2', 'E3') +
        slap('F2', 'F3', 'C3', 'F2') +
        slap('G2', 'G3', 'D3', 'F#2') +
        slap('B2', 'F#3', 'A2', 'D#3') +
        slap('C3', 'C4', 'G3', 'B2') +
        slap('D3', 'D4', 'A3', 'C3') +
        slap('E2', 'E3', 'B2', 'D3') +
        slap('G2', 'G3', 'D3', 'B2') +
        slap('A2', 'A3', 'E3', 'G2') +
        slap('F2', 'F3', 'C3', 'F2') +
        slap('E2', 'E3', 'B2', 'G2') +
        slap('B2', 'B3', 'F#3', 'D#3')
    )

    noi: list[tuple[str | None, int]] = (beat_boss * 7 + beat_fill) * 2
    return {'sq1': sq1, 'sq2': sq2, 'tri': tri, 'noi': noi}


# ---------------------------------------------------------------------------
# Score 4: "Sewer Stalker" (Underground / Sewer BGM — Tracks 04 & 07)
# Key: A minor / Dorian | Tempo: 120 BPM (E=15f, Q=30f, dQ=45f, H=60f, Bar=120f)
# 12 bars = 1,440 frames (~23.96 seconds per seamless loop)
# ---------------------------------------------------------------------------

def build_sewer_score() -> dict[str, list[tuple[str | None, int]]]:
    E, Q, dQ, H = 15, 30, 45, 60

    def drip(a: str, b: str, c: str) -> list[tuple[str | None, int]]:
        return [(None, E), (a, E), (b, E), (None, E), (c, E), (None, E), (b, E), (a, E)]

    def funk_bass(r: str, m3: str, p4: str, tr: str, p5: str, b7: str) -> list[tuple[str | None, int]]:
        return [(r, Q), (m3, E), (p4, E), (tr, E), (p5, E), (b7, E), (p5, E)]

    beat_sewer: list[tuple[str | None, int]] = [
        ('K', Q), ('h', E), ('R', E), ('K', E), ('h', E), ('S', Q),
    ]
    beat_fill: list[tuple[str | None, int]] = [
        ('K', E), ('h', E), ('R', E), ('K', E), ('T', E), ('S', E), ('T', E), ('R', E),
    ]

    sq1: list[tuple[str | None, int]] = [
        # Bars 1-4: Pipe Creep (Am -> Am -> Dm -> E7)
        ('A4', dQ), ('C5', E), ('B4', E), ('A4', E), ('G4', Q),
        ('E4', Q), ('A4', E), ('C5', E), ('D5', E), ('C5', E), ('B4', Q),
        ('D5', dQ), ('F5', E), ('E5', E), ('D5', E), ('C5', Q),
        ('B4', Q), ('G#4', E), ('B4', E), ('E5', Q), (None, Q),
        # Bars 5-8: Subterranean Jazz-Vampire (Am -> F -> Dm -> E7)
        ('A4', E), ('C5', E), ('E5', Q), ('D#5', E), ('E5', E), ('C5', Q),
        ('F5', dQ), ('E5', E), ('D5', E), ('C5', E), ('A4', Q),
        ('D5', E), ('F5', E), ('A5', Q), ('G5', E), ('F5', E), ('E5', E), ('D5', E),
        ('E5', Q), ('D5', E), ('C5', E), ('B4', Q), ('G#4', Q),
        # Bars 9-12: Sewer Turnaround (C -> G -> F -> E7)
        ('C5', dQ), ('E5', E), ('G5', Q), ('E5', Q),
        ('D5', dQ), ('B4', E), ('G4', Q), ('B4', Q),
        ('C5', E), ('A4', E), ('F4', Q), ('A4', E), ('C5', E), ('D5', Q),
        ('E5', Q), ('B4', E), ('G#4', E), ('E4', Q), (None, Q),
    ]

    sq2: list[tuple[str | None, int]] = (
        drip('E4', 'A4', 'C5') +
        drip('E4', 'G4', 'C5') +
        drip('F4', 'A4', 'D5') +
        drip('E4', 'G#4', 'B4') +
        drip('E4', 'A4', 'C5') +
        drip('F4', 'A4', 'C5') +
        drip('F4', 'A4', 'D5') +
        drip('E4', 'G#4', 'D5') +
        drip('E4', 'G4', 'C5') +
        drip('D4', 'G4', 'B4') +
        drip('F4', 'A4', 'C5') +
        drip('E4', 'G#4', 'B4')
    )

    tri: list[tuple[str | None, int]] = (
        funk_bass('A2', 'C3', 'D3', 'D#3', 'E3', 'G3') +
        funk_bass('A2', 'C3', 'D3', 'D#3', 'E3', 'G2') +
        funk_bass('D2', 'F2', 'G2', 'G#2', 'A2', 'C3') +
        funk_bass('E2', 'G#2', 'A2', 'B2', 'D3', 'B2') +
        funk_bass('A2', 'C3', 'D3', 'D#3', 'E3', 'G3') +
        funk_bass('F2', 'A2', 'Bb2', 'B2', 'C3', 'E3') +
        funk_bass('D2', 'F2', 'G2', 'G#2', 'A2', 'C3') +
        funk_bass('E2', 'G#2', 'B2', 'D3', 'E3', 'B2') +
        funk_bass('C3', 'E3', 'F3', 'F#3', 'G3', 'E3') +
        funk_bass('G2', 'B2', 'C3', 'C#3', 'D3', 'B2') +
        funk_bass('F2', 'A2', 'Bb2', 'B2', 'C3', 'A2') +
        funk_bass('E2', 'G#2', 'B2', 'C3', 'B2', 'G#2')
    )

    noi: list[tuple[str | None, int]] = (beat_sewer * 5 + beat_fill) * 2
    return {'sq1': sq1, 'sq2': sq2, 'tri': tri, 'noi': noi}


# ---------------------------------------------------------------------------
# Score 5: "Hallway of Endless Small Talk" (3D Building Maze — Track 06)
# Key: C harmonic minor | 3/4 Haunted Waltz (E=15f, Q=30f, H=60f, dH=90f, Bar=90f)
# 12 bars = 1,080 frames (~17.97 seconds per seamless loop)
# ---------------------------------------------------------------------------

def build_maze_score() -> dict[str, list[tuple[str | None, int]]]:
    E, Q, H, dH = 15, 30, 60, 90

    def waltz_ch(a: str, b: str, c: str) -> list[tuple[str | None, int]]:
        return [(None, Q), (a, E), (b, E), (c, Q)]

    def waltz_bass(root: str, fifth: str) -> list[tuple[str | None, int]]:
        return [(root, Q), (fifth, Q), (fifth, Q)]

    waltz_noi: list[tuple[str | None, int]] = [('K', Q), ('h', Q), ('H', Q)]

    sq1: list[tuple[str | None, int]] = [
        # Bars 1-4: Haunted Parlor Waltz (Cm -> Fm -> G7 -> Cm)
        ('G4', Q), ('C5', Q), ('Eb5', Q),
        ('D5', H), ('C5', Q),
        ('B4', Q), ('D5', Q), ('F5', Q),
        ('Eb5', H), ('C5', Q),
        # Bars 5-8: Winding Corridors (Ab -> Fm -> G7 -> G7)
        ('Eb5', Q), ('F5', E), ('Eb5', E), ('D5', Q),
        ('C5', Q), ('Ab4', Q), ('C5', Q),
        ('B4', Q), ('D5', Q), ('G5', Q),
        ('F5', Q), ('D5', Q), ('B4', Q),
        # Bars 9-12: Colin's Monologue (Cm -> Ab -> Ddim -> G7)
        ('C5', Q), ('Eb5', Q), ('G5', Q),
        ('Ab5', H), ('F5', Q),
        ('D5', Q), ('F5', E), ('Eb5', E), ('D5', Q),
        ('B4', H), ('G4', Q),
    ]

    sq2: list[tuple[str | None, int]] = (
        waltz_ch('C4', 'Eb4', 'G4') +
        waltz_ch('C4', 'F4', 'Ab4') +
        waltz_ch('B3', 'D4', 'G4') +
        waltz_ch('C4', 'Eb4', 'G4') +
        waltz_ch('C4', 'Eb4', 'Ab4') +
        waltz_ch('C4', 'F4', 'Ab4') +
        waltz_ch('B3', 'D4', 'G4') +
        waltz_ch('B3', 'F4', 'G4') +
        waltz_ch('C4', 'Eb4', 'G4') +
        waltz_ch('C4', 'Eb4', 'Ab4') +
        waltz_ch('D4', 'F4', 'Ab4') +
        waltz_ch('B3', 'D4', 'G4')
    )

    tri: list[tuple[str | None, int]] = (
        waltz_bass('C3', 'G2') +
        waltz_bass('F2', 'C3') +
        waltz_bass('G2', 'D3') +
        waltz_bass('C3', 'G2') +
        waltz_bass('Ab2', 'Eb3') +
        waltz_bass('F2', 'C3') +
        waltz_bass('G2', 'D3') +
        waltz_bass('G2', 'B2') +
        waltz_bass('C3', 'G2') +
        waltz_bass('Ab2', 'Eb3') +
        waltz_bass('D2', 'Ab2') +
        waltz_bass('G2', 'B2')
    )

    noi: list[tuple[str | None, int]] = waltz_noi * 12
    return {'sq1': sq1, 'sq2': sq2, 'tri': tri, 'noi': noi}


# ---------------------------------------------------------------------------
# Score 6: "Emotionally Drained" (Game Over BGM — Track 08)
# Key: G minor | Tempo: 100 BPM (E=18f, Q=36f, dQ=54f, H=72f, Bar=144f)
# 8 bars = 1,152 frames (~19.17 seconds per seamless loop)
# ---------------------------------------------------------------------------

def build_gameover_score() -> dict[str, list[tuple[str | None, int]]]:
    E, Q, dQ, H = 18, 36, 54, 72

    def lament_arp(a: str, b: str, c: str, d: str) -> list[tuple[str | None, int]]:
        return [(a, Q), (b, Q), (c, Q), (d, Q)]

    def heart_bass(root: str, fifth: str) -> list[tuple[str | None, int]]:
        return [(root, H), (fifth, Q), (root, Q)]

    slow_noi: list[tuple[str | None, int]] = [('K', H), ('h', Q), ('R', Q)]

    sq1: list[tuple[str | None, int]] = [
        # Bars 1-4: Descending Vampire Sigh (Gm -> F -> Eb -> D7)
        ('D5', dQ), ('C5', E), ('Bb4', H),
        ('C5', dQ), ('Bb4', E), ('A4', H),
        ('Bb4', dQ), ('A4', E), ('G4', Q), ('Bb4', Q),
        ('A4', H), ('F#4', H),
        # Bars 5-8: Empty Room Resolution (Cm -> Gm -> D7 -> Gm)
        ('C5', Q), ('Eb5', Q), ('D5', Q), ('C5', Q),
        ('Bb4', dQ), ('A4', E), ('G4', H),
        ('A4', Q), ('G4', E), ('F#4', E), ('A4', Q), ('F#4', Q),
        ('G4', H), (None, H),
    ]

    sq2: list[tuple[str | None, int]] = (
        lament_arp('G3', 'Bb3', 'D4', 'Bb3') +
        lament_arp('F3', 'A3', 'C4', 'A3') +
        lament_arp('Eb3', 'G3', 'Bb3', 'G3') +
        lament_arp('D3', 'F#3', 'A3', 'C4') +
        lament_arp('C4', 'Eb4', 'G4', 'Eb4') +
        lament_arp('G3', 'Bb3', 'D4', 'Bb3') +
        lament_arp('D3', 'F#3', 'A3', 'C4') +
        lament_arp('G3', 'Bb3', 'D4', 'G3')
    )

    tri: list[tuple[str | None, int]] = (
        heart_bass('G2', 'D3') +
        heart_bass('F2', 'C3') +
        heart_bass('Eb2', 'Bb2') +
        heart_bass('D2', 'A2') +
        heart_bass('C3', 'G2') +
        heart_bass('G2', 'D2') +
        heart_bass('D2', 'A2') +
        heart_bass('G2', 'D2')
    )

    noi: list[tuple[str | None, int]] = slow_noi * 8
    return {'sq1': sq1, 'sq2': sq2, 'tri': tri, 'noi': noi}


def _track_header(sq1: int, sq2: int, tri: int, noi: int, dpcm: int = SILENT_STREAM_ADDR) -> bytes:
    """Build a 27-byte Sunsoft 4-channel + silent-DPCM track header."""
    return bytes([
        0, 0, 0xFF, 0x88, sq1 & 0xFF, sq1 >> 8,
        1, 1, 0x0F, 0x88, sq2 & 0xFF, sq2 >> 8,
        2, 2, 0xFF, 0x88, tri & 0xFF, tri >> 8,
        3, 3, 0x8F, 0x88, noi & 0xFF, noi >> 8,
        0xFE, dpcm & 0xFF, dpcm >> 8,
    ])


def _write_bank3(rom: bytearray, addr: int, data: bytes) -> None:
    off = BANK3_ROM_OFF + (addr - 0x8000)
    assert 0x8000 <= addr and addr + len(data) <= 0xC000
    rom[off:off + len(data)] = data


def _place_score(
    rom: bytearray,
    alloc: Bank3Allocator,
    score: dict[str, list[tuple[str | None, int]]],
    env_addrs: dict[str, int],
    melodic_cfgs: list[tuple[str, dict]],
    label: str,
    audio_out_dir: Path | None,
    file_prefix: str,
) -> tuple[bytes, int]:
    ptrs: dict[str, int] = {}
    frames: dict[str, int] = {}
    for ch, cfg in melodic_cfgs:
        probe, _ = compile_melodic_stream(score[ch], ch, 0xAC00, **cfg)
        addr = alloc.alloc(len(probe))
        blob, total_f = compile_melodic_stream(score[ch], ch, addr, **cfg)
        assert len(blob) == len(probe)
        _write_bank3(rom, addr, blob)
        ptrs[ch] = addr
        frames[ch] = total_f
        if audio_out_dir is not None:
            (audio_out_dir / f'{file_prefix}_{ch}.bin').write_bytes(blob)

    probe_n, _ = compile_noise_stream(score['noi'], 0xAC00, env_addrs)
    addr_n = alloc.alloc(len(probe_n))
    blob_n, tf_n = compile_noise_stream(score['noi'], addr_n, env_addrs)
    assert len(blob_n) == len(probe_n)
    _write_bank3(rom, addr_n, blob_n)
    ptrs['noi'] = addr_n
    frames['noi'] = tf_n
    if audio_out_dir is not None:
        (audio_out_dir / f'{file_prefix}_noi.bin').write_bytes(blob_n)

    assert len(set(frames.values())) == 1, f'{label} channel frame mismatch: {frames}'
    hdr = _track_header(ptrs['sq1'], ptrs['sq2'], ptrs['tri'], ptrs['noi'])
    assert len(hdr) == 27
    return hdr, frames['sq1']


def apply_music(rom: bytearray, audio_out_dir: Path | None = None) -> dict[str, int]:
    """Compile and patch all 6 Colin's Quest BGM themes into PRG bank 3."""
    alloc = Bank3Allocator(SAFE_REGIONS)

    # 1) Place all custom envelopes in safe bank-3 space
    env_addrs: dict[str, int] = {}
    for name, data in ENVELOPES.items():
        addr = alloc.alloc(len(data))
        _write_bank3(rom, addr, data)
        env_addrs[name] = addr

    # 2) Compile & place all 6 scores
    title_hdr, title_f = _place_score(
        rom, alloc, build_title_score(), env_addrs,
        [
            ('sq1', dict(env_addr=env_addrs['vocal'], vibrato=(12, 1, 3), staccato_gap=0)),
            ('sq2', dict(env_addr=env_addrs['pluck'], vibrato=None, staccato_gap=0)),
            ('tri', dict(env_addr=None, direct_vol=0xFF, vibrato=None, staccato_gap=2)),
        ],
        'Title', audio_out_dir, 'intro',
    )
    over_hdr, over_f = _place_score(
        rom, alloc, build_overworld_score(), env_addrs,
        [
            ('sq1', dict(env_addr=env_addrs['echo'], vibrato=(10, 1, 3), staccato_gap=0)),
            ('sq2', dict(env_addr=env_addrs['harp'], vibrato=None, staccato_gap=0)),
            ('tri', dict(env_addr=None, direct_vol=0xFF, vibrato=None, staccato_gap=2)),
        ],
        'Overworld', audio_out_dir, 'bgm',
    )
    boss_hdr, boss_f = _place_score(
        rom, alloc, build_boss_score(), env_addrs,
        [
            ('sq1', dict(env_addr=env_addrs['echo'], vibrato=(6, 2, 2), staccato_gap=0)),
            ('sq2', dict(env_addr=env_addrs['harp'], vibrato=None, staccato_gap=0)),
            ('tri', dict(env_addr=None, direct_vol=0xFF, vibrato=None, staccato_gap=2)),
        ],
        'Boss', audio_out_dir, 'boss',
    )
    sewer_hdr, sewer_f = _place_score(
        rom, alloc, build_sewer_score(), env_addrs,
        [
            ('sq1', dict(env_addr=env_addrs['vocal'], vibrato=(14, 1, 4), staccato_gap=0)),
            ('sq2', dict(env_addr=env_addrs['pluck'], vibrato=None, staccato_gap=0)),
            ('tri', dict(env_addr=None, direct_vol=0xFF, vibrato=None, staccato_gap=2)),
        ],
        'Sewer', audio_out_dir, 'sewer',
    )
    maze_hdr, maze_f = _place_score(
        rom, alloc, build_maze_score(), env_addrs,
        [
            ('sq1', dict(env_addr=env_addrs['echo'], vibrato=(10, 1, 3), staccato_gap=0)),
            ('sq2', dict(env_addr=env_addrs['harp'], vibrato=None, staccato_gap=0)),
            ('tri', dict(env_addr=None, direct_vol=0xFF, vibrato=None, staccato_gap=3)),
        ],
        'Maze', audio_out_dir, 'maze',
    )
    gameover_hdr, gameover_f = _place_score(
        rom, alloc, build_gameover_score(), env_addrs,
        [
            ('sq1', dict(env_addr=env_addrs['vocal'], vibrato=(16, 1, 4), staccato_gap=0)),
            ('sq2', dict(env_addr=env_addrs['harp'], vibrato=None, staccato_gap=0)),
            ('tri', dict(env_addr=None, direct_vol=0xFF, vibrato=None, staccato_gap=4)),
        ],
        'GameOver', audio_out_dir, 'gameover',
    )

    # 3) Write all 7 track headers (T04 and T07 share $9B57)
    _write_bank3(rom, 0x8998, title_hdr)     # Track 00: Title
    _write_bank3(rom, 0x9452, title_hdr)     # Track 01: Intro
    _write_bank3(rom, 0xA17D, over_hdr)      # Track 02: Overworld
    _write_bank3(rom, 0x9532, boss_hdr)      # Track 03: Boss Battle
    _write_bank3(rom, 0x9B57, sewer_hdr)     # Track 04 & 07: Underground / Sewer
    _write_bank3(rom, 0xA8F1, maze_hdr)      # Track 06: 3D Building Maze
    _write_bank3(rom, 0xB340, gameover_hdr)  # Track 08: Game Over
    # Guarantee the silent DPCM sentinel at $946D stays 0xFF
    _write_bank3(rom, SILENT_STREAM_ADDR, bytes([0xFF]))

    return {
        'bytes_used': alloc.used,
        'title_loop_frames': title_f,
        'overworld_loop_frames': over_f,
        'boss_loop_frames': boss_f,
        'sewer_loop_frames': sewer_f,
        'maze_loop_frames': maze_f,
        'gameover_loop_frames': gameover_f,
    }
