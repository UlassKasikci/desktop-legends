"""
Desktop Legends — entry point.

Controls:
    A / D or ← / →   Move
    Space             Jump
    J                 Attack
    K                 Dash
    L                 Skill (costs mana)
    H                 Use Potion
    I                 Inventory
    U                 Upgrades
    Esc               Pause / Menu
    F5                Quick Save
    Right-click drag  Move window (borderless mode)
"""

import sys
import os

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import pygame
from src.config import (FPS, TITLE, IS_WINDOWS, IS_MAC)
import src.config as _cfg
import src.audio as audio


def _adapt_to_screen():
    """Cap window to monitor size and position at bottom-center."""
    import src.config as cfg
    try:
        info = pygame.display.Info()
        sw, sh = info.current_w, info.current_h
        if sw > 0 and sh > 0:
            actual_w = min(cfg.SCREEN_WIDTH, sw)
            actual_h = min(cfg.SCREEN_HEIGHT, sh - 80)
            if actual_w != cfg.SCREEN_WIDTH or actual_h != cfg.SCREEN_HEIGHT:
                cfg.SCREEN_WIDTH  = actual_w
                cfg.SCREEN_HEIGHT = actual_h
                cfg.GAME_HEIGHT   = actual_h - cfg.UI_HEIGHT
                cfg.GROUND_Y      = actual_h - 52
            wx = max(0, (sw - actual_w) // 2)
            wy = max(0, sh - actual_h - 60)
            os.environ['SDL_VIDEO_WINDOW_POS'] = f'{wx},{wy}'
    except Exception:
        pass


def main():
    if IS_MAC:
        os.environ.setdefault('SDL_AUDIODRIVER', 'coreaudio')

    pygame.init()
    _adapt_to_screen()

    import src.config as cfg
    W, H = cfg.SCREEN_WIDTH, cfg.SCREEN_HEIGHT

    if IS_MAC:
        flags = 0
    else:
        flags = pygame.NOFRAME

    try:
        screen = pygame.display.set_mode((W, H), flags)
    except Exception:
        screen = pygame.display.set_mode((W, H))

    pygame.display.set_caption(TITLE)

    # Bring window to front on macOS using AppKit (most reliable method)
    if IS_MAC:
        try:
            from AppKit import NSApplication, NSApp
            app = NSApplication.sharedApplication()
            app.setActivationPolicy_(0)   # NSApplicationActivationPolicyRegular
            app.activateIgnoringOtherApps_(True)
        except Exception:
            # Fallback: osascript
            try:
                import subprocess
                subprocess.Popen(
                    ['osascript', '-e',
                     f'tell application "System Events" to set frontmost of '
                     f'every process whose unix id is {os.getpid()} to true'],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
            except Exception:
                pass

    # App icon
    try:
        icon = pygame.Surface((32, 32))
        icon.fill((20, 20, 50))
        pygame.draw.rect(icon, (80, 100, 160), (8, 8, 16, 20))
        pygame.draw.rect(icon, (200, 200, 220), (18, 10, 4, 14))
        pygame.display.set_icon(icon)
    except Exception:
        pass

    audio.init()

    # Always-on-top (Windows only, optional)
    if IS_WINDOWS:
        try:
            import ctypes
            hwnd = pygame.display.get_wm_info().get('window', 0)
            if hwnd:
                ctypes.windll.user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0003)
        except Exception:
            pass

    import src.renderer as renderer_mod
    renderer_mod.init()

    from src.game import Game
    game = Game(screen)

    clock = pygame.time.Clock()
    running = True

    # Window drag state (click anywhere and drag)
    _dragging    = False
    _drag_start  = (0, 0)   # mouse pos when drag began
    _win_start   = (0, 0)   # window pos when drag began

    def _win_pos():
        try:
            if IS_WINDOWS:
                import ctypes
                hwnd = pygame.display.get_wm_info().get('window', 0)
                r = ctypes.wintypes.RECT()
                ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
                return (r.left, r.top)
        except Exception:
            pass
        return (0, 0)

    def _move_win(dx, dy):
        try:
            if IS_WINDOWS:
                import ctypes
                hwnd = pygame.display.get_wm_info().get('window', 0)
                if hwnd:
                    r = ctypes.wintypes.RECT()
                    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
                    ctypes.windll.user32.MoveWindow(
                        hwnd, r.left + dx, r.top + dy,
                        W, H, True
                    )
        except Exception:
            pass

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F4 and (event.mod & pygame.KMOD_ALT):
                    running = False
                game.handle_event(event)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                from src.config import UI_HEIGHT
                mx, my = event.pos
                # Right-click or click on HUD bar = drag window
                if event.button == 3 or (event.button == 1 and my < UI_HEIGHT):
                    _dragging   = True
                    _drag_start = pygame.mouse.get_pos()
                    _win_start  = _win_pos()
                else:
                    game.handle_event(event)

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button in (1, 3) and _dragging:
                    _dragging = False
                else:
                    game.handle_event(event)

            elif event.type == pygame.MOUSEMOTION:
                if _dragging:
                    mx, my = pygame.mouse.get_pos()
                    dx = mx - _drag_start[0]
                    dy = my - _drag_start[1]
                    _move_win(dx, dy)
                else:
                    game.handle_event(event)

            else:
                game.handle_event(event)

        game.update()
        game.draw()
        clock.tick(FPS)

    if game.player:
        game.save_game()
    pygame.quit()
    sys.exit(0)


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        # Write crash log next to the game folder
        import traceback
        log_path = os.path.join(_ROOT, 'crash.log')
        with open(log_path, 'w') as f:
            traceback.print_exc(file=f)
        # Also try to show a dialog on Mac
        if IS_MAC:
            try:
                import subprocess
                subprocess.call([
                    'osascript', '-e',
                    f'display alert "Desktop Legends crashed" message "{e}\\n\\nDetay: {log_path}"'
                ])
            except Exception:
                pass
        raise
