"""
Desktop Legends — Asset-based renderer (meta-driven).

Reads assets/meta.json produced by process_assets.py. Every sprite sheet is
described there (cell size, row roles, frame counts), so adding or
regenerating assets never requires touching this file.

Backgrounds and the ground strip tile with modulo wrap — the world scrolls
endlessly with no visible seam in either direction.

Falls back to procedural drawing if any asset is missing.
"""

import os
import sys
import json
import math
import pygame
from src.config import *
from src.utils  import clamp


def _find_assets_dir() -> str:
    if getattr(sys, 'frozen', False):
        contents = os.path.dirname(os.path.dirname(sys.executable))
        return os.path.join(contents, 'Resources', 'assets')
    return os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")


ASSETS = _find_assets_dir()

# Player animation → (row role, start frame, end frame|None, ticks/frame).
# The ronin sheet rows mix content (verified visually):
#   row0 'idle'  = 2 standing poses then a walk cycle
#   row1 'move'  = run        row2 'action' = roll/jump
#   row3 'special' = sword swing (+ smear)   row4 'death' = dash smears + hurt
PLAYER_ANIM_SPEC = {
    'idle':   ('idle',   0, None, 8),
    'run':    ('run',    0, None, 4),
    'jump':   ('jump',   0, None, 5),
    'attack': ('attack', 0, None, 3),
    'dash':   ('dash',   0, None, 3),
    'hurt':   ('hurt',   0, None, 5),
}

# Enemy NAME → sheet key in meta.json
ENEMY_SHEET = {
    'Karakasa':        'karakasa',
    'Oni Imp':         'oni_imp',
    'Karasu-Tengu':    'tengu',
    'Ghost Samurai':   'ghost',
    'Onmyoji':         'onmyoji',
    'Oni Lord':        'oni_lord',
    'Elite Oni':       'oni_imp',
}

# Enemy logical state → row role (with fallbacks if a sheet lacks a row)
STATE_ROLE = {
    'idle':   ['idle', 'move'],
    'walk':   ['move', 'idle'],
    'attack': ['action', 'move', 'idle'],
    'special':['special', 'action', 'idle'],
    'death':  ['death', 'idle'],
}

# FX sheet: (row, start frame, end frame) — verified against the artwork.
# row0/1 = slash sweeping into a starburst, row2/3 = blue spirit waves,
# row5 = long horizontal wind streak.
FX_KIND_SPEC = {
    'slash': (0, 0, 7),     # full sweep incl. impact follow-through
    'hit':   (1, 4, 7),     # starburst frames only
    'crit':  (1, 3, 7),
    'nova':  (2, 0, 7),
    'dash':  (5, 0, 4),     # wind streak
}

# Animation speed (game frames per animation frame)
ANIM_SPEED = 6


class AssetRenderer:
    def __init__(self):
        self.meta: dict = {}
        self._sheets: dict[str, pygame.Surface] = {}
        self._bg_far = self._bg_mid = self._bg_near = None
        self._ground: pygame.Surface | None = None
        self._cache: dict[str, pygame.Surface] = {}
        self._loaded = False

    # ── Loading ──────────────────────────────────────────────────────────────

    def load(self) -> bool:
        meta_path = os.path.join(ASSETS, "meta.json")
        if not os.path.exists(meta_path):
            return False
        try:
            with open(meta_path) as f:
                self.meta = json.load(f)
        except Exception:
            return False

        ok = True
        for key, info in self.meta.items():
            if key in ('bg', 'ground', 'ui_bars'):
                continue
            path = os.path.join(ASSETS, info['file'])
            try:
                self._sheets[key] = pygame.image.load(path).convert_alpha()
            except Exception:
                ok = False

        def _img(name):
            p = os.path.join(ASSETS, name)
            try:
                return pygame.image.load(p).convert_alpha()
            except Exception:
                return None

        if 'bg' in self.meta:
            self._bg_far  = _img(self.meta['bg']['far'])
            self._bg_mid  = _img(self.meta['bg']['mid'])
            self._bg_near = _img(self.meta['bg']['near'])
        if 'ground' in self.meta:
            self._ground = _img(self.meta['ground']['file'])

        self._loaded = ok and self._bg_far is not None
        return self._loaded

    # ── Frame extraction ─────────────────────────────────────────────────────

    def _frame(self, sheet_key: str, role: str, frame_idx: int,
               facing: int = 1) -> pygame.Surface | None:
        info = self.meta.get(sheet_key)
        sheet = self._sheets.get(sheet_key)
        if not info or sheet is None:
            return None
        row_info = info['rows'].get(role)
        if row_info is None:
            return None
        row, count = row_info
        if count <= 0:
            return None
        fi = frame_idx % count
        cw, ch = info['cell']
        key = f"{sheet_key}_{role}_{fi}_{facing}"
        if key in self._cache:
            return self._cache[key]
        rect = pygame.Rect(fi * cw, row * ch, cw, ch)
        if rect.right > sheet.get_width() or rect.bottom > sheet.get_height():
            return None
        surf = sheet.subsurface(rect).copy()
        if facing == -1:
            surf = pygame.transform.flip(surf, True, False)
        self._cache[key] = surf
        return surf

    def entity_frame(self, sheet_key: str, state: str, frame_idx: int,
                     facing: int = 1) -> pygame.Surface | None:
        """Resolve a logical state to a sheet row with fallbacks."""
        info = self.meta.get(sheet_key)
        if not info:
            return None
        for role in STATE_ROLE.get(state, [state]):
            if role in info['rows']:
                return self._frame(sheet_key, role, frame_idx, facing)
        return None

    def role_frames(self, sheet_key: str, state: str) -> int:
        """Frame count of the row a state resolves to (for death anims)."""
        info = self.meta.get(sheet_key)
        if not info:
            return 0
        for role in STATE_ROLE.get(state, [state]):
            if role in info['rows']:
                return info['rows'][role][1]
        return 0

    # ── FX frames ────────────────────────────────────────────────────────────

    def fx_frame(self, kind: str, frame_idx: int, facing: int = 1,
                 scale: float = 1.0) -> pygame.Surface | None:
        info = self.meta.get('fx')
        sheet = self._sheets.get('fx')
        if not info or sheet is None or kind not in FX_KIND_SPEC:
            return None
        row, f0, f1 = FX_KIND_SPEC[kind]
        by_row = {r: n for r, n in info['rows'].values()}
        n_row = by_row.get(row, 0)
        f1 = min(f1, n_row)
        n = f1 - f0
        if n <= 0 or frame_idx >= n:
            return None
        fi = f0 + frame_idx
        cw, ch = info['cell']
        key = f"fx_{kind}_{frame_idx}_{facing}_{scale}"
        if key in self._cache:
            return self._cache[key]
        rect = pygame.Rect(fi * cw, row * ch, cw, ch)
        if rect.right > sheet.get_width() or rect.bottom > sheet.get_height():
            return None
        surf = sheet.subsurface(rect).copy()
        if facing == -1:
            surf = pygame.transform.flip(surf, True, False)
        if scale != 1.0:
            surf = pygame.transform.smoothscale(
                surf, (int(cw * scale), int(ch * scale)))
        self._cache[key] = surf
        return surf

    def fx_count(self, kind: str) -> int:
        info = self.meta.get('fx')
        if not info or kind not in FX_KIND_SPEC:
            return 0
        row, f0, f1 = FX_KIND_SPEC[kind]
        by_row = {r: n for r, n in info['rows'].values()}
        return max(0, min(f1, by_row.get(row, 0)) - f0)

    # ── UI bars ──────────────────────────────────────────────────────────────

    def ui_bar(self, name: str, w: int, h: int) -> pygame.Surface | None:
        """Scaled bar artwork ('hp_frame', 'hp_fill', 'mana_frame',
        'mana_fill', 'xp_frame', 'boss_frame')."""
        bars = self.meta.get('ui_bars')
        if not bars or name not in bars:
            return None
        key = f"uibar_{name}_{w}x{h}"
        if key in self._cache:
            return self._cache[key]
        path = os.path.join(ASSETS, bars[name])
        try:
            img = pygame.image.load(path).convert_alpha()
        except Exception:
            return None
        surf = pygame.transform.smoothscale(img, (w, h))
        self._cache[key] = surf
        return surf

    # ── Background (endless modulo tiling) ───────────────────────────────────

    @staticmethod
    def _tile_layer(surface, layer, offset: float, y: int):
        """Blit a layer repeatedly so it covers the screen at any offset."""
        w = layer.get_width()
        x = -int(offset) % w - w
        while x < SCREEN_WIDTH:
            surface.blit(layer, (x, y))
            x += w

    def draw_background(self, surface: pygame.Surface, cam_x: float):
        from src.utils import draw_gradient_rect
        draw_gradient_rect(surface, (0, GAME_Y, SCREEN_WIDTH, GAME_HEIGHT),
                           BG_SKY_TOP, BG_SKY_BOT)
        if self._bg_far is None:
            return
        # far: full-height sky panorama
        self._tile_layer(surface, self._bg_far, cam_x * 0.12, GAME_Y)
        # mid / near: anchored to the ground line, faded tops
        if self._bg_mid:
            y = GROUND_Y - self._bg_mid.get_height()
            self._tile_layer(surface, self._bg_mid, cam_x * 0.35, y)
        if self._bg_near:
            y = GROUND_Y - self._bg_near.get_height()
            self._tile_layer(surface, self._bg_near, cam_x * 0.65, y)

    def draw_ground(self, surface: pygame.Surface, cam_x: float):
        if self._ground is not None:
            self._tile_layer(surface, self._ground, cam_x, GROUND_Y)
        else:
            pygame.draw.rect(surface, BG_GROUND_TOP,
                             (0, GROUND_Y, SCREEN_WIDTH, 2))
            pygame.draw.rect(surface, BG_GROUND_BOT,
                             (0, GROUND_Y + 2, SCREEN_WIDTH,
                              SCREEN_HEIGHT - GROUND_Y - 2))

    # ── HUD frame (procedural) ───────────────────────────────────────────────

    def draw_hud_frame(self, surface: pygame.Surface):
        pygame.draw.rect(surface, UI_BG, (0, 0, SCREEN_WIDTH, UI_HEIGHT))
        pygame.draw.line(surface, UI_BORDER,
                         (0, UI_HEIGHT - 1), (SCREEN_WIDTH, UI_HEIGHT - 1), 1)

    # ── Player ───────────────────────────────────────────────────────────────

    def _ground_shadow(self, surface, cx: int, gy: int, w: int):
        """Soft contact shadow ellipse — grounds the sprite and lifts it off
        the busy background."""
        sw = max(12, int(w * 0.62))
        sh = max(5, sw // 4)
        key = f"shadow_{sw}"
        sh_surf = self._cache.get(key)
        if sh_surf is None:
            sh_surf = pygame.Surface((sw, sh), pygame.SRCALPHA)
            pygame.draw.ellipse(sh_surf, (0, 0, 0, 110), (0, 0, sw, sh))
            self._cache[key] = sh_surf
        surface.blit(sh_surf, (cx - sw // 2, gy - sh // 2))

    def _outlined(self, surf: pygame.Surface, cache_key: str):
        """Return the sprite with a thin dark rim so it reads against any
        background. Cached because it's pure pixel work."""
        ck = f"ol_{cache_key}"
        out = self._cache.get(ck)
        if out is not None:
            return out
        w, h = surf.get_size()
        out = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
        # silhouette in near-black, blitted in 8 directions
        mask = pygame.mask.from_surface(surf, 40)
        sil = mask.to_surface(setcolor=(8, 6, 14, 230), unsetcolor=(0, 0, 0, 0))
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2),
                       (-2, -2), (2, -2), (-2, 2), (2, 2)):
            out.blit(sil, (2 + dx, 2 + dy))
        out.blit(surf, (2, 2))
        self._cache[ck] = out
        return out

    def draw_player(self, surface: pygame.Surface, player, cam_x: int):
        sx = int(player.x) - cam_x
        sy = int(player.y)
        if sx < -200 or sx > SCREEN_WIDTH + 200:
            return
        if player.invinc_timer > 0 and (player.invinc_timer // 4) % 2 == 0:
            return

        if player.hp <= 0:
            anim = 'hurt'
        elif player.dashing:
            anim = 'dash'
        elif player.attacking:
            anim = 'attack'
        elif not player.on_ground:
            anim = 'jump'
        elif abs(player.vx) > 0.2:
            anim = 'run'
        else:
            anim = 'idle'

        role, f0, f1, speed = PLAYER_ANIM_SPEC.get(anim,
                                                   ('idle', 0, None, 8))
        row_info = self.meta.get('ronin', {}).get('rows', {}).get(role)
        if row_info:
            n_row = row_info[1]
            end = n_row if f1 is None else min(f1, n_row)
            count = max(1, end - f0)
            fi = f0 + (player.frame // speed) % count
        else:
            fi = 0
        surf = self._frame('ronin', role, fi, player.facing)

        if surf is None:
            from src.utils import draw_knight
            draw_knight(surface, sx, sy, player.facing,
                        attacking=player.attacking, dashing=player.dashing)
            return

        cw, ch = self.meta['ronin']['cell']
        # contact shadow on the ground line (skip while airborne)
        if player.on_ground and not player.dashing:
            self._ground_shadow(surface, sx, sy - 2, int(cw * 0.5))
        surf = self._outlined(surf, f"ronin_{role}_{fi}_{player.facing}")
        cw, ch = surf.get_size()
        blit_x = sx - cw // 2
        blit_y = sy - ch
        if player.dashing:
            surf = surf.copy()
            surf.set_alpha(170)
        if player.hit_flash.active:
            # RGB_ADD leaves alpha untouched — only sprite pixels brighten
            flash = surf.copy()
            a = player.hit_flash.alpha
            flash.fill((a, a, a), special_flags=pygame.BLEND_RGB_ADD)
            surface.blit(flash, (blit_x, blit_y))
        else:
            surface.blit(surf, (blit_x, blit_y))

    # ── Enemies ──────────────────────────────────────────────────────────────

    def draw_enemy(self, surface: pygame.Surface, enemy, cam_x: int):
        sx = int(enemy.x) - cam_x
        sy = int(enemy.y)
        if sx < -250 or sx > SCREEN_WIDTH + 250:
            return

        sheet_key = ENEMY_SHEET.get(enemy.NAME)
        if sheet_key is None or sheet_key not in self.meta:
            enemy._draw_sprite(surface, sx, sy)
            enemy._draw_hp_bar(surface, sx, sy)
            return

        # Logical state
        if not enemy.alive:
            state = 'death'
            total = max(1, getattr(enemy, 'DEATH_FRAMES', 40))
            n = max(1, self.role_frames(sheet_key, 'death'))
            elapsed = total - enemy.death_timer
            fi = min(n - 1, elapsed * n // total)
        elif getattr(enemy, 'attack_anim', 0) > 0:
            state = 'attack'
            n = max(1, self.role_frames(sheet_key, 'attack'))
            total = max(1, getattr(enemy, 'ATTACK_ANIM_LEN', 20))
            elapsed = total - enemy.attack_anim
            fi = min(n - 1, elapsed * n // total)
        elif getattr(enemy, '_charging', False):
            state = 'special'
            fi = enemy.frame // ANIM_SPEED
        elif abs(getattr(enemy, 'vx', 0)) > 0.3 or enemy.IS_FLYING:
            state = 'walk'
            fi = enemy.frame // ANIM_SPEED
        else:
            state = 'idle'
            fi = enemy.frame // ANIM_SPEED

        surf = self.entity_frame(sheet_key, state, fi, enemy.facing)
        if surf is None:
            enemy._draw_sprite(surface, sx, sy)
            enemy._draw_hp_bar(surface, sx, sy)
            return

        cw, ch = self.meta[sheet_key]['cell']
        scale = getattr(enemy, 'SPRITE_SCALE', 1.0)
        if scale != 1.0:
            key = f"sc_{sheet_key}_{state}_{fi}_{enemy.facing}_{scale}"
            if key in self._cache:
                surf = self._cache[key]
            else:
                surf = pygame.transform.scale(
                    surf, (int(cw * scale), int(ch * scale)))
                self._cache[key] = surf
            cw, ch = surf.get_size()

        # thin dark rim so the sprite reads against the dimmed background
        ol_key = f"{sheet_key}_{state}_{fi}_{enemy.facing}_{scale}"
        surf = self._outlined(surf, ol_key)
        cw, ch = surf.get_size()
        bx = sx - cw // 2
        by = sy - ch

        if not enemy.alive:
            s2 = surf.copy()
            total = max(1, getattr(enemy, 'DEATH_FRAMES', 40))
            s2.set_alpha(int(255 * enemy.death_timer / total))
            surface.blit(s2, (bx, by))
            return

        # contact shadow grounds the enemy (flyers cast a fainter one lower)
        if not enemy.IS_FLYING:
            self._ground_shadow(surface, sx, sy - 2, int(cw * 0.55))

        if enemy.hit_flash.active:
            flash = surf.copy()
            a = enemy.hit_flash.alpha
            flash.fill((a, a, a), special_flags=pygame.BLEND_RGB_ADD)
            surface.blit(flash, (bx, by))
        else:
            surface.blit(surf, (bx, by))

        # HP bar above sprite (only when damaged)
        if enemy.hp < enemy.max_hp:
            self._draw_enemy_hpbar(surface, sx, by - 8, enemy.hp_pct(),
                                   min(cw, 90), enemy.IS_BOSS)

    @staticmethod
    def _draw_enemy_hpbar(surface, sx, sy, pct, width, is_boss):
        bw = width
        bx = sx - bw // 2
        col = (220, 60, 60) if not is_boss else (255, 120, 40)
        pygame.draw.rect(surface, (40, 15, 15), (bx, sy, bw, 4))
        fw = max(0, int(bw * pct))
        if fw > 0:
            pygame.draw.rect(surface, col, (bx, sy, fw, 4))
        pygame.draw.rect(surface, (15, 8, 8), (bx, sy, bw, 4), 1)


# ── Module-level singleton ────────────────────────────────────────────────────
renderer = AssetRenderer()


def init():
    ok = renderer.load()
    print("[Renderer] Assets loaded." if ok
          else "[Renderer] Assets missing — procedural fallbacks.")
    return ok
