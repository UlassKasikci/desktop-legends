# Desktop Legends

A micro side-scrolling action RPG that lives in a small desktop window.

## Quick Start

```bash
# Install dependency
pip install pygame

# Run
python main.py
```

## Controls

| Key | Action |
|-----|--------|
| A / ← | Move left |
| D / → | Move right |
| Space | Jump |
| J | Attack |
| K | Dash (brief invincibility) |
| L | Skill — area burst (costs mana) |
| H | Use Potion |
| I | Inventory |
| U | Upgrades |
| Esc | Pause / Menu |
| F5 | Quick Save |
| Right-click drag | Move window |

## Features

- Wave-based combat with 6 enemy types
- Full loot system: Common → Legendary items
- Equip / sell / upgrade menus
- JSON save system — progress is kept between sessions
- Procedural pixel-art sprites (no external assets needed)
- Procedural sound effects (no audio files needed)
- Works on Windows and macOS

## Save File

Save stored at `~/.desktop_legends.json`
