"""
Desktop Legends — permanent upgrade system purchased with gold.
"""

from src.config import *
from src.utils import draw_text, draw_panel


# Each upgrade: id, display name, description, cost per level, max level, stat_key, per_level value
UPGRADE_DEFS = [
    {
        'id':       'max_hp',
        'name':     'Max HP',
        'desc':     '+20 Max HP',
        'base_cost': 40,
        'cost_scale': 1.5,
        'max_level': 10,
        'stat':     'max_hp',
        'value':    20,
    },
    {
        'id':       'attack',
        'name':     'Attack',
        'desc':     '+4 Attack',
        'base_cost': 35,
        'cost_scale': 1.5,
        'max_level': 10,
        'stat':     'attack',
        'value':    4,
    },
    {
        'id':       'defense',
        'name':     'Defense',
        'desc':     '+3 Defense',
        'base_cost': 30,
        'cost_scale': 1.5,
        'max_level': 10,
        'stat':     'defense',
        'value':    3,
    },
    {
        'id':       'crit',
        'name':     'Crit Chance',
        'desc':     '+3% Crit',
        'base_cost': 50,
        'cost_scale': 1.6,
        'max_level': 8,
        'stat':     'crit_chance',
        'value':    0.03,
    },
    {
        'id':       'max_mana',
        'name':     'Max Mana',
        'desc':     '+15 Max Mana',
        'base_cost': 35,
        'cost_scale': 1.45,
        'max_level': 8,
        'stat':     'max_mana',
        'value':    15,
    },
    {
        'id':       'potions',
        'name':     'Potion Cap',
        'desc':     '+1 Max Potions',
        'base_cost': 60,
        'cost_scale': 2.0,
        'max_level': 5,
        'stat':     'max_potions',
        'value':    1,
    },
    {
        'id':       'dash_cd',
        'name':     'Dash CD',
        'desc':     '-8 Dash Cooldown',
        'base_cost': 55,
        'cost_scale': 1.7,
        'max_level': 6,
        'stat':     'dash_cd_reduction',
        'value':    8,
    },
]


class UpgradeSystem:
    def __init__(self):
        # {upgrade_id: level_purchased}
        self.levels: dict[str, int] = {u['id']: 0 for u in UPGRADE_DEFS}

    def cost(self, upgrade_id: str) -> int:
        defn = self._get_def(upgrade_id)
        if defn is None:
            return 0
        lvl = self.levels[upgrade_id]
        return int(defn['base_cost'] * (defn['cost_scale'] ** lvl))

    def can_purchase(self, upgrade_id: str, gold: int) -> bool:
        defn = self._get_def(upgrade_id)
        if defn is None:
            return False
        if self.levels[upgrade_id] >= defn['max_level']:
            return False
        return gold >= self.cost(upgrade_id)

    def purchase(self, upgrade_id: str, gold: int) -> tuple[int, str]:
        """Returns (new_gold, message)."""
        if not self.can_purchase(upgrade_id, gold):
            defn = self._get_def(upgrade_id)
            if defn and self.levels[upgrade_id] >= defn['max_level']:
                return gold, "Max level!"
            return gold, "Not enough gold"
        c = self.cost(upgrade_id)
        self.levels[upgrade_id] += 1
        return gold - c, f"Upgraded!"

    def total_bonus(self, stat_key: str) -> float:
        """Sum all bonus for a given stat from all upgrades."""
        total = 0.0
        for defn in UPGRADE_DEFS:
            if defn['stat'] == stat_key:
                lvl = self.levels[defn['id']]
                total += defn['value'] * lvl
        return total

    def _get_def(self, upgrade_id: str) -> dict | None:
        for d in UPGRADE_DEFS:
            if d['id'] == upgrade_id:
                return d
        return None

    def to_dict(self) -> dict:
        return dict(self.levels)

    def load_dict(self, d: dict):
        for uid in self.levels:
            self.levels[uid] = d.get(uid, 0)
