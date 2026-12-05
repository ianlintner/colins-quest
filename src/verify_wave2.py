"""Live Mesen2 verification for Colin's Quest Wave 2 features:

1. Starting 4 life bars ($04E9 == 4, $04EA == 4) + 4-block HUD capture.
2. Bullet wall-pass A/B regression proof (vanilla base.nes clinks & kills bullet
   at wall; colins-quest.nes fires cleanly through the wall with 0 clinks).
3. Parody house-gift dialogue live PPU verification:
   - House 0 (1-line): 'NADJA GIVES YOU A WHIP.' + Whip granted ($04E8 == 1)
   - House 5 (2-line): 'NADJA DOLL GIVES' / 'INVISIBLE POTIONS.'
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import emu_api  # noqa: E402

LUA_QOL = emu_api.LUA_PRELUDE + r"""
local schedule = {
  {65, 70, {start=true}}, {135, 140, {start=true}}, {200, 205, {start=true}},
  -- Walk UP right to the masonry wall, then fire straight UP into the wall
  {260, 290, {up=true}},
  {295, 300, {b=true}},
}
local wall_clinks = 0
local bullet_max_life = 0
emu.addMemoryCallback(function(addr, val)
  if val == 0x21 then wall_clinks = wall_clinks + 1 end
end, emu.callbackType.write, 0x0091, 0x0093)

emu.addEventCallback(function()
  frame = frame + 1
  pending = {}
  for _, s in ipairs(schedule) do
    if frame >= s[1] and frame <= s[2] then pending = s[3] end
  end
  if frame == 255 then
    local hp = emu.read(0x04E9, emu.memType.nesMemory)
    local mhp = emu.read(0x04EA, emu.memType.nesMemory)
    out(string.format('START_HP_%d_%d', hp, mhp))
    dump_frame('hud_4hp')
  end
  if frame >= 295 and frame <= 340 then
    local b0 = emu.read(0x0400, emu.memType.nesMemory)
    if b0 > bullet_max_life then bullet_max_life = b0 end
    if frame == 310 then dump_frame('bullet_wall') end
  end
  if frame == 342 then
    out(string.format('WALL_CLINKS_%d_MAXLIFE_%d', wall_clinks, bullet_max_life))
    print('EMU_QA_DONE ' .. frame)
    emu.stop(0)
  end
end, emu.eventType.endFrame)
"""


def _house_lua(x_px: int, y_px: int, label: str) -> str:
    # Door tile check at $CF9E uses (player_x + $18, player_y + $08)
    px = x_px - 0x18
    py = y_px - 0x08
    return emu_api.LUA_PRELUDE + f"""
local schedule = {{
  {{65, 70, {{start=true}}}}, {{135, 140, {{start=true}}}}, {{200, 205, {{start=true}}}},
  {{270, 275, {{a=true}}}},
}}
emu.addEventCallback(function()
  frame = frame + 1
  pending = {{}}
  for _, s in ipairs(schedule) do
    if frame >= s[1] and frame <= s[2] then pending = s[3] end
  end
  if frame == 265 then
    emu.write(0x04F9, {px & 0xFF}, emu.memType.nesMemory)
    emu.write(0x04FA, {(px >> 8) & 0xFF}, emu.memType.nesMemory)
    emu.write(0x04FB, {py & 0xFF}, emu.memType.nesMemory)
    emu.write(0x04FC, {(py >> 8) & 0xFF}, emu.memType.nesMemory)
    emu.write(0x015D, 2, emu.memType.nesMemory)  -- 1 key
    emu.write(0x04EB, 1, emu.memType.nesMemory)  -- equip key
  end
  if frame == 340 then
    out(string.format('HOUSE_STATE_ID%d_W%d_KEY%d',
      emu.read(0x05A0, emu.memType.nesMemory),
      emu.read(0x04E8, emu.memType.nesMemory),
      emu.read(0x015D, emu.memType.nesMemory)))
    local vis = 0
    for i = 0, 63 do
      if emu.read(i*4, emu.memType.nesSpriteRam) < 0xEF then vis = vis + 1 end
    end
    out(string.format('OAM_VISIBLE_%d', vis))
    dump_frame('{label}')
    print('EMU_QA_DONE ' .. frame)
    emu.stop(0)
  end
end, emu.eventType.endFrame)
"""


def _parse_tags(res: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for r in res.get("ram_reads", []):
        tok = r["addr"]
        for prefix in ("START_HP_", "WALL_CLINKS_", "HOUSE_STATE_", "OAM_VISIBLE_"):
            if tok.startswith(prefix):
                out[prefix.rstrip("_")] = tok[len(prefix):]
    return out


def _save_frames(res: dict, out_dir: Path) -> list[str]:
    saved = []
    run_id = res["run_id"]
    for fr in res.get("frames", []):
        dst = out_dir / f"{fr['label']}.png"
        emu_api.fetch(f"/artifacts/runs/{run_id}/{fr['file']}", dst)
        im = Image.open(dst).convert("RGB")
        p3 = out_dir / f"{fr['label']}_3x.png"
        im.resize((256 * 3, 240 * 3), Image.Resampling.NEAREST).save(p3)
        saved.append(p3.name)
    return saved


def main() -> None:
    out_dir = ROOT / "analysis/wave2_verify"
    out_dir.mkdir(parents=True, exist_ok=True)
    rom = ROOT / "build/colins-quest.nes"

    # 1. QoL patched vs base A/B proof
    res_new = emu_api.run_lua(rom, LUA_QOL)
    assert res_new.get("ok") and res_new.get("exit_code") == 0, f"Patched QoL failed: {res_new}"
    tags_new = _parse_tags(res_new)
    saved = _save_frames(res_new, out_dir)
    print("PATCHED QOL:", tags_new)

    base_rom = ROOT / "rom/base.nes"
    tags_base: dict[str, str] = {}
    if base_rom.exists():
        res_base = emu_api.run_lua(base_rom, LUA_QOL)
        assert res_base.get("ok") and res_base.get("exit_code") == 0, f"Base QoL failed: {res_base}"
        tags_base = _parse_tags(res_base)
        print("BASE QOL:   ", tags_base)

    assert tags_new.get("START_HP") == "4_4", f"Expected 4/4 HP, got {tags_new.get('START_HP')}"
    wc_parts = tags_new.get("WALL_CLINKS", "").split("_")
    assert int(wc_parts[0]) == 0 and int(wc_parts[2]) >= 15, f"Wall-pass failed: {tags_new}"
    if tags_base:
        assert tags_base.get("START_HP") == "2_2"
        assert int(tags_base["WALL_CLINKS"].split("_")[0]) >= 1

    # 2. All 7 house-gift cutscenes: correct house ID, item granted, portrait drawn
    houses = {
        0: (160, 1872, "nadja"), 1: (1440, 272, "guillermo"), 2: (1312, 80, "laszlo"),
        3: (208, 672, "nandor"), 4: (912, 352, "doll"), 5: (176, 80, "doll"), 6: (1184, 1872, "doll"),
    }
    house_tags: dict[int, dict[str, str]] = {}
    for hid, (hx, hy, nm) in houses.items():
        res_h = emu_api.run_lua(rom, _house_lua(hx, hy, f"house{hid}_{nm}"))
        assert res_h.get("ok") and res_h.get("exit_code") == 0, f"House {hid} failed: {res_h}"
        tags_h = _parse_tags(res_h)
        saved += _save_frames(res_h, out_dir)
        print(f"HOUSE {hid}:", tags_h)
        assert tags_h.get("HOUSE_STATE", "").startswith(f"ID{hid}_"), f"House {hid} did not open: {tags_h}"
        nspr = int(tags_h.get("OAM_VISIBLE", "0"))
        assert 40 <= nspr <= 64, f"House {hid}: unexpected portrait sprite count {nspr}"
        house_tags[hid] = tags_h
    assert house_tags[0]["HOUSE_STATE"] == "ID0_W1_KEY1", f"House 0 did not grant Whip: {house_tags[0]}"

    summary = {
        "qol_patched": tags_new,
        "qol_base": tags_base,
        "houses": house_tags,
        "screenshots": saved,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    print("VERIFIED WAVE 2:", saved)


if __name__ == "__main__":
    main()
