"""
Desktop Legends — Player character (Knight class).
"""

import pygame
import math
from src.config import *
from src.utils import clamp, draw_knight
from src.combat import Hitbox, SkillHitbox, calc_damage
from src.effects import HitFlash
import src.audio as audio


class Player:
    def __init__(self, upgrades, inventory):
        self.upgrades  = upgrades
        self.inventory = inventory

        # Position (world coords, feet at ground level)
        self.x = float(WORLD_WIDTH // 2)
        self.y = float(GROUND_Y)

        self.vx = 0.0
        self.vy = 0.0
        self.frame = 0   # global frame counter for animation

        self.on_ground = False
        self.facing    = 1    # 1=right, -1=left

        # ── Level / XP / Gold ──────────────────────────────────────────────
        self.level = 1
        self.xp    = 0
        self.gold  = 0

        # ── Potions ────────────────────────────────────────────────────────
        self.potions     = POTION_START
        self.max_potions = POTION_START

        # ── Combat cooldowns ───────────────────────────────────────────────
        self.atk_cooldown   = 0
        self.dash_cooldown  = 0
        self.skill_cooldown = 0
        self.invinc_timer   = 0

        # Active hitboxes this frame
        self.hitboxes:  list[Hitbox]      = []
        self.skill_box: SkillHitbox | None = None

        # Dash state
        self.dashing     = False
        self.dash_timer  = 0
        self.dash_dir    = 1
        self.dash_vx     = 0.0

        # Attack animation
        self.attacking       = False
        self.attack_anim_timer = 0

        self.hit_flash = HitFlash(duration=5)

        self._recalc_stats()

    # ── Stat calculation ───────────────────────────────────────────────────────

    def _recalc_stats(self):
        """Recompute derived stats from level + upgrades + equipment."""
        up  = self.upgrades
        inv_stats = self.inventory.total_stats()

        level_bonus = (self.level - 1) * 0.08   # 8% per level

        self.max_hp   = int((P_HP + up.total_bonus('max_hp') +
                             inv_stats.get('max_hp', 0)) * (1 + level_bonus))
        self.max_mana = int((P_MANA + up.total_bonus('max_mana') +
                             inv_stats.get('max_mana', 0)) * (1 + level_bonus * 0.5))

        self.base_attack  = (P_ATK + up.total_bonus('attack') +
                             inv_stats.get('attack', 0)) * (1 + level_bonus)
        self.base_defense = (P_DEF + up.total_bonus('defense') +
                             inv_stats.get('defense', 0)) * (1 + level_bonus * 0.5)

        self.crit_chance = clamp(P_CRIT + up.total_bonus('crit_chance') +
                                 inv_stats.get('crit_chance', 0), 0.0, 0.80)

        self.move_speed  = P_SPEED + inv_stats.get('move_speed', 0)

        cd_reduction = up.total_bonus('dash_cd_reduction')
        self.dash_cd_frames = max(30, P_DASH_CD - int(cd_reduction))

        self.max_potions = POTION_START + int(up.total_bonus('max_potions'))
        self.potions     = clamp(self.potions, 0, self.max_potions)

        # Init HP/Mana to max if not yet set
        if not hasattr(self, 'hp'):
            self.hp   = self.max_hp
            self.mana = self.max_mana

    def full_heal(self):
        self._recalc_stats()
        self.hp   = self.max_hp
        self.mana = self.max_mana

    # ── Rect ──────────────────────────────────────────────────────────────────

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x) - P_W // 2,
                           int(self.y) - P_H,
                           P_W, P_H)

    # ── Input handling ────────────────────────────────────────────────────────

    def handle_input(self, keys, effects):
        # ── Movement ──────────────────────────────────────────────────────────
        if not self.dashing:
            moving = False
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                self.vx    = -self.move_speed
                self.facing = -1
                moving = True
            elif keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                self.vx    = self.move_speed
                self.facing = 1
                moving = True
            else:
                self.vx = 0.0

        # ── Jump ──────────────────────────────────────────────────────────────
        if (keys[pygame.K_SPACE]) and self.on_ground:
            self.vy = JUMP_POWER
            self.on_ground = False
            audio.play('jump')

        # ── Attack ────────────────────────────────────────────────────────────
        if keys[pygame.K_j] and self.atk_cooldown == 0:
            self._do_attack(effects)

        # ── Dash ──────────────────────────────────────────────────────────────
        if keys[pygame.K_k] and self.dash_cooldown == 0 and not self.dashing:
            self._do_dash(effects)

        # ── Skill ─────────────────────────────────────────────────────────────
        if keys[pygame.K_l] and self.skill_cooldown == 0 and self.mana >= P_SKILL_MANA:
            self._do_skill(effects)

        # ── Potion ────────────────────────────────────────────────────────────
        # Potion handled in game.py on KEYDOWN event

    # ── Actions ───────────────────────────────────────────────────────────────

    def use_potion(self, effects):
        if self.potions > 0 and self.hp < self.max_hp:
            heal = min(POTION_HEAL, self.max_hp - self.hp)
            self.hp += heal
            self.potions -= 1
            effects.damage_number(int(self.x), int(self.y) - P_H - 5,
                                  heal, is_heal=True)
            audio.play('potion')

    def _do_attack(self, effects):
        dmg, is_crit = calc_damage(self.base_attack, 0,
                                   self.crit_chance, P_CRIT_MULT)
        # Build hit-box in front of player
        hx = int(self.x) + (P_ATK_RANGE // 2) * self.facing
        hy = int(self.y) - P_H // 2
        hbox = pygame.Rect(hx - 28, hy - 10, 56, 26)

        self.hitboxes.append(
            Hitbox(hbox, dmg, 3.5 * self.facing, self, P_ATK_DUR, is_crit)
        )
        cd_base = P_ATK_CD
        self.atk_cooldown   = int(cd_base)
        self.attacking       = True
        self.attack_anim_timer = P_ATK_DUR

        # The new ronin attack frames already contain a katana slash arc, so
        # we no longer overlay an FX slash here (avoids a doubled swoosh).
        audio.play('attack_crit' if is_crit else 'attack')

    def _do_dash(self, effects):
        self.dashing     = True
        self.dash_timer  = P_DASH_DUR
        self.dash_dir    = self.facing
        self.dash_vx     = self.facing * (P_DASH_DIST / P_DASH_DUR)
        self.dash_cooldown = self.dash_cd_frames
        effects.spawn_dash(self.x, self.y - P_H // 2, self.facing)
        audio.play('dash')

    def _do_skill(self, effects):
        dmg = int(self.base_attack * P_SKILL_MULT)
        self.skill_box = SkillHitbox(
            self.x, self.y - P_H // 2,
            P_SKILL_RADIUS, dmg, self, duration=8
        )
        self.mana          = max(0, self.mana - P_SKILL_MANA)
        self.skill_cooldown = P_SKILL_CD
        effects.spawn_skill(self.x, self.y - P_H // 2)
        effects.shake(3.5, 10)
        audio.play('skill')

    def take_damage(self, amount: int, knockback: float = 0, is_crit: bool = False):
        # Invincible during dash or iframe window
        if self.dashing or self.invinc_timer > 0:
            return

        reduced = max(1, int(amount - self.base_defense * 0.5))
        self.hp = max(0, self.hp - reduced)
        self.invinc_timer = P_INVINC_DUR
        self.vx  += knockback * 0.5
        self.hit_flash.trigger()
        audio.play('hit')

    # ── XP / Level ────────────────────────────────────────────────────────────

    def gain_xp(self, amount: int, effects) -> bool:
        """Returns True if levelled up."""
        if self.level >= MAX_LEVEL:
            return False
        self.xp += amount
        levelled = False
        while self.level < MAX_LEVEL and self.xp >= XP_TABLE[self.level]:
            self.xp   -= XP_TABLE[self.level]
            self.level += 1
            old_hp = self.hp
            self._recalc_stats()
            # Restore proportional HP on level-up + bonus
            self.hp   = min(self.max_hp, old_hp + 20)
            self.mana = self.max_mana
            effects.spawn_level_up(self.x, self.y - P_H)
            audio.play('level_up')
            levelled = True
        return levelled

    def xp_progress(self) -> float:
        """0-1 fraction toward next level."""
        if self.level >= MAX_LEVEL:
            return 1.0
        needed = XP_TABLE[self.level]
        return clamp(self.xp / needed, 0, 1) if needed > 0 else 1.0

    # ── Update ────────────────────────────────────────────────────────────────

    def update(self):
        self._tick_cooldowns()
        self._physics()
        self._tick_hitboxes()

    def _tick_cooldowns(self):
        self.frame += 1
        if self.atk_cooldown   > 0: self.atk_cooldown   -= 1
        if self.dash_cooldown  > 0: self.dash_cooldown  -= 1
        if self.skill_cooldown > 0: self.skill_cooldown -= 1
        if self.invinc_timer   > 0: self.invinc_timer   -= 1
        if self.attack_anim_timer > 0:
            self.attack_anim_timer -= 1
            self.attacking = self.attack_anim_timer > 0
        self.hit_flash.update()

    def _physics(self):
        if self.dashing:
            self.dash_timer -= 1
            self.x += self.dash_vx
            if self.dash_timer <= 0:
                self.dashing = False
                self.vx      = 0.0
        else:
            self.vy += GRAVITY
            self.vy  = min(self.vy, MAX_FALL)
            self.x  += self.vx
            self.y  += self.vy

        # ── World bounds ──────────────────────────────────────────────────────
        half = P_W // 2
        self.x = clamp(self.x, half, WORLD_WIDTH - half)

        # ── Ground collision ──────────────────────────────────────────────────
        if self.y >= GROUND_Y:
            self.y         = float(GROUND_Y)
            self.vy        = 0.0
            self.on_ground = True
        else:
            self.on_ground = False

        # ── Screen top (prevent going off-screen) ─────────────────────────────
        if self.y - P_H < GAME_Y + 2:
            self.y  = GAME_Y + 2 + P_H
            self.vy = 0.0

    def _tick_hitboxes(self):
        self.hitboxes = [h for h in self.hitboxes if h.update()]
        if self.skill_box is not None:
            if not self.skill_box.update():
                self.skill_box = None

    def mana_regen(self):
        """Passive mana regen, call once per frame."""
        if self.mana < self.max_mana:
            self.mana = min(self.max_mana, self.mana + 0.08)

    # ── Draw ──────────────────────────────────────────────────────────────────

    def draw(self, surface: pygame.Surface, cam_x: int):
        sx = int(self.x) - cam_x
        sy = int(self.y)

        if sx < -50 or sx > SCREEN_WIDTH + 50:
            return

        # Blink when invincible
        if self.invinc_timer > 0 and (self.invinc_timer // 4) % 2 == 0:
            return

        alpha = 140 if self.dashing else 255

        draw_knight(surface, sx, sy, self.facing,
                    attacking=self.attacking, dashing=self.dashing, alpha=alpha)

        # White hit flash overlay
        if self.hit_flash.active:
            flash = pygame.Surface((P_W + 4, P_H + 4), pygame.SRCALPHA)
            flash.fill((255, 255, 255, self.hit_flash.alpha))
            surface.blit(flash, (sx - P_W // 2 - 2, sy - P_H - 2))

        # Draw skill ring
        if self.skill_box is not None:
            self.skill_box.draw(surface, cam_x)

    def draw_debug_hitboxes(self, surface: pygame.Surface, cam_x: int):
        for h in self.hitboxes:
            r = h.rect.move(-cam_x, 0)
            pygame.draw.rect(surface, (255, 100, 0), r, 1)

    # ── Serialise ─────────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return {
            'level':   self.level,
            'xp':      self.xp,
            'gold':    self.gold,
            'potions': self.potions,
            'hp':      self.hp,
            'mana':    self.mana,
        }

    def load_dict(self, d: dict):
        self.level   = d.get('level',   1)
        self.xp      = d.get('xp',      0)
        self.gold    = d.get('gold',    0)
        self.potions = d.get('potions', POTION_START)
        self._recalc_stats()
        self.hp   = clamp(d.get('hp',   self.max_hp), 1, self.max_hp)
        self.mana = clamp(d.get('mana', self.max_mana), 0, self.max_mana)
