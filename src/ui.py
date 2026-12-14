"""
Desktop Legends — all UI screens and the HUD.
Laid out for the 1920×600 window. Every clickable rect is produced by the
same helper that draws it, so hitboxes can never drift from visuals.
"""

import math
import pygame
from src.config import *
from src.utils import (draw_text, draw_bar, draw_panel, clamp,
                       get_font, draw_gradient_rect)
from src.upgrades import UPGRADE_DEFS
import src.audio as audio


# ── Colours used locally ──────────────────────────────────────────────────────
_PANEL_BG     = (10, 10, 28)
_PANEL_BORDER = (55, 55, 110)
_SELECTED_BG  = (30, 30, 70)
_HOVER_BG     = (20, 20, 50)
_BTN_NORMAL   = (35, 35, 80)
_BTN_HOVER    = (55, 55, 120)
_BTN_PRESS    = (25, 25, 60)
_ACCENT       = (120, 110, 220)

CX = SCREEN_WIDTH // 2          # horizontal centre
CY = GAME_Y + GAME_HEIGHT // 2  # vertical centre of the play area


# ── Shared widgets ────────────────────────────────────────────────────────────

def _button(surface, rect, label, hover: bool, enabled: bool = True,
            size: int = 16):
    rect = pygame.Rect(rect)
    bg = _BTN_HOVER if (hover and enabled) else _BTN_NORMAL
    if not enabled:
        bg = (20, 20, 35)
    pygame.draw.rect(surface, bg, rect, border_radius=6)
    border = _ACCENT if (hover and enabled) else _PANEL_BORDER
    pygame.draw.rect(surface, border, rect, 2, border_radius=6)
    color = WHITE if enabled else DARK_GRAY
    draw_text(surface, label, rect.centerx, rect.centery,
              size=size, color=color, anchor='center', bold=hover and enabled)


def _stacked_rects(count: int, w: int, h: int, gap: int,
                   center_y: int | None = None) -> list[pygame.Rect]:
    """Vertically stacked, horizontally centred button rects."""
    cy = CY if center_y is None else center_y
    total = count * h + (count - 1) * gap
    y0 = cy - total // 2
    return [pygame.Rect(CX - w // 2, y0 + i * (h + gap), w, h)
            for i in range(count)]


# ── HUD (always visible during gameplay) ─────────────────────────────────────

class HUD:
    @staticmethod
    def _art_bar(surface, name: str, x: int, y: int, w: int, h: int,
                 pct: float):
        """Bar drawn with the hand-made UI kit artwork: filled version
        cropped to pct, empty frame on top. Procedural fallback."""
        import src.renderer as rnd
        pct = clamp(pct, 0.0, 1.0)
        frame = rnd.renderer.ui_bar(f'{name}_frame', w, h)
        fill  = rnd.renderer.ui_bar(f'{name}_fill', w, h)
        if frame is None:
            fg, bg = {'hp':   (BAR_HP_FG, BAR_HP_BG),
                      'mana': (BAR_MANA_FG, BAR_MANA_BG),
                      'xp':   (BAR_XP_FG, BAR_XP_BG)}.get(
                          name, (BAR_XP_FG, BAR_XP_BG))
            draw_bar(surface, x, y, w, h, pct * 100, 100, fg, bg)
            return
        surface.blit(frame, (x, y))
        if fill is not None:
            fw = int(w * pct)
            if fw > 0:
                surface.blit(fill, (x, y), area=pygame.Rect(0, 0, fw, h))
        else:
            # frame only (xp): procedural fill inside an inset
            ins = max(2, h // 5)
            fw = int((w - ins * 2) * pct)
            if fw > 0:
                pygame.draw.rect(surface, BAR_XP_FG,
                                 (x + ins, y + ins, fw, h - ins * 2))
            surface.blit(frame, (x, y))

    def draw(self, surface: pygame.Surface, player, wave: int, enemies_left: int,
             next_wave_countdown: int, enemies=None, total_wave_enemies: int = 0):
        # HUD frame (asset or fallback)
        try:
            import src.renderer as rnd
            rnd.renderer.draw_hud_frame(surface)
        except Exception:
            pygame.draw.rect(surface, UI_BG, (0, 0, SCREEN_WIDTH, UI_HEIGHT))
            pygame.draw.line(surface, UI_BORDER, (0, UI_HEIGHT - 1),
                             (SCREEN_WIDTH, UI_HEIGHT - 1), 1)

        p = player
        # ── HP / Mana bars (pixel-art frames from the UI kit) ─────────────────
        self._art_bar(surface, 'hp', 16, 5, 300, 22,
                      p.hp / max(1, p.max_hp))
        draw_text(surface, f"HP {p.hp}/{p.max_hp}", 166, 16,
                  size=12, color=WHITE, anchor='center', bold=True)

        self._art_bar(surface, 'mana', 16, 29, 300, 14,
                      p.mana / max(1, p.max_mana))
        draw_text(surface, f"MP {int(p.mana)}/{p.max_mana}", 166, 36,
                  size=10, color=WHITE, anchor='center')

        # ── Level + XP bar ────────────────────────────────────────────────────
        lvl_txt = "MAX" if p.level >= MAX_LEVEL else f"Lv {p.level}"
        draw_text(surface, lvl_txt, 334, 9, size=14, color=GOLD_COL, bold=True)
        self._art_bar(surface, 'xp', 334, 28, 180, 12, p.xp_progress())

        # ── Gold / potions ────────────────────────────────────────────────────
        draw_text(surface, f"♦ {p.gold}g", 530, 8, size=15,
                  color=GOLD_COL, bold=True)
        pot_col = (100, 220, 120) if p.potions > 0 else (90, 90, 90)
        draw_text(surface, f"[H] Potion {p.potions}/{p.max_potions}",
                  530, 30, size=11, color=pot_col)

        # ── Cooldown indicators ───────────────────────────────────────────────
        atk_rdy   = p.atk_cooldown   == 0
        dash_rdy  = p.dash_cooldown  == 0
        skill_rdy = p.skill_cooldown == 0 and p.mana >= P_SKILL_MANA
        dots = [
            ("[J] Attack", atk_rdy,   RED,    p.atk_cooldown,   P_ATK_CD),
            ("[K] Dash",   dash_rdy,  CYAN,   p.dash_cooldown,  P_DASH_CD),
            ("[L] Skill",  skill_rdy, PURPLE, p.skill_cooldown, P_SKILL_CD),
        ]
        cx = 720
        for label, rdy, col, cd, cd_max in dots:
            c = col if rdy else DARK_GRAY
            draw_text(surface, label, cx, 8, size=12, color=c, bold=rdy)
            # cooldown sweep bar under the label
            if not rdy and cd_max > 0:
                pct = 1.0 - cd / cd_max
                pygame.draw.rect(surface, (40, 40, 60), (cx, 26, 90, 5))
                pygame.draw.rect(surface, col, (cx, 26, int(90 * pct), 5))
            elif rdy:
                pygame.draw.rect(surface, col, (cx, 26, 90, 5))
            cx += 130

        # ── Wave / enemies (right side) ───────────────────────────────────────
        wave_col = GOLD_COL if enemies_left == 0 else WHITE
        draw_text(surface, f"WAVE {wave}", SCREEN_WIDTH - 320, 8,
                  size=16, color=wave_col, bold=True)

        bar_x = SCREEN_WIDTH - 320
        if total_wave_enemies > 0 and enemies_left > 0:
            pct = 1.0 - enemies_left / total_wave_enemies
            draw_bar(surface, bar_x, 28, 170, 12, pct * 100, 100,
                     (200, 60, 60), (50, 20, 20))
            draw_text(surface, f"{enemies_left} left", bar_x + 85, 34,
                      size=10, color=(255, 220, 220), anchor='center')
        elif next_wave_countdown > 0:
            secs = next_wave_countdown // FPS + 1
            draw_text(surface, f"Next wave in {secs}s", bar_x, 29,
                      size=12, color=GREEN)

        # ── Keybind hints ─────────────────────────────────────────────────────
        draw_text(surface, "[I] Inventory   [U] Upgrades   [Esc] Menu",
                  SCREEN_WIDTH - 345, UI_HEIGHT - 14, size=11,
                  color=(110, 110, 160), anchor='topright')

    def draw_boss_bar(self, surface: pygame.Surface, boss_enemy):
        """Big prominent boss HP bar at the top of the game area."""
        if boss_enemy is None or not boss_enemy.alive:
            return
        import src.renderer as rnd
        bw = 640
        bh = 58            # keep the ornate frame's native aspect (~647×60)
        bx = (SCREEN_WIDTH - bw) // 2
        by = UI_HEIGHT + 22
        pct = max(0.0, boss_enemy.hp_pct())

        frame = rnd.renderer.ui_bar('boss_frame', bw, bh)
        if frame is not None:
            # bar cavity sits in the middle band of the artwork
            ins_x = int(bw * 0.095)
            iy    = by + int(bh * 0.34)
            ih    = int(bh * 0.33)
            fw = int((bw - ins_x * 2) * pct)
            if fw > 0:
                # crimson → orange as HP drops (sunset theme)
                col = (200 + int(40 * (1 - pct)),
                       40 + int(90 * (1 - pct)), 25)
                pygame.draw.rect(surface, col, (bx + ins_x, iy, fw, ih))
            surface.blit(frame, (bx, by))
        else:
            pygame.draw.rect(surface, (40, 10, 40), (bx, by, bw, 16),
                             border_radius=4)
            fw = int(bw * pct)
            if fw > 0:
                col = (220, 60, 30)
                pygame.draw.rect(surface, col, (bx, by, fw, 16),
                                 border_radius=4)
            pygame.draw.rect(surface, (200, 80, 200), (bx, by, bw, 16), 2,
                             border_radius=4)

        draw_text(surface, boss_enemy.NAME, CX, by - 4, size=14,
                  color=(255, 150, 255), bold=True, anchor='midbottom',
                  shadow=True)


# ── Inventory screen ──────────────────────────────────────────────────────────

class InventoryScreen:
    COLS = 5
    ROWS = 4
    CELL = 72
    GAP  = 6

    # panel layout: grid block on the left-centre, equip column to its right
    GRID_X  = CX - 560
    GRID_Y  = GAME_Y + 90
    EQUIP_X = CX + 0
    EQUIP_W = 320
    BTN_X   = CX + 360

    def __init__(self):
        self.selected_inv  = -1   # index in inventory.items
        self.selected_equip = ''   # slot name
        self.hover_inv     = -1
        self.hover_equip   = ''
        self.message       = ''
        self.msg_timer     = 0

    def _grid_rect(self, idx: int) -> pygame.Rect:
        col = idx % self.COLS
        row = idx // self.COLS
        x = self.GRID_X + col * (self.CELL + self.GAP)
        y = self.GRID_Y + row * (self.CELL + self.GAP)
        return pygame.Rect(x, y, self.CELL, self.CELL)

    def _equip_rects(self) -> dict:
        rects = {}
        for i, slot in enumerate(ITEM_SLOTS):
            rects[slot] = pygame.Rect(self.EQUIP_X,
                                      self.GRID_Y + i * 46,
                                      self.EQUIP_W, 38)
        return rects

    def _btn_rects(self) -> dict:
        return {
            'equip':   pygame.Rect(self.BTN_X,       self.GRID_Y,      120, 36),
            'sell':    pygame.Rect(self.BTN_X + 130, self.GRID_Y,      100, 36),
            'unequip': pygame.Rect(self.BTN_X,       self.GRID_Y + 46, 150, 36),
        }

    def handle_event(self, event: pygame.event.Event,
                     inventory, player) -> str | None:
        mx, my = pygame.mouse.get_pos()
        action = None

        if event.type == pygame.MOUSEMOTION:
            self.hover_inv    = -1
            self.hover_equip  = ''
            for i in range(len(inventory.items)):
                if self._grid_rect(i).collidepoint(mx, my):
                    self.hover_inv = i
            for slot, r in self._equip_rects().items():
                if r.collidepoint(mx, my):
                    self.hover_equip = slot

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i in range(len(inventory.items)):
                if self._grid_rect(i).collidepoint(mx, my):
                    if inventory.items[i] is not None:
                        self.selected_inv = i
                    return None
            for slot, r in self._equip_rects().items():
                if r.collidepoint(mx, my):
                    self.selected_equip = slot
                    return None
            btns = self._btn_rects()
            if self.selected_inv >= 0:
                if btns['equip'].collidepoint(mx, my):
                    ok, msg = inventory.equip(self.selected_inv)
                    self._msg(msg)
                    if ok:
                        player._recalc_stats()
                        audio.play('equip')
                    self.selected_inv = -1
                if btns['sell'].collidepoint(mx, my):
                    gold, msg = inventory.sell(self.selected_inv)
                    player.gold += gold
                    self._msg(msg)
                    if gold:
                        audio.play('sell')
                    self.selected_inv = -1
            if self.selected_equip:
                if btns['unequip'].collidepoint(mx, my):
                    ok, msg = inventory.unequip(self.selected_equip)
                    self._msg(msg)
                    if ok:
                        player._recalc_stats()
                    self.selected_equip = ''

        return action

    def _msg(self, text: str):
        self.message   = text
        self.msg_timer = 90

    def update(self):
        if self.msg_timer > 0:
            self.msg_timer -= 1

    def draw(self, surface: pygame.Surface, inventory, player):
        draw_panel(surface, (0, GAME_Y, SCREEN_WIDTH, GAME_HEIGHT),
                   bg=_PANEL_BG, alpha=242)

        draw_text(surface, "INVENTORY", CX, GAME_Y + 24,
                  size=26, color=GOLD_COL, bold=True, anchor='midtop',
                  shadow=True)
        draw_text(surface, "[I] Close", SCREEN_WIDTH - 24, GAME_Y + 24,
                  size=13, color=GRAY, anchor='topright')

        # ── Grid ──────────────────────────────────────────────────────────────
        draw_text(surface, "ITEMS", self.GRID_X, self.GRID_Y - 26,
                  size=14, color=CYAN, bold=True)
        for i in range(len(inventory.items)):
            r = self._grid_rect(i)
            item = inventory.items[i]
            is_sel = (i == self.selected_inv)
            bg = _SELECTED_BG if is_sel else (
                _HOVER_BG if i == self.hover_inv else _BTN_NORMAL)
            pygame.draw.rect(surface, bg, r, border_radius=4)
            border = _ACCENT if is_sel else _PANEL_BORDER
            pygame.draw.rect(surface, border, r, 2 if is_sel else 1,
                             border_radius=4)
            if item:
                col = RARITY_COLORS.get(item.rarity, WHITE)
                draw_text(surface, item.item_type[:5], r.x + 6, r.y + 6,
                          size=12, color=col, bold=True)
                draw_text(surface, item.rarity, r.x + 6, r.y + 26,
                          size=10, color=col)
                draw_text(surface, item.name[:11], r.x + 6, r.y + r.h - 18,
                          size=10, color=LIGHT_GRAY)

        # ── Equipped ──────────────────────────────────────────────────────────
        draw_text(surface, "EQUIPPED", self.EQUIP_X, self.GRID_Y - 26,
                  size=14, color=CYAN, bold=True)
        for slot, r in self._equip_rects().items():
            item = inventory.equipped.get(slot)
            is_sel = (slot == self.selected_equip)
            bg = _SELECTED_BG if is_sel else (
                _HOVER_BG if slot == self.hover_equip else _BTN_NORMAL)
            pygame.draw.rect(surface, bg, r, border_radius=4)
            border = _ACCENT if is_sel else _PANEL_BORDER
            pygame.draw.rect(surface, border, r, 2 if is_sel else 1,
                             border_radius=4)
            if item:
                col = RARITY_COLORS.get(item.rarity, WHITE)
                draw_text(surface, f"{slot}:  {item.name[:18]}",
                          r.x + 10, r.centery, size=13, color=col,
                          anchor='midleft')
            else:
                draw_text(surface, f"{slot}:  —", r.x + 10, r.centery,
                          size=13, color=DARK_GRAY, anchor='midleft')

        # ── Buttons ───────────────────────────────────────────────────────────
        mx, my = pygame.mouse.get_pos()
        btns = self._btn_rects()
        has_sel = (self.selected_inv >= 0 and
                   inventory.items[self.selected_inv] is not None)
        _button(surface, btns['equip'], "Equip",
                btns['equip'].collidepoint(mx, my), has_sel, size=14)
        _button(surface, btns['sell'], "Sell",
                btns['sell'].collidepoint(mx, my), has_sel, size=14)
        _button(surface, btns['unequip'], "Unequip",
                btns['unequip'].collidepoint(mx, my),
                bool(self.selected_equip), size=14)

        # ── Tooltip for hovered item ──────────────────────────────────────────
        if self.hover_inv >= 0:
            item = inventory.items[self.hover_inv]
            if item:
                self._draw_tooltip(surface, item)

        # ── Message ───────────────────────────────────────────────────────────
        if self.msg_timer > 0:
            draw_text(surface, self.message, CX, SCREEN_HEIGHT - 36,
                      size=15, color=(200, 240, 200), anchor='center')

    def _draw_tooltip(self, surface, item):
        lines = [item.name, f"Type: {item.item_type}", f"Rarity: {item.rarity}",
                 item.stat_description(), f"Sell: {item.sell_value}g"]
        w, h = 240, len(lines) * 20 + 12
        tx = min(SCREEN_WIDTH - w - 8, pygame.mouse.get_pos()[0] + 14)
        ty = max(GAME_Y + 4, pygame.mouse.get_pos()[1] - h - 6)
        draw_panel(surface, (tx, ty, w, h), bg=(5, 5, 20), alpha=235)
        col = RARITY_COLORS.get(item.rarity, WHITE)
        for i, line in enumerate(lines):
            c = col if i == 0 else (LIGHT_GRAY if i < 3 else WHITE)
            draw_text(surface, line, tx + 10, ty + 7 + i * 20, size=12, color=c,
                      bold=(i == 0))


# ── Upgrades screen ───────────────────────────────────────────────────────────

class UpgradesScreen:
    COLS = 3
    BW, BH = 480, 56
    GX, GY = 24, 14

    def __init__(self):
        self.hover = -1

    def _btn_rect(self, i: int) -> pygame.Rect:
        col = i % self.COLS
        row = i // self.COLS
        grid_w = self.COLS * self.BW + (self.COLS - 1) * self.GX
        x0 = CX - grid_w // 2
        x = x0 + col * (self.BW + self.GX)
        y = GAME_Y + 100 + row * (self.BH + self.GY)
        return pygame.Rect(x, y, self.BW, self.BH)

    def handle_event(self, event, upgrades, player) -> bool:
        mx, my = pygame.mouse.get_pos()
        self.hover = -1
        for i in range(len(UPGRADE_DEFS)):
            r = self._btn_rect(i)
            if r.collidepoint(mx, my):
                self.hover = i
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    uid = UPGRADE_DEFS[i]['id']
                    new_gold, msg = upgrades.purchase(uid, player.gold)
                    player.gold = new_gold
                    player._recalc_stats()
                    if 'Upgraded' in msg:
                        audio.play('upgrade')
                    return True
        return False

    def draw(self, surface, upgrades, player):
        draw_panel(surface, (0, GAME_Y, SCREEN_WIDTH, GAME_HEIGHT),
                   bg=_PANEL_BG, alpha=242)
        draw_text(surface, "UPGRADES", CX, GAME_Y + 24,
                  size=26, color=GOLD_COL, bold=True, anchor='midtop',
                  shadow=True)
        draw_text(surface, f"Gold: {player.gold}g", SCREEN_WIDTH - 24,
                  GAME_Y + 24, size=17, color=GOLD_COL, anchor='topright',
                  bold=True)
        draw_text(surface, "[U] Close", SCREEN_WIDTH - 24, GAME_Y + 52,
                  size=13, color=GRAY, anchor='topright')

        mx, my = pygame.mouse.get_pos()
        for i, defn in enumerate(UPGRADE_DEFS):
            r     = self._btn_rect(i)
            lvl   = upgrades.levels[defn['id']]
            maxed = lvl >= defn['max_level']
            cost  = upgrades.cost(defn['id'])
            can   = player.gold >= cost and not maxed

            hover = r.collidepoint(mx, my)
            bg    = _BTN_HOVER if hover else _BTN_NORMAL
            if maxed:
                bg = (20, 50, 20)
            pygame.draw.rect(surface, bg, r, border_radius=5)
            pygame.draw.rect(surface, _ACCENT if hover else _PANEL_BORDER,
                             r, 2 if hover else 1, border_radius=5)

            # Level progress fill
            if defn['max_level'] > 0:
                bar_w = int(r.w * lvl / defn['max_level'])
                if bar_w > 0:
                    bar_surf = pygame.Surface((bar_w, r.h), pygame.SRCALPHA)
                    bar_surf.fill((60, 120, 60, 50))
                    surface.blit(bar_surf, r.topleft)

            name_col = GREEN if maxed else (GOLD_COL if can else LIGHT_GRAY)
            draw_text(surface, defn['name'], r.x + 14, r.y + 12,
                      size=14, color=name_col, bold=True)
            draw_text(surface, defn['desc'], r.x + 14, r.y + 34,
                      size=11, color=GRAY)
            if maxed:
                draw_text(surface, "MAX", r.right - 14, r.centery,
                          size=14, color=GREEN, anchor='midright', bold=True)
            else:
                draw_text(surface, f"Lv {lvl}/{defn['max_level']}",
                          r.right - 14, r.y + 12, size=12,
                          color=LIGHT_GRAY, anchor='topright')
                draw_text(surface, f"{cost}g",
                          r.right - 14, r.y + 32, size=13,
                          color=(GOLD_COL if can else GRAY), anchor='topright',
                          bold=can)


# ── Settings screen ───────────────────────────────────────────────────────────

class SettingsScreen:
    ROW_W, ROW_H, ROW_GAP = 420, 46, 16

    def __init__(self):
        self.message   = ''
        self.msg_timer = 0

    def _rows(self) -> list[pygame.Rect]:
        return _stacked_rects(4, self.ROW_W, self.ROW_H, self.ROW_GAP)

    def handle_event(self, event, settings: dict, player) -> str | None:
        mx, my = pygame.mouse.get_pos()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            rows = self._rows()
            if rows[0].collidepoint(mx, my):
                settings['sound'] = not settings.get('sound', True)
                import src.audio as audio
                audio.set_enabled(settings['sound'])
                return 'settings_changed'
            if rows[1].collidepoint(mx, my):
                settings['always_on_top'] = not settings.get('always_on_top', False)
                return 'toggle_aot'
            if rows[2].collidepoint(mx, my):
                return 'delete_save'
            if rows[3].collidepoint(mx, my):
                return 'close_settings'
        return None

    def draw(self, surface, settings):
        draw_panel(surface, (0, GAME_Y, SCREEN_WIDTH, GAME_HEIGHT),
                   bg=_PANEL_BG, alpha=242)
        draw_text(surface, "SETTINGS", CX, GAME_Y + 40,
                  size=26, color=GOLD_COL, bold=True, anchor='midtop',
                  shadow=True)

        mx, my = pygame.mouse.get_pos()
        sound_on = settings.get('sound', True)
        aot      = settings.get('always_on_top', False)
        rows = self._rows()

        def row(rect, label, val_text, val_color):
            hover = rect.collidepoint(mx, my)
            bg = _BTN_HOVER if hover else _BTN_NORMAL
            pygame.draw.rect(surface, bg, rect, border_radius=6)
            pygame.draw.rect(surface, _ACCENT if hover else _PANEL_BORDER,
                             rect, 2 if hover else 1, border_radius=6)
            draw_text(surface, label, rect.x + 16, rect.centery,
                      size=15, color=WHITE, anchor='midleft')
            draw_text(surface, val_text, rect.right - 16, rect.centery,
                      size=15, color=val_color, anchor='midright', bold=True)

        row(rows[0], "Sound Effects", "ON" if sound_on else "OFF",
            GREEN if sound_on else RED)
        row(rows[1], "Always on Top", "ON" if aot else "OFF",
            GREEN if aot else GRAY)
        row(rows[2], "Delete Save File", "click", RED)
        row(rows[3], "Back", "", CYAN)


# ── Main menu ─────────────────────────────────────────────────────────────────

class MainMenu:
    BTN_W, BTN_H, BTN_GAP = 300, 54, 18

    def __init__(self):
        self._blink = 0
        self._t     = 0

    def update(self):
        self._blink = (self._blink + 1) % 120
        self._t += 1

    def _btn_rects(self, has_save: bool) -> dict:
        labels = (['continue'] if has_save else []) + ['new_game', 'settings']
        rects = _stacked_rects(len(labels), self.BTN_W, self.BTN_H,
                               self.BTN_GAP, center_y=CY + 60)
        return dict(zip(labels, rects))

    def handle_event(self, event, has_save: bool) -> str | None:
        mx, my = pygame.mouse.get_pos()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for action, r in self._btn_rects(has_save).items():
                if r.collidepoint(mx, my):
                    return action
        return None

    def draw(self, surface, has_save: bool):
        # Full-window gradient (covers HUD strip too — no black band)
        draw_gradient_rect(surface, (0, 0, SCREEN_WIDTH, SCREEN_HEIGHT),
                           BG_SKY_TOP, BG_SKY_BOT)

        # Subtle drifting stars for atmosphere
        for i in range(40):
            sx = (i * 487 + int(self._t * (0.2 + (i % 5) * 0.1))) % SCREEN_WIDTH
            sy = (i * 263) % (SCREEN_HEIGHT - 80) + 20
            b = 90 + (i * 37) % 110
            tw = abs(math.sin(self._t * 0.03 + i)) * 0.6 + 0.4
            c = int(b * tw)
            surface.set_at((sx, sy), (c, c, min(255, c + 30)))

        # Title with glow
        title_y = CY - 150
        glow_pulse = abs(math.sin(self._t * 0.02))
        for off, col in [(3, (60, 45, 0)), (0, GOLD_COL)]:
            draw_text(surface, "DESKTOP LEGENDS", CX + off, title_y + off,
                      size=52, color=col, bold=True, anchor='midtop')
        draw_text(surface, "— Ronin's Oath —", CX, title_y + 64,
                  size=18, color=(160 + int(40 * glow_pulse),
                                  140 + int(40 * glow_pulse), 220),
                  anchor='midtop')

        # Buttons
        mx, my = pygame.mouse.get_pos()
        label_map = {'continue': "Continue", 'new_game':
                     "New Game" if has_save else "Start Game",
                     'settings': "Settings"}
        for action, r in self._btn_rects(has_save).items():
            _button(surface, r, label_map[action],
                    r.collidepoint(mx, my), size=18)

        # Blink hint
        if self._blink < 80:
            draw_text(surface,
                      "A/D Move    Space Jump    J Attack    K Dash    L Skill    H Potion",
                      CX, SCREEN_HEIGHT - 28,
                      size=14, color=(110, 130, 200), anchor='center')


# ── Pause menu ────────────────────────────────────────────────────────────────

class PauseMenu:
    BTN_W, BTN_H, BTN_GAP = 280, 50, 16

    def _btn_rects(self) -> dict:
        rects = _stacked_rects(3, self.BTN_W, self.BTN_H, self.BTN_GAP,
                               center_y=CY + 30)
        return dict(zip(['resume', 'main_menu', 'settings'], rects))

    def handle_event(self, event) -> str | None:
        mx, my = pygame.mouse.get_pos()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for action, r in self._btn_rects().items():
                if r.collidepoint(mx, my):
                    return action
        return None

    def draw(self, surface):
        overlay = pygame.Surface((SCREEN_WIDTH, GAME_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 165))
        surface.blit(overlay, (0, GAME_Y))

        draw_text(surface, "PAUSED", CX, CY - 110,
                  size=34, color=WHITE, bold=True, anchor='midtop',
                  shadow=True)

        mx, my = pygame.mouse.get_pos()
        labels = {'resume': "Resume", 'main_menu': "Main Menu",
                  'settings': "Settings"}
        for action, r in self._btn_rects().items():
            _button(surface, r, labels[action], r.collidepoint(mx, my),
                    size=17)


# ── Game Over screen ──────────────────────────────────────────────────────────

class GameOverScreen:
    BTN_W, BTN_H = 220, 50

    def _btn_rects(self) -> dict:
        y = CY + 70
        return {
            'retry':     pygame.Rect(CX - self.BTN_W - 20, y,
                                     self.BTN_W, self.BTN_H),
            'main_menu': pygame.Rect(CX + 20, y, self.BTN_W, self.BTN_H),
        }

    def handle_event(self, event) -> str | None:
        mx, my = pygame.mouse.get_pos()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for action, r in self._btn_rects().items():
                if r.collidepoint(mx, my):
                    return action
        return None

    def draw(self, surface, wave: int, gold: int, level: int):
        overlay = pygame.Surface((SCREEN_WIDTH, GAME_HEIGHT), pygame.SRCALPHA)
        overlay.fill((80, 0, 0, 185))
        surface.blit(overlay, (0, GAME_Y))

        draw_text(surface, "YOU DIED", CX, CY - 120,
                  size=44, color=RED, bold=True, anchor='midtop', shadow=True)
        draw_text(surface, f"Wave {wave}      Level {level}      Gold {gold}g",
                  CX, CY - 50, size=18, color=LIGHT_GRAY, anchor='midtop')

        mx, my = pygame.mouse.get_pos()
        labels = {'retry': "Retry", 'main_menu': "Main Menu"}
        for action, r in self._btn_rects().items():
            _button(surface, r, labels[action], r.collidepoint(mx, my),
                    size=17)


# ── Boss alert banner ─────────────────────────────────────────────────────────

class BossAlert:
    def __init__(self):
        self._timer = 0
        self._name  = ""

    def trigger(self, name: str = "BOSS"):
        self._timer = 180
        self._name  = name
        audio.play('boss_alert')

    def update(self):
        if self._timer > 0:
            self._timer -= 1

    def draw(self, surface):
        if self._timer <= 0:
            return
        blink = (self._timer // 8) % 2 == 0
        if blink:
            draw_text(surface, f"!  {self._name} INCOMING  !",
                      CX, CY - 14,
                      size=28, color=(255, 60, 60), bold=True, anchor='center',
                      shadow=True)
