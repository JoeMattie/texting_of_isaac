"""Room manager system for handling room state and transitions."""
import esper
import random
from src.game.dungeon import Dungeon, DungeonRoom, RoomType, RoomState, generate_dungeon
from src.entities.rewards import spawn_room_clear_reward as _spawn_room_clear_reward
from src.entities.doors import spawn_door
from src.entities.shop import create_shop_item, generate_shop_items
from src.entities.enemies import create_enemy
from src.entities.bosses import create_boss
from src.entities.trapdoor import create_trapdoor
from src.components.dungeon import Door, MiniMap, Bomb
from src.components.currency import Coin, BombPickup, HeartPickup
from src.components.core import Sprite, Position
from src.components.game import Enemy, Player, Item
from src.components.combat import Collider, Projectile
from src.components.boss import Boss, Trapdoor
from src.config import Config


class RoomManager(esper.Processor):
    """Manages current room state and transitions.

    Responsibilities:
    - Track current room position and floor number
    - Handle room state transitions
    - Spawn/despawn room contents (enemies, bosses, trapdoors)
    - Lock/unlock doors based on room state
    - Handle floor transitions
    """

    def __init__(self, dungeon: Dungeon, current_floor: int = 1):
        """Initialize room manager with dungeon.

        Args:
            dungeon: Complete dungeon layout
            current_floor: Current floor number (default: 1)
        """
        super().__init__()
        self.dungeon = dungeon
        self.current_position = dungeon.start_position
        self.current_room = dungeon.rooms[self.current_position]
        self.current_floor = current_floor
        self.world_name = esper.current_world

        esper.switch_world(self.world_name)
        self.current_room.visited = True

        # Ensure a minimap exists before revealing start room
        if not list(esper.get_components(MiniMap)):
            minimap_ent = esper.create_entity()
            esper.add_component(minimap_ent, MiniMap())

        # Reveal start room in minimap
        self._reveal_current_room()

    def despawn_current_room_entities(self) -> None:
        """Remove all room-scoped entities from current room, keeping the player."""
        esper.switch_world(self.world_name)

        component_types = (
            Door, Enemy, Boss, Projectile, Coin, BombPickup,
            HeartPickup, Item, Bomb, Trapdoor,
        )
        for comp_type in component_types:
            for entity, _ in list(esper.get_components(comp_type)):
                if esper.entity_exists(entity) and not esper.has_component(entity, Player):
                    esper.delete_entity(entity, immediate=True)

    def spawn_room_contents(self) -> None:
        """Spawn entities for current room.

        This method spawns all entities that should exist in the current
        room based on room type, cleared status, and door connections.
        """
        esper.switch_world(self.world_name)

        # Determine if doors should be locked
        should_lock = self._should_lock_doors()

        # Spawn doors for each connection
        for direction, leads_to in self.current_room.doors.items():
            spawn_door(self.world_name, direction, leads_to, locked=should_lock)

        # Spawn shop items if shop room
        if self.current_room.room_type == RoomType.SHOP:
            self._spawn_shop_items()

        # Spawn boss in boss room
        if self.current_room.room_type == RoomType.BOSS and not self.current_room.cleared:
            self._spawn_boss()

        # Spawn enemies in combat/miniboss rooms (if not cleared and not boss room)
        elif (self.current_room.room_type in (RoomType.COMBAT, RoomType.MINIBOSS)
              and not self.current_room.cleared):
            self._spawn_enemies()

    def _should_lock_doors(self) -> bool:
        """Determine if doors should be locked based on room state."""
        if (self.current_room.room_type in (RoomType.COMBAT, RoomType.MINIBOSS, RoomType.BOSS)
                and not self.current_room.cleared):
            return True
        return False

    def transition_to_room(self, new_position: tuple[int, int], entry_direction: str) -> None:
        """Transition player to new room.

        Args:
            new_position: Grid coordinates of new room (x, y)
            entry_direction: Direction player came from ("north", "south", "east", "west")
        """
        esper.switch_world(self.world_name)

        # Clean up old room
        self.despawn_current_room_entities()

        # Update position tracking
        self.current_position = new_position
        self.current_room = self.dungeon.rooms[new_position]

        # Mark room as visited
        self.current_room.visited = True

        # Spawn new room contents
        self.spawn_room_contents()

        # Determine and set room state based on room type and cleared status
        if self.current_room.room_type in [RoomType.START, RoomType.TREASURE, RoomType.SHOP, RoomType.SECRET]:
            # Peaceful rooms (no combat)
            self.current_room.state = RoomState.PEACEFUL
        elif self.current_room.cleared:
            # Revisiting a previously cleared combat room
            self.current_room.state = RoomState.CLEARED
        else:
            # Entering uncleared combat room
            self.current_room.state = RoomState.COMBAT

        # Reveal room in minimap
        self._reveal_current_room()

    def on_room_cleared(self) -> None:
        """Called when last enemy (or boss) in room dies."""
        esper.switch_world(self.world_name)

        if self.current_room.cleared:
            return

        # Mark room as cleared
        self.current_room.cleared = True
        self.current_room.state = RoomState.CLEARED

        # Unlock all doors
        self.unlock_all_doors()

        # Spawn trapdoor if boss room, otherwise a room-clear reward
        if self.current_room.room_type == RoomType.BOSS:
            self._spawn_trapdoor()
        elif self.current_room.room_type in (RoomType.COMBAT, RoomType.MINIBOSS):
            self.spawn_room_clear_reward()

    def lock_all_doors(self) -> None:
        """Lock all doors in current room."""
        esper.switch_world(self.world_name)
        for door_ent, (door, sprite) in esper.get_components(Door, Sprite):
            door.locked = True
            sprite.char = "▮"
            sprite.color = "red"

    def unlock_all_doors(self) -> None:
        """Unlock all doors in current room."""
        esper.switch_world(self.world_name)
        for door_ent, (door, sprite) in esper.get_components(Door, Sprite):
            door.locked = False
            sprite.char = "▯"
            sprite.color = "cyan"

    def spawn_room_clear_reward(self) -> None:
        """Spawn reward when room is cleared."""
        _spawn_room_clear_reward(self.world_name)

    def _reveal_current_room(self) -> None:
        """Reveal current room in minimap."""
        esper.switch_world(self.world_name)

        minimap_entities = list(esper.get_components(MiniMap))
        if not minimap_entities:
            minimap_ent = esper.create_entity()
            minimap = MiniMap()
            esper.add_component(minimap_ent, minimap)
        else:
            minimap_ent, (minimap,) = minimap_entities[0]

        minimap.reveal_room(self.current_position[0], self.current_position[1])
        minimap.current_position = self.current_position
        self.current_room.visited = True

    def _spawn_shop_items(self) -> None:
        """Spawn shop items in current room."""
        item_names = generate_shop_items()

        num_items = len(item_names)
        spacing = Config.ROOM_WIDTH / (num_items + 1)
        y_pos = 8.0  # Top third of room

        for i, item_name in enumerate(item_names):
            x_pos = spacing * (i + 1)
            create_shop_item(self.world_name, item_name, x_pos, y_pos)

    def _spawn_enemies(self) -> None:
        """Spawn enemies in current room with floor scaling within room bounds."""
        min_x, max_x = 2.0, Config.ROOM_WIDTH - 3.0
        min_y, max_y = 2.0, Config.ROOM_HEIGHT - 3.0
        center_x = Config.ROOM_WIDTH / 2
        center_y = Config.ROOM_HEIGHT / 2

        for enemy_config in self.current_room.enemies:
            enemy_type = enemy_config["type"]
            count = enemy_config["count"]

            for _ in range(count):
                x = random.uniform(min_x, max_x)
                y = random.uniform(min_y, max_y)

                # Keep spawns away from room center (and within bounds)
                if abs(x - center_x) < 4 and abs(y - center_y) < 4:
                    if random.random() < 0.5:
                        x = random.uniform(min_x, max(min_x, center_x - 4))
                    else:
                        x = random.uniform(min(max_x, center_x + 4), max_x)

                create_enemy(self.world_name, enemy_type, x, y, floor=self.current_floor)

    def _spawn_boss(self) -> None:
        """Spawn boss in current room based on current floor."""
        boss_types = {
            1: "boss_a",
            2: "boss_b",
            3: "boss_c"
        }

        boss_type = boss_types.get(self.current_floor, "boss_a")
        center_x = Config.ROOM_WIDTH / 2
        center_y = Config.ROOM_HEIGHT / 2

        create_boss(self.world_name, boss_type, center_x, center_y,
                    floor=self.current_floor)

    def _spawn_trapdoor(self) -> None:
        """Spawn trapdoor after boss defeat."""
        center_x = Config.ROOM_WIDTH / 2
        center_y = Config.ROOM_HEIGHT / 2
        next_floor = self.current_floor + 1
        create_trapdoor(self.world_name, center_x, center_y, next_floor)

    def advance_to_next_floor(self, target_floor: int) -> None:
        """Advance to the next floor."""
        esper.switch_world(self.world_name)

        # Update floor number
        self.current_floor = target_floor

        # Generate new dungeon scaled to the new floor
        self.dungeon = generate_dungeon(floor=target_floor)
        self.current_position = self.dungeon.start_position
        self.current_room = self.dungeon.rooms[self.current_position]
        self.current_room.visited = True

        # Clear all room-scoped entities except player
        self.despawn_current_room_entities()

        # Reset minimap
        minimap_entities = list(esper.get_components(MiniMap))
        if minimap_entities:
            _, (minimap,) = minimap_entities[0]
            minimap.visible_rooms.clear()
            minimap.current_position = self.current_position
        else:
            minimap_ent = esper.create_entity()
            minimap = MiniMap(current_position=self.current_position)
            esper.add_component(minimap_ent, minimap)

        # Reset player position to center of start room
        self._reset_player_position()

        # Spawn new room contents
        self.spawn_room_contents()

        # Reveal start room
        self._reveal_current_room()

    def _clear_all_entities_except_player(self) -> None:
        """Clear all entities except the player."""
        self.despawn_current_room_entities()

    def _reset_player_position(self) -> None:
        """Reset player to center of start room."""
        esper.switch_world(self.world_name)
        player_entities = list(esper.get_components(Player, Position))

        if player_entities:
            player_ent, (player, pos) = player_entities[0]
            pos.x = Config.ROOM_WIDTH / 2
            pos.y = Config.ROOM_HEIGHT / 2

    def process(self):
        """Process room manager (currently no per-frame logic)."""
        pass
