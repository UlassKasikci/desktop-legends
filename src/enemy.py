"""
Desktop Legends — enemy types (Japanese mythology roster).

Each enemy has: stats, AI (telegraphed melee or ranged patterns),
take_damage, death animation timing, and loot info.
Hitboxes are sized to match the 80–190 px sprites.
"""

import math
import random
import pygame
from src.config import *
from src.utils import (clamp, draw_slime, draw_goblin, draw_bat,
                       draw_skeleton, draw_mage_enemy, draw_dark_knight)
from src.effects import HitFlash
import src.audio as audio


# ── Base class ────────────────────────────────────────────────────────────────

class Enemy:
    WIDTH  = 36
    HEIGHT = 70
    SPEED  = 1.4
    HP     = 30
    ATK    = 8
    DEF    = 0
    XP     = 15
    GOLD_DROP = 8
    ATK_RANGE  = 55
    ATK_CD     = 80
    KNOCKBACK  = 2.5
    IS_FLYING  = False
    IS_BOSS    = False
    NAME       = "Enemy"
    COLOR      = RED
    SPRITE_SCALE = 1.0

    # Telegraphed attack: wind-up frames before the hit lands, total anim length
    ATTACK_ANIM_LEN = 22
    ATTACK_HIT_AT   = 10        # damage frame (anim frames elapsed)
    DEATH_FRAMES    = 40        # death animation length

    def __init__(self, x: float, wave: int = 1):
        scale = 1 + (wave - 1) * 0.12
        self.x   = float(x)
        self.y   = float(GROUND_Y)
        self.vx  = 0.0
        self.vy  = 0.0
        self.facing    = 1
        self.on_ground = True
        self.frame     = 0
        self.atk_timer = random.randint(0, self.ATK_CD)
        self.attack_anim = 0          # >0 while playing the attack animation
        self._hit_done   = False      # damage applied for current swing
        self.hp        = int(self.HP  * scale)
        self.max_hp    = self.hp
        self.atk       = int(self.ATK * scale)
        self.defense   = int(self.DEF * scale)
        self.xp_value  = int(self.XP  * scale)
        self.gold_value= int(self.GOLD_DROP * scale)
        self.alive     = True
        self.death_timer = 0
        self.hit_flash = HitFlash(duration=5)
        self._knockback_vx = 0.0
        self._knocked_timer = 0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(
            int(self.x) - self.WIDTH  // 2,
            int(self.y) - self.HEIGHT,
            self.WIDTH, self.HEIGHT
        )

    def hp_pct(self) -> float:
        return self.hp / self.max_hp if self.max_hp > 0 else 0

    def take_damage(self, amount: int, knockback: float = 0,
                    is_crit: bool = False):
        reduced = max(1, amount - self.defense // 2)
        self.hp = max(0, self.hp - reduced)
        self._knockback_vx  = knockback
        self._knocked_timer = 8
        self.hit_flash.trigger()
        if self.hp <= 0:
            self.alive = False
            self.death_timer = self.DEATH_FRAMES
        audio.play('enemy_hit')

    def update(self, player_x: float, player_y: float):
        self.frame += 1
        self.hit_flash.update()

        if self.attack_anim > 0:
            self.attack_anim -= 1
            self.vx = 0.0          # rooted while swinging
        elif self._knocked_timer > 0:
            self._knocked_timer -= 1
            self.x += self._knockback_vx
            self._knockback_vx *= 0.7
        else:
            self._ai(player_x, player_y)

        self._physics()
        self._clamp_world()

    def _ai(self, px: float, py: float):
        dx = px - self.x
        dist = abs(dx)
        self.facing = 1 if dx > 0 else -1

        if dist > self.ATK_RANGE + 8:
            self.vx = self.facing * self.SPEED
        else:
            self.vx = 0.0
            self._try_attack(px, py)

    def _try_attack(self, px: float, py: float):
        if self.atk_timer > 0:
            self.atk_timer -= 1
            return
        self.atk_timer = self.ATK_CD
        self.attack_anim = self.ATTACK_ANIM_LEN
        self._hit_done = False

    def attack_hits_player(self, player_rect: pygame.Rect) -> int:
        """Damage lands mid-swing (telegraphed), once per swing."""
        if self.attack_anim <= 0 or self._hit_done:
            return 0
        elapsed = self.ATTACK_ANIM_LEN - self.attack_anim
        if elapsed != self.ATTACK_HIT_AT:
            return 0
        self._hit_done = True
        reach = self.ATK_RANGE + 12
        atk_rect = pygame.Rect(
            int(self.x) if self.facing == 1 else int(self.x) - reach,
            int(self.y) - self.HEIGHT, reach, self.HEIGHT)
        if atk_rect.colliderect(player_rect):
            return self.atk
        return 0

    def _physics(self):
        if not self.IS_FLYING:
            self.vy += GRAVITY
            self.vy  = min(self.vy, MAX_FALL)
            self.y  += self.vy
            if self.y >= GROUND_Y:
                self.y = float(GROUND_Y)
                self.vy = 0.0
                self.on_ground = True
            else:
                self.on_ground = False
        else:
            target_y = GROUND_Y - self.HEIGHT - 40
            self.y = lerp_val(self.y,
                              target_y + math.sin(self.frame * 0.06) * 14, 0.08)
        self.x += self.vx

    def _clamp_world(self):
        half = self.WIDTH // 2
        self.x = clamp(self.x, half, WORLD_WIDTH - half)

    def draw(self, surface: pygame.Surface, cam_x: int):
        sx = int(self.x) - cam_x
        sy = int(self.y)
        self._draw_sprite(surface, sx, sy)
        self._draw_hp_bar(surface, sx, sy)

    def _draw_sprite(self, surface, sx, sy):
        pygame.draw.rect(surface, self.COLOR,
                         (sx - self.WIDTH // 2, sy - self.HEIGHT,
                          self.WIDTH, self.HEIGHT))

    def _draw_hp_bar(self, surface, sx, sy):
        pct = self.hp_pct()
        bw  = self.WIDTH + 6
        bx  = sx - bw // 2
        by  = sy - self.HEIGHT - 6
        pygame.draw.rect(surface, (60, 20, 20), (bx, by, bw, 4))
        pygame.draw.rect(surface, (200, 60, 60), (bx, by, int(bw * pct), 4))


def lerp_val(a, b, t):
    return a + (b - a) * t


# ── Concrete enemy types ──────────────────────────────────────────────────────

class Karakasa(Enemy):
    """Hopping haunted-umbrella yokai — weak, bouncy melee."""
    WIDTH = 40; HEIGHT = 78; SPEED = 1.1; HP = 25; ATK = 6
    DEF = 0; XP = 12; GOLD_DROP = 5; ATK_RANGE = 50; ATK_CD = 70
    NAME = "Karakasa"; COLOR = (170, 60, 50)
    _HOP_VY = -7.5

    def _ai(self, px, py):
        super()._ai(px, py)
        # hop while moving (it has one leg!)
        if abs(self.vx) > 0.1 and self.on_ground and random.random() < 0.05:
            self.vy = self._HOP_VY

    def _draw_sprite(self, surface, sx, sy):
        draw_slime(surface, sx, sy, self.hp_pct())


class OniImp(Enemy):
    """Fast club-swinging imp."""
    WIDTH = 44; HEIGHT = 92; SPEED = 2.1; HP = 35; ATK = 10
    DEF = 1; XP = 18; GOLD_DROP = 8; ATK_RANGE = 60; ATK_CD = 65
    NAME = "Oni Imp"; COLOR = (190, 50, 40)

    def _draw_sprite(self, surface, sx, sy):
        draw_goblin(surface, sx, sy, self.facing)


class KarasuTengu(Enemy):
    """Flying crow demon — circles then dives."""
    WIDTH = 60; HEIGHT = 50; SPEED = 2.4; HP = 20; ATK = 8
    DEF = 0; XP = 15; GOLD_DROP = 6; ATK_RANGE = 55; ATK_CD = 70
    IS_FLYING = True; NAME = "Karasu-Tengu"; COLOR = (60, 40, 90)

    def _ai(self, px, py):
        dx = px - self.x
        dy = (py - self.HEIGHT) - self.y
        dist = math.hypot(dx, dy)
        self.facing = 1 if dx > 0 else -1
        if dist > self.ATK_RANGE + 14:
            spd = self.SPEED
            self.x += (dx / dist) * spd
            self.y += (dy / dist) * spd * 0.45
        else:
            self._try_attack(px, py)

    def _draw_sprite(self, surface, sx, sy):
        draw_bat(surface, sx, sy, self.frame)


class GhostSamurai(Enemy):
    """Spectral warrior with a long naginata — slow but heavy hits."""
    WIDTH = 46; HEIGHT = 104; SPEED = 1.5; HP = 50; ATK = 12
    DEF = 3; XP = 25; GOLD_DROP = 12; ATK_RANGE = 80; ATK_CD = 75
    NAME = "Ghost Samurai"; COLOR = (140, 190, 210)
    ATTACK_ANIM_LEN = 26
    ATTACK_HIT_AT   = 13

    def _draw_sprite(self, surface, sx, sy):
        draw_skeleton(surface, sx, sy, self.facing)


class Onmyoji(Enemy):
    """Ranged caster — keeps far away and fires homing-ish talismans."""
    WIDTH = 44; HEIGHT = 104; SPEED = 1.2; HP = 40; ATK = 16
    DEF = 1; XP = 30; GOLD_DROP = 14; ATK_RANGE = 520; ATK_CD = 110
    NAME = "Onmyoji"; COLOR = (150, 120, 200)
    _PREF_DIST = 400
    ATTACK_ANIM_LEN = 24
    ATTACK_HIT_AT   = 999       # never melee — damage comes from projectiles

    def __init__(self, x, wave=1):
        super().__init__(x, wave)
        self.projectiles: list[dict] = []

    def _ai(self, px, py):
        dx = px - self.x
        dist = abs(dx)
        self.facing = 1 if dx > 0 else -1

        if dist < self._PREF_DIST - 60:
            self.vx = -self.facing * self.SPEED       # retreat
        elif dist > self._PREF_DIST + 80:
            self.vx = self.facing * self.SPEED * 0.6  # close in a little
        else:
            self.vx = 0.0
            self._try_attack(px, py)

    def _try_attack(self, px, py):
        if self.atk_timer > 0:
            self.atk_timer -= 1
            return
        self.atk_timer = self.ATK_CD
        self.attack_anim = self.ATTACK_ANIM_LEN
        self._hit_done = True
        # fire a talisman at the player's chest
        spd = 6.5
        dx  = px - self.x
        dy  = (py - 50) - (self.y - self.HEIGHT * 0.6)
        dist = math.hypot(dx, dy) or 1
        self.projectiles.append({
            'x': self.x + self.facing * 30,
            'y': self.y - self.HEIGHT * 0.6,
            'vx': (dx / dist) * spd, 'vy': (dy / dist) * spd,
            'life': 160, 'spin': 0.0,
        })

    def update_projectiles(self, player_rect: pygame.Rect) -> int:
        damage = 0
        alive_projs = []
        for p in self.projectiles:
            p['x'] += p['vx']
            p['y'] += p['vy']
            p['life'] -= 1
            p['spin'] += 0.25
            hit_rect = pygame.Rect(int(p['x']) - 9, int(p['y']) - 9, 18, 18)
            if hit_rect.colliderect(player_rect):
                damage += self.atk
            elif p['life'] > 0 and GAME_Y < p['y'] < SCREEN_HEIGHT:
                alive_projs.append(p)
        self.projectiles = alive_projs
        return damage

    def draw(self, surface, cam_x):
        super().draw(surface, cam_x)
        self.draw_projectiles(surface, cam_x)

    def draw_projectiles(self, surface, cam_x):
        for p in self.projectiles:
            sx = int(p['x']) - cam_x
            sy = int(p['y'])
            if sx < -30 or sx > SCREEN_WIDTH + 30:
                continue
            # glowing violet talisman: outer aura + spinning paper slip
            pygame.draw.circle(surface, (120, 60, 200), (sx, sy), 10, 2)
            ang = p['spin']
            w, h = 7, 11
            pts = []
            for cx, cy in [(-w, -h), (w, -h), (w, h), (-w, h)]:
                rx = cx * math.cos(ang) - cy * math.sin(ang)
                ry = cx * math.sin(ang) + cy * math.cos(ang)
                pts.append((sx + rx, sy + ry))
            pygame.draw.polygon(surface, (235, 230, 245), pts)
            pygame.draw.circle(surface, (180, 120, 255), (sx, sy), 4)

    def _draw_sprite(self, surface, sx, sy):
        draw_mage_enemy(surface, sx, sy, self.frame)


class OniLord(Enemy):
    """Boss — huge oni with a charge attack and a roar shockwave."""
    WIDTH = 86; HEIGHT = 175; SPEED = 1.1; HP = 450; ATK = 22
    DEF = 8; XP = 200; GOLD_DROP = 80; ATK_RANGE = 110; ATK_CD = 60
    IS_BOSS = True; NAME = "Oni Lord"; COLOR = (140, 40, 40)
    ATTACK_ANIM_LEN = 30
    ATTACK_HIT_AT   = 16
    DEATH_FRAMES    = 60

    def __init__(self, x, wave=1):
        super().__init__(x, wave)
        self._charge_cd    = 0
        self._charging     = False
        self._charge_timer = 0
        self._charge_vx    = 0.0

    def _ai(self, px, py):
        dx = px - self.x
        dist = abs(dx)
        self.facing = 1 if dx > 0 else -1

        if self._charging:
            self._charge_timer -= 1
            self.x += self._charge_vx
            if self._charge_timer <= 0:
                self._charging = False
                self.vx = 0.0
            return

        if self._charge_cd > 0:
            self._charge_cd -= 1

        if dist > 320 and self._charge_cd == 0:
            self._charging     = True
            self._charge_timer = 26
            self._charge_vx    = self.facing * 7.0
            self._charge_cd    = 170
        elif dist > self.ATK_RANGE + 12:
            self.vx = self.facing * self.SPEED
        else:
            self.vx = 0.0
            self._try_attack(px, py)

    def _draw_sprite(self, surface, sx, sy):
        draw_dark_knight(surface, sx, sy, self.facing, self.frame)


class EliteOni(Enemy):
    """Mini-boss — an oversized Oni Imp."""
    WIDTH = 56; HEIGHT = 118; SPEED = 1.8; HP = 180; ATK = 18
    DEF = 5; XP = 80; GOLD_DROP = 35; ATK_RANGE = 75; ATK_CD = 58
    IS_BOSS = True; NAME = "Elite Oni"; COLOR = (220, 70, 40)
    SPRITE_SCALE = 1.3
    ATTACK_ANIM_LEN = 24
    ATTACK_HIT_AT   = 12

    def _draw_sprite(self, surface, sx, sy):
        draw_goblin(surface, sx, sy, self.facing)
        pts = [
            (sx - 10, sy - self.HEIGHT - 2),
            (sx - 5,  sy - self.HEIGHT - 8),
            (sx,      sy - self.HEIGHT - 2),
            (sx + 5,  sy - self.HEIGHT - 8),
            (sx + 10, sy - self.HEIGHT - 2),
        ]
        pygame.draw.lines(surface, GOLD_COL, False, pts, 2)


# Backwards-compatible aliases (save files / older imports)
Slime      = Karakasa
Goblin     = OniImp
Bat        = KarasuTengu
Skeleton   = GhostSamurai
MageEnemy  = Onmyoji
DarkKnight = OniLord
MiniBoss   = EliteOni


# ── Wave composition factory ──────────────────────────────────────────────────

_WAVE_POOL = {
    1: [Karakasa],
    2: [Karakasa, OniImp],
    3: [OniImp, KarasuTengu],
    4: [GhostSamurai, OniImp, KarasuTengu],
    5: [GhostSamurai, Onmyoji, KarasuTengu],
    6: [Onmyoji, GhostSamurai],
    7: [Onmyoji, GhostSamurai, OniImp],
}

def enemy_pool_for_wave(wave: int) -> list:
    key = min(wave, max(_WAVE_POOL.keys()))
    return _WAVE_POOL[key]


def spawn_wave(wave: int, cam_x: int) -> list:
    """Return a list of Enemy instances for the given wave."""
    enemies = []

    if wave % BOSS_INT == 0:
        boss_x = cam_x + SCREEN_WIDTH + SPAWN_MARGIN
        enemies.append(OniLord(boss_x, wave))
        audio.play('boss_alert')
        return enemies

    if wave % MINI_BOSS_INT == 0:
        boss_x = cam_x + SCREEN_WIDTH + SPAWN_MARGIN
        enemies.append(EliteOni(boss_x, wave))
        n = max(1, int(WAVE_BASE + (wave - 1) * WAVE_SCALE) - 1)
    else:
        n = int(WAVE_BASE + (wave - 1) * WAVE_SCALE)

    pool = enemy_pool_for_wave(wave)
    for i in range(n):
        cls = random.choice(pool)
        if i % 2 == 0:
            ex = cam_x + SCREEN_WIDTH + SPAWN_MARGIN + i * 60
        else:
            ex = cam_x - SPAWN_MARGIN - i * 60
        enemies.append(cls(ex, wave))

    return enemies
