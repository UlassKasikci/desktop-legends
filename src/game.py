"""
Desktop Legends — main game class.
Owns state machine, wave system, camera, background drawing, and the main loop step.
"""

import pygame
import math
import random
from src.config import *
from src.utils   import draw_gradient_rect, draw_text, clamp
from src.player  import Player
from src.enemy   import Enemy, MageEnemy, spawn_wave
from src.combat  import Hitbox
from src.items   import drop_loot
from src.inventory  import Inventory
from src.upgrades   import UpgradeSystem
from src.effects    import EffectManager
from src.ui import (HUD, InventoryScreen, UpgradesScreen,
                    SettingsScreen, MainMenu, PauseMenu,
                    GameOverScreen, BossAlert)
import src.audio    as audio
import src.save_system as save_sys
import src.renderer as rnd


# ── Game states ───────────────────────────────────────────────────────────────
ST_MENU      = 'menu'
ST_PLAYING   = 'playing'
ST_INVENTORY = 'inventory'
ST_UPGRADES  = 'upgrades'
ST_SETTINGS  = 'settings'
ST_PAUSE     = 'pause'
ST_GAME_OVER = 'game_over'


class Game:
    def __init__(self, screen: pygame.Surface):
        self.screen  = screen
        self.clock   = pygame.time.Clock()

        # Sub-systems
        self.inventory = Inventory()
        self.upgrades  = UpgradeSystem()
        self.effects   = EffectManager()

        # UI screens
        self.hud        = HUD()
        self.inv_screen = InventoryScreen()
        self.upg_screen = UpgradesScreen()
        self.set_screen = SettingsScreen()
        self.main_menu  = MainMenu()
        self.pause_menu = PauseMenu()
        self.gameover   = GameOverScreen()
        self.boss_alert = BossAlert()

        # Settings
        self.settings = {
            'sound': False,   # sound off by default for now
            'always_on_top': False,
        }

        # State
        self.state     = ST_MENU
        self.prev_state = ST_MENU

        # These are initialised on new_game / load
        self.player  = None
        self.enemies: list[Enemy] = []
        self.wave    = 0
        self.highest_wave = 0
        self.wave_total_enemies = 0
        self.between_timer = 0    # countdown to next wave
        self.cam_x   = 0
        self._stars  = self._gen_stars()

        # Background platforms (decorative, no collision needed in micro game)
        self._platforms = self._gen_platforms()

        self._load_settings_if_exists()

    # ── Initialise / reset ────────────────────────────────────────────────────

    def new_game(self):
        self.inventory = Inventory()
        self.upgrades  = UpgradeSystem()
        self.player    = Player(self.upgrades, self.inventory)
        self.player.full_heal()
        self.enemies   = []
        self.wave      = 0
        self.highest_wave = 0
        self.between_timer = 0
        self.cam_x     = self.player.x - SCREEN_WIDTH // 2
        self._start_next_wave()

    def _load_settings_if_exists(self):
        data = save_sys.load()
        if data:
            self.settings.update(data.get('settings', {}))
        audio.set_enabled(self.settings.get('sound', False))

    def load_game(self):
        data = save_sys.load()
        if not data:
            self.new_game()
            return
        self.upgrades  = UpgradeSystem()
        self.upgrades.load_dict(data.get('upgrades', {}))
        self.inventory = Inventory()
        self.inventory.load_dict(data.get('inventory', {}))
        self.player    = Player(self.upgrades, self.inventory)
        self.player.load_dict(data.get('player', {}))
        self.enemies   = []
        self.wave      = data.get('wave', 0)
        self.highest_wave = data.get('highest_wave', 0)
        self.settings.update(data.get('settings', {}))
        audio.set_enabled(self.settings.get('sound', False))
        self.cam_x     = self.player.x - SCREEN_WIDTH // 2
        self._start_next_wave()

    def save_game(self):
        if self.player is None:
            return
        data = {
            'player':       self.player.to_dict(),
            'inventory':    self.inventory.to_dict(),
            'upgrades':     self.upgrades.to_dict(),
            'wave':         self.wave,
            'highest_wave': self.highest_wave,
            'settings':     self.settings,
        }
        save_sys.save(data)

    # ── Wave management ───────────────────────────────────────────────────────

    def _start_next_wave(self):
        self.wave += 1
        self.enemies = spawn_wave(self.wave, int(self.cam_x))
        self.wave_total_enemies = len(self.enemies)  # track for progress bar
        if self.wave % BOSS_INT == 0:
            boss_name = "DARK KNIGHT"
            self.boss_alert.trigger(boss_name)
        elif self.wave % MINI_BOSS_INT == 0:
            self.boss_alert.trigger("ELITE GOBLIN")
        if self.wave > self.highest_wave:
            self.highest_wave = self.wave

    def _check_wave_end(self):
        if self.enemies:
            return   # still fighting
        # Give reward exactly once per completed wave
        if not hasattr(self, '_wave_reward_given') or self._wave_reward_given != self.wave:
            self._give_wave_reward()
            self._wave_reward_given = self.wave
            self.between_timer = PAUSE_FRAMES
            return
        # Count down to next wave
        if self.between_timer > 0:
            self.between_timer -= 1
            return
        # Timer expired — spawn next wave
        self._start_next_wave()

    def _give_wave_reward(self):
        is_boss = (self.wave % BOSS_INT == 0 or self.wave % MINI_BOSS_INT == 0)
        items, gold = drop_loot(self.wave, is_boss)
        self.player.gold += gold
        self.effects.spawn_coin(self.player.x, self.player.y - P_H - 10,
                                count=min(gold // 5, 15))
        audio.play('coin')
        for item in items:
            if not self.inventory.add(item):
                break   # full
        audio.play('wave_clear')

    # ── Camera ────────────────────────────────────────────────────────────────

    def _update_camera(self):
        target = self.player.x - SCREEN_WIDTH // 2
        self.cam_x = lerp_val(self.cam_x, target, 0.12)
        self.cam_x = clamp(self.cam_x, 0, WORLD_WIDTH - SCREEN_WIDTH)

    # ── Main update ───────────────────────────────────────────────────────────

    def update(self):
        if self.state == ST_PLAYING:
            self._update_playing()
        elif self.state == ST_INVENTORY:
            self.inv_screen.update()
        elif self.state == ST_MENU:
            self.main_menu.update()
        self.effects.update()
        self.boss_alert.update()

    def _update_playing(self):
        p = self.player
        keys = pygame.key.get_pressed()
        p.handle_input(keys, self.effects)
        p.update()
        p.mana_regen()
        self._update_camera()

        # ── Enemy updates and combat ──────────────────────────────────────────
        dead_enemies = []
        for enemy in self.enemies:
            if not enemy.alive and enemy.death_timer <= 0:
                dead_enemies.append(enemy)
                continue
            if not enemy.alive:
                enemy.death_timer -= 1
                continue

            enemy.update(p.x, p.y)

            # Mage projectiles
            if isinstance(enemy, MageEnemy):
                dmg = enemy.update_projectiles(p.rect)
                if dmg > 0:
                    p.take_damage(dmg, 0)
                    self.effects.shake(1.5, 6)

            # Melee attack against player
            atk_dmg = enemy.attack_hits_player(p.rect)
            if atk_dmg > 0:
                p.take_damage(atk_dmg, 2.0 * (1 if enemy.x > p.x else -1))
                self.effects.spawn_hit(p.x, p.y - P_H // 2)
                self.effects.shake(2.0, 7)

            # Player hitboxes vs enemy
            for hbox in p.hitboxes:
                if hbox.test(enemy):
                    # impact burst only — the swing itself already drew its
                    # slash via the player's attack
                    ex, ey = enemy.x, enemy.y - enemy.HEIGHT // 2
                    self.effects.spawn_hit(ex, ey, hbox.is_crit)
                    self.effects.damage_number(
                        int(enemy.x), int(enemy.y) - enemy.HEIGHT - 5,
                        hbox.damage, hbox.is_crit
                    )
                    self.effects.shake(1.5 if hbox.is_crit else 0.8, 5)

            # Skill hitbox vs enemy
            if p.skill_box is not None:
                if p.skill_box.test(enemy):
                    self.effects.spawn_hit(enemy.x, enemy.y - enemy.HEIGHT // 2)
                    self.effects.damage_number(
                        int(enemy.x), int(enemy.y) - enemy.HEIGHT - 5,
                        p.skill_box.damage
                    )

            # Handle death (fires once, on the first death frame)
            if not enemy.alive and enemy.death_timer == enemy.DEATH_FRAMES:
                gained = p.gain_xp(enemy.xp_value, self.effects)
                self.effects.spawn_death(enemy.x, enemy.y - enemy.HEIGHT // 2,
                                         enemy.COLOR)
                self.effects.spawn_coin(enemy.x, enemy.y - enemy.HEIGHT // 2,
                                        count=3)
                audio.play('coin')

        # Remove fully dead enemies
        for e in dead_enemies:
            self.enemies.remove(e)

        # Player death
        if p.hp <= 0:
            audio.play('death')
            self.effects.shake(5.0, 20)
            self.save_game()
            self.state = ST_GAME_OVER

        self._check_wave_end()

    # ── Events ────────────────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event):
        if event.type == pygame.KEYDOWN:
            self._handle_keydown(event.key)

        if self.state == ST_MENU:
            action = self.main_menu.handle_event(event, save_sys.exists())
            if action == 'continue':
                self.load_game()
                self.state = ST_PLAYING
            elif action == 'new_game':
                save_sys.delete()
                self.new_game()
                self.state = ST_PLAYING
            elif action == 'settings':
                self.prev_state = ST_MENU
                self.state = ST_SETTINGS

        elif self.state == ST_PAUSE:
            action = self.pause_menu.handle_event(event)
            if action == 'resume':
                self.state = ST_PLAYING
            elif action == 'main_menu':
                self.save_game()
                self.state = ST_MENU
            elif action == 'settings':
                self.prev_state = ST_PAUSE
                self.state = ST_SETTINGS

        elif self.state == ST_INVENTORY:
            self.inv_screen.handle_event(event, self.inventory, self.player)

        elif self.state == ST_UPGRADES:
            self.upg_screen.handle_event(event, self.upgrades, self.player)

        elif self.state == ST_SETTINGS:
            action = self.set_screen.handle_event(event, self.settings, self.player)
            if action == 'close_settings':
                self.state = self.prev_state
            elif action == 'delete_save':
                save_sys.delete()
            elif action == 'toggle_aot':
                self._apply_aot()
            elif action == 'settings_changed':
                pass  # already applied inside SettingsScreen

        elif self.state == ST_GAME_OVER:
            action = self.gameover.handle_event(event)
            if action == 'retry':
                self.new_game()
                self.state = ST_PLAYING
            elif action == 'main_menu':
                self.state = ST_MENU

    def _handle_keydown(self, key):
        if key == pygame.K_ESCAPE:
            if self.state == ST_PLAYING:
                self.state = ST_PAUSE
            elif self.state in (ST_PAUSE, ST_INVENTORY,
                                 ST_UPGRADES, ST_SETTINGS):
                if self.state == ST_SETTINGS:
                    self.state = self.prev_state
                else:
                    self.state = ST_PLAYING
            elif self.state == ST_MENU:
                pass

        elif key == pygame.K_i and self.state in (ST_PLAYING, ST_INVENTORY):
            self.state = ST_PLAYING if self.state == ST_INVENTORY else ST_INVENTORY

        elif key == pygame.K_u and self.state in (ST_PLAYING, ST_UPGRADES):
            self.state = ST_PLAYING if self.state == ST_UPGRADES else ST_UPGRADES

        elif key == pygame.K_h and self.state == ST_PLAYING:
            if self.player:
                self.player.use_potion(self.effects)

        # Quick save
        elif key == pygame.K_F5 and self.state == ST_PLAYING:
            self.save_game()

    def _apply_aot(self):
        """Try to set always-on-top on the pygame window (best-effort)."""
        try:
            import os
            aot = self.settings.get('always_on_top', False)
            if IS_WINDOWS:
                import ctypes
                hwnd = pygame.display.get_wm_info().get('window', 0)
                if hwnd:
                    HWND_TOPMOST    = -1
                    HWND_NOTOPMOST  = -2
                    SWP_FLAGS       = 0x0001 | 0x0002
                    ctypes.windll.user32.SetWindowPos(
                        hwnd, HWND_TOPMOST if aot else HWND_NOTOPMOST,
                        0, 0, 0, 0, SWP_FLAGS
                    )
            elif IS_MAC:
                # macOS: use SDL2 hint (works on some versions)
                os.environ['SDL_VIDEO_ALWAYS_ON_TOP'] = '1' if aot else '0'
        except Exception:
            pass  # silently skip if unavailable

    # ── Drawing ───────────────────────────────────────────────────────────────

    def draw(self):
        shake = self.effects.screen_shake.offset
        # Apply shake by translating a sub-surface
        if shake != (0, 0):
            canvas = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        else:
            canvas = self.screen

        self._draw_background(canvas)

        if self.state in (ST_PLAYING, ST_PAUSE,
                          ST_INVENTORY, ST_UPGRADES):
            self._draw_game_world(canvas)
            self._draw_vignette(canvas)
            alive_enemies = [e for e in self.enemies if e.alive]
            self.hud.draw(canvas, self.player, self.wave,
                          len(alive_enemies),
                          self.between_timer,
                          total_wave_enemies=self.wave_total_enemies)
            # Boss HP bar
            boss = next((e for e in alive_enemies if e.IS_BOSS), None)
            self.hud.draw_boss_bar(canvas, boss)
            self.effects.draw(canvas, int(self.cam_x))
            self.boss_alert.draw(canvas)
            # Wave clear banner
            self._draw_wave_clear_banner(canvas)

        if self.state == ST_INVENTORY:
            self.inv_screen.draw(canvas, self.inventory, self.player)
        elif self.state == ST_UPGRADES:
            self.upg_screen.draw(canvas, self.upgrades, self.player)
        elif self.state == ST_SETTINGS:
            self.set_screen.draw(canvas, self.settings)
        elif self.state == ST_PAUSE:
            self.pause_menu.draw(canvas)
        elif self.state == ST_MENU:
            self.main_menu.draw(canvas, save_sys.exists())
        elif self.state == ST_GAME_OVER:
            self.gameover.draw(canvas, self.wave,
                               self.player.gold if self.player else 0,
                               self.player.level if self.player else 1)

        if shake != (0, 0):
            self.screen.blit(canvas, shake)
        pygame.display.flip()

    def _draw_background(self, surface):
        in_game = self.state in (ST_PLAYING, ST_PAUSE, ST_INVENTORY, ST_UPGRADES)
        cam = self.cam_x if in_game else 0

        # Parallax backgrounds (asset renderer or gradient fallback)
        rnd.renderer.draw_background(surface, cam)

        # Dim the busy background so foreground sprites read clearly
        # (Katana-Zero style depth separation)
        if in_game:
            if not hasattr(self, '_bg_dim'):
                d = pygame.Surface((SCREEN_WIDTH, GAME_HEIGHT), pygame.SRCALPHA)
                d.fill((6, 4, 16, 95))
                self._bg_dim = d
            surface.blit(self._bg_dim, (0, GAME_Y))

        # Tiled ground
        if in_game:
            rnd.renderer.draw_ground(surface, cam)
        else:
            gy = GROUND_Y
            pygame.draw.rect(surface, BG_GROUND_BOT,
                             (0, gy, SCREEN_WIDTH, SCREEN_HEIGHT - gy))
            pygame.draw.line(surface, BG_GROUND_TOP,
                             (0, gy), (SCREEN_WIDTH, gy), 2)

    def _draw_game_world(self, surface):
        cam = int(self.cam_x)
        # Player (asset renderer or procedural fallback)
        if rnd.renderer._loaded:
            rnd.renderer.draw_player(surface, self.player, cam)
            # Skill ring
            if self.player.skill_box is not None:
                self.player.skill_box.draw(surface, cam)
        else:
            self.player.draw(surface, cam)
        # Enemies
        for enemy in self.enemies:
            sx = int(enemy.x) - cam
            if -80 < sx < SCREEN_WIDTH + 80:
                if rnd.renderer._loaded:
                    rnd.renderer.draw_enemy(surface, enemy, cam)
                else:
                    enemy.draw(surface, cam)

    # ── Atmosphere helpers ────────────────────────────────────────────────────

    def _draw_vignette(self, surface):
        """Dark edge vignette for depth."""
        if not hasattr(self, '_vignette'):
            v = pygame.Surface((SCREEN_WIDTH, GAME_HEIGHT), pygame.SRCALPHA)
            # Left and right dark bands
            for i in range(90):
                alpha = int(80 * (1 - i / 90))
                pygame.draw.rect(v, (0, 0, 0, alpha),
                                 (i, 0, 1, GAME_HEIGHT))
                pygame.draw.rect(v, (0, 0, 0, alpha),
                                 (SCREEN_WIDTH - 1 - i, 0, 1, GAME_HEIGHT))
            # Bottom fade to dark
            for i in range(20):
                alpha = int(60 * (1 - i / 20))
                pygame.draw.rect(v, (0, 0, 0, alpha),
                                 (0, GAME_HEIGHT - 1 - i, SCREEN_WIDTH, 1))
            self._vignette = v
        surface.blit(self._vignette, (0, GAME_Y))

    def _draw_wave_clear_banner(self, surface):
        """Flash 'Wave X Clear!' when transitioning between waves."""
        if self.between_timer <= 0:
            return
        # Only show for first 90 frames of the PAUSE_FRAMES countdown
        show_frames = 90
        if self.between_timer > PAUSE_FRAMES - show_frames:
            t = PAUSE_FRAMES - self.between_timer
            alpha = min(255, t * 8)
            if self.between_timer < 20:
                alpha = int(255 * self.between_timer / 20)
            txt = f"Wave {self.wave} Clear!"
            from src.utils import draw_text
            # Shadow
            draw_text(surface, txt, SCREEN_WIDTH // 2 + 2,
                      GAME_Y + GAME_HEIGHT // 2 - 14,
                      size=36, color=(0, 0, 0), bold=True, anchor='center')
            draw_text(surface, txt, SCREEN_WIDTH // 2,
                      GAME_Y + GAME_HEIGHT // 2 - 16,
                      size=36, color=GOLD_COL, bold=True, anchor='center')

    # ── Static generation helpers ─────────────────────────────────────────────

    @staticmethod
    def _gen_stars():
        stars = []
        random.seed(42)
        for _ in range(60):
            sx = random.randint(0, SCREEN_WIDTH)
            sy = random.randint(GAME_Y + 2, GROUND_Y - 30)
            brightness = random.randint(80, 220)
            stars.append((sx, sy, brightness))
        random.seed()
        return stars

    @staticmethod
    def _gen_platforms():
        platforms = []
        random.seed(7)
        for _ in range(12):
            px = random.randint(0, SCREEN_WIDTH)
            py = random.randint(GAME_Y + 20, GROUND_Y - 35)
            pw = random.randint(30, 80)
            platforms.append((px, py, pw))
        random.seed()
        return platforms


def lerp_val(a, b, t):
    return a + (b - a) * t
