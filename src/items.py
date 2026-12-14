"""
Desktop Legends — item definitions and loot generation.
"""

import random
from src.config import RARITY_WEIGHTS, RARITY_COLORS
from src.utils import weighted_choice


# ── Stat bonus ranges per rarity ─────────────────────────────────────────────
_RARITY_MULTIPLIER = {
    'Common': 1.0, 'Rare': 1.8, 'Epic': 3.0, 'Legendary': 5.0
}

# item_type → {stat: (min_base, max_base)} at Common quality
_BASE_STATS = {
    'Sword':  {'attack': (4, 8),   'crit_chance': (0.0, 0.04)},
    'Armor':  {'defense': (3, 6),  'max_hp': (8, 16)},
    'Boots':  {'move_speed': (0.2, 0.4), 'defense': (1, 3)},
    'Ring':   {'crit_chance': (0.03, 0.07), 'attack': (2, 5)},
    'Amulet': {'max_mana': (10, 20), 'attack': (1, 4)},
}

_SELL_BASE = {
    'Common': 5, 'Rare': 15, 'Epic': 35, 'Legendary': 80
}

_PREFIXES = {
    'Common':    ['Iron', 'Worn', 'Simple', 'Basic', 'Crude'],
    'Rare':      ['Silver', 'Keen', 'Swift', 'Sharp', 'Battle'],
    'Epic':      ['Dark', 'Storm', 'Shadow', 'Void', 'Arcane'],
    'Legendary': ['Divine', 'Ancient', 'Mythic', 'Dragon', 'Chaos'],
}

_TYPE_SUFFIXES = {
    'Sword':  ['Blade', 'Edge', 'Cleaver', 'Saber', 'Fang'],
    'Armor':  ['Plate', 'Mail', 'Vest', 'Carapace', 'Shell'],
    'Boots':  ['Treads', 'Greaves', 'Striders', 'Steps', 'Walkers'],
    'Ring':   ['Band', 'Loop', 'Seal', 'Sigil', 'Circle'],
    'Amulet': ['Charm', 'Pendant', 'Talisman', 'Locket', 'Stone'],
}


class Item:
    __slots__ = ('name', 'item_type', 'rarity', 'stats', 'sell_value', 'color')

    def __init__(self, name: str, item_type: str, rarity: str, stats: dict):
        self.name      = name
        self.item_type = item_type
        self.rarity    = rarity
        self.stats     = stats   # {stat_key: float}
        self.sell_value = _SELL_BASE[rarity] + random.randint(0, 8)
        self.color     = RARITY_COLORS[rarity]

    def stat_description(self) -> str:
        parts = []
        for k, v in self.stats.items():
            label = k.replace('_', ' ').title()
            if isinstance(v, float) and v < 1.0 and v > 0:
                parts.append(f"+{v*100:.0f}% {label}")
            else:
                parts.append(f"+{v:.0f} {label}")
        return '  '.join(parts)

    def to_dict(self) -> dict:
        return {
            'name': self.name,
            'item_type': self.item_type,
            'rarity': self.rarity,
            'stats': self.stats,
            'sell_value': self.sell_value,
        }

    @classmethod
    def from_dict(cls, d: dict) -> 'Item':
        obj = cls(d['name'], d['item_type'], d['rarity'], d['stats'])
        obj.sell_value = d.get('sell_value', _SELL_BASE[d['rarity']])
        return obj

    def __repr__(self):
        return f"<Item {self.rarity} {self.name}>"


def generate_item(item_type: str | None = None,
                  rarity: str | None = None,
                  wave: int = 1) -> Item:
    """
    Generate a random item, optionally forcing type / rarity.
    Higher waves slightly improve rarity chances.
    """
    if item_type is None:
        item_type = random.choice(list(_BASE_STATS.keys()))

    if rarity is None:
        weights = dict(RARITY_WEIGHTS)
        # Every 3 waves shift some weight from Common to Rare/Epic
        bonus = min(wave // 3, 8)
        weights['Common'] = max(20, weights['Common'] - bonus * 3)
        weights['Rare']   = weights['Rare']   + bonus * 2
        weights['Epic']   = weights['Epic']   + bonus
        rarity = weighted_choice(weights)

    mult = _RARITY_MULTIPLIER[rarity]
    base = _BASE_STATS[item_type]
    stats = {}
    for stat, (lo, hi) in base.items():
        val = random.uniform(lo, hi) * mult
        # Round integers, keep floats for %-based stats
        if 'chance' in stat or 'speed' in stat:
            stats[stat] = round(val, 3)
        else:
            stats[stat] = round(val)

    prefix = random.choice(_PREFIXES[rarity])
    suffix = random.choice(_TYPE_SUFFIXES[item_type])
    name   = f"{prefix} {suffix}"

    return Item(name, item_type, rarity, stats)


def drop_loot(wave: int, is_boss: bool = False) -> list:
    """Return a list of Items and a gold amount (as a dict)."""
    drops = []
    base_gold = wave * 6 + random.randint(5, 15)

    if is_boss:
        drops.append(generate_item(rarity='Epic', wave=wave))
        if random.random() < 0.3:
            drops.append(generate_item(rarity='Rare', wave=wave))
        base_gold *= 3
    else:
        if random.random() < 0.55:
            drops.append(generate_item(wave=wave))
        if random.random() < 0.20:
            drops.append(generate_item(wave=wave))

    return drops, base_gold
