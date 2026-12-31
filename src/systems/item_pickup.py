"""Item pickup and stat modification system."""
from typing import Optional
import esper
import math
from src.components.core import Position, Health
from src.components.combat import Stats, Collider
from src.components.game import Player, Item, CollectedItems
from src.components.currency import Coin, BombPickup, HeartPickup
from src.components.dungeon import Currency


class ItemPickupSystem(esper.Processor):
    """Handles item pickup detection and stat application."""

    def __init__(self):
        super().__init__()
        self.notification: Optional[str] = None
        self.notification_timer: float = 0.0
        self.dt: float = 0.0

    def process(self):
        """Check for item pickups and apply effects."""
        from src.config import Config
        from src.components.dungeon import Currency, ShopItem

        # Decrement notification timer
        if self.notification_timer > 0:
            self.notification_timer -= self.dt
            if self.notification_timer <= 0:
                self.notification = None

        # Check for Player + Item collisions
        for player_ent, (player, player_pos, player_col) in esper.get_components(Player, Position, Collider):
            # Get player currency (may not exist)
            currency = None
            if esper.has_component(player_ent, Currency):
                currency = esper.component_for_entity(player_ent, Currency)

            for item_ent, (item, item_pos, item_col) in esper.get_components(Item, Position, Collider):
                # Skip if entity was already deleted in this frame
                if not esper.entity_exists(item_ent):
                    continue

                if self._check_overlap(player_pos, player_col, item_pos, item_col):
                    # Check if this is a shop item
                    if esper.has_component(item_ent, ShopItem):
                        shop_item = esper.component_for_entity(item_ent, ShopItem)

                        # Skip if already purchased
                        if shop_item.purchased:
                            continue

                        # Check if player has currency component and enough coins
                        if currency is None or currency.coins < shop_item.price:
                            # Cannot afford - show notification
                            self.notification = "Not enough coins!"
                            self.notification_timer = Config.NOTIFICATION_DURATION
                            continue

                        # Purchase item
                        currency.coins -= shop_item.price
                        shop_item.purchased = True

                        # Apply item effects
                        self._apply_item(player_ent, item)

                        # Show notification
                        self.notification = f"Purchased {item.name}!"
                        self.notification_timer = Config.NOTIFICATION_DURATION

                        # Remove item entity
                        esper.delete_entity(item_ent)
                    else:
                        # Regular item - free pickup
                        self._pickup_item(player_ent, item_ent, item)

        # Coin pickup
        for player_ent, (player, player_pos, currency) in esper.get_components(Player, Position, Currency):
            for coin_ent, (coin, coin_pos) in esper.get_components(Coin, Position):
                # Check if player is close enough
                distance = ((player_pos.x - coin_pos.x) ** 2 + (player_pos.y - coin_pos.y) ** 2) ** 0.5

                if distance < Config.ITEM_PICKUP_RADIUS:
                    # Pick up coin
                    currency.coins += coin.value
                    esper.delete_entity(coin_ent)
                    # Show notification
                    self.notification = f"+{coin.value} coin{'s' if coin.value != 1 else ''}"
                    self.notification_timer = Config.NOTIFICATION_DURATION

        # Bomb pickup
        for player_ent, (player, player_pos, currency) in esper.get_components(Player, Position, Currency):
            for bomb_ent, (bomb_pickup, bomb_pos) in esper.get_components(BombPickup, Position):
                # Check if player is close enough
                distance = ((player_pos.x - bomb_pos.x) ** 2 + (player_pos.y - bomb_pos.y) ** 2) ** 0.5

                if distance < Config.ITEM_PICKUP_RADIUS:
                    # Pick up bomb
                    currency.bombs += bomb_pickup.quantity
                    esper.delete_entity(bomb_ent)
                    # Show notification
                    self.notification = f"+{bomb_pickup.quantity} bomb{'s' if bomb_pickup.quantity != 1 else ''}"
                    self.notification_timer = Config.NOTIFICATION_DURATION

        # Heart pickup
        for player_ent, (player, player_pos) in esper.get_components(Player, Position):
            if not esper.entity_exists(player_ent):
                continue
            if not esper.has_component(player_ent, Health):
                continue
            health = esper.component_for_entity(player_ent, Health)

            for heart_ent, (heart_pickup, heart_pos) in list(esper.get_components(HeartPickup, Position)):
                if not esper.entity_exists(heart_ent):
                    continue
                # Skip if player is already at full health
                if health.current >= health.max:
                    continue

                distance = ((player_pos.x - heart_pos.x) ** 2 + (player_pos.y - heart_pos.y) ** 2) ** 0.5
                if distance < Config.ITEM_PICKUP_RADIUS:
                    healed = min(heart_pickup.heal_amount, health.max - health.current)
                    health.current += healed
                    esper.delete_entity(heart_ent)
                    self.notification = f"+{healed} health"
                    self.notification_timer = Config.NOTIFICATION_DURATION

    def _check_overlap(self, pos1: Position, col1: Collider, pos2: Position, col2: Collider) -> bool:
        """Check if two circles overlap.

        Args:
            pos1: First position
            col1: First collider
            pos2: Second position
            col2: Second collider

        Returns:
            True if circles overlap
        """
        dx = pos2.x - pos1.x
        dy = pos2.y - pos1.y
        distance = math.sqrt(dx * dx + dy * dy)
        return distance < (col1.radius + col2.radius)

    def _apply_item(self, player_ent: int, item: Item):
        """Apply item effects to player.

        Args:
            player_ent: Player entity ID
            item: Item component
        """
        # Apply stat modifiers
        stats = esper.component_for_entity(player_ent, Stats)
        for stat_name, value in item.stat_modifiers.items():
            if stat_name in ["damage", "fire_rate"]:
                # Additive stats
                setattr(stats, stat_name, getattr(stats, stat_name) + value)
            elif stat_name in ["speed", "shot_speed"]:
                # Multiplicative stats
                setattr(stats, stat_name, getattr(stats, stat_name) * value)
            elif stat_name == "max_hp":
                if esper.has_component(player_ent, Health):
                    health = esper.component_for_entity(player_ent, Health)
                    health.max = max(1, health.max + int(value))
                    health.current = max(1, min(health.max, health.current + int(value)))

        # Clamp stats to valid ranges
        stats.damage = max(0.0, stats.damage)
        stats.fire_rate = max(0.1, stats.fire_rate)
        stats.speed = max(0.5, stats.speed)
        stats.shot_speed = max(1.0, stats.shot_speed)

        # Apply special effects
        if "set_hp_1" in item.special_effects:
            if esper.has_component(player_ent, Health):
                health = esper.component_for_entity(player_ent, Health)
                health.max = 1
                health.current = 1

        # Add to collected items
        if not esper.has_component(player_ent, CollectedItems):
            esper.add_component(player_ent, CollectedItems())
        collected = esper.component_for_entity(player_ent, CollectedItems)
        collected.items.append(item)

    def _pickup_item(self, player_ent: int, item_ent: int, item: Item):
        """Apply item effects and remove item entity.

        Args:
            player_ent: Player entity ID
            item_ent: Item entity ID
            item: Item component
        """
        from src.config import Config

        # Apply item effects
        self._apply_item(player_ent, item)

        # Show notification
        self.notification = f"Picked up: {item.name}"
        self.notification_timer = Config.NOTIFICATION_DURATION

        # Remove item entity
        esper.delete_entity(item_ent)
