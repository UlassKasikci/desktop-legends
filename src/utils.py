"""
Desktop Legends — general-purpose utilities.
"""

import math
import random
import pygame
from src.config import *


# ── Math helpers ──────────────────────────────────────────────────────────────

def clamp(value, lo, hi):
    return max(lo, min(hi, value))

def lerp(a, b, t):
    return a + (b - a) * t

def dist(ax, ay, bx, by):
    return math.hypot(bx - ax, by - ay)

def sign(x):
    return 1 if x > 0 else (-1 if x < 0 else 0)

def rnd(lo, hi):
    """Random float in [lo, hi]."""
    return random.uniform(lo, hi)

def rnd_int(lo, hi):
    return random.randint(lo, hi)

def chance(p):
    """Return True with probability p (0-1)."""
    return random.random() < p

def weighted_choice(options: dict):
    """Pick a key from {key: weight} dict."""
    total = sum(options.values())
    r = random.uniform(0, total)
    cumulative = 0
    for key, weight in options.items():
        cumulative += weight
        if r <= cumulative:
            return key
    return list(options.keys())[-1]


# ── Pygame draw helpers ───────────────────────────────────────────────────────

_font_cache: dict = {}

def get_font(size: int, bold: bool = False) -> pygame.font.Font:
    key = (size, bold)
    if key not in _font_cache:
        try:
            _font_cache[key] = pygame.font.SysFont("monospace", size, bold=bold)
        except Exception:
            _font_cache[key] = pygame.font.Font(None, size)
    return _font_cache[key]


def draw_text(surface, text: str, x: int, y: int,
              size: int = 12, color=WHITE, bold: bool = False,
              anchor: str = "topleft", shadow: bool = False):
    font = get_font(size, bold)
    if shadow:
        s = font.render(text, True, (0, 0, 0))
        sr = s.get_rect(**{anchor: (x + 1, y + 1)})
        surface.blit(s, sr)
    img = font.render(text, True, color)
    r = img.get_rect(**{anchor: (x, y)})
    surface.blit(img, r)
    return r


def draw_bar(surface, x, y, w, h, value, maximum,
             fg_color, bg_color, border_color=DARK_GRAY, label: str = ""):
    """Draw a filled horizontal bar."""
    pygame.draw.rect(surface, bg_color, (x, y, w, h))
    if maximum > 0:
        fill_w = int(w * clamp(value / maximum, 0, 1))
        if fill_w > 0:
            pygame.draw.rect(surface, fg_color, (x, y, fill_w, h))
    pygame.draw.rect(surface, border_color, (x, y, w, h), 1)
    if label:
        draw_text(surface, label, x + w // 2, y + h // 2,
                  size=10, color=WHITE, anchor="center")


def draw_panel(surface, rect, bg=(12, 12, 32), border=UI_BORDER,
               border_w=1, alpha: int = 230):
    """Draw a semi-transparent panel."""
    panel = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
    panel.fill((*bg, alpha))
    surface.blit(panel, (rect[0], rect[1]))
    pygame.draw.rect(surface, border, rect, border_w)


def draw_gradient_rect(surface, rect, color_top, color_bot):
    """Vertical gradient fill."""
    x, y, w, h = rect
    for i in range(h):
        t = i / max(h - 1, 1)
        c = (
            int(lerp(color_top[0], color_bot[0], t)),
            int(lerp(color_top[1], color_bot[1], t)),
            int(lerp(color_top[2], color_bot[2], t)),
        )
        pygame.draw.line(surface, c, (x, y + i), (x + w - 1, y + i))


# ── Procedural sprite drawing ─────────────────────────────────────────────────

def draw_knight(surface, x, y, facing: int = 1, attacking: bool = False,
                dashing: bool = False, alpha: int = 255):
    """
    Draw a ~18×26 pixel knight sprite procedurally.
    x, y = center-bottom of character.
    facing: 1 = right, -1 = left.
    """
    # Colours
    helm    = (80, 100, 140)
    visor   = (40, 55, 80)
    armor   = (70, 85, 125)
    cape    = (130, 30, 30)
    sword_c = (200, 200, 220)
    boot_c  = (50, 40, 30)
    skin    = (220, 185, 150)

    if dashing:
        alpha = 160

    def pix(px, py, color):
        if alpha < 255:
            s = pygame.Surface((1, 1), pygame.SRCALPHA)
            s.fill((*color, alpha))
            surface.blit(s, (x + px * facing, y + py))
        else:
            surface.set_at((x + px * facing, y + py), color)

    def rect(rx, ry, rw, rh, color):
        col = (*color, alpha) if alpha < 255 else color
        surf_r = pygame.Surface((rw, rh), pygame.SRCALPHA)
        surf_r.fill(col)
        draw_x = x + rx * facing if facing == 1 else x - rx - rw + 1
        surface.blit(surf_r, (draw_x, y + ry))

    # Body offset so feet at (x, y)
    # Legs
    rect(-4, -9, 4, 9, boot_c)   # left leg
    rect(1,  -9, 4, 9, boot_c)   # right leg
    # Torso / armor
    rect(-4, -20, 9, 11, armor)
    # Cape
    rect(-6, -19, 3, 14, cape)
    # Head / helm
    rect(-3, -26, 8, 7, helm)
    rect(-2, -22, 6, 3, visor)   # visor slit
    # Sword
    if attacking:
        rect(5, -20, 12, 2, sword_c)   # horizontal swing
    else:
        rect(5, -18, 3, 10, sword_c)   # vertical at side
    # Shield hint
    rect(-7, -19, 3, 8, (90, 70, 110))


def draw_slime(surface, x, y, hp_pct: float = 1.0):
    """Draw slime enemy. x,y = center-bottom."""
    g = int(lerp(50, 120, hp_pct))
    color = (30, g, 50)
    highlight = (60, 200, 100)
    # blob body
    pygame.draw.ellipse(surface, color, (x - 10, y - 14, 20, 14))
    pygame.draw.ellipse(surface, highlight, (x - 4, y - 12, 5, 4))
    # eyes
    pygame.draw.circle(surface, (200, 240, 200), (x - 3, y - 7), 2)
    pygame.draw.circle(surface, (200, 240, 200), (x + 3, y - 7), 2)
    pygame.draw.circle(surface, BLACK, (x - 3, y - 7), 1)
    pygame.draw.circle(surface, BLACK, (x + 3, y - 7), 1)


def draw_goblin(surface, x, y, facing: int = 1):
    armor  = (60, 110, 60)
    skin   = (100, 160, 80)
    eye_c  = (255, 60, 60)
    # legs
    pygame.draw.rect(surface, (50, 40, 20), (x - 4, y - 10, 3, 10))
    pygame.draw.rect(surface, (50, 40, 20), (x + 2, y - 10, 3, 10))
    # body
    pygame.draw.rect(surface, armor, (x - 5, y - 20, 11, 10))
    # head
    pygame.draw.ellipse(surface, skin, (x - 5, y - 28, 11, 10))
    # eyes
    pygame.draw.circle(surface, eye_c, (x - 2, y - 24), 2)
    pygame.draw.circle(surface, eye_c, (x + 3, y - 24), 2)
    # weapon (dagger)
    dx = 8 if facing == 1 else -8
    pygame.draw.line(surface, (200, 200, 200), (x + dx, y - 18), (x + dx + facing * 8, y - 22), 2)


def draw_bat(surface, x, y, frame: int = 0):
    """Winged bat that flaps."""
    body_c = (80, 40, 100)
    wing_c = (60, 25, 80)
    flap = math.sin(frame * 0.25) * 5
    # wings
    pygame.draw.polygon(surface, wing_c, [
        (x, y - 8), (x - 14, y - 14 + flap), (x - 8, y - 6)
    ])
    pygame.draw.polygon(surface, wing_c, [
        (x, y - 8), (x + 14, y - 14 + flap), (x + 8, y - 6)
    ])
    # body
    pygame.draw.ellipse(surface, body_c, (x - 5, y - 12, 10, 10))
    # eyes
    pygame.draw.circle(surface, RED, (x - 2, y - 9), 2)
    pygame.draw.circle(surface, RED, (x + 3, y - 9), 2)


def draw_skeleton(surface, x, y, facing: int = 1):
    bone  = (220, 215, 195)
    joint = (190, 185, 165)
    eye_c = (255, 150, 0)
    # legs
    pygame.draw.line(surface, bone, (x - 2, y), (x - 4, y - 10), 2)
    pygame.draw.line(surface, bone, (x + 2, y), (x + 4, y - 10), 2)
    # spine
    pygame.draw.line(surface, bone, (x, y - 10), (x, y - 20), 2)
    # ribs
    for ry in [y - 12, y - 15, y - 18]:
        pygame.draw.line(surface, joint, (x - 4, ry), (x + 4, ry), 1)
    # skull
    pygame.draw.circle(surface, bone, (x, y - 24), 6)
    pygame.draw.circle(surface, eye_c, (x - 2, y - 25), 2)
    pygame.draw.circle(surface, eye_c, (x + 3, y - 25), 2)
    # scythe
    sx = x + facing * 8
    pygame.draw.line(surface, bone, (sx, y - 20), (sx, y - 5), 2)
    pygame.draw.arc(surface, (180, 150, 50),
                    (sx - 8, y - 22, 10, 8), 0, math.pi, 2)


def draw_mage_enemy(surface, x, y, frame: int = 0):
    robe  = (60, 30, 120)
    hat_c = (40, 20, 90)
    skin  = (200, 180, 160)
    orb_c = (100, 200, 255)
    pulse = int(abs(math.sin(frame * 0.05)) * 40)
    # robe
    pygame.draw.polygon(surface, robe, [
        (x - 6, y), (x + 6, y), (x + 4, y - 16), (x - 4, y - 16)
    ])
    # head
    pygame.draw.circle(surface, skin, (x, y - 20), 5)
    # hat
    pygame.draw.polygon(surface, hat_c, [
        (x - 6, y - 20), (x + 6, y - 20), (x, y - 30)
    ])
    # orb
    orb_col = (orb_c[0], orb_c[1], min(255, orb_c[2] - pulse))
    pygame.draw.circle(surface, orb_col, (x + 10, y - 15), 4)


def draw_dark_knight(surface, x, y, facing: int = 1, frame: int = 0):
    """Boss enemy — larger and more detailed."""
    armor  = (30, 30, 50)
    trim   = (100, 60, 180)
    eye_c  = (255, 50, 255)
    cape_c = (80, 0, 100)
    sword_c = (160, 120, 220)
    pulse = int(abs(math.sin(frame * 0.04)) * 30)

    def r(rx, ry, rw, rh, color):
        pygame.draw.rect(surface, color,
                         (x + rx * facing if facing == 1 else x - rx - rw,
                          y + ry, rw, rh))

    # Legs
    r(-6, -14, 5, 14, armor)
    r(2,  -14, 5, 14, armor)
    # Cape
    r(-9, -30, 4, 22, cape_c)
    # Body
    r(-6, -30, 13, 16, armor)
    # Shoulder pads
    r(-9, -30, 4,  6, trim)
    r(6,  -30, 4,  6, trim)
    # Head
    r(-5, -38, 11, 9, armor)
    r(-3, -34, 7,  3, (0, 0, 0))   # visor
    pygame.draw.circle(surface, (min(255, eye_c[0]),
                                 min(255, eye_c[1] + pulse),
                                 min(255, eye_c[2])),
                       (x + facing * 2, y - 32), 2)
    # Great-sword
    sx = 7 * facing
    pygame.draw.rect(surface, sword_c, (x + sx, y - 36, 3 * facing, 24))
    pygame.draw.polygon(surface, (220, 200, 255), [
        (x + sx, y - 36),
        (x + sx + 3 * facing, y - 36),
        (x + sx + facing, y - 44)
    ])


def hp_color(pct: float):
    """Return a colour that goes green → yellow → red as HP drops."""
    if pct > 0.5:
        t = (pct - 0.5) * 2
        return (int(lerp(255, 55, t)), 200, 55)
    else:
        t = pct * 2
        return (220, int(lerp(55, 200, t)), 55)
