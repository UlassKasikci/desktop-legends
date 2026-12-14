"""
Desktop Legends — inventory, equipment and sell system.
"""

from src.config import ITEM_SLOTS
from src.items import Item


MAX_INVENTORY = 20   # slot limit


class Inventory:
    def __init__(self):
        self.items: list[Item | None] = [None] * MAX_INVENTORY
        # One slot per equipment type
        self.equipped: dict[str, Item | None] = {slot: None for slot in ITEM_SLOTS}

    # ── Basic access ──────────────────────────────────────────────────────────

    def _free_slot(self) -> int | None:
        for i, item in enumerate(self.items):
            if item is None:
                return i
        return None

    def add(self, item: Item) -> bool:
        """Return True if added, False if inventory is full."""
        idx = self._free_slot()
        if idx is None:
            return False
        self.items[idx] = item
        return True

    def remove(self, index: int) -> Item | None:
        item = self.items[index]
        self.items[index] = None
        return item

    def count(self) -> int:
        return sum(1 for i in self.items if i is not None)

    def is_full(self) -> bool:
        return self._free_slot() is None

    # ── Equipment ─────────────────────────────────────────────────────────────

    def equip(self, inv_index: int) -> tuple[bool, str]:
        """
        Equip item from inventory slot inv_index.
        If something is already equipped in that slot, swap them.
        Returns (success, message).
        """
        item = self.items[inv_index]
        if item is None:
            return False, "Empty slot"

        slot = item.item_type
        if slot not in self.equipped:
            return False, "Can't equip this type"

        current = self.equipped[slot]
        if current is not None:
            # Swap: put old equipped item back into inventory slot
            self.items[inv_index] = current
        else:
            self.items[inv_index] = None

        self.equipped[slot] = item
        return True, f"Equipped {item.name}"

    def unequip(self, slot: str) -> tuple[bool, str]:
        """Move equipped item from slot back into bag."""
        item = self.equipped.get(slot)
        if item is None:
            return False, "Nothing equipped"
        if self.is_full():
            return False, "Inventory full"
        self.equipped[slot] = None
        self.add(item)
        return True, f"Unequipped {item.name}"

    def sell(self, inv_index: int) -> tuple[int, str]:
        """
        Sell item at inventory index.
        Returns (gold_gained, message).
        """
        item = self.items[inv_index]
        if item is None:
            return 0, "Empty slot"
        gold = item.sell_value
        self.items[inv_index] = None
        return gold, f"Sold {item.name} for {gold}g"

    # ── Stat aggregation ──────────────────────────────────────────────────────

    def total_stats(self) -> dict:
        """Sum all stats from equipped items."""
        totals = {}
        for item in self.equipped.values():
            if item is None:
                continue
            for k, v in item.stats.items():
                totals[k] = totals.get(k, 0) + v
        return totals

    # ── Serialise ─────────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return {
            'items': [item.to_dict() if item else None for item in self.items],
            'equipped': {k: (v.to_dict() if v else None)
                         for k, v in self.equipped.items()},
        }

    def load_dict(self, d: dict):
        self.items = [Item.from_dict(i) if i else None for i in d.get('items', [])]
        # Pad to MAX_INVENTORY
        while len(self.items) < MAX_INVENTORY:
            self.items.append(None)
        eq = d.get('equipped', {})
        for slot in ITEM_SLOTS:
            raw = eq.get(slot)
            self.equipped[slot] = Item.from_dict(raw) if raw else None
