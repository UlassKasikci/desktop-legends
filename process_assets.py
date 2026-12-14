"""
Desktop Legends — Asset Processor v3 (Samurai / Japanese mythology theme).

Reads the 11 ChatGPT-generated PNGs from ~/Desktop, auto-detects animation
rows and frame boundaries, normalises everything into per-entity sprite
sheets with uniform cells, and writes assets/meta.json describing the layout
so the renderer never needs hard-coded frame counts again.

Run: python3 process_assets.py
"""

import os
import json
import numpy as np
from PIL import Image

SRC = os.path.expanduser("~/Desktop")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
os.makedirs(OUT, exist_ok=True)

GAME_HEIGHT = 552          # must match src/config.py
GROUND_H    = 52           # SCREEN_HEIGHT - GROUND_Y

# Gemini exports: full filenames, processed through clean_gemini() because
# Gemini bakes the "transparent" checker into opaque pixels and adds text
# labels + a watermark that must be keyed out before frame detection.
GEMINI_FILES = {
    'ronin': "Gemini_Generated_Image_79232j79232j7923.png",
}

PREFIX = "ChatGPT Image 12 Haz 2026 "
FILES = {
    'ronin':    "22_19_32",
    'karakasa': "22_19_23",
    'oni_imp':  "22_19_17",
    'tengu':    "22_19_10",
    'ghost':    "22_18_59",
    'onmyoji':  "22_18_52",
    'oni_lord': "22_18_45",
    'fx':       "22_22_02",
    'ui':       "22_24_10",
    'bg':       "22_25_18",
    'ground':   "22_27_09",
}

# Target on-screen height (px) of a typical idle frame for each entity.
TARGET_H = {
    'ronin': 140, 'karakasa': 84, 'oni_imp': 100, 'tengu': 76,
    'ghost': 112, 'onmyoji': 112, 'oni_lord': 190, 'fx': 110,
}

# Animation role names assigned to detected rows, by row count.
ROLE_SETS = {
    3: ['move', 'action', 'death'],
    4: ['idle', 'move', 'action', 'death'],
    5: ['idle', 'move', 'action', 'special', 'death'],
    6: ['idle', 'run', 'jump', 'attack', 'dash', 'hurt'],
}

ALPHA_T = 40        # alpha threshold for "content"


def clean_gemini(path: str) -> Image.Image:
    """Turn a Gemini sprite export into a clean transparent sheet.
    Gemini paints the checkerboard as opaque neutral-gray pixels and stamps
    white row labels + a corner watermark. We key the checker out by border
    flood-fill (with a saturation guard so coloured sprite pixels survive),
    then erase the labels (bright-neutral pixels in the left margin) and the
    bottom-right watermark."""
    from collections import deque
    arr = np.array(Image.open(path).convert("RGB")).astype(np.int16)
    H, W, _ = arr.shape
    mx = arr.max(2); mn = arr.min(2); sat = mx - mn
    neutral = (sat <= 22) & (mx <= 130)          # checker grays + black grid
    bg = np.zeros((H, W), bool)
    st = deque()
    for x in range(W):
        if neutral[0, x]:   st.append((0, x))
        if neutral[H-1, x]: st.append((H-1, x))
    for y in range(H):
        if neutral[y, 0]:   st.append((y, 0))
        if neutral[y, W-1]: st.append((y, W-1))
    for y, x in st: bg[y, x] = True
    while st:
        y, x = st.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < H and 0 <= nx < W and not bg[ny, nx] and neutral[ny, nx]:
                bg[ny, nx] = True; st.append((ny, nx))
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    # labels: bright + neutral, confined to the left margin (slash/hat/skin
    # are warm/coloured, never bright-neutral, so they're untouched)
    labels = (mx > 150) & (sat < 35) & (alpha > 0)
    labels[:, int(W * 0.18):] = False
    alpha[labels] = 0
    alpha[int(H * 0.95):, int(W * 0.93):] = 0    # corner watermark
    return Image.fromarray(np.dstack([arr.astype(np.uint8), alpha]), "RGBA")


def load(key) -> Image.Image:
    if key in GEMINI_FILES:
        path = os.path.join(SRC, GEMINI_FILES[key])
        if os.path.exists(path):
            return clean_gemini(path)
        print(f"  [WARN] Gemini source missing for {key}, falling back")
    path = os.path.join(SRC, PREFIX + FILES[key] + ".png")
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    return Image.open(path).convert("RGBA")


# ── Row / frame detection ─────────────────────────────────────────────────────

def find_rows(alpha: np.ndarray, min_h=30, merge_gap=6) -> list[tuple]:
    """Detect horizontal content bands (animation rows).
    Bands much taller than the median are split at their weakest internal
    row-density valley (handles rows whose sprites touch vertically)."""
    row_sum = (alpha > ALPHA_T).sum(axis=1)
    on = row_sum > 2
    bands = []
    y = 0
    H = len(on)
    while y < H:
        if on[y]:
            y0 = y
            while y < H and on[y]:
                y += 1
            bands.append([y0, y])
        else:
            y += 1
    merged = []
    for b in bands:
        if merged and b[0] - merged[-1][1] < merge_gap:
            merged[-1][1] = b[1]
        else:
            merged.append(b)
    bands = [(a, b) for a, b in merged if b - a >= min_h]
    if not bands:
        return bands

    # split over-tall bands at internal valleys
    med_h = sorted(b - a for a, b in bands)[len(bands) // 2]
    out = []
    stack = list(bands)
    while stack:
        a, b = stack.pop(0)
        h = b - a
        if h > med_h * 1.55:
            n = round(h / med_h)
            # weakest valley near the expected split line
            exp = a + h // n
            lo, hi = exp - med_h // 3, exp + med_h // 3
            cut = lo + int(np.argmin(row_sum[lo:hi]))
            stack.insert(0, (cut, b))
            stack.insert(0, (a, cut))
        else:
            out.append((a, b))
    return out


def _segments(col_on: np.ndarray, min_w=9, merge=6) -> list[tuple]:
    """Contiguous True runs along an on/off column profile."""
    segs = []
    x, W = 0, len(col_on)
    while x < W:
        if col_on[x]:
            x0 = x
            while x < W and col_on[x]:
                x += 1
            segs.append([x0, x])
        else:
            x += 1
    merged = []
    for s in segs:
        if merged and s[0] - merged[-1][1] < merge:
            merged[-1][1] = s[1]
        else:
            merged.append(s)
    return [tuple(s) for s in merged if s[1] - s[0] > min_w]


def frame_pitch(alpha: np.ndarray) -> float:
    """Estimate the horizontal frame pitch (cell width) of a grid-laid-out
    sprite sheet via autocorrelation of the column-density profile.
    ChatGPT sheets are near-uniform grids, so the period is strong."""
    col = (alpha > ALPHA_T).sum(axis=0).astype(float)
    col -= col.mean()
    n = len(col)
    ac = np.correlate(col, col, mode='full')[n - 1:]
    lo, hi = 80, min(420, n // 3)
    lag = lo + int(np.argmax(ac[lo:hi]))
    # refine: the true pitch may be a multiple/divisor — prefer the smallest
    # lag whose score is close to the best
    best = ac[lag]
    for cand in range(lo, lag):
        if abs(lag - cand * round(lag / max(cand, 1))) <= 3 and \
           ac[cand] > best * 0.55 and round(lag / cand) > 1:
            lag = cand
            break
    return float(lag)


def split_frames(alpha_row: np.ndarray, pitch: float,
                 max_expected=12) -> list[tuple]:
    """Split one animation row into frames on a fixed pitch grid anchored at
    the row's content start; each boundary is refined to the nearest local
    column-density valley so touching frames split cleanly."""
    col = (alpha_row > ALPHA_T).sum(axis=0).astype(float)
    on = np.where(col > 1)[0]
    if len(on) == 0:
        return []
    x0, x1 = int(on[0]), int(on[-1]) + 1
    n = max(1, round((x1 - x0) / pitch))
    n = min(n, max_expected)
    fw = (x1 - x0) / n
    smooth = np.convolve(col, np.ones(11) / 11, mode='same')
    bounds = [x0]
    for i in range(1, n):
        exp = x0 + int(i * fw)
        lo = max(x0 + 1, exp - int(fw * 0.25))
        hi = min(x1 - 1, exp + int(fw * 0.25))
        bounds.append(lo + int(np.argmin(smooth[lo:hi])) if hi > lo else exp)
    bounds.append(x1)
    out = []
    for i in range(n):
        a, b = bounds[i], bounds[i + 1]
        if (col[a:b] > 1).sum() > 6:      # skip empty grid cells
            out.append((a, b))
    return out


# ── Sprite sheet processing ───────────────────────────────────────────────────

def process_entity(key: str, meta: dict):
    img = load(key)
    arr = np.array(img)
    alpha = arr[:, :, 3]
    rows = find_rows(alpha)
    print(f"  {key}: {len(rows)} rows detected", end="")
    pitch = frame_pitch(alpha)

    # Collect tight-cropped frames per row
    all_rows = []
    for (y0, y1) in rows:
        cells = split_frames(alpha[y0:y1], pitch)
        ws = sorted(b - a for a, b in cells)
        med = ws[len(ws) // 2] if ws else 1
        # pass 1: two adjacent narrow cells are one figure cut in half —
        # merge them back (fixes "half a character" frames)
        merged_cells = []
        i = 0
        while i < len(cells):
            a, b = cells[i]
            if (b - a < med * 0.72 and i + 1 < len(cells)
                    and cells[i + 1][0] - b < 12
                    and cells[i + 1][1] - cells[i + 1][0] < med * 0.72):
                merged_cells.append((a, cells[i + 1][1]))
                i += 2
            else:
                merged_cells.append((a, b))
                i += 1
        cells = merged_cells
        # pass 2: a cell much wider than the median holds two figures
        # (re-split at valley); a leftover sliver is dropped
        fixed = []
        for (a, b) in cells:
            w = b - a
            if w < med * 0.55:
                continue                       # sliver — would flicker
            if w > med * 1.5:
                n = max(2, round(w / med))
                col = (alpha[y0:y1, a:b] > ALPHA_T).sum(axis=0).astype(float)
                smooth = np.convolve(col, np.ones(11) / 11, mode='same')
                bounds = [0]
                fw = w / n
                for i in range(1, n):
                    exp = int(i * fw)
                    lo, hi = max(1, exp - int(fw * 0.3)), min(w - 1, exp + int(fw * 0.3))
                    bounds.append(lo + int(np.argmin(smooth[lo:hi])))
                bounds.append(w)
                fixed += [(a + bounds[i], a + bounds[i + 1]) for i in range(n)]
            else:
                fixed.append((a, b))
        frames = []
        for (x0, x1) in fixed:
            cell = arr[y0:y1, x0:x1]
            a = cell[:, :, 3]
            ys, xs = np.where(a > ALPHA_T)
            if len(ys) == 0:
                continue
            crop = cell[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            frames.append(Image.fromarray(crop))
        if frames:
            all_rows.append(frames)
    counts = [len(r) for r in all_rows]
    print(f", frames per row: {counts}")

    # Uniform scale from the median frame height of row 0 (idle) so every
    # animation keeps consistent proportions.
    hs = sorted(f.height for f in all_rows[0])
    base_h = hs[len(hs) // 2]
    scale = TARGET_H.get(key, 100) / base_h

    scaled = [[f.resize((max(1, int(f.width * scale)),
                         max(1, int(f.height * scale))), Image.LANCZOS)
               for f in row] for row in all_rows]

    cell_w = max(f.width  for row in scaled for f in row) + 2
    cell_h = max(f.height for row in scaled for f in row) + 2
    max_n  = max(len(r) for r in scaled)

    sheet = Image.new("RGBA", (cell_w * max_n, cell_h * len(scaled)), (0,) * 4)
    for ri, row in enumerate(scaled):
        for fi, f in enumerate(row):
            # bottom-centre alignment: feet on cell bottom
            ox = fi * cell_w + (cell_w - f.width) // 2
            oy = ri * cell_h + (cell_h - f.height)
            sheet.paste(f, (ox, oy), f)

    name = f"{key}_sheet.png"
    sheet.save(os.path.join(OUT, name))

    roles = ROLE_SETS.get(len(scaled))
    if roles is None:                      # unexpected count — pad/crop
        base = ROLE_SETS[min(ROLE_SETS, key=lambda k: abs(k - len(scaled)))]
        roles = (base + [f"extra{i}" for i in range(9)])[:len(scaled)]
    meta[key] = {
        'file': name,
        'cell': [cell_w, cell_h],
        'rows': {role: [ri, len(scaled[ri])] for ri, role in enumerate(roles)},
    }


# ── Background processing ─────────────────────────────────────────────────────

def make_seamless(img: Image.Image, blend_px=90) -> Image.Image:
    """Cross-fade the left edge over the right edge so the image tiles
    horizontally with zero visible seam."""
    arr = np.array(img).astype(float)
    h, w = arr.shape[:2]
    out = arr[:, :w - blend_px].copy()
    left  = arr[:, :blend_px]          # will be blended onto the tail
    tail  = out[:, -blend_px:]
    t = np.linspace(0.0, 1.0, blend_px)[None, :, None]
    out[:, -blend_px:] = tail * (1 - t) + left * t
    return Image.fromarray(out.astype(np.uint8))


def fade_top(img: Image.Image, fade_px: int) -> Image.Image:
    """Make the top edge of a layer fade to transparent (soft blend over the
    farther parallax layer)."""
    arr = np.array(img.convert("RGBA"))
    t = np.linspace(0.0, 1.0, fade_px)[:, None]
    arr[:fade_px, :, 3] = (arr[:fade_px, :, 3] * t).astype(np.uint8)
    return Image.fromarray(arr)


def process_background(meta: dict):
    img = load('bg').convert("RGB")
    bands = [(0, 297), (299, 585), (587, 884)]   # measured separator rows
    names = ['bg_far', 'bg_mid', 'bg_near']
    # far = full-height sky; mid/near sit lower and fade in at their top
    heights = [GAME_HEIGHT, int(GAME_HEIGHT * 0.62), int(GAME_HEIGHT * 0.45)]
    fades   = [0, 70, 60]
    for (y0, y1), name, th, fp in zip(bands, names, heights, fades):
        band = img.crop((0, y0, img.width, y1))
        ratio = th / band.height
        band = band.resize((int(band.width * ratio), th), Image.LANCZOS)
        band = make_seamless(band.convert("RGBA"))
        if fp:
            band = fade_top(band, fp)
        band.save(os.path.join(OUT, f"{name}.png"))
        print(f"  {name}: {band.size}")
    meta['bg'] = {'far': 'bg_far.png', 'mid': 'bg_mid.png',
                  'near': 'bg_near.png'}


def process_ground(meta: dict):
    img = load('ground')
    arr = np.array(img)
    alpha = arr[:, :, 3]
    rows = find_rows(alpha, min_h=24)
    # pick the widest CONTIGUOUS segment across all strips — no internal
    # transparent gaps that would show as dark patches when tiled
    best, best_w = None, 0
    for (y0, y1) in rows:
        col = (alpha[y0:y1] > ALPHA_T).sum(axis=0)
        for (x0, x1) in _segments(col > (y1 - y0) * 0.35, min_w=200, merge=4):
            if x1 - x0 > best_w:
                best_w = x1 - x0
                best = (y0, y1, x0, x1)
    y0, y1, x0, x1 = best
    # inset a little so we don't catch ragged strip ends
    inset = 14
    strip = img.crop((x0 + inset, y0, x1 - inset, y1))
    ratio = GROUND_H / strip.height
    strip = strip.resize((int(strip.width * ratio), GROUND_H), Image.LANCZOS)
    # flatten alpha onto dark earth so the strip is opaque, then loop it
    base = Image.new("RGBA", strip.size, (24, 18, 14, 255))
    base.paste(strip, (0, 0), strip)
    base = make_seamless(base, blend_px=60)
    base.save(os.path.join(OUT, "ground_strip.png"))
    print(f"  ground_strip: {base.size}")
    meta['ground'] = {'file': 'ground_strip.png'}


def process_ui(meta: dict):
    """Extract HP / Mana / XP / Boss bar artwork from the UI kit.
    Layout (measured): row0 = HP frame + red fill, row2 = Mana frame +
    blue fill, row3 = XP gold bar + ornate boss frame."""
    img = load('ui')
    arr = np.array(img)
    alpha = arr[:, :, 3]
    rows = find_rows(alpha, min_h=14, merge_gap=10)

    def seg_imgs(row_idx, max_segs=2):
        y0, y1 = rows[row_idx]
        col = (alpha[y0:y1] > ALPHA_T).sum(axis=0)
        out = []
        for (x0, x1) in _segments(col > 1, min_w=200)[:max_segs]:
            cell = arr[y0:y1, x0:x1]
            a = cell[:, :, 3]
            ys, xs = np.where(a > ALPHA_T)
            out.append(Image.fromarray(
                cell[ys.min():ys.max() + 1, xs.min():xs.max() + 1]))
        return out

    names = {}
    try:
        hp_f, hp_fill = seg_imgs(0)
        mn_f, mn_fill = seg_imgs(2)
        xp_f, boss_f  = seg_imgs(3)
        for nm, im in [('ui_hp_frame', hp_f), ('ui_hp_fill', hp_fill),
                       ('ui_mana_frame', mn_f), ('ui_mana_fill', mn_fill),
                       ('ui_xp_frame', xp_f), ('ui_boss_frame', boss_f)]:
            im.save(os.path.join(OUT, nm + ".png"))
            names[nm.replace('ui_', '')] = nm + ".png"
            print(f"  {nm}: {im.size}")
        meta['ui_bars'] = names
    except Exception as e:
        print(f"  [WARN] UI bar extraction failed: {e}")


def main():
    print("=" * 50)
    print("Desktop Legends — Asset Processor v3 (Samurai)")
    print("=" * 50)
    meta: dict = {}

    print("\n[1] Character & enemy sprite sheets")
    for key in ['ronin', 'karakasa', 'oni_imp', 'tengu',
                'ghost', 'onmyoji', 'oni_lord', 'fx']:
        process_entity(key, meta)

    print("\n[2] Parallax background")
    process_background(meta)

    print("\n[3] Ground strip")
    process_ground(meta)

    print("\n[4] UI bars")
    process_ui(meta)
    load('ui').save(os.path.join(OUT, "ui_kit.png"))

    # Remove stale v2 outputs the renderer no longer reads
    for old in ['knight_sheet.png', 'enemies_sheet.png', 'tileset.png',
                'effects_sheet.png', 'ui_sheet.png', 'hud_frame.png']:
        p = os.path.join(OUT, old)
        if os.path.exists(p):
            os.remove(p)

    with open(os.path.join(OUT, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)

    print("\n" + "=" * 50)
    print(f"Done → {OUT}/  (+ meta.json)")
    print("=" * 50)


if __name__ == '__main__':
    main()
