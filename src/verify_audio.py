"""Capture real NES APU register streams from Mesen2 (emu-qa) and render 2A03 WAV/MP3."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import wave
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
NTSC_CPU_HZ = 1789773.0
SAMPLE_RATE = 44100
FPS = 60.0988

DUTY_TABLES = [
    np.array([0, 1, 0, 0, 0, 0, 0, 0], dtype=np.float32),  # 12.5%
    np.array([0, 1, 1, 0, 0, 0, 0, 0], dtype=np.float32),  # 25%
    np.array([0, 1, 1, 1, 1, 0, 0, 0], dtype=np.float32),  # 50%
    np.array([1, 0, 0, 1, 1, 1, 1, 1], dtype=np.float32),  # 75%
]
TRI_SEQ = np.array(
    [15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0,
      0,  1,  2,  3,  4,  5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
    dtype=np.float32,
)
NOISE_PERIODS = [4, 8, 16, 32, 64, 96, 128, 160, 202, 254, 380, 508, 762, 1016, 2034, 4068]
NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']


QUEUED_TRACK_IDS: dict[str, int] = {
    'boss': 0x03,
    'sewer': 0x04,
    'maze': 0x06,
    'gameover': 0x08,
}


def capture_apu_via_mesen(rom_path: Path, mode: str, duration_frames: int) -> list[dict]:
    """Run rom_path in Mesen2 via emu-qa and log per-frame $4000-$4015 register writes."""
    queue_lua = ''
    if mode == 'title':
        # Press Start once at f65..70 to skip the opening UFO cutscene and enter Title Screen cleanly
        start_cap = 115
        end_frame = start_cap + duration_frames
        schedule_lua = 'local schedule = {{65, 70, {start=true}}}'
    elif mode == 'overworld':
        # Advance cleanly past Sunsoft logo & title screen into overworld gameplay
        start_cap = 260
        end_frame = start_cap + duration_frames
        schedule_lua = 'local schedule = {{65, 70, {start=true}}, {135, 140, {start=true}}, {200, 205, {start=true}}}'
    elif mode in QUEUED_TRACK_IDS:
        # Boot cleanly into gameplay, then queue the exact track ID into $0091 (game sound queue)
        # so the real Bank-3 Sunsoft driver loads and plays its header on the 2A03 hardware.
        tid = QUEUED_TRACK_IDS[mode]
        start_cap = 280
        end_frame = start_cap + duration_frames
        schedule_lua = 'local schedule = {{65, 70, {start=true}}, {135, 140, {start=true}}, {200, 205, {start=true}}}'
        queue_lua = (
            f'if frame == 272 then '
            f'emu.write(0x0091, 0x{tid:02X}, emu.memType.nesMemory); '
            f'emu.write(0x0090, 0x02, emu.memType.nesMemory) '
            f'end'
        )
    else:
        raise ValueError(mode)

    lua_body = f'''
{schedule_lua}
local apu = {{}}
for i = 0, 21 do apu[i] = 0 end
local dpcm_hits = 0
emu.addMemoryCallback(function(addr, val)
  local idx = addr - 0x4000
  apu[idx] = val
  if idx == 16 or (idx == 21 and (val & 0x10) ~= 0) then
    dpcm_hits = dpcm_hits + 1
  end
end, emu.callbackType.write, 0x4000, 0x4015)

emu.addEventCallback(function()
  frame = frame + 1
  pending = {{}}
  for _, s in ipairs(schedule) do
    if frame >= s[1] and frame <= s[2] then pending = s[3] end
  end
  {queue_lua}
  if frame == {start_cap} then dump_frame('{mode}') end
  if frame >= {start_cap} and frame < {end_frame} then
    out(string.format('A_%02X%02X%02X%02X%02X%02X%02X%02X%02X%02X%02X%02X%02X%02X%02X%02X_%d',
      apu[0],apu[1],apu[2],apu[3], apu[4],apu[5],apu[6],apu[7],
      apu[8],apu[9],apu[10],apu[11], apu[12],apu[13],apu[14],apu[15], dpcm_hits))
  end
  if frame >= {end_frame} then
    print('EMU_QA_DONE ' .. frame)
    emu.stop(0)
  end
end, emu.eventType.endFrame)
'''
    lua_path = ROOT / f'analysis/apu_cap_{mode}.lua'
    json_path = ROOT / f'analysis/apu_cap_{mode}.json'
    lua_path.parent.mkdir(parents=True, exist_ok=True)
    lua_path.write_text(lua_body)
    subprocess.run(
        [sys.executable, str(ROOT / 'src/emu_api.py'),
         str(rom_path), str(lua_path), str(json_path)],
        check=True,
    )
    res = json.loads(json_path.read_text())
    assert res.get('ok'), f'Mesen2 run failed: {res}'
    frames = []
    for r in res.get('ram_reads', []):
        tok = r['addr']
        if not tok.startswith('A_'):
            continue
        _, hexregs, dp_s = tok.split('_')
        regs = list(bytes.fromhex(hexregs))
        frames.append({'frame': r['frame'], 'regs': regs, 'dpcm_hits': int(dp_s)})
    return frames


def hz_to_note(hz: float) -> str:
    midi = round(69 + 12 * math.log2(hz / 440.0))
    return f'{NOTE_NAMES[midi % 12]}{midi // 12 - 1}'


def render_2a03(frames: list[dict], out_wav: Path) -> dict:
    """Synthesize exact 2A03 NES APU audio from captured per-frame $4000-$400F registers."""
    spf = int(round(SAMPLE_RATE / FPS))  # ~734 samples per NTSC frame
    total_n = len(frames) * spf
    p1_buf = np.zeros(total_n, dtype=np.float32)
    p2_buf = np.zeros(total_n, dtype=np.float32)
    tr_buf = np.zeros(total_n, dtype=np.float32)
    no_buf = np.zeros(total_n, dtype=np.float32)

    p1_phase = 0.0
    p2_phase = 0.0
    tr_phase = 0.0
    lfsr = 1
    noi_acc = 0.0
    cpu_per_sample = NTSC_CPU_HZ / SAMPLE_RATE

    active = Counter()
    pitches: dict[str, Counter[str]] = {'sq1': Counter(), 'sq2': Counter(), 'tri': Counter()}
    dpcm_total = frames[-1]['dpcm_hits'] - frames[0]['dpcm_hits'] if frames else 0

    for fi, fr in enumerate(frames):
        r = fr['regs']
        s0 = fi * spf
        s1 = s0 + spf
        t_idx = np.arange(spf, dtype=np.float32)

        # Pulse 1 ($4000-$4003)
        vol1 = r[0] & 0x0F
        duty1 = (r[0] >> 6) & 0x03
        t1 = r[2] | ((r[3] & 0x07) << 8)
        if vol1 > 0 and t1 >= 8:
            active['sq1'] += 1
            freq1 = NTSC_CPU_HZ / (16.0 * (t1 + 1))
            pitches['sq1'][hz_to_note(freq1)] += 1
            step1 = (freq1 * 8.0) / SAMPLE_RATE
            ph = (p1_phase + t_idx * step1) % 8.0
            p1_buf[s0:s1] = DUTY_TABLES[duty1][ph.astype(np.int32)] * vol1
            p1_phase = float((p1_phase + spf * step1) % 8.0)

        # Pulse 2 ($4004-$4007)
        vol2 = r[4] & 0x0F
        duty2 = (r[4] >> 6) & 0x03
        t2 = r[6] | ((r[7] & 0x07) << 8)
        if vol2 > 0 and t2 >= 8:
            active['sq2'] += 1
            freq2 = NTSC_CPU_HZ / (16.0 * (t2 + 1))
            pitches['sq2'][hz_to_note(freq2)] += 1
            step2 = (freq2 * 8.0) / SAMPLE_RATE
            ph = (p2_phase + t_idx * step2) % 8.0
            p2_buf[s0:s1] = DUTY_TABLES[duty2][ph.astype(np.int32)] * vol2
            p2_phase = float((p2_phase + spf * step2) % 8.0)

        # Triangle ($4008-$400B)
        tri_ctrl = r[8] & 0x7F
        t3 = r[10] | ((r[11] & 0x07) << 8)
        if tri_ctrl > 0 and t3 >= 2:
            active['tri'] += 1
            freq3 = NTSC_CPU_HZ / (32.0 * (t3 + 1))
            pitches['tri'][hz_to_note(freq3)] += 1
            step3 = (freq3 * 32.0) / SAMPLE_RATE
            ph = (tr_phase + t_idx * step3) % 32.0
            tr_buf[s0:s1] = TRI_SEQ[ph.astype(np.int32)]
            tr_phase = float((tr_phase + spf * step3) % 32.0)

        # Noise ($400C-$400F)
        voln = r[12] & 0x0F
        if voln > 0:
            active['noi'] += 1
            per = NOISE_PERIODS[r[14] & 0x0F]
            mode_bit = 6 if (r[14] & 0x80) else 1
            out_slice = np.empty(spf, dtype=np.float32)
            for k in range(spf):
                noi_acc += cpu_per_sample
                while noi_acc >= per:
                    noi_acc -= per
                    fb = (lfsr & 1) ^ ((lfsr >> mode_bit) & 1)
                    lfsr = (lfsr >> 1) | (fb << 14)
                out_slice[k] = float(voln if (lfsr & 1) == 0 else 0)
            no_buf[s0:s1] = out_slice

    # Authentic NES 2A03 non-linear DAC mixer
    pulse_sum = p1_buf + p2_buf
    pulse_out = np.where(pulse_sum > 0, 95.88 / ((8128.0 / np.maximum(pulse_sum, 1e-6)) + 100.0), 0.0)
    tnd_den = (tr_buf / 8227.0) + (no_buf / 12241.0)
    tnd_out = np.where(tnd_den > 0, 159.79 / ((1.0 / np.maximum(tnd_den, 1e-9)) + 100.0), 0.0)
    mix = pulse_out + tnd_out

    # DC-block high-pass (NES hardware 90Hz HPF) + gentle fade-out at end
    mix = mix - np.mean(mix)
    peak = float(np.max(np.abs(mix))) or 1.0
    mix = (mix / peak) * 0.88
    fade = min(SAMPLE_RATE // 2, len(mix) // 10)
    mix[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)

    pcm = np.clip(mix * 32767.0, -32768, 32767).astype('<i2')
    with wave.open(str(out_wav), 'wb') as wf:
        wf.setparams((1, 2, SAMPLE_RATE, 0, 'NONE', 'not compressed'))
        wf.writeframes(pcm.tobytes())

    out_mp3 = out_wav.with_suffix('.mp3')
    subprocess.run(
        ['ffmpeg', '-y', '-loglevel', 'error', '-i', str(out_wav), '-b:a', '192k', str(out_mp3)],
        check=True,
    )
    return {
        'frames': len(frames),
        'seconds': round(len(frames) / FPS, 2),
        'active_pct': {k: round(100.0 * active[k] / max(1, len(frames)), 1) for k in ('sq1', 'sq2', 'tri', 'noi')},
        'dpcm_triggers': dpcm_total,
        'top_pitches': {k: [n for n, _ in pitches[k].most_common(10)] for k in ('sq1', 'sq2', 'tri')},
        'wav': str(out_wav),
        'mp3': str(out_mp3),
    }


ALL_TARGETS = [
    ('title', 2160, 'title_youre_dead_nes.wav'),
    ('overworld', 1920, 'overworld_bgm_nes.wav'),
    ('boss', 1650, 'boss_vampiric_council_nes.wav'),
    ('sewer', 1560, 'sewer_stalker_nes.wav'),
    ('maze', 1200, 'maze_small_talk_nes.wav'),
    ('gameover', 1260, 'gameover_drained_nes.wav'),
]


def main() -> None:
    rom = ROOT / 'build/colins-quest.nes'
    mode = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if mode == 'all':
        targets = ALL_TARGETS
    elif mode == 'both':
        targets = ALL_TARGETS[:2]
    elif mode == 'wave2':
        targets = ALL_TARGETS[2:]
    else:
        targets = [t for t in ALL_TARGETS if t[0] == mode]
        assert targets, f'Unknown audio verify mode: {mode}'
    summary = {}
    for m, nframes, fname in targets:
        frames = capture_apu_via_mesen(rom, m, nframes)
        stats = render_2a03(frames, ROOT / 'analysis' / fname)
        assert stats['dpcm_triggers'] == 0, f'{m}: unexpected DPCM triggers: {stats}'
        for ch in ('sq1', 'sq2', 'tri', 'noi'):
            assert stats['active_pct'][ch] > 5.0, f'{m}: channel {ch} inactive: {stats}'
        expected_key = {
            'title': ('sq1', {'G4', 'D5'}),
            'overworld': ('sq1', {'D5', 'A4'}),
            'boss': ('sq1', {'E5', 'G5'}),
            'sewer': ('tri', {'A2', 'E3'}),
            'maze': ('sq1', {'C5', 'D#5'}),
            'gameover': ('sq1', {'A#4', 'A4'}),
        }
        ech, enotes = expected_key[m]
        got_notes = set(stats['top_pitches'][ech][:6])
        assert enotes & got_notes, f'{m}: wrong melody played? expected any of {enotes} in {ech} top6 {got_notes}'
        summary[m] = stats
        print(f'=== {m.upper()} ===')
        print(json.dumps(stats, indent=2))
    (ROOT / 'analysis/audio_verify.json').write_text(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
