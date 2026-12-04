"""Tiny client for a headless Mesen2 emu-qa HTTP runner.

Run a raw Mesen2 Lua script against a ROM and get the parsed JSON back.
Data channel trick: Lua prints `RAM <frame> <token> <int>`; the server returns
those as ram_reads entries with `addr` = token, so tokens can carry payloads.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx

EMU = os.environ.get("EMU_QA_URL", "http://127.0.0.1:8095")


def run_lua(rom: str | Path, lua: str, record_mp4: bool = False, timeout: float = 300.0) -> dict:
    rom = Path(rom)
    with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0),
                      transport=httpx.HTTPTransport(local_address="0.0.0.0")) as c, rom.open("rb") as fh:
        r = c.post(f"{EMU}/api/run",
                   files={"rom": (rom.name, fh, "application/octet-stream")},
                   data={"steps_json": "", "lua_script": lua, "record_mp4": str(record_mp4).lower()})
        r.raise_for_status()
        return r.json()


def fetch(url_path: str, dest: str | Path) -> Path:
    dest = Path(dest)
    with httpx.Client(timeout=60, transport=httpx.HTTPTransport(local_address="0.0.0.0")) as c:
        r = c.get(f"{EMU}{url_path}")
        r.raise_for_status()
        dest.write_bytes(r.content)
    return dest


LUA_PRELUDE = r"""
local frame = 0
local pending = {}
local function out(tok) print(string.format("RAM %d %s 0", frame, tok)) end
local function dump_frame(label)
  local sz = emu.getScreenSize()
  local w, h = sz.width, sz.height
  local buf = emu.getScreenBuffer()
  print(string.format("FRAME %s %d %d %d", label, frame, w, h))
  for y = 0, h - 1 do
    local row = {}
    local base = y * w
    for x = 0, w - 1 do
      row[#row + 1] = string.format("%06x", buf[base + x + 1] & 0xFFFFFF)
    end
    print("R" .. table.concat(row))
  end
  print("ENDFRAME")
end
emu.addEventCallback(function() emu.setInput(pending, 0) end, emu.eventType.inputPolled)
"""

if __name__ == "__main__":
    rom, lua_file, out = sys.argv[1], sys.argv[2], sys.argv[3]
    res = run_lua(rom, LUA_PRELUDE + Path(lua_file).read_text())
    Path(out).write_text(json.dumps(res, indent=1))
    print({k: res.get(k) for k in ("ok", "exit_code", "frame_count", "done_frame")}, len(res.get("ram_reads", [])))
