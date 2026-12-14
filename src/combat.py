"""
Desktop Legends — combat helpers: hitboxes, damage calculation, knockback.
"""

import math
import random
import pygame
from src.config import *
from src.utils import clamp


def calc_damage(attack: float, defense: float,
                crit_chance: float, crit_mult: float = P_CRIT_MULT
                ) -> tuple[int, bool]:
    """
    Calculate final damage and whether it was a crit.
    Returns (damage, is_crit).
    """
    base = max(1, attack - defense * 0.4)
    # ±15 % variance
    variance = random.uniform(0.85, 1.15)
    is_crit  = random.random() < crit_chance
    mult     = crit_mult if is_crit else 1.0
    dmg      = max(1, int(base * variance * mult))
    return dmg, is_crit


class Hitbox:
    """
    A short-lived rectangular hitbox that can hit each entity once.
    """
    def __init__(self, rect: pygame.Rect, damage: int,
                 knockback: float, owner,
                 duration: int = P_ATK_DUR, is_crit: bool = False):
        self.rect      = rect
        self.damage    = damage
        self.knockback = knockback
        self.owner     = owner
        self.duration  = duration
        self.is_crit   = is_crit
        self._hit_ids: set = set()  # entity ids already struck this swing

    def update(self) -> bool:
        """Returns True while still active."""
        self.duration -= 1
        return self.duration > 0

    def test(self, entity) -> bool:
        """
        Check collision with entity; returns True on fresh hit.
        Applies damage and knockback to the entity.
        """
        eid = id(entity)
        if eid in self._hit_ids:
            return False
        if not self.rect.colliderect(entity.rect):
            return False
        self._hit_ids.add(eid)

        # Direction of knockback
        cx = self.rect.centerx
        direction = 1 if entity.rect.centerx > cx else -1
        entity.take_damage(self.damage, direction * self.knockback, self.is_crit)
        return True


class SkillHitbox:
    """
    Radial hitbox centred on the player for the skill attack.
    Hits all enemies within radius once.
    """
    def __init__(self, cx: float, cy: float, radius: float,
                 damage: int, owner, duration: int = 8):
        self.cx       = cx
        self.cy       = cy
        self.radius   = radius
        self.damage   = damage
        self.owner    = owner
        self.duration = duration
        self._hit_ids: set = set()

    def update(self) -> bool:
        self.duration -= 1
        return self.duration > 0

    def test(self, entity) -> bool:
        eid = id(entity)
        if eid in self._hit_ids:
            return False
        ex = entity.rect.centerx
        ey = entity.rect.centery
        if math.hypot(ex - self.cx, ey - self.cy) > self.radius:
            return False
        self._hit_ids.add(eid)
        direction = 1 if ex > self.cx else -1
        entity.take_damage(self.damage, direction * 4.0, False)
        return True

    def draw(self, surface: pygame.Surface, cam_x: int = 0):
        alpha = int(120 * self.duration / 8)
        s = pygame.Surface((self.radius * 2 + 4, self.radius * 2 + 4),
                           pygame.SRCALPHA)
        pygame.draw.circle(s, (160, 60, 255, alpha),
                           (int(self.radius) + 2, int(self.radius) + 2),
                           int(self.radius), 3)
        surface.blit(s, (int(self.cx - self.radius - 2) - cam_x,
                         int(self.cy - self.radius - 2)))
