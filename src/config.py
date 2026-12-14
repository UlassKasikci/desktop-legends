"""
Desktop Legends — central configuration.
All magic numbers live here so every other module imports from config.
"""

import os
import sys
import platform

# ── Platform detection ───────────────────────────────────────────────────────
PLATFORM = platform.system()   # 'Windows' | 'Darwin' | 'Linux'
IS_WINDOWS = PLATFORM == 'Windows'
IS_MAC     = PLATFORM == 'Darwin'

# ── Window ───────────────────────────────────────────────────────────────────
SCREEN_WIDTH  = 1920
SCREEN_HEIGHT = 600
FPS           = 60
TITLE         = "Desktop Legends"

# ── Layout ───────────────────────────────────────────────────────────────────
UI_HEIGHT   = 48            # top HUD strip
GAME_Y      = UI_HEIGHT     # game area starts below HUD
GAME_HEIGHT = SCREEN_HEIGHT - UI_HEIGHT   # 552 px
GROUND_Y    = SCREEN_HEIGHT - 52          # foot-level of the ground surface

# ── Physics ──────────────────────────────────────────────────────────────────
GRAVITY       = 0.55
JUMP_POWER    = -14.0
MAX_FALL      = 18.0
WORLD_WIDTH   = 24000       # effectively endless — bg/ground tile seamlessly

# ── Player base stats ────────────────────────────────────────────────────────
P_W            = 44         # hitbox matches the ~120px ronin sprite
P_H            = 110
P_SPEED        = 5.5
P_HP           = 120
P_MANA         = 80
P_ATK          = 18
P_DEF          = 5
P_CRIT         = 0.10       # 10 %
P_CRIT_MULT    = 2.0
P_ATK_CD       = 38
P_ATK_RANGE    = 120
P_ATK_DUR      = 15
P_DASH_DIST    = 200
P_DASH_DUR     = 12
P_DASH_CD      = 88
P_SKILL_RADIUS = 220
P_SKILL_MULT   = 2.5
P_SKILL_MANA   = 25
P_SKILL_CD     = 200
P_INVINC_DUR   = 55
POTION_HEAL    = 45
POTION_START   = 3

# ── XP table (cumulative XP required to reach each level) ───────────────────
XP_TABLE  = [0, 100, 240, 430, 670, 970, 1340, 1790, 2330, 2970, 3720]
MAX_LEVEL = 10

# ── Wave system ──────────────────────────────────────────────────────────────
WAVE_BASE      = 3
WAVE_SCALE     = 0.5
MINI_BOSS_INT  = 5
BOSS_INT       = 10
PAUSE_FRAMES   = 210
WAVE_GOLD_BASE = 28

# ── Enemy spawn ──────────────────────────────────────────────────────────────
SPAWN_MARGIN = 120

# ── Colours ──────────────────────────────────────────────────────────────────
BLACK       = (0,   0,   0  )
WHITE       = (255, 255, 255)
RED         = (210,  55,  55)
GREEN       = ( 55, 200,  55)
BLUE        = ( 55, 100, 210)
YELLOW      = (255, 215,   0)
ORANGE      = (255, 135,   0)
PURPLE      = (155,  55, 215)
CYAN        = ( 55, 215, 215)
PINK        = (215, 100, 155)
GRAY        = (120, 120, 120)
DARK_GRAY   = ( 55,  55,  55)
LIGHT_GRAY  = (185, 185, 185)
GOLD_COL    = (255, 195,   0)
DARK_PURPLE = ( 80,  20, 100)
LIME        = (160, 240,  60)

RARITY_COLORS = {
    'Common':    (180, 180, 180),
    'Rare':      ( 55, 115, 255),
    'Epic':      (175,  55, 255),
    'Legendary': (255, 155,   0),
}

RARITY_WEIGHTS = {
    'Common': 60, 'Rare': 25, 'Epic': 12, 'Legendary': 3
}

# ── Background / UI palette (sunset / feudal Japan) ─────────────────────────
BG_SKY_TOP    = ( 60,  16,  40)
BG_SKY_BOT    = (160,  55,  30)
BG_GROUND_TOP = ( 70,  52,  40)
BG_GROUND_BOT = ( 30,  22,  16)
UI_BG         = ( 8,   8,  22)
UI_BORDER     = (42,  42,  85)

BAR_HP_FG    = (210,  55,  55)
BAR_HP_BG    = ( 70,  20,  20)
BAR_MANA_FG  = ( 55, 100, 210)
BAR_MANA_BG  = ( 20,  30,  70)
BAR_XP_FG    = ( 55, 200, 100)
BAR_XP_BG    = ( 20,  60,  35)

PLATFORM_COL = ( 60,  44,  28)
PLATFORM_TOP = ( 88,  66,  44)

# ── Item slots ───────────────────────────────────────────────────────────────
ITEM_SLOTS = ['Sword', 'Armor', 'Boots', 'Ring', 'Amulet']

# ── Save file path ────────────────────────────────────────────────────────────
SAVE_PATH = os.path.join(os.path.expanduser("~"), ".desktop_legends.json")

def _assets_dir() -> str:
    if getattr(sys, 'frozen', False):
        contents = os.path.dirname(os.path.dirname(sys.executable))
        return os.path.join(contents, 'Resources', 'assets')
    return os.path.join(os.path.dirname(__file__), '..', 'assets')
