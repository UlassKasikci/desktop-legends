"""
Desktop Legends — JSON save/load system.
"""

import json
import os
from src.config import SAVE_PATH


def save(data: dict):
    """Write save data to disk, silently on failure."""
    try:
        with open(SAVE_PATH, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"[Save] Warning: could not save: {e}")


def load() -> dict | None:
    """Load save data from disk.  Returns None if no save exists."""
    if not os.path.exists(SAVE_PATH):
        return None
    try:
        with open(SAVE_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"[Save] Warning: could not load: {e}")
        return None


def delete():
    """Remove the save file."""
    try:
        if os.path.exists(SAVE_PATH):
            os.remove(SAVE_PATH)
    except Exception:
        pass


def exists() -> bool:
    return os.path.exists(SAVE_PATH)
