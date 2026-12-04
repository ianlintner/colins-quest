"""Static walker for Fester's Quest's Sunsoft sound driver (PRG bank 3, $8000-$BFFF).

Walks every track in the song table ($BDAB), following channel streams through
calls (E0), loops (B0/B1), envelope pointers (C2) and DPCM streams (FE), and
records which bytes each track owns. Used to find bytes we can safely reuse.
"""
from __future__ import annotations

import struct
from collections import defaultdict
from pathlib import Path

ROM = str(Path(__file__).resolve().parents[1] / 'rom/base.nes')
BANK = 3
BASE = 0x8000
SONG_TABLE = 0xBDAB
NUM_TRACKS = 73


def load_bank(rom: bytes) -> bytes:
    return rom[16 + BANK * 16384: 16 + (BANK + 1) * 16384]


class Walker:
    def __init__(self, bank: bytes):
        self.b = bank
        self.own: dict[int, set[int]] = defaultdict(set)  # addr -> tracks
        self.env_ptrs: dict[int, set[int]] = defaultdict(set)
        self.dpcm_ptrs: dict[int, set[int]] = defaultdict(set)

    def rd(self, a: int) -> int:
        return self.b[a - BASE]

    def mark(self, a: int, n: int, t: int):
        for i in range(n):
            self.own[a + i].add(t)

    def walk_stream(self, start: int, t: int):
        # state: (addr, c6, cf, callstack)
        todo = [(start, False, False, ())]
        seen = set()
        while todo:
            a, c6, cf, stack = todo.pop()
            while True:
                key = (a, c6, cf, stack)
                if key in seen or not (BASE <= a < 0xC000):
                    break
                seen.add(key)
                op = self.rd(a)
                if op < 0xA0:  # note / rest
                    n = 1 if (c6 or cf) else 2
                    self.mark(a, n, t); a += n
                elif op < 0xB0:
                    if op in (0xA2, 0xA3, 0xA4):
                        self.mark(a, 1, t); a += 1
                    else:
                        self.mark(a, 2, t); a += 2
                elif op < 0xC0:
                    if op in (0xB2, 0xB3):
                        self.mark(a, 2, t); a += 2
                    else:  # loop: count lo hi
                        cnt = self.rd(a + 1)
                        tgt = self.rd(a + 2) | (self.rd(a + 3) << 8)
                        self.mark(a, 4, t)
                        todo.append((tgt, c6, cf, stack))
                        if cnt == 0:
                            break  # infinite loop / goto
                        a += 4
                elif op < 0xD0:
                    if op == 0xC2:
                        v = self.rd(a + 1)
                        if v & 0x80:
                            self.mark(a, 2, t); a += 2
                        elif v & 0x10:
                            self.mark(a, 2, t); a += 2
                        else:
                            p = self.rd(a + 2) | (self.rd(a + 3) << 8)
                            self.env_ptrs[p].add(t)
                            self.mark(a, 4, t); a += 4
                    elif op == 0xC4:
                        self.mark(a, 2, t); a += 2
                    else:
                        self.mark(a, 1, t); a += 1
                elif op < 0xE0:
                    if op == 0xD0:
                        self.mark(a, 3, t); a += 3
                    elif op == 0xD3:
                        if c6:
                            self.mark(a, 1, t); a += 1; c6 = False
                        else:
                            v = self.rd(a + 1); self.mark(a, 2, t); a += 2; c6 = v != 0
                    elif op == 0xD4:
                        if cf:
                            self.mark(a, 1, t); a += 1; cf = False
                        else:
                            v = self.rd(a + 1); self.mark(a, 2, t); a += 2; cf = v != 0
                    else:
                        self.mark(a, 2, t); a += 2
                elif op < 0xF0:
                    if op & 1:  # return
                        self.mark(a, 1, t)
                        if not stack:
                            break
                        a = stack[-1]; stack = stack[:-1]
                    else:
                        tgt = self.rd(a + 1) | (self.rd(a + 2) << 8)
                        self.mark(a, 3, t)
                        todo.append((tgt, c6, cf, stack + (a + 3,)))
                        break
                else:
                    self.mark(a, 1, t)
                    break

    def walk_env(self, p: int, t: int):
        a = p
        for _ in range(64):
            if not (BASE <= a < 0xC000):
                return
            v = self.rd(a)
            self.mark(a, 1, t)
            a += 1
            if v == 0:
                nxt = self.rd(a)
                self.mark(a, 1, t)
                if nxt & 0x80:
                    self.mark(a + 1, 1, t)
                return

    def walk_dpcm(self, start: int, t: int):
        todo = [(start, False, ())]
        seen = set()
        while todo:
            a, c2, stack = todo.pop()
            while BASE <= a < 0xC000 and (a, c2, stack) not in seen:
                seen.add((a, c2, stack))
                op = self.rd(a)
                if op < 0xB0:
                    n = 1 if c2 else 2
                    self.mark(a, n, t); a += n
                elif op < 0xC0:  # loops cnt lo hi
                    cnt = self.rd(a + 1)
                    tgt = self.rd(a + 2) | (self.rd(a + 3) << 8)
                    self.mark(a, 4, t)
                    todo.append((tgt, c2, stack))
                    if cnt == 0:
                        break
                    a += 4
                elif op < 0xD0:
                    if op == 0xC2:
                        if c2:
                            self.mark(a, 1, t); a += 1; c2 = False
                        else:
                            v = self.rd(a + 1); self.mark(a, 2, t); a += 2; c2 = v != 0
                    elif op == 0xC0:  # call
                        tgt = self.rd(a + 1) | (self.rd(a + 2) << 8)
                        self.mark(a, 3, t)
                        todo.append((tgt, c2, stack + (a + 3,)))
                        break
                    elif op == 0xC1:
                        self.mark(a, 1, t)
                        if not stack:
                            break
                        a = stack[-1]; stack = stack[:-1]
                    else:
                        self.mark(a, 2, t); a += 2
                elif op < 0xE0:
                    self.mark(a, 2, t); a += 2  # unknown D-ops: assume 1 operand
                else:
                    self.mark(a, 1, t)
                    break

    def walk_track(self, t: int):
        p = self.rd(SONG_TABLE + 2 * t) | (self.rd(SONG_TABLE + 2 * t + 1) << 8)
        a = p
        while True:
            v = self.rd(a)
            if v < 0x80:
                ptr = self.rd(a + 4) | (self.rd(a + 5) << 8)
                self.mark(a, 6, t)
                self.walk_stream(ptr, t)
                a += 6
            elif v == 0xFE:
                ptr = self.rd(a + 1) | (self.rd(a + 2) << 8)
                self.mark(a, 3, t)
                self.dpcm_ptrs[ptr].add(t)
                self.walk_dpcm(ptr, t)
                break
            elif v == 0xFA:
                self.mark(a, 4, t)
                break
            else:
                self.mark(a, 1, t)
                break
        return p

    def run(self):
        heads = {}
        for t in range(NUM_TRACKS):
            heads[t] = self.walk_track(t)
        for p, ts in self.env_ptrs.items():
            for t in ts:
                self.walk_env(p, t)
        return heads


def free_runs(own, replace: set[int], lo=BASE, hi=0xBDAB):
    """Bytes owned only by tracks in `replace` -> contiguous runs."""
    runs, start = [], None
    for a in range(lo, hi):
        ok = a in own and own[a] <= replace
        if ok and start is None:
            start = a
        if not ok and start is not None:
            runs.append((start, a)); start = None
    if start is not None:
        runs.append((start, hi))
    return runs


if __name__ == '__main__':
    rom = open(ROM, 'rb').read()
    w = Walker(load_bank(rom))
    heads = w.run()
    owned = len(w.own)
    print(f'bytes owned by any track: {owned}')
    rep = {0, 1, 2}
    runs = free_runs(w.own, rep)
    runs.sort(key=lambda r: r[1] - r[0], reverse=True)
    tot = sum(e - s for s, e in runs)
    print(f'reusable bytes (owned only by tracks {sorted(rep)}): {tot}')
    for s, e in runs[:12]:
        print(f'  ${s:04X}-${e-1:04X}  {e-s} bytes')
    # unowned gaps inside $8990-$BDAB for awareness
    gaps, start = [], None
    for a in range(0x8998, 0xBDAB):
        if a not in w.own and start is None:
            start = a
        if a in w.own and start is not None:
            gaps.append((start, a)); start = None
    big = [(s, e) for s, e in gaps if e - s >= 16]
    print('unowned gaps >=16B in song area:', [(hex(s), e - s) for s, e in big][:20])
    print('DPCM ptrs:', {hex(k): sorted(v) for k, v in w.dpcm_ptrs.items()})
