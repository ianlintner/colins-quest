"""Authoring only: compose the indexed 256x240 black-BG NES title master."""
from __future__ import annotations
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]

# Indexed master palette matching the 4 NES 2C02 title BG palettes on $0F black:
#   0:       $0F black (universal BG)
#   1, 2, 3: Pal 0 — $06 dark maroon, $16 crimson red, $30 white (WWDITS + COLIN'S QUEST)
#   4, 5, 6: Pal 1 — $26 terracotta-peach shadow, $36 rosy peach, $37 warm peach (Colin head)
#   7, 8, 9: Pal 2 — $07 dark brown, $17 warm brown, $27 amber-orange (ENERGY VAMPIRE)
#  10,11,12: Pal 3 — $16 crimson tie, $37 beige suit, $30 white shirt / PRESS START
MASTER_PAL_RGB = [
    (0, 0, 0),
    (108, 6, 0),    (181, 49, 32),   (255, 254, 255),
    (220, 108, 86), (254, 204, 197), (247, 216, 165),
    (86, 29, 0),    (153, 78, 0),    (234, 158, 34),
    (181, 49, 32),  (247, 216, 165), (255, 254, 255),
]


def main() -> None:
    wwd_crop = Image.open(ROOT / 'assets/concepts/wwd_logo.png').convert('L')
    con = Image.open(ROOT / 'assets/concepts/title_concept.png').convert('RGB')

    grid = [[0] * 256 for _ in range(240)]

    # 1) WWDITS logo: 128x40 at x=64, y=8 (Pal 0, pure white on $0F black, zero box)
    w_w, w_h = 128, 40
    wwd_small = wwd_crop.resize((w_w, w_h), Image.Resampling.LANCZOS)
    wp = wwd_small.tobytes()
    for y in range(w_h):
        thresh = 76 if y < 13 else 106
        row_off = y * w_w
        for x in range(w_w):
            if wp[row_off + x] >= thresh:
                grid[8 + y][64 + x] = 3

    # 2) COLIN'S QUEST lettering: 160x56 at x=48, y=52 (inside Pal 0 y=0..111)
    title_crop = con.crop((126, 98, 892, 474))
    t_w, t_h = 160, 56
    t_small = title_crop.resize((t_w, t_h), Image.Resampling.BOX)
    tp = t_small.tobytes()
    t_idx = [[0] * t_w for _ in range(t_h)]
    is_black_src = [[False] * t_w for _ in range(t_h)]
    for y in range(t_h):
        for x in range(t_w):
            off = (y * t_w + x) * 3
            r, g, b = tp[off], tp[off + 1], tp[off + 2]
            if g > r + 12 and b > r + 12:
                continue  # teal bg -> $0F black
            if r > 140 and g > 125 and b > 95:
                t_idx[y][x] = 3  # white face
            elif r > 58 and r > g + 16:
                t_idx[y][x] = 2  # crimson lower bevel
            elif r < 55 and g < 55 and b < 55:
                is_black_src[y][x] = True

    # Add clean down-right dark maroon ($06) drop shadow where concept had black shadow
    for y in range(t_h):
        for x in range(t_w):
            if t_idx[y][x] == 0 and is_black_src[y][x]:
                if ((y >= 1 and x >= 1 and t_idx[y - 1][x - 1] in (2, 3)) or
                    (y >= 2 and x >= 1 and t_idx[y - 2][x - 1] in (2, 3)) or
                    (y >= 1 and x >= 2 and t_idx[y - 1][x - 2] in (2, 3))):
                    t_idx[y][x] = 1

    # Remove isolated 1px red/maroon speckles around letter edges
    cleaned_t = [row[:] for row in t_idx]
    for y in range(1, t_h - 1):
        for x in range(1, t_w - 1):
            if t_idx[y][x] in (1, 2):
                n4 = ((t_idx[y - 1][x] > 0) + (t_idx[y + 1][x] > 0) +
                      (t_idx[y][x - 1] > 0) + (t_idx[y][x + 1] > 0))
                if n4 <= 1:
                    cleaned_t[y][x] = 0
    for y in range(t_h):
        for x in range(t_w):
            grid[52 + y][48 + x] = cleaned_t[y][x]

    # 3) Centered Colin Robinson bust: 72x74 at x=92..163, y=112..185 (inside x=80..175)
    #    Head  (y=112..159, 48px = exact 3 attr rows) -> Pal 1 (4=$26, 5=$36, 6=$37)
    #    Torso (y=160..185, 26px = inside 2 attr rows) -> Pal 3 (10=$16, 11=$37, 12=$30)
    bust_crop = con.crop((330, 482, 690, 847))
    b_w, b_h = 72, 74
    b_small = bust_crop.resize((b_w, b_h), Image.Resampling.BOX)
    bp = b_small.tobytes()

    head = [[0] * b_w for _ in range(48)]
    for y in range(48):
        for x in range(b_w):
            off = (y * b_w + x) * 3
            r, g, b = bp[off], bp[off + 1], bp[off + 2]
            if (g > r + 10 and b > r + 10) or (r < 68 and g < 68 and b < 68):
                head[y][x] = 0
            else:
                lum = 0.299 * r + 0.587 * g + 0.114 * b
                if lum < 185 or (r - g > 42):
                    head[y][x] = 4  # $26 warm terracotta shadow
                elif lum < 224:
                    head[y][x] = 5  # $36 rosy peach midtone
                else:
                    head[y][x] = 6  # $37 warm golden peach main skin

    # Smooth isolated stray rosy-pink specks on upper forehead
    for _ in range(2):
        h2 = [row[:] for row in head]
        for y in range(1, 18):
            for x in range(1, b_w - 1):
                if head[y][x] == 5:
                    n6 = sum(head[y + dy][x + dx] == 6 for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)))
                    if n6 >= 3:
                        h2[y][x] = 6
        head = h2

    torso_h = b_h - 48
    torso = [[0] * b_w for _ in range(torso_h)]
    for y in range(torso_h):
        for x in range(b_w):
            off = ((48 + y) * b_w + x) * 3
            r, g, b = bp[off], bp[off + 1], bp[off + 2]
            if (g > r + 10 and b > r + 10) or (r < 68 and g < 68 and b < 68):
                torso[y][x] = 0
            else:
                # Red tie strictly in center chest (never spill onto shaded right shoulder!)
                if (30 <= x <= 44) and r > 75 and (r - g > 25) and (r - b > 25):
                    torso[y][x] = 10  # $16 crimson tie
                elif (24 <= x <= 48) and (r > 200 and g > 190 and b > 175):
                    torso[y][x] = 12  # $30 crisp white shirt collar
                elif r > 135 and g > 95:
                    torso[y][x] = 11  # $37 boring beige suit jacket
                else:
                    torso[y][x] = 0

    # Ensure continuous tie knot -> blade connection down center (rows 6..23, x=35..38)
    for y in range(6, 24):
        for x in range(35, 39):
            if torso[y][x] == 0 and y in range(9, 14):
                torso[y][x] = 10
    # Keep symmetric crisp white collar edges flanking the tie knot (rows 4..12)
    for y in range(5, 13):
        for x in (31, 32, 41, 42):
            if torso[y][x] == 11:
                torso[y][x] = 12

    bx0 = (256 - b_w) // 2  # 92
    for y in range(48):
        for x in range(b_w):
            grid[112 + y][bx0 + x] = head[y][x]
    for y in range(torso_h):
        for x in range(b_w):
            grid[160 + y][bx0 + x] = torso[y][x]

    # Verify strict 16x16 NES attribute-cell palette purity
    for ay in range(0, 240, 16):
        for ax in range(0, 256, 16):
            pals = {(grid[ay + dy][ax + dx] - 1) // 3
                    for dy in range(16) for dx in range(16)
                    if grid[ay + dy][ax + dx] > 0}
            assert len(pals) <= 1, f'Attribute conflict at ({ax},{ay}): {pals}'

    im = Image.new('P', (256, 240))
    im.putpalette([c for rgb in MASTER_PAL_RGB for c in rgb] + [0] * (768 - 3 * len(MASTER_PAL_RGB)))
    im.putdata([v for row in grid for v in row])
    out_path = ROOT / 'assets/title/master.png'
    out_path.parent.mkdir(exist_ok=True, parents=True)
    im.save(out_path)
    print('WROTE', out_path)


if __name__ == '__main__':
    main()
