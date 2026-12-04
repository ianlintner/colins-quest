"""Sunsoft NES sound-driver compiler and original chiptune scores for Colin's Quest.

Compiles 4-channel (SQ1, SQ2, TRI, NOISE) looping music streams for Fester's Quest's
Sunsoft sound engine (PRG bank 3, $8000-$BFFF), placing all envelopes and streams strictly
inside verified safe regions owned only by tracks 0, 1, and 2 (never touching tracks 3..72).

Tracks patched:
  - Track 00 ($8998, Title Screen) & Track 01 ($9452, Intro): "You're Dead" NES parody
    arrangement (G minor, 112.5 BPM, 16-bar seamless loop).
  - Track 02 ($A17D, Overworld BGM): "Staten Island Nocturne" original WWDITS-inspired
    vampire-hunt overworld theme (D harmonic minor, 128.6 BPM, 16-bar seamless loop).
"""
from __future__ import annotations

from pathlib import Path

BANK3_ROM_OFF = 16 + 3 * 16384
SILENT_STREAM_ADDR = 0x946D  # verified 0xFF byte owned only by Track 01

# Verified safe bank-3 ranges (not owned by tracks 03..72 per src/sunsoft_walk.py),
# keeping the 27-byte track headers at $8998 (T00), $9452 (T01), and $A17D (T02) intact.
SAFE_REGIONS: list[tuple[int, int]] = [
    (0xAC01, 0xB340),  # 1,855 bytes (unowned gap before Track 08)
    (0xA198, 0xA8F1),  # 1,881 bytes (Track 02 body after header)
    (0x8D45, 0x9452),  # 1,805 bytes (Track 00 body before Track 01 header)
    (0x89B3, 0x8D34),  #   897 bytes (Track 00 body after header)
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


def apply_music(rom: bytearray, audio_out_dir: Path | None = None) -> dict[str, int]:
    """Compile and patch Colin's Quest intro/title and overworld music into PRG bank 3."""
    alloc = Bank3Allocator(SAFE_REGIONS)

    # 1) Place all custom envelopes in safe bank-3 space
    env_addrs: dict[str, int] = {}
    for name, data in ENVELOPES.items():
        addr = alloc.alloc(len(data))
        _write_bank3(rom, addr, data)
        env_addrs[name] = addr

    # 2) Compile & place Title/Intro ("You're Dead" parody arrangement)
    title = build_title_score()
    title_ptrs: dict[str, int] = {}
    title_frames: dict[str, int] = {}
    for ch, cfg in [
        ('sq1', dict(env_addr=env_addrs['vocal'], vibrato=(12, 1, 3), staccato_gap=0)),
        ('sq2', dict(env_addr=env_addrs['pluck'], vibrato=None, staccato_gap=0)),
        ('tri', dict(env_addr=None, direct_vol=0xFF, vibrato=None, staccato_gap=2)),
    ]:
        # Two-pass compile so loop_addr uses the exact allocated address
        probe, _ = compile_melodic_stream(title[ch], ch, 0xAC00, **cfg)
        addr = alloc.alloc(len(probe))
        blob, total_f = compile_melodic_stream(title[ch], ch, addr, **cfg)
        assert len(blob) == len(probe)
        _write_bank3(rom, addr, blob)
        title_ptrs[ch] = addr
        title_frames[ch] = total_f
        if audio_out_dir is not None:
            (audio_out_dir / f'intro_{ch}.bin').write_bytes(blob)

    probe_n, _ = compile_noise_stream(title['noi'], 0xAC00, env_addrs)
    addr_n = alloc.alloc(len(probe_n))
    blob_n, tf_n = compile_noise_stream(title['noi'], addr_n, env_addrs)
    assert len(blob_n) == len(probe_n)
    _write_bank3(rom, addr_n, blob_n)
    title_ptrs['noi'] = addr_n
    title_frames['noi'] = tf_n
    if audio_out_dir is not None:
        (audio_out_dir / 'intro_noi.bin').write_bytes(blob_n)

    assert len(set(title_frames.values())) == 1, f'Title channel frame mismatch: {title_frames}'

    # 3) Compile & place Overworld BGM ("Staten Island Nocturne")
    over = build_overworld_score()
    over_ptrs: dict[str, int] = {}
    over_frames: dict[str, int] = {}
    for ch, cfg in [
        ('sq1', dict(env_addr=env_addrs['echo'], vibrato=(10, 1, 3), staccato_gap=0)),
        ('sq2', dict(env_addr=env_addrs['harp'], vibrato=None, staccato_gap=0)),
        ('tri', dict(env_addr=None, direct_vol=0xFF, vibrato=None, staccato_gap=2)),
    ]:
        probe, _ = compile_melodic_stream(over[ch], ch, 0xAC00, **cfg)
        addr = alloc.alloc(len(probe))
        blob, total_f = compile_melodic_stream(over[ch], ch, addr, **cfg)
        assert len(blob) == len(probe)
        _write_bank3(rom, addr, blob)
        over_ptrs[ch] = addr
        over_frames[ch] = total_f
        if audio_out_dir is not None:
            (audio_out_dir / f'bgm_{ch}.bin').write_bytes(blob)

    probe_on, _ = compile_noise_stream(over['noi'], 0xAC00, env_addrs)
    addr_on = alloc.alloc(len(probe_on))
    blob_on, of_n = compile_noise_stream(over['noi'], addr_on, env_addrs)
    assert len(blob_on) == len(probe_on)
    _write_bank3(rom, addr_on, blob_on)
    over_ptrs['noi'] = addr_on
    over_frames['noi'] = of_n
    if audio_out_dir is not None:
        (audio_out_dir / 'bgm_noi.bin').write_bytes(blob_on)

    assert len(set(over_frames.values())) == 1, f'Overworld channel frame mismatch: {over_frames}'

    # 4) Write Track 00 (Title @ $8998), Track 01 (Intro @ $9452), Track 02 (Overworld @ $A17D)
    title_hdr = _track_header(title_ptrs['sq1'], title_ptrs['sq2'], title_ptrs['tri'], title_ptrs['noi'])
    over_hdr = _track_header(over_ptrs['sq1'], over_ptrs['sq2'], over_ptrs['tri'], over_ptrs['noi'])
    assert len(title_hdr) == 27 and len(over_hdr) == 27
    _write_bank3(rom, 0x8998, title_hdr)
    _write_bank3(rom, 0x9452, title_hdr)
    _write_bank3(rom, 0xA17D, over_hdr)
    # Guarantee the silent DPCM sentinel at $946D stays 0xFF
    _write_bank3(rom, SILENT_STREAM_ADDR, bytes([0xFF]))

    return {
        'bytes_used': alloc.used,
        'title_loop_frames': title_frames['sq1'],
        'overworld_loop_frames': over_frames['sq1'],
    }
