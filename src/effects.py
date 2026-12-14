"""
Desktop Legends — visual effects (fully procedural, 60fps smooth).
No image assets required. All effects use pygame.draw primitives + particles.
"""

import math
import random
import pygame
from src.config import *
from src.utils import clamp, lerp, rnd, rnd_int


# ── Screen shake ──────────────────────────────────────────────────────────────

class ScreenShake:
    def __init__(self):
        self._intensity = 0.0
        self._duration  = 0
        self._offset    = (0, 0)

    def trigger(self, intensity: float, duration: int = 8):
        if intensity > self._intensity:
            self._intensity = intensity
            self._duration  = duration

    def update(self) -> tuple[int, int]:
        if self._duration > 0:
            self._duration -= 1
            ox = random.randint(-int(self._intensity), int(self._intensity))
            oy = random.randint(-int(self._intensity), int(self._intensity))
            self._offset = (ox, oy)
            self._intensity = lerp(self._intensity, 0, 0.3)
        else:
            self._offset    = (0, 0)
            self._intensity = 0.0
        return self._offset

    @property
    def offset(self):
        return self._offset


# ── Damage numbers ────────────────────────────────────────────────────────────

class DamageNumber:
    __slots__ = ('x', 'y', 'vx', 'vy', 'text', 'color', 'life', 'max_life',
                 'size', 'alpha', 'scale')

    def __init__(self, x: int, y: int, amount: int,
                 is_crit: bool = False, is_heal: bool = False):
        self.x     = float(x)
        self.y     = float(y)
        self.vx    = rnd(-0.8, 0.8)
        self.vy    = -2.5 - random.random() * 1.2
        self.text  = str(amount)
        self.scale = 1.0
        if is_heal:
            self.color = (60, 230, 100)
            self.size  = 16
            self.text  = f"+{amount}"
        elif is_crit:
            self.color = (255, 60, 60)
            self.size  = 22
            self.text  = f"CRIT {amount}!"
            self.vy    = -3.5
            self.scale = 1.4
        else:
            self.color = (255, 230, 60)
            self.size  = 15
        self.max_life = 65
        self.life  = self.max_life
        self.alpha = 255

    def update(self):
        self.x  += self.vx
        self.y  += self.vy
        self.vy *= 0.90   # decelerate
        self.vx *= 0.94
        self.life -= 1
        # Fade in last 25 frames
        fade = min(1.0, self.life / 25)
        self.alpha = int(255 * fade)
        # Pop scale effect: grow then shrink
        t = 1.0 - self.life / self.max_life
        self.scale = 1.0 + 0.4 * math.sin(t * math.pi)

    @property
    def alive(self):
        return self.life > 0

    def draw(self, surface: pygame.Surface, cam_x: int = 0):
        if self.alpha <= 0:
            return
        from src.utils import get_font
        sz = max(8, int(self.size * self.scale))
        font = get_font(sz, bold=True)
        # Shadow
        shadow = font.render(self.text, True, (0, 0, 0))
        shadow.set_alpha(self.alpha // 2)
        cx, cy = int(self.x) - cam_x, int(self.y)
        surface.blit(shadow, shadow.get_rect(center=(cx + 1, cy + 1)))
        img = font.render(self.text, True, self.color)
        img.set_alpha(self.alpha)
        surface.blit(img, img.get_rect(center=(cx, cy)))


# ── Particles ─────────────────────────────────────────────────────────────────

class Particle:
    __slots__ = ('x', 'y', 'vx', 'vy', 'color', 'size', 'life', 'max_life',
                 'gravity', 'alpha', 'shrink')

    def __init__(self, x: float, y: float, vx: float, vy: float,
                 color: tuple, size: int = 2, life: int = 30,
                 gravity: float = 0.10, shrink: bool = True):
        self.x       = x;  self.y  = y
        self.vx      = vx; self.vy = vy
        self.color   = color
        self.size    = float(size)
        self.life    = life
        self.max_life = life
        self.gravity = gravity
        self.alpha   = 255
        self.shrink  = shrink

    def update(self):
        self.x  += self.vx
        self.y  += self.vy
        self.vy += self.gravity
        self.vx *= 0.97
        self.life -= 1
        t = self.life / self.max_life
        self.alpha = int(255 * t)
        if self.shrink:
            self.size = max(0.5, self.size * 0.98)

    @property
    def alive(self):
        return self.life > 0 and self.size >= 0.5

    def draw(self, surface: pygame.Surface, cam_x: int = 0):
        sx = int(self.x) - cam_x
        sy = int(self.y)
        if sx < -8 or sx > SCREEN_WIDTH + 8:
            return
        if self.alpha <= 8 or self.size < 0.5:
            return
        sz = max(1, int(self.size))
        s = pygame.Surface((sz * 2 + 1, sz * 2 + 1), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color[:3], self.alpha),
                           (sz, sz), sz)
        surface.blit(s, (sx - sz, sy - sz))


# ── Sprite FX (katana slash, impacts, nova, dash wind) ───────────────────────

def _fx_renderer():
    """Late import — avoids a circular import at module load."""
    try:
        from src.renderer import renderer
        return renderer
    except Exception:
        return None


class FXSprite:
    """Plays one row of the pixel-art FX sheet over its lifetime.
    Falls back to a procedural arc if the sheet is unavailable."""

    FRAME_TICKS = 2          # game frames per animation frame (60fps-smooth)

    def __init__(self, kind: str, x: float, y: float,
                 direction: int = 1, scale: float = 1.0):
        self.kind  = kind
        self.cx    = x
        self.cy    = y
        self.dir   = 1 if direction >= 0 else -1
        self.scale = scale
        rnd_r = _fx_renderer()
        self.n_frames = rnd_r.fx_count(kind) if rnd_r else 0
        self.max_life = max(1, self.n_frames * self.FRAME_TICKS)
        self.life     = self.max_life

    def update(self):
        self.life -= 1

    @property
    def alive(self):
        return self.life > 0

    def draw(self, surface: pygame.Surface, cam_x: int = 0):
        rnd_r = _fx_renderer()
        if rnd_r is None or self.n_frames == 0:
            return
        fi = min(self.n_frames - 1,
                 (self.max_life - self.life) // self.FRAME_TICKS)
        surf = rnd_r.fx_frame(self.kind, fi, self.dir, self.scale)
        if surf is None:
            return
        sx = int(self.cx) - cam_x
        sy = int(self.cy)
        surface.blit(surf, (sx - surf.get_width() // 2,
                            sy - surf.get_height() // 2))


class SlashArc:
    """Katana slash — pixel-art sprite anim when assets are loaded,
    procedural arc otherwise."""

    def __init__(self, x: float, y: float, direction: int, is_crit: bool = False):
        self.cx   = x
        self.cy   = y
        self.dir  = 1 if direction >= 0 else -1
        self.is_crit  = is_crit
        self.radius   = 55
        rnd_r = _fx_renderer()
        self._sprite = None
        if rnd_r and rnd_r.fx_count('slash') > 0:
            self._sprite = FXSprite('slash', x, y, direction,
                                    scale=1.35 if is_crit else 1.1)
        self.max_life = self._sprite.max_life if self._sprite else 10
        self.life     = self.max_life

    def update(self):
        self.life -= 1
        if self._sprite:
            self._sprite.update()

    @property
    def alive(self):
        return self.life > 0

    def draw(self, surface: pygame.Surface, cam_x: int = 0):
        if self._sprite:
            self._sprite.draw(surface, cam_x)
            return
        # procedural fallback
        t = self.life / self.max_life
        alpha = int(220 * t)
        if alpha <= 10:
            return
        sx = int(self.cx) - cam_x
        sy = int(self.cy)
        r  = int(self.radius * (1.2 - t * 0.3))
        if self.dir >= 0:
            start_a, end_a = math.radians(-60), math.radians(60)
        else:
            start_a, end_a = math.radians(120), math.radians(240)
        col_inner = (255, 255, 255) if self.is_crit else (200, 220, 255)
        col_outer = (255, 80,  80)  if self.is_crit else (100, 160, 255)
        for width, col in [(5, col_outer), (2, col_inner)]:
            s = pygame.Surface((r * 2 + 20, r * 2 + 20), pygame.SRCALPHA)
            pygame.draw.arc(s, (*col, alpha),
                            pygame.Rect(10, 10, r * 2, r * 2),
                            start_a, end_a, width)
            surface.blit(s, (sx - r - 10, sy - r - 10))


# ── Ring burst ────────────────────────────────────────────────────────────────

class RingBurst:
    """Expanding ring for skill / death."""

    def __init__(self, x: float, y: float, color: tuple,
                 max_radius: float = 80, duration: int = 18):
        self.x    = x
        self.y    = y
        self.color = color
        self.max_r = max_radius
        self.life  = duration
        self.max_life = duration

    def update(self):
        self.life -= 1

    @property
    def alive(self):
        return self.life > 0

    def draw(self, surface: pygame.Surface, cam_x: int = 0):
        t = 1.0 - self.life / self.max_life
        r = int(self.max_r * t)
        alpha = int(200 * (1 - t))
        if r < 2 or alpha < 10:
            return
        sx = int(self.x) - cam_x
        sy = int(self.y)
        s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        w = max(1, int(4 * (1 - t)))
        pygame.draw.circle(s, (*self.color[:3], alpha), (r + 2, r + 2), r, w)
        surface.blit(s, (sx - r - 2, sy - r - 2))


# ── Flash overlay ─────────────────────────────────────────────────────────────

class FlashOverlay:
    """Full-screen or area white/color flash."""

    def __init__(self, color: tuple = (255, 255, 255), alpha_start: int = 80,
                 duration: int = 6):
        self.color  = color
        self.alpha  = alpha_start
        self.life   = duration
        self.max_life = duration

    def update(self):
        self.life -= 1
        self.alpha = int(self.alpha * self.life / self.max_life)

    @property
    def alive(self):
        return self.life > 0

    def draw(self, surface: pygame.Surface, cam_x: int = 0):
        if self.alpha <= 5:
            return
        s = pygame.Surface((SCREEN_WIDTH, GAME_HEIGHT), pygame.SRCALPHA)
        s.fill((*self.color[:3], self.alpha))
        surface.blit(s, (0, GAME_Y))


# ── High-level effect manager ─────────────────────────────────────────────────

class EffectManager:
    def __init__(self):
        self.particles:   list[Particle]     = []
        self.damage_nums: list[DamageNumber] = []
        self.slashes:     list[SlashArc]     = []
        self.rings:       list[RingBurst]    = []
        self.flashes:     list[FlashOverlay] = []
        self.screen_shake: ScreenShake       = ScreenShake()

    # ── Spawners ──────────────────────────────────────────────────────────────

    def spawn_hit(self, x: float, y: float, is_crit: bool = False):
        """Impact burst on enemy hit — pixel-art impact + spark garnish."""
        rnd_r = _fx_renderer()
        kind = 'crit' if is_crit else 'hit'
        if rnd_r and rnd_r.fx_count(kind) > 0:
            self.slashes.append(FXSprite(kind, x, y,
                                         scale=1.2 if is_crit else 0.9))
            count = 6 if is_crit else 3      # just a few sparks on top
        else:
            count = 14 if is_crit else 8
            self.rings.append(RingBurst(
                x, y, (255, 255, 200) if is_crit else (220, 200, 100),
                max_radius=30 if is_crit else 18, duration=8))
        col_inner = (255, 255, 200)
        col_outer = (255, 80, 60) if is_crit else (255, 160, 60)
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = rnd(2.0, 5.5) * (1.6 if is_crit else 1.0)
            col = random.choice([col_inner, col_outer])
            self.particles.append(Particle(
                x, y,
                math.cos(ang) * spd,
                math.sin(ang) * spd - 1.0,
                col, rnd_int(2, 4 if is_crit else 3),
                rnd_int(12, 28), 0.18
            ))
        if is_crit:
            self.flashes.append(FlashOverlay((255, 200, 50), 40, 5))
            self.screen_shake.trigger(3.0, 10)

    def spawn_slash(self, x: float, y: float, direction: int, is_crit: bool = False):
        """Procedural sword slash arc."""
        self.slashes.append(SlashArc(x, y, direction, is_crit))
        # Spark particles along the arc
        for _ in range(6 if is_crit else 3):
            ang = math.radians(rnd(-50, 50)) * direction
            spd = rnd(2.5, 5.0)
            col = (255, 220, 80) if is_crit else (180, 200, 255)
            self.particles.append(Particle(
                x + math.cos(ang) * 30, y + math.sin(ang) * 30,
                math.cos(ang) * spd * direction,
                math.sin(ang) * spd - 1.0,
                col, rnd_int(2, 3), rnd_int(8, 18), 0.10
            ))

    def spawn_dash(self, x: float, y: float, direction: int):
        """Wind streak + petal trail on dash."""
        rnd_r = _fx_renderer()
        if rnd_r and rnd_r.fx_count('dash') > 0:
            self.slashes.append(FXSprite('dash', x - direction * 30, y,
                                         direction, scale=1.2))
        else:
            self.rings.append(RingBurst(x, y, (100, 160, 255),
                                        max_radius=40, duration=10))
        for i in range(10):
            ox = -direction * i * 12 + rnd(-4, 4)
            oy = rnd(-10, 10)
            col = random.choice([(255, 200, 215), (235, 170, 190),
                                 (220, 220, 235)])      # petals & dust
            self.particles.append(Particle(
                x + ox, y + oy,
                -direction * rnd(0.2, 0.8), rnd(-0.3, 0.4),
                col, rnd_int(2, 3), rnd_int(12, 26), 0.02,
                shrink=True
            ))

    def spawn_skill(self, x: float, y: float):
        """Area skill — spirit nova + shockwave rings + particles."""
        rnd_r = _fx_renderer()
        if rnd_r and rnd_r.fx_count('nova') > 0:
            self.slashes.append(FXSprite('nova', x, y, scale=2.4))
        self.rings.append(RingBurst(x, y, (180, 80, 255), max_radius=220, duration=22))
        self.rings.append(RingBurst(x, y, (255, 200, 80), max_radius=180, duration=18))
        self.flashes.append(FlashOverlay((140, 40, 200), 55, 8))
        self.screen_shake.trigger(4.0, 14)
        for _ in range(40):
            ang = random.uniform(0, math.tau)
            spd = rnd(3.0, 9.0)
            col = random.choice([(180, 80, 255), (220, 160, 255),
                                  (255, 255, 100), (80, 200, 255)])
            self.particles.append(Particle(
                x, y,
                math.cos(ang) * spd,
                math.sin(ang) * spd - 2.0,
                col, rnd_int(2, 5), rnd_int(30, 55), 0.06
            ))

    def spawn_coin(self, x: float, y: float, count: int = 5):
        for _ in range(count):
            ang = random.uniform(-math.pi, 0)
            spd = rnd(2.0, 4.5)
            self.particles.append(Particle(
                x, y,
                math.cos(ang) * spd,
                math.sin(ang) * spd,
                GOLD_COL, rnd_int(2, 4), rnd_int(22, 42), 0.22
            ))

    def spawn_level_up(self, x: float, y: float):
        """Golden burst + rising stars."""
        self.rings.append(RingBurst(x, y, GOLD_COL, max_radius=120, duration=25))
        self.rings.append(RingBurst(x, y, (255, 255, 180), max_radius=80, duration=18))
        self.flashes.append(FlashOverlay(GOLD_COL, 70, 10))
        self.screen_shake.trigger(3.5, 14)
        for _ in range(45):
            ang = random.uniform(0, math.tau)
            spd = rnd(2.0, 7.0)
            col = random.choice([GOLD_COL, (255, 255, 120), (200, 255, 100),
                                  (255, 200, 80)])
            self.particles.append(Particle(
                x, y,
                math.cos(ang) * spd,
                math.sin(ang) * spd - 2.5,
                col, rnd_int(2, 5), rnd_int(35, 65), -0.04
            ))

    def spawn_death(self, x: float, y: float, color=(200, 80, 80)):
        """Enemy death explosion."""
        self.rings.append(RingBurst(x, y, color, max_radius=50, duration=14))
        for _ in range(22):
            ang = random.uniform(0, math.tau)
            spd = rnd(1.5, 6.0)
            self.particles.append(Particle(
                x, y,
                math.cos(ang) * spd,
                math.sin(ang) * spd - 1.5,
                color, rnd_int(2, 5), rnd_int(20, 45), 0.16
            ))

    def spawn_attack_slash(self, x: float, y: float, direction: int):
        self.spawn_slash(x, y, direction, is_crit=False)

    def damage_number(self, x: int, y: int, amount: int,
                      is_crit: bool = False, is_heal: bool = False):
        self.damage_nums.append(DamageNumber(x, y, amount, is_crit, is_heal))

    def shake(self, intensity: float = 2.0, duration: int = 8):
        self.screen_shake.trigger(intensity, duration)

    # ── Update & draw ─────────────────────────────────────────────────────────

    def update(self):
        self.particles   = [p for p in self.particles   if (p.update() or True) and p.alive]
        self.damage_nums = [d for d in self.damage_nums if (d.update() or True) and d.alive]
        self.slashes     = [s for s in self.slashes     if (s.update() or True) and s.alive]
        self.rings       = [r for r in self.rings       if (r.update() or True) and r.alive]
        self.flashes     = [f for f in self.flashes     if (f.update() or True) and f.alive]
        self.screen_shake.update()

    def draw(self, surface: pygame.Surface, cam_x: int = 0):
        # Draw order: rings → particles → slashes → flashes → numbers
        for r in self.rings:
            r.draw(surface, cam_x)
        for p in self.particles:
            p.draw(surface, cam_x)
        for s in self.slashes:
            s.draw(surface, cam_x)
        for f in self.flashes:
            f.draw(surface, 0)
        for d in self.damage_nums:
            d.draw(surface, cam_x)


# ── Hit flash helper ──────────────────────────────────────────────────────────

class HitFlash:
    def __init__(self, duration: int = 6):
        self._timer    = 0
        self._duration = duration

    def trigger(self):
        self._timer = self._duration

    def update(self):
        if self._timer > 0:
            self._timer -= 1

    @property
    def active(self) -> bool:
        return self._timer > 0

    @property
    def alpha(self) -> int:
        return int(200 * self._timer / self._duration) if self._timer > 0 else 0
