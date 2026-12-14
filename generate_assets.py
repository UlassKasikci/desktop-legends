"""
Desktop Legends — Procedural Pixel Art Asset Generator
Generates all sprite sheets, tilesets, backgrounds and UI elements.
Run once:  python3 generate_assets.py
"""

from PIL import Image, ImageDraw, ImageFilter
import os, math, random

OUT = os.path.join(os.path.dirname(__file__), "assets")
os.makedirs(OUT, exist_ok=True)

# ─────────────────────────────────────────────────────────────────────────────
# Palette helpers
# ─────────────────────────────────────────────────────────────────────────────
T  = (0, 0, 0, 0)          # transparent

def rgb(r, g, b):           return (r, g, b, 255)
def rgba(r, g, b, a):       return (r, g, b, a)
def shade(c, amt):
    if len(c) == 3:
        c = (*c, 255)
    return tuple(max(0,min(255, c[i]+amt)) for i in range(3)) + (c[3],)
def mix(a, b, t):
    return tuple(int(a[i]*(1-t)+b[i]*t) for i in range(4))

def new(w, h):
    return Image.new("RGBA", (w, h), T)

def put(img, x, y, color):
    if 0 <= x < img.width and 0 <= y < img.height and color[3] > 0:
        img.putpixel((x, y), color)

def rect(img, x, y, w, h, color):
    for dy in range(h):
        for dx in range(w):
            put(img, x+dx, y+dy, color)

def hline(img, x, y, w, color):
    rect(img, x, y, w, 1, color)

def vline(img, x, y, h, color):
    rect(img, x, y, 1, h, color)

def outline(img, x, y, w, h, color):
    hline(img, x, y, w, color)
    hline(img, x, y+h-1, w, color)
    vline(img, x, y, h, color)
    vline(img, x+w-1, y, h, color)

def circle_fill(img, cx, cy, r, color):
    for dy in range(-r, r+1):
        for dx in range(-r, r+1):
            if dx*dx+dy*dy <= r*r:
                put(img, cx+dx, cy+dy, color)

def draw_from_map(img, ox, oy, pixel_map, palette):
    """Draw a sprite from a list-of-strings pixel map."""
    for row, line in enumerate(pixel_map):
        for col, ch in enumerate(line):
            if ch in palette and palette[ch][3] > 0:
                put(img, ox+col, oy+row, palette[ch])


# ═════════════════════════════════════════════════════════════════════════════
# KNIGHT SPRITE SHEET  (32×32 per frame, 6 cols × 6 rows)
# Row 0: Idle (4f)  Row 1: Run (6f)  Row 2: Jump (3f)
# Row 3: Attack (5f) Row 4: Dash (4f)  Row 5: Hurt/Death (4f)
# ═════════════════════════════════════════════════════════════════════════════

def make_knight_sheet():
    FRAME = 32
    COLS  = 6
    ROWS  = 6
    img   = new(FRAME*COLS, FRAME*ROWS)

    # Colour palette
    P = {
        '.': T,
        'H': rgb(80, 100, 145),   # helm
        'h': rgb(60,  78, 115),   # helm shadow
        'V': rgb(30,  42,  68),   # visor
        'v': rgb(22,  30,  55),   # visor inner
        'A': rgb(72,  88, 130),   # armour
        'a': rgb(52,  66, 105),   # armour shadow
        'S': rgb(95, 115, 160),   # armour highlight
        'C': rgb(140,  30,  30),  # cape
        'c': rgb(100,  18,  18),  # cape shadow
        'B': rgb(52,  38,  24),   # boot
        'b': rgb(38,  26,  14),   # boot shadow
        'W': rgb(210, 215, 230),  # sword
        'w': rgb(155, 160, 175),  # sword shadow
        'G': rgb(185, 145,  45),  # guard (crossguard)
        'g': rgb(140, 108,  28),  # guard shadow
        'K': rgb(68,  52,  95),   # shield
        'k': rgb(50,  38,  72),   # shield shadow
        'E': rgb(160, 200, 255),  # eye glow
        'O': rgb( 25,  20,  45),  # outline/dark
        'L': rgb(100,  90,  75),  # leather strap
        'N': rgb(200, 175, 140),  # skin (neck)
    }

    # ── Base knight frame builder (facing right) ───────────────────────────
    def knight_frame(bob=0, leg_phase=0, arm_up=0, attacking=False,
                     dashing=False, hurt=False):
        """Returns a 32×32 image of the knight."""
        f = new(FRAME, FRAME)
        by = bob  # vertical bob offset

        # Cape (behind body)
        cape = [
            (4, 9+by, 4, 10),
            (3, 12+by, 5, 6),
        ]
        for cx,cy,cw,ch in cape:
            rect(f, cx, cy, cw, ch, P['C'])
            rect(f, cx, cy+ch-2, cw, 2, P['c'])

        # Torso / armour
        rect(f, 7, 9+by, 12, 10, P['A'])
        # Highlight
        hline(f, 8, 9+by, 10, P['S'])
        vline(f, 7, 9+by, 5,  P['S'])
        # Shadow side
        vline(f, 18, 9+by, 10, P['a'])
        hline(f, 7, 18+by, 12, P['a'])

        # Pauldrons (shoulder pads)
        rect(f, 5,  9+by, 3, 4, P['H'])
        rect(f, 18, 9+by, 3, 4, P['H'])

        # Helmet
        rect(f, 7, 2+by, 12, 7, P['H'])
        hline(f, 8, 2+by, 10, P['S'])  # top highlight
        vline(f, 7, 3+by, 5,  P['S'])  # left highlight
        # Visor
        rect(f, 8, 5+by, 9, 3, P['V'])
        rect(f, 9, 6+by, 7, 1, P['v'])
        # Eye glow
        put(f, 15, 6+by, P['E'])
        put(f, 14, 6+by, P['E'])

        # Neck
        rect(f, 10, 8+by, 4, 2, P['N'])

        # Belt
        hline(f, 7, 19+by, 12, P['L'])
        hline(f, 7, 20+by, 12, P['g'])

        # Legs (animated by leg_phase)
        lp = leg_phase
        # Left leg
        llo = int(math.sin(lp) * 2)
        rect(f, 8,  21+by,   5, 6, P['A'])
        rect(f, 8,  27+by+llo, 5, 3, P['B'])
        # Right leg
        rlo = int(math.sin(lp + math.pi) * 2)
        rect(f, 14, 21+by,   5, 6, P['A'])
        rect(f, 14, 27+by+rlo, 5, 3, P['B'])
        # Leg shadows
        vline(f, 12, 21+by, 9, P['a'])
        vline(f, 18, 21+by, 9, P['a'])

        # Sword
        if attacking:
            # Horizontal slash
            rect(f, 19, 12+by-arm_up, 12, 2, P['W'])
            rect(f, 19, 13+by-arm_up, 12, 1, P['w'])
            rect(f, 18, 11+by-arm_up, 2, 4,  P['G'])
        elif dashing:
            rect(f, 19, 14+by, 9, 2, P['W'])
            rect(f, 18, 13+by, 2, 4, P['G'])
        else:
            # Held at side
            rect(f, 19, 12+by-arm_up, 2, 12, P['W'])
            rect(f, 18, 17+by-arm_up, 4, 2,  P['G'])

        # Shield (left arm)
        rect(f, 3, 13+by, 5, 7, P['K'])
        hline(f, 4, 13+by, 3, P['k'])
        vline(f, 3, 14+by, 5, P['k'])

        # Hurt red tint
        if hurt:
            for px in range(FRAME):
                for py in range(FRAME):
                    c = f.getpixel((px, py))
                    if c[3] > 0:
                        f.putpixel((px, py),
                            (min(255, c[0]+60), max(0, c[1]-30),
                             max(0, c[2]-30), c[3]))

        # Outline pass — darken border pixels
        _outline_pass(f)
        return f

    def _outline_pass(img):
        """Add a 1px dark outline around all opaque pixels."""
        w, h = img.size
        shadow = rgb(15, 12, 25)
        pixels = list(img.getdata())
        out = pixels[:]
        for y in range(h):
            for x in range(w):
                if pixels[y*w+x][3] > 0:
                    for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)):
                        nx,ny = x+dx, y+dy
                        if 0<=nx<w and 0<=ny<h and pixels[ny*w+nx][3] == 0:
                            out[ny*w+nx] = shadow
        img.putdata(out)

    # ── Row 0: Idle (4 frames) ─────────────────────────────────────────────
    for i in range(4):
        bob = int(math.sin(i * math.pi / 2) * 1)
        f = knight_frame(bob=bob)
        img.paste(f, (i*FRAME, 0), f)

    # ── Row 1: Run (6 frames) ──────────────────────────────────────────────
    for i in range(6):
        phase = i * math.pi / 3
        bob   = int(abs(math.sin(phase)) * -2)
        f = knight_frame(bob=bob, leg_phase=phase)
        img.paste(f, (i*FRAME, FRAME), f)

    # ── Row 2: Jump (3 frames) ─────────────────────────────────────────────
    for i in range(3):
        arm = i * 3
        f = knight_frame(bob=-2 if i==1 else 0, arm_up=arm)
        img.paste(f, (i*FRAME, FRAME*2), f)

    # ── Row 3: Attack (5 frames) ──────────────────────────────────────────
    for i in range(5):
        atk = i >= 1 and i <= 3
        arm = max(0, (3-abs(i-2))*3)
        f = knight_frame(attacking=atk, arm_up=arm)
        img.paste(f, (i*FRAME, FRAME*3), f)

    # ── Row 4: Dash (4 frames) ────────────────────────────────────────────
    for i in range(4):
        f = knight_frame(dashing=True, bob=i%2-1)
        # Ghost trail
        ghost = f.copy()
        ghost.putalpha(80)
        img.paste(ghost, (i*FRAME - 4, FRAME*4), ghost)
        img.paste(f, (i*FRAME, FRAME*4), f)

    # ── Row 5: Hurt / Death (4 frames) ───────────────────────────────────
    for i in range(4):
        bob_d = i * 4
        f = knight_frame(bob=bob_d, hurt=True)
        img.paste(f, (i*FRAME, FRAME*5), f)

    img.save(os.path.join(OUT, "knight_sheet.png"))
    print("  knight_sheet.png")


# ═════════════════════════════════════════════════════════════════════════════
# ENEMIES SPRITE SHEET  (32×32 per frame)
# Row 0-1: Slime   Row 2-3: Goblin   Row 4-5: Bat
# Row 6-7: Skeleton  Row 8-9: Mage   Row 10-12: Dark Knight boss
# ═════════════════════════════════════════════════════════════════════════════

def make_enemies_sheet():
    FRAME = 32
    COLS  = 6
    ROWS  = 13
    img   = new(FRAME*COLS, FRAME*ROWS)

    def _outline_pass(im):
        w, h = im.size
        shadow = rgb(10, 8, 18)
        pixels = list(im.getdata())
        out = pixels[:]
        for y in range(h):
            for x in range(w):
                if pixels[y*w+x][3] > 0:
                    for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)):
                        nx,ny = x+dx, y+dy
                        if 0<=nx<w and 0<=ny<h and pixels[ny*w+nx][3] == 0:
                            out[ny*w+nx] = shadow
        im.putdata(out)

    # ── SLIME (rows 0–1) ────────────────────────────────────────────────────
    def slime_frame(squish=0, angry=False):
        f = new(FRAME, FRAME)
        ec = rgb(255,80,80) if angry else rgb(200,240,200)
        body = rgb(35, 160, 70)
        hi   = rgb(70, 220, 110)
        sh   = rgb(20, 100, 45)
        h = 14 - squish
        oy = 18 + squish
        # Body blob
        for dy in range(h):
            t = dy/h
            w2 = int(8 + 3*math.sin(t*math.pi))
            for dx in range(-w2, w2+1):
                c = body if dy > 1 else hi
                if dy >= h-3: c = sh
                put(f, 16+dx, oy+dy, c)
        # Highlight
        circle_fill(f, 13, oy+3, 3, rgba(150,255,170,120))
        # Eyes
        ex_off = 1 if angry else 0
        circle_fill(f, 13, oy+6, 2, ec)
        circle_fill(f, 19, oy+6, 2, ec)
        put(f, 13, oy+6, rgb(20,20,20))
        put(f, 19, oy+6, rgb(20,20,20))
        if angry:
            hline(f, 11, oy+4, 4, rgb(20,20,20))
            hline(f, 17, oy+4, 4, rgb(20,20,20))
        # Drip
        put(f, 16, oy+h, sh)
        put(f, 16, oy+h+1, rgba(35,160,70,120))
        _outline_pass(f)
        return f

    for i in range(4):  # idle
        sq = int(abs(math.sin(i*math.pi/2))*2)
        img.paste(slime_frame(sq), (i*FRAME, 0), slime_frame(sq))
    for i in range(4):  # attack
        sq = int(abs(math.sin(i*math.pi/2))*3)
        f = slime_frame(sq, angry=True)
        img.paste(f, (i*FRAME, FRAME), f)

    # ── GOBLIN (rows 2–3) ───────────────────────────────────────────────────
    def goblin_frame(run_phase=0, attacking=False):
        f = new(FRAME, FRAME)
        sk   = rgb(100, 160, 75)
        sk_d = rgb(70,  115, 50)
        eye  = rgb(255, 60,  60)
        arm  = rgb(80,  130, 60)
        armor= rgb(60,  90,  45)
        boot = rgb(55,  38,  20)
        wep  = rgb(185, 185, 190)
        # Legs
        lp = run_phase
        ll = int(math.sin(lp)*3)
        rl = int(math.sin(lp+math.pi)*3)
        rect(f, 10, 21+ll, 4, 8, boot)
        rect(f, 16, 21+rl, 4, 8, boot)
        # Body
        rect(f, 9, 13, 14, 9, armor)
        # Head
        for dy in range(9):
            w2 = int(5 + 1.5*math.sin(dy/9*math.pi))
            for dx in range(-int(w2), int(w2)+1):
                put(f, 16+dx, 4+dy, sk if dy<6 else sk_d)
        # Ears
        put(f, 8, 6, sk); put(f, 7, 5, sk)
        put(f, 24, 6, sk); put(f, 25, 5, sk)
        # Eyes
        put(f, 13, 8, eye); put(f, 13, 7, eye)
        put(f, 19, 8, eye); put(f, 19, 7, eye)
        put(f, 13, 8, rgb(10,10,10))
        put(f, 19, 8, rgb(10,10,10))
        # Nose
        put(f, 16, 10, sk_d); put(f, 15, 10, sk_d)
        # Weapon (dagger)
        if attacking:
            rect(f, 22, 10, 2, 10, wep)
            rect(f, 21, 10, 4, 2, rgb(150,110,30))
        else:
            rect(f, 22, 14, 2, 9, wep)
        _outline_pass(f)
        return f

    for i in range(4):
        f = goblin_frame(i*math.pi/2)
        img.paste(f, (i*FRAME, FRAME*2), f)
    for i in range(4):
        f = goblin_frame(0, attacking=(i in (1,2)))
        img.paste(f, (i*FRAME, FRAME*3), f)

    # ── BAT (rows 4–5) ──────────────────────────────────────────────────────
    def bat_frame(flap=0):
        f = new(FRAME, FRAME)
        body = rgb(75, 35, 95)
        wing = rgb(55, 22, 75)
        whi  = rgb(100, 50, 130)
        eye  = rgb(255, 50, 50)
        fang = rgb(230, 225, 235)
        wp   = flap  # wing position
        # Wings
        wing_l = [(16,14),(14,14),(11,13),(8,11+wp),(6,10+wp*2),(5,12+wp),(7,14),(10,15),(13,15)]
        wing_r = [(16,14),(18,14),(21,13),(24,11+wp),(26,10+wp*2),(27,12+wp),(25,14),(22,15),(19,15)]
        for pts in (wing_l, wing_r):
            for i in range(len(pts)-1):
                x1,y1 = pts[i]; x2,y2 = pts[i+1]
                steps = max(abs(x2-x1),abs(y2-y1),1)
                for s in range(steps+1):
                    t=s/steps
                    put(f, int(x1+t*(x2-x1)), int(y1+t*(y2-y1)), wing)
        # Body
        circle_fill(f, 16, 15, 5, body)
        circle_fill(f, 16, 14, 3, whi)
        # Eyes
        put(f, 14, 13, eye); put(f, 14, 12, eye)
        put(f, 18, 13, eye); put(f, 18, 12, eye)
        # Fangs
        put(f, 15, 18, fang); put(f, 17, 18, fang)
        put(f, 15, 19, fang); put(f, 17, 19, fang)
        # Ears
        put(f, 13, 10, body); put(f, 12, 9, body)
        put(f, 19, 10, body); put(f, 20, 9, body)
        _outline_pass(f)
        return f

    for i in range(4):
        fp = int(math.sin(i*math.pi/2)*4)
        f = bat_frame(fp)
        img.paste(f, (i*FRAME, FRAME*4), f)
    for i in range(4):  # dive attack
        fp = int(math.sin(i*math.pi/2)*6)
        f = bat_frame(fp)
        img.paste(f, (i*FRAME, FRAME*5), f)

    # ── SKELETON (rows 6–7) ─────────────────────────────────────────────────
    def skeleton_frame(walk_phase=0, attacking=False):
        f = new(FRAME, FRAME)
        bone = rgb(215, 210, 190)
        joint= rgb(180, 172, 148)
        eye  = rgb(255, 140,   0)
        scythe_c = rgb(175, 165, 155)
        scythe_h = rgb(120, 90,  40)
        # Legs
        lp = walk_phase
        ll = int(math.sin(lp)*4)
        rl = int(math.sin(lp+math.pi)*4)
        # Left leg
        vline(f, 13, 22+ll, 7, bone)
        hline(f, 10, 28+ll, 5, bone)
        # Right leg
        vline(f, 19, 22+rl, 7, bone)
        hline(f, 17, 28+rl, 5, bone)
        # Pelvis
        hline(f, 11, 21, 10, joint)
        # Spine
        vline(f, 16, 9, 13, bone)
        # Ribs
        for ry in range(3):
            hline(f, 12, 12+ry*3, 8, joint)
            put(f, 12, 12+ry*3, bone)
            put(f, 19, 12+ry*3, bone)
        # Arms
        if attacking:
            hline(f, 20, 12, 9, bone)
            put(f, 28, 11, joint); put(f, 28, 12, joint)
        else:
            vline(f, 12, 9, 8, bone)
            vline(f, 20, 9, 8, bone)
        # Skull
        circle_fill(f, 16, 6, 5, bone)
        circle_fill(f, 16, 6, 4, shade(bone, -10))
        # Eye sockets
        circle_fill(f, 14, 5, 2, rgb(20,20,20))
        circle_fill(f, 18, 5, 2, rgb(20,20,20))
        put(f, 14, 5, eye); put(f, 18, 5, eye)
        # Scythe
        rect(f, 21, 5, 2, 22, scythe_h)
        for i in range(8):
            t = i/7
            sx = int(21 + 8*math.sin(t*math.pi))
            sy = int(5 + t*6)
            put(f, sx, sy, scythe_c)
            put(f, sx+1, sy, scythe_c)
        _outline_pass(f)
        return f

    for i in range(4):
        f = skeleton_frame(i*math.pi/2)
        img.paste(f, (i*FRAME, FRAME*6), f)
    for i in range(4):
        f = skeleton_frame(0, attacking=(i in (1,2,3)))
        img.paste(f, (i*FRAME, FRAME*7), f)

    # ── MAGE ENEMY (rows 8–9) ───────────────────────────────────────────────
    def mage_frame(cast_phase=0):
        f = new(FRAME, FRAME)
        robe  = rgb(55, 25, 110)
        robe_d= rgb(38, 15, 80)
        hat_c = rgb(38, 15, 80)
        hat_b = rgb(65, 30, 130)
        skin  = rgb(200, 175, 150)
        eye   = rgb(80, 210, 255)
        orb   = rgb(100, 200, 255)
        orb_g = rgb(160, 240, 255)
        # Robe
        for dy in range(16):
            t = dy/16
            w2 = int(5 + t*4)
            for dx in range(-w2, w2+1):
                c = robe if dx > -w2+1 else robe_d
                put(f, 16+dx, 14+dy, c)
        # Robe highlight
        vline(f, 12, 14, 12, rgba(120,60,200,80))
        # Body top
        rect(f, 11, 11, 10, 4, robe)
        # Head
        circle_fill(f, 16, 8, 5, skin)
        # Eyes
        put(f, 14, 7, eye); put(f, 14, 6, eye)
        put(f, 18, 7, eye); put(f, 18, 6, eye)
        # Hat
        rect(f, 9, 5, 14, 3, hat_b)   # brim
        polygon_hat = [(16,0),(12,5),(20,5)]
        for py in range(6):
            t = py/5
            pw = int(2+t*4)
            hline(f, 16-pw, py, pw*2, hat_c)
        hline(f, 9, 5, 14, hat_b)
        # Orb / casting effect
        pulse = int(abs(math.sin(cast_phase))*6)
        ox = 22
        oy = 12 - pulse//2
        circle_fill(f, ox, oy, 4+pulse//3, rgba(100,200,255,60))
        circle_fill(f, ox, oy, 3, orb)
        circle_fill(f, ox, oy, 2, orb_g)
        put(f, ox, oy, rgb(255,255,255))
        # Stars around orb when casting
        if cast_phase > 0:
            for s in range(4):
                ang = cast_phase + s*math.pi/2
                sx2 = int(ox + 6*math.cos(ang))
                sy2 = int(oy + 6*math.sin(ang))
                put(f, sx2, sy2, orb_g)
        _outline_pass(f)
        return f

    for i in range(4):
        f = mage_frame(i*0.4)
        img.paste(f, (i*FRAME, FRAME*8), f)
    for i in range(5):
        f = mage_frame(i*0.8)
        img.paste(f, (i*FRAME, FRAME*9), f)

    # ── DARK KNIGHT BOSS (rows 10–12) ───────────────────────────────────────
    def dark_knight_frame(walk_phase=0, attacking=False):
        f = new(FRAME, FRAME)
        arm  = rgb(25,  22,  48)
        arm_h= rgb(45,  42,  78)
        arm_d= rgb(12,  10,  28)
        trim = rgb(100,  55, 175)
        eye  = rgb(255,  30, 255)
        cape = rgb(70,    5, 90)
        cape_d= rgb(45,   2, 60)
        sw   = rgb(155, 110, 230)
        sw_h = rgb(200, 165, 255)
        gold = rgb(220, 175,  40)
        # Cape
        for dy in range(26):
            t = dy/26
            cw = int(4 + t*2.5)
            for dx in range(-cw, cw+1):
                c = cape if dx > -cw else cape_d
                put(f, 6+dx+cw, 4+dy, c)
        # Legs
        lp = walk_phase
        ll = int(math.sin(lp)*3)
        rl = int(math.sin(lp+math.pi)*3)
        rect(f, 10, 22+ll, 5, 9, arm)
        rect(f, 17, 22+rl, 5, 9, arm)
        hline(f, 9,  30+ll, 7, arm_d)  # boots
        hline(f, 16, 30+rl, 7, arm_d)
        # Body
        rect(f, 8, 10, 16, 13, arm)
        vline(f, 8,  11, 10, arm_h)
        vline(f, 23, 11, 10, arm_d)
        hline(f, 8, 10, 16, arm_h)
        # Pauldrons
        rect(f, 5, 9, 5, 6, trim)
        rect(f, 22, 9, 5, 6, trim)
        hline(f, 5, 9, 5, shade(trim, 30))
        hline(f, 22, 9, 5, shade(trim, 30))
        # Chest rune
        put(f, 16, 15, trim); put(f, 15, 14, trim); put(f, 17, 14, trim)
        put(f, 16, 13, trim); put(f, 14, 16, trim); put(f, 18, 16, trim)
        # Helm
        rect(f, 9, 2, 14, 8, arm)
        hline(f, 9, 2, 14, arm_h)
        vline(f, 9, 3, 6, arm_h)
        # Visor
        rect(f, 10, 5, 12, 3, rgb(10,8,20))
        put(f, 14, 6, eye); put(f, 15, 6, eye)
        put(f, 17, 6, eye); put(f, 18, 6, eye)
        # Helm crest
        vline(f, 16, 0, 3, trim)
        put(f, 15, 0, trim); put(f, 17, 0, trim)
        # Great-sword
        if attacking:
            rect(f, 24, 3, 3, 26, sw)
            hline(f, 21, 12, 9, gold)
            hline(f, 24, 2, 3, sw_h)
            put(f, 25, 1, sw_h)
        else:
            rect(f, 24, 4, 3, 24, sw)
            hline(f, 21, 14, 9, gold)
            put(f, 25, 3, sw_h); put(f, 25, 2, sw_h)
        # Sword glow
        put(f, 25, 5, rgba(180,130,255,80))
        _outline_pass(f)
        return f

    for i in range(6):  # idle
        f = dark_knight_frame(i*0.3)
        img.paste(f, (i*FRAME, FRAME*10), f)
    for i in range(4):  # walk
        f = dark_knight_frame(i*math.pi/2)
        img.paste(f, (i*FRAME, FRAME*11), f)
    for i in range(6):  # attack
        f = dark_knight_frame(0, attacking=(i in (2,3,4)))
        img.paste(f, (i*FRAME, FRAME*12), f)

    img.save(os.path.join(OUT, "enemies_sheet.png"))
    print("  enemies_sheet.png")


# ═════════════════════════════════════════════════════════════════════════════
# TILESET  (16×16 per tile, 8 cols × 4 rows)
# ═════════════════════════════════════════════════════════════════════════════

def make_tileset():
    T_SIZE = 16
    COLS, ROWS = 8, 4
    img = new(T_SIZE*COLS, T_SIZE*ROWS)

    def _tile(col, row):
        t = new(T_SIZE, T_SIZE)
        return t, col*T_SIZE, row*T_SIZE

    # ── Dirt ground top ────────────────────────────────────────────────────
    t, tx, ty = _tile(0, 0)
    # Dirt body
    rect(t, 0, 3, 16, 13, rgb(72, 50, 28))
    # Grass top
    hline(t, 0, 0, 16, rgb(65, 150, 40))
    hline(t, 0, 1, 16, rgb(55, 130, 32))
    hline(t, 0, 2, 16, rgb(48, 110, 28))
    # Grass tufts
    for gx in range(0, 16, 3):
        put(t, gx,   0, rgb(80, 180, 50))
        put(t, gx+1, 0, rgb(75, 170, 45))
    # Dirt detail
    for _ in range(6):
        random.seed(_+100)
        dx, dy = random.randint(1,14), random.randint(4,14)
        put(t, dx, dy, rgb(60, 42, 22))
    img.paste(t, (tx, ty), t)

    # ── Dirt middle ────────────────────────────────────────────────────────
    t, tx, ty = _tile(1, 0)
    rect(t, 0, 0, 16, 16, rgb(65, 44, 24))
    for _ in range(8):
        random.seed(_+200)
        dx, dy = random.randint(0,15), random.randint(0,15)
        put(t, dx, dy, rgb(52, 34, 16))
        put(t, dx, min(dy+1,15), rgb(78, 54, 30))
    img.paste(t, (tx, ty), t)

    # ── Stone platform top ─────────────────────────────────────────────────
    t, tx, ty = _tile(2, 0)
    rect(t, 0, 0, 16, 16, rgb(90, 88, 100))
    hline(t, 0, 0, 16, rgb(130, 128, 145))
    hline(t, 0, 1, 16, rgb(110, 108, 125))
    # Stone cracks
    put(t, 5, 6, rgb(65, 63, 75))
    put(t, 6, 7, rgb(65, 63, 75))
    put(t, 4, 7, rgb(65, 63, 75))
    put(t, 10, 10, rgb(65, 63, 75))
    put(t, 11, 10, rgb(65, 63, 75))
    put(t, 10, 11, rgb(65, 63, 75))
    img.paste(t, (tx, ty), t)

    # ── Stone middle ───────────────────────────────────────────────────────
    t, tx, ty = _tile(3, 0)
    rect(t, 0, 0, 16, 16, rgb(80, 78, 92))
    for bx in range(0, 16, 8):
        outline(t, bx, 2, 8, 6, rgb(65, 63, 75))
        outline(t, bx+4, 9, 8, 6, rgb(65, 63, 75))
    img.paste(t, (tx, ty), t)

    # ── Dark stone (dungeon) ───────────────────────────────────────────────
    t, tx, ty = _tile(4, 0)
    rect(t, 0, 0, 16, 16, rgb(35, 30, 55))
    hline(t, 0, 0, 16, rgb(55, 50, 85))
    for bx in range(0, 16, 8):
        outline(t, bx, 3, 8, 5, rgb(25, 20, 42))
        outline(t, bx+4, 9, 8, 5, rgb(25, 20, 42))
    # Moss/glow spots
    put(t, 3, 8, rgba(60,255,80,80))
    put(t, 11, 4, rgba(60,255,80,60))
    img.paste(t, (tx, ty), t)

    # ── Lava tile (animated base) ──────────────────────────────────────────
    t, tx, ty = _tile(5, 0)
    for py in range(16):
        for px in range(16):
            t2 = (math.sin(px*0.5)*0.5+0.5)*(math.sin(py*0.4)*0.5+0.5)
            r2 = int(180+t2*75)
            g2 = int(t2*80)
            put(t, px, py, rgb(r2, g2, 0))
    img.paste(t, (tx, ty), t)

    # ── Water tile ─────────────────────────────────────────────────────────
    t, tx, ty = _tile(6, 0)
    for py in range(16):
        for px in range(16):
            t2 = (math.sin(px*0.6+py*0.3)*0.5+0.5)
            r2 = int(20+t2*30)
            g2 = int(80+t2*60)
            b2 = int(160+t2*60)
            put(t, px, py, rgb(r2, g2, b2))
    hline(t, 0, 0, 16, rgba(120,200,255,150))
    img.paste(t, (tx, ty), t)

    # ── Sky/empty tile ─────────────────────────────────────────────────────
    t, tx, ty = _tile(7, 0)
    img.paste(t, (tx, ty), t)

    # Row 1 — alternate and corner tiles
    # Grass left edge
    t, tx, ty = _tile(0, 1)
    rect(t, 0, 0, 16, 16, rgb(72, 50, 28))
    hline(t, 0, 0, 16, rgb(65, 150, 40))
    hline(t, 0, 1, 16, rgb(55, 130, 32))
    hline(t, 0, 2, 16, rgb(48, 110, 28))
    vline(t, 0, 0, 16, rgb(50, 120, 30))
    vline(t, 1, 0, 16, rgb(56, 135, 35))
    img.paste(t, (tx, ty), t)

    # Grass right edge
    t, tx, ty = _tile(1, 1)
    rect(t, 0, 0, 16, 16, rgb(72, 50, 28))
    hline(t, 0, 0, 16, rgb(65, 150, 40))
    hline(t, 0, 1, 16, rgb(55, 130, 32))
    hline(t, 0, 2, 16, rgb(48, 110, 28))
    vline(t, 15, 0, 16, rgb(50, 120, 30))
    vline(t, 14, 0, 16, rgb(56, 135, 35))
    img.paste(t, (tx, ty), t)

    # Dark dirt (deep underground)
    t, tx, ty = _tile(2, 1)
    rect(t, 0, 0, 16, 16, rgb(40, 26, 12))
    for _ in range(5):
        random.seed(_+300)
        dx,dy = random.randint(0,15),random.randint(0,15)
        put(t, dx, dy, rgb(55,36,18))
    img.paste(t, (tx, ty), t)

    img.save(os.path.join(OUT, "tileset.png"))
    print("  tileset.png")


# ═════════════════════════════════════════════════════════════════════════════
# PARALLAX BACKGROUNDS  (900×145 each, 3 layers)
# ═════════════════════════════════════════════════════════════════════════════

def make_backgrounds():
    W, H = 1200, 145   # wider than screen for scroll room

    # ── Far layer: castle silhouette + moon ───────────────────────────────
    far = Image.new("RGBA", (W, H), T)
    sky_top = (8, 6, 25)
    sky_bot = (22, 16, 52)
    # Sky gradient
    for y in range(H):
        t = y/H
        c = tuple(int(sky_top[i]*(1-t)+sky_bot[i]*t) for i in range(3))
        for x in range(W):
            far.putpixel((x, y), (*c, 255))

    # Stars
    random.seed(77)
    for _ in range(200):
        sx = random.randint(0, W-1)
        sy = random.randint(0, H//2)
        br = random.randint(120, 240)
        far.putpixel((sx, sy), (br, br, min(255,br+30), 200))

    # Moon
    moon_x, moon_y = W//4, 25
    for dy in range(-18, 19):
        for dx in range(-18, 19):
            if dx*dx+dy*dy <= 18*18:
                t2 = 1-(dx*dx+dy*dy)/(18*18)
                mc = int(200+t2*55)
                far.putpixel((moon_x+dx, moon_y+dy), (mc, mc, int(mc*0.85), 255))
    # Moon craters
    for cr_x, cr_y, cr_r in [(moon_x-5, moon_y+4, 4), (moon_x+7, moon_y-5, 3)]:
        for dy in range(-cr_r, cr_r+1):
            for dx in range(-cr_r, cr_r+1):
                if dx*dx+dy*dy <= cr_r*cr_r:
                    far.putpixel((cr_x+dx, cr_y+dy), (160, 158, 135, 255))

    # Distant mountains
    for mx in range(0, W, 80):
        mh = random.randint(30, 65)
        mc = (35+random.randint(-8,8), 28+random.randint(-5,5), 58+random.randint(-8,8))
        mc_hi = (mc[0]+20, mc[1]+15, mc[2]+30)
        for x in range(mx, mx+80):
            t2 = abs(x-(mx+40))/40
            height = int(mh * (1-t2**1.5))
            for y in range(H-height, H):
                d = y-(H-height)
                c2 = mc_hi if d<2 else mc
                far.putpixel((x%W, y), (*c2, 255))

    # Castle silhouette
    castle_x = W*2//3
    def castle_col(x, h, c=(18,14,35)):
        for y in range(H-h, H):
            far.putpixel((x%W, y), (*c, 255))
    # Main tower
    for x in range(castle_x, castle_x+60):
        castle_col(x, 80)
    # Battlements
    for bx in range(castle_x, castle_x+60, 10):
        for x in range(bx, bx+6):
            castle_col(x, 90)
    # Side towers
    for stx in [castle_x-25, castle_x+60]:
        for x in range(stx, stx+25):
            castle_col(x, 65)
        for bx in range(stx, stx+25, 8):
            for x in range(bx, bx+5):
                castle_col(x, 75)
    # Windows glow
    for wx2, wy in [(castle_x+20, H-60), (castle_x+40, H-60),
                    (castle_x-15, H-45), (castle_x+70, H-45)]:
        for dy in range(-3,4):
            for dx in range(-2,3):
                t3 = 1-(dx*dx+dy*dy*0.5)/12
                if t3 > 0:
                    far.putpixel(((wx2+dx)%W, wy+dy),
                                 (int(255*t3), int(180*t3), int(40*t3), int(200*t3)))

    far.save(os.path.join(OUT, "bg_far.png"))
    print("  bg_far.png")

    # ── Mid layer: trees, ruins ────────────────────────────────────────────
    mid = Image.new("RGBA", (W, H), T)

    def tree(x, h, trunk_c=(55,35,18), leaf_c=(30,80,30), leaf_hi=(45,110,40)):
        # Trunk
        for ty in range(H-h//3, H):
            for tx in range(x-3, x+4):
                if 0<=tx<W:
                    mid.putpixel((tx, ty), (*trunk_c, 255))
        # Canopy
        for layer in range(3):
            lw = 18-layer*4
            ly = H-h+layer*8
            for dy in range(-lw//2, lw//2+1):
                for dx in range(-lw+abs(dy), lw-abs(dy)+1):
                    px2, py2 = x+dx, ly+dy
                    if 0<=px2<W and 0<=py2<H:
                        c2 = leaf_hi if (abs(dx)+abs(dy)<lw//3) else leaf_c
                        mid.putpixel((px2, py2), (*c2, 255))

    def ruin_pillar(x, h):
        w2 = 8
        c = (75, 70, 90)
        c_hi = (100, 95, 120)
        c_dk = (50, 46, 65)
        for y in range(H-h, H):
            for dx in range(-w2, w2+1):
                px2 = x+dx
                if 0<=px2<W:
                    face = c_hi if dx<-w2+2 else (c_dk if dx>w2-2 else c)
                    mid.putpixel((px2, y), (*face, 255))
        # Crumbled top
        for dx in range(-w2, w2+1):
            offsets = [0, -1, 1, 0, -2, 0, 1]
            oy = offsets[abs(dx) % len(offsets)]
            px2 = x+dx
            if 0<=px2<W:
                mid.putpixel((px2, H-h+oy), (*c_hi, 255))

    random.seed(42)
    for i in range(0, W, 55):
        if random.random() < 0.6:
            tree(i+random.randint(-10,10),
                 random.randint(40,80))
        else:
            ruin_pillar(i+random.randint(-5,5), random.randint(30,60))

    mid.save(os.path.join(OUT, "bg_mid.png"))
    print("  bg_mid.png")

    # ── Near layer: ground details, bushes ────────────────────────────────
    near = Image.new("RGBA", (W, H), T)

    def bush(x, w2=12, h2=8, c=(38,88,30)):
        for dy in range(-h2, 1):
            fw = int(w2*(1-(dy/(-h2))**2))
            for dx in range(-fw, fw+1):
                px2, py2 = x+dx, H+dy
                if 0<=px2<W and 0<=py2<H:
                    hi = shade(c, 25 if abs(dx)<fw//2 and dy<-h2//2 else 0)
                    near.putpixel((px2, py2), (*hi[:3], 255))

    def rock(x, w2=10, h2=6):
        c = (88, 82, 100)
        c_hi = (115, 110, 130)
        for dy in range(-h2, 1):
            fw = int(w2*math.sqrt(1-(dy/(-h2))**2))
            for dx in range(-fw, fw+1):
                px2, py2 = x+dx, H-1+dy
                if 0<=px2<W and 0<=py2<H:
                    hi = c_hi if (dx<-fw//2 and dy<-h2//2) else c
                    near.putpixel((px2, py2), (*hi, 255))

    random.seed(13)
    for i in range(0, W, 35):
        if random.random() < 0.5:
            bush(i+random.randint(-8,8), random.randint(8,18), random.randint(5,12),
                 c=(random.randint(28,48), random.randint(75,110), random.randint(22,40)))
        if random.random() < 0.3:
            rock(i+random.randint(-10,10), random.randint(6,14), random.randint(4,8))

    near.save(os.path.join(OUT, "bg_near.png"))
    print("  bg_near.png")


# ═════════════════════════════════════════════════════════════════════════════
# UI SHEET  (various elements, packed in a 256×128 atlas)
# ═════════════════════════════════════════════════════════════════════════════

def make_ui_sheet():
    img = new(256, 256)

    # ── HP bar frame (120×14) at (0,0) ────────────────────────────────────
    bx, by = 0, 0
    rect(img, bx, by, 120, 14, rgb(15, 8, 8))
    outline(img, bx, by, 120, 14, rgb(200, 60, 60))
    # Corner ornaments
    for ox, oy in [(bx,by),(bx+119,by),(bx,by+13),(bx+119,by+13)]:
        put(img, ox, oy, rgb(255, 100, 80))
    # Inner groove
    rect(img, bx+2, by+2, 116, 10, rgb(30, 10, 10))
    # HP fill (16 width sample)
    rect(img, bx+2, by+2, 16, 10, rgb(220, 55, 55))
    hline(img, bx+2, by+2, 16, rgb(255, 100, 80))

    # ── Mana bar frame (120×10) at (0,16) ─────────────────────────────────
    bx, by = 0, 16
    rect(img, bx, by, 120, 10, rgb(8, 10, 18))
    outline(img, bx, by, 120, 10, rgb(55, 100, 210))
    for ox, oy in [(bx,by),(bx+119,by),(bx,by+9),(bx+119,by+9)]:
        put(img, ox, oy, rgb(80, 140, 255))
    rect(img, bx+2, by+2, 116, 6, rgb(15, 20, 38))
    rect(img, bx+2, by+2, 20, 6, rgb(55, 100, 210))
    hline(img, bx+2, by+2, 20, rgb(100, 155, 255))

    # ── XP bar frame (90×8) at (0,28) ─────────────────────────────────────
    bx, by = 0, 28
    rect(img, bx, by, 90, 8, rgb(8, 18, 10))
    outline(img, bx, by, 90, 8, rgb(55, 200, 100))
    rect(img, bx+2, by+2, 86, 4, rgb(12, 28, 15))
    rect(img, bx+2, by+2, 30, 4, rgb(55, 200, 100))
    hline(img, bx+2, by+2, 30, rgb(100, 255, 140))

    # ── Inventory slot (38×38) at (0,38) ──────────────────────────────────
    sx, sy = 0, 38
    rect(img, sx, sy, 38, 38, rgb(12, 10, 28))
    outline(img, sx, sy, 38, 38, rgb(55, 52, 95))
    # Inner bevel
    hline(img, sx+1, sy+1, 36, rgb(38, 35, 68))
    vline(img, sx+1, sy+1, 36, rgb(38, 35, 68))
    hline(img, sx+1, sy+36, 36, rgb(8, 6, 20))
    vline(img, sx+36, sy+1, 36, rgb(8, 6, 20))

    # ── Slot hover (38×38) at (40,38) ─────────────────────────────────────
    sx, sy = 40, 38
    rect(img, sx, sy, 38, 38, rgb(22, 18, 50))
    outline(img, sx, sy, 38, 38, rgb(100, 95, 175))
    hline(img, sx+1, sy+1, 36, rgb(80, 75, 145))
    vline(img, sx+1, sy+1, 36, rgb(80, 75, 145))

    # ── Slot selected (38×38) at (80,38) ──────────────────────────────────
    sx, sy = 80, 38
    rect(img, sx, sy, 38, 38, rgb(30, 24, 65))
    outline(img, sx, sy, 38, 38, rgb(200, 180, 80))
    hline(img, sx+1, sy+1, 36, rgb(255, 230, 100))
    vline(img, sx+1, sy+1, 36, rgb(255, 230, 100))

    # ── Button normal (80×20) at (0,80) ───────────────────────────────────
    bx, by = 0, 80
    rect(img, bx, by, 80, 20, rgb(28, 26, 60))
    outline(img, bx, by, 80, 20, rgb(55, 52, 110))
    hline(img, bx+1, by+1, 78, rgb(55, 52, 95))
    hline(img, bx+1, by+18, 78, rgb(15, 12, 35))

    # ── Button hover (80×20) at (0,102) ───────────────────────────────────
    bx, by = 0, 102
    rect(img, bx, by, 80, 20, rgb(45, 42, 95))
    outline(img, bx, by, 80, 20, rgb(100, 95, 185))
    hline(img, bx+1, by+1, 78, rgb(120, 115, 210))
    hline(img, bx+1, by+18, 78, rgb(28, 24, 65))

    # ── Panel 9-slice corner (8×8) at (0,124) ─────────────────────────────
    # Top-left corner
    cx, cy = 0, 124
    rect(img, cx, cy, 8, 8, rgb(10, 8, 25))
    # Corner detail
    put(img, cx, cy, rgb(80, 75, 140))
    put(img, cx+1, cy, rgb(55, 52, 105))
    put(img, cx, cy+1, rgb(55, 52, 105))
    hline(img, cx+1, cy+1, 6, rgb(35, 32, 72))
    vline(img, cx+1, cy+1, 6, rgb(35, 32, 72))

    # ── Coin icon (12×12) at (120,0) ──────────────────────────────────────
    cx2, cy2 = 120, 0
    circle_fill(img, cx2+6, cy2+6, 5, rgb(200, 160, 20))
    circle_fill(img, cx2+6, cy2+6, 4, rgb(230, 190, 40))
    circle_fill(img, cx2+6, cy2+6, 3, rgb(255, 215, 60))
    put(img, cx2+5, cy2+5, rgb(255, 240, 120))
    put(img, cx2+6, cy2+5, rgb(255, 240, 120))
    # G letter
    put(img, cx2+5, cy2+7, rgb(160, 120, 10))
    put(img, cx2+7, cy2+7, rgb(160, 120, 10))
    put(img, cx2+6, cy2+8, rgb(160, 120, 10))

    # ── Potion icon (14×16) at (134,0) ────────────────────────────────────
    px2, py2 = 134, 0
    # Cork
    rect(img, px2+4, py2, 6, 3, rgb(140, 95, 45))
    # Neck
    rect(img, px2+5, py2+3, 4, 2, rgb(120, 190, 230))
    # Bottle
    for dy in range(10):
        t2 = dy/10
        pw = int(3 + t2*4)
        c2 = (80 if t2>0.7 else 100, int(150+t2*40), int(200+t2*30))
        for dx in range(-pw, pw+1):
            put(img, px2+7+dx, py2+5+dy, (*c2, 255))
    # Shine
    put(img, px2+5, py2+7, rgba(220, 240, 255, 180))
    put(img, px2+5, py2+8, rgba(220, 240, 255, 120))
    # Liquid
    for dy in range(3):
        t2 = (dy)/3
        pw2 = int(3+t2*3)
        for dx in range(-pw2, pw2+1):
            put(img, px2+7+dx, py2+10+dy, (60, 200, 255, 200))

    # ── Rarity overlays (38×38) Common/Rare/Epic/Legendary at (0,138+) ────
    rarities = [
        ('common',    (180, 180, 180, 30)),
        ('rare',      ( 55, 115, 255, 50)),
        ('epic',      (175,  55, 255, 55)),
        ('legendary', (255, 155,   0, 60)),
    ]
    for ri, (name, color) in enumerate(rarities):
        rx, ry = ri*42, 200
        rect(img, rx, ry, 38, 38, T)
        # Gradient glow from top-left
        for dy in range(38):
            for dx in range(38):
                t2 = max(0, 1-(dx+dy)/40)
                alpha = int(color[3] * t2 * 2)
                if alpha > 0 and 0<=rx+dx<256 and 0<=ry+dy<256:
                    existing = img.getpixel((rx+dx, ry+dy))
                    merged = (
                        min(255, existing[0]+color[0]*alpha//255),
                        min(255, existing[1]+color[1]*alpha//255),
                        min(255, existing[2]+color[2]*alpha//255),
                        min(255, existing[3]+alpha),
                    )
                    img.putpixel((rx+dx, ry+dy), merged)
        # Border glow
        outline(img, rx, ry, 38, 38, (*color[:3], 200))

    img.save(os.path.join(OUT, "ui_sheet.png"))
    print("  ui_sheet.png")


# ═════════════════════════════════════════════════════════════════════════════
# EFFECTS SHEET  (various sizes, packed)
# Col 0-4: slash (48×32 each)   Row 0
# Col 0-5: skill burst (64×64)  Row 1
# Col 0-4: hit spark (24×24)    Row 2
# Col 0-3: coin pop (16×16)     Row 3
# Col 0-5: level-up (64×64)     Row 4
# Col 0-3: dust/dash (32×16)    Row 5
# ═════════════════════════════════════════════════════════════════════════════

def make_effects_sheet():
    img = new(384, 448)

    # ── Slash (5 frames × 48×32) ──────────────────────────────────────────
    for fi in range(5):
        f = new(48, 32)
        t = fi/4
        # Arc swipe
        c_bright = (255, 240, 200)
        c_mid    = (220, 180, 80)
        c_trail  = rgba(180, 130, 40, 150)
        arc_len  = int(t * 40)
        for i in range(arc_len):
            ang = math.pi * 0.2 + i/40 * math.pi * 0.8
            r2  = 18 - i*0.2
            x2  = int(4 + r2*math.cos(ang))
            y2  = int(16 + r2*math.sin(ang)*0.4)
            w2  = max(1, int(3*(1-i/arc_len)))
            for dy in range(-w2, w2+1):
                alpha = int(255*(1-i/arc_len))
                c = (*c_bright, alpha) if i < 5 else (*c_mid, alpha)
                put(f, x2, y2+dy, c)
        # Flash at tip
        if fi < 3:
            circle_fill(f, int(4+18*math.cos(math.pi*0.2 + t*math.pi*0.8)),
                        16, 3-fi, (*c_bright, 200-fi*50))
        img.paste(f, (fi*48, 0), f)

    # ── Skill burst (6 frames × 64×64) ───────────────────────────────────
    for fi in range(6):
        f = new(64, 64)
        t = fi/5
        cx2, cy2 = 32, 32
        r_max = int(t * 30)
        colors = [(160,60,255),(200,100,255),(255,200,100)]
        for ring in range(3):
            ring_r = r_max - ring*4
            if ring_r < 2: continue
            alpha = int(255*(1-t)*max(0,1-ring*0.3))
            c = colors[ring % 3]
            for ang in range(0, 360, 4):
                rad = math.radians(ang)
                rx = cx2 + int(ring_r*math.cos(rad))
                ry = cy2 + int(ring_r*math.sin(rad))
                put(f, rx, ry, (*c, alpha))
                if ring == 0:
                    put(f, rx+1, ry, (*c, alpha//2))
        # Center flash
        if fi < 3:
            circle_fill(f, cx2, cy2, 4-fi, (255,255,200,int(200*(1-t))))
        img.paste(f, (fi*64, 64), f)

    # ── Hit spark (5 frames × 24×24) ─────────────────────────────────────
    for fi in range(5):
        f = new(24, 24)
        t = fi/4
        cx2, cy2 = 12, 12
        spark_c = [(255,220,80),(255,160,40),(255,80,30)]
        for s in range(8):
            ang = s*math.pi/4
            length = int((1-t)*10)
            for l in range(length):
                lt = l/max(length,1)
                x2 = cx2 + int((t*6+l)*math.cos(ang))
                y2 = cy2 + int((t*6+l)*math.sin(ang))
                c = spark_c[min(2, l//3)]
                alpha = int(255*(1-lt)*(1-t))
                put(f, x2, y2, (*c, alpha))
        img.paste(f, (fi*24, 128), f)

    # ── Coin pop (4 frames × 16×16) ──────────────────────────────────────
    for fi in range(4):
        f = new(16, 16)
        t = fi/3
        coin_c = rgb(255, 200, 30)
        for i in range(5):
            ang = i*math.pi*2/5
            cx2 = 8 + int(t*6*math.cos(ang))
            cy2 = 8 + int(t*6*math.sin(ang) - t*4)
            circle_fill(f, cx2, cy2, max(1, 3-fi), coin_c)
        img.paste(f, (fi*16, 160), f)

    # ── Level-up aura (6 frames × 64×64) ─────────────────────────────────
    for fi in range(6):
        f = new(64, 64)
        t = fi/5
        cx2, cy2 = 32, 48
        # Rising pillar of light
        alpha = int(200*(1-t))
        for y2 in range(64):
            col_t = y2/64
            c_top = (255, 220, 80)
            c_bot = (255, 160, 30)
            c2 = tuple(int(c_top[i]*(1-col_t)+c_bot[i]*col_t) for i in range(3))
            w2 = int(3 + (1-t)*8*(1-y2/64))
            for dx in range(-w2, w2+1):
                a2 = int(alpha*(1-abs(dx)/(w2+1)))
                put(f, cx2+dx, y2, (*c2, a2))
        # Sparkles
        for si in range(12):
            ang = si*math.pi/6 + t*math.pi
            r2  = int(10+t*20)
            sx2 = cx2 + int(r2*math.cos(ang))
            sy2 = cy2 - int(r2*abs(math.sin(ang)))
            star_c = (255, 240, 100)
            circle_fill(f, sx2, sy2, 2, (*star_c, int(200*(1-t))))
        img.paste(f, (fi*64, 192), f)

    # ── Dash dust (4 frames × 32×16) ─────────────────────────────────────
    for fi in range(4):
        f = new(32, 16)
        t = fi/3
        dust_c = [(180,170,160),(155,145,135),(130,120,112)]
        for di in range(6):
            dx = int(t*25) + di*3
            dy = 8 + int(math.sin(di)*3)
            r2 = max(1, 4-fi-di//2)
            c = dust_c[di%3]
            alpha = int(200*(1-t)*(1-di/6))
            circle_fill(f, dx, dy, r2, (*c, alpha))
        img.paste(f, (fi*32, 320), f)

    # ── Projectile orb (4 frames × 16×16) ────────────────────────────────
    for fi in range(4):
        f = new(16, 16)
        t = fi/3
        pulse = int(math.sin(t*math.pi)*2)
        circle_fill(f, 8, 8, 5+pulse, rgba(60, 140, 255, 120))
        circle_fill(f, 8, 8, 4, rgb(100, 190, 255))
        circle_fill(f, 8, 8, 3, rgb(160, 220, 255))
        circle_fill(f, 8, 8, 2, rgb(220, 240, 255))
        put(f, 8, 8, rgb(255,255,255))
        img.paste(f, (fi*16, 336), f)

    img.save(os.path.join(OUT, "effects_sheet.png"))
    print("  effects_sheet.png")


# ═════════════════════════════════════════════════════════════════════════════
# HUD FRAME  (full 900×36 strip)
# ═════════════════════════════════════════════════════════════════════════════

def make_hud_frame():
    img = Image.new("RGBA", (900, 36), T)

    # Base fill with gradient
    for y in range(36):
        t = y/36
        c = (
            int(6+t*4),
            int(5+t*4),
            int(18+t*8),
            int(235+t*20),
        )
        for x in range(900):
            img.putpixel((x, y), c)

    # Top edge highlight
    for x in range(900):
        img.putpixel((x, 0), (80, 75, 140, 180))
    for x in range(900):
        img.putpixel((x, 1), (50, 48, 95, 120))

    # Bottom border
    for x in range(900):
        img.putpixel((x, 35), (45, 42, 90, 255))
    for x in range(900):
        img.putpixel((x, 34), (30, 28, 65, 200))

    # Subtle inner panels (separator lines)
    for sx in [210, 490, 690]:
        for y in range(4, 32):
            alpha = 80
            existing = img.getpixel((sx, y))
            img.putpixel((sx, y), (*existing[:3], min(255,existing[3])))
            img.putpixel((sx, y), (55, 52, 95, alpha))

    # Rivets / corner decorations
    for rx in [2, 8, 892, 898]:
        for ry in [2, 33]:
            circle_fill(img, rx, ry, 2, (80, 75, 130, 200))

    img.save(os.path.join(OUT, "hud_frame.png"))
    print("  hud_frame.png")


# ═════════════════════════════════════════════════════════════════════════════
# RUN ALL
# ═════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("Generating assets...")
    make_knight_sheet()
    make_enemies_sheet()
    make_tileset()
    make_backgrounds()
    make_ui_sheet()
    make_effects_sheet()
    make_hud_frame()
    print(f"\nAll assets saved to: {OUT}/")
    print("Files:")
    for f in sorted(os.listdir(OUT)):
        size = os.path.getsize(os.path.join(OUT, f))
        print(f"  {f:30s}  {size//1024}KB")
