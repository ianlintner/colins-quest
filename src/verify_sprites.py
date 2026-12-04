"""Capture live Mesen2 gameplay frames for Colin in all 4 directions + firing."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import emu_api  # noqa: E402

LUA = emu_api.LUA_PRELUDE + r"""
local schedule = {
  {65, 70, {start=true}}, {135, 140, {start=true}}, {200, 205, {start=true}},
  {310, 365, {right=true}},
  {380, 425, {down=true}},
  {440, 485, {left=true}},
  {500, 545, {up=true}},
  {560, 575, {down=true}},
  {580, 586, {b=true}},
}
local function log_player_pos(tag)
  local minx, miny = 999, 999
  for i = 0, 63 do
    local y = emu.read(0x0200 + i*4, emu.memType.nesMemory)
    local t = emu.read(0x0201 + i*4, emu.memType.nesMemory)
    local x = emu.read(0x0203 + i*4, emu.memType.nesMemory)
    if t >= 0x10 and t <= 0x2F and y < 230 then
      if x < minx then minx = x end
      if y < miny then miny = y end
    end
  end
  out(string.format('POS_%s_%d_%d', tag, minx, miny))
end
emu.addEventCallback(function()
  frame = frame + 1
  pending = {}
  for _, s in ipairs(schedule) do
    if frame >= s[1] and frame <= s[2] then pending = s[3] end
  end
  if frame == 125 then dump_frame('title') end
  if frame == 345 then
    local p = {}
    for i = 0, 31 do p[#p+1] = string.format('%02X', emu.read(0x3F00+i, emu.memType.nesPpuDebug)) end
    out('PAL_GAME_' .. table.concat(p))
    log_player_pos('right_walk')
    dump_frame('right_walk')
  end
  if frame == 405 then log_player_pos('down_walk'); dump_frame('down_walk') end
  if frame == 465 then log_player_pos('left_walk'); dump_frame('left_walk') end
  if frame == 525 then log_player_pos('up_walk'); dump_frame('up_walk') end
  if frame == 584 then log_player_pos('down_fire'); dump_frame('down_fire') end
  if frame >= 595 then print('EMU_QA_DONE ' .. frame); emu.stop(0) end
end, emu.eventType.endFrame)
"""


def main() -> None:
    res = emu_api.run_lua(ROOT / "build/colins-quest.nes", LUA)
    assert res.get("ok") and res.get("exit_code") == 0, f"emu-qa failed: {res}"
    run_id = res["run_id"]
    (ROOT / "analysis").mkdir(parents=True, exist_ok=True)
    (ROOT / "analysis/verify_sprites.json").write_text(json.dumps(res, indent=1))

    pos: dict[str, tuple[int, int]] = {}
    pal_game = ""
    for r in res.get("ram_reads", []):
        tok = r["addr"]
        if tok.startswith("PAL_GAME_"):
            pal_game = tok[len("PAL_GAME_"):]
        elif tok.startswith("POS_"):
            parts = tok.split("_")
            tag = "_".join(parts[1:-2])
            pos[tag] = (int(parts[-2]), int(parts[-1]))

    print("PAL_GAME:", pal_game)
    assert pal_game[32:40] == "0F0F3736", f"Expected SPR0=0F0F3736, got {pal_game[32:40]}"

    cap_dir = ROOT / "analysis/sprite_v2"
    cap_dir.mkdir(parents=True, exist_ok=True)
    fmap: dict[str, Path] = {}
    for fr in res.get("frames", []):
        lbl = fr["label"]
        dst = cap_dir / f"{lbl}.png"
        emu_api.fetch(f"/artifacts/runs/{run_id}/{fr['file']}", dst)
        fmap[lbl] = dst

    game_labels = ["down_walk", "right_walk", "left_walk", "up_walk", "down_fire"]
    crop_w, crop_h, sc = 56, 56, 4
    montage = Image.new(
        "RGB",
        (len(game_labels) * (crop_w * sc + 8) + 8, crop_h * sc + 32),
        (18, 18, 22),
    )
    dr = ImageDraw.Draw(montage)
    for idx, lbl in enumerate(game_labels):
        im = Image.open(fmap[lbl]).convert("RGB")
        px, py = pos.get(lbl, (118, 108))
        cx = max(0, min(256 - crop_w, px - 20))
        cy = max(0, min(240 - crop_h, py - 12))
        c = im.crop((cx, cy, cx + crop_w, cy + crop_h)).resize(
            (crop_w * sc, crop_h * sc), Image.Resampling.NEAREST
        )
        x0 = 8 + idx * (crop_w * sc + 8)
        montage.paste(c, (x0, 24))
        dr.text((x0 + 6, 6), f"{lbl.upper()} ({px},{py})", fill=(255, 240, 120))
    montage_path = ROOT / "analysis/colin_ingame_v2_4x.png"
    montage.save(montage_path)

    full_down = Image.open(fmap["down_walk"]).convert("RGB")
    full_path = ROOT / "analysis/colin_gameplay_down_3x.png"
    full_down.resize((256 * 3, 240 * 3), Image.Resampling.NEAREST).save(full_path)
    print("VERIFIED:", run_id, montage_path, full_path)


if __name__ == "__main__":
    main()
