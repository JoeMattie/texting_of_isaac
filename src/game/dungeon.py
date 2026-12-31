"""Dungeon generation and data structures."""
import random
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional

from src.config import Config


class RoomType(Enum):
    """Types of rooms in the dungeon."""
    START = "start"
    COMBAT = "combat"
    TREASURE = "treasure"
    SHOP = "shop"
    BOSS = "boss"
    MINIBOSS = "miniboss"
    SECRET = "secret"


class RoomState(Enum):
    """States a room can be in."""
    UNVISITED = "unvisited"
    ENTERING = "entering"
    COMBAT = "combat"
    CLEARED = "cleared"
    PEACEFUL = "peaceful"


@dataclass
class DungeonRoom:
    """Represents one room in the dungeon."""
    position: tuple[int, int]
    room_type: RoomType
    doors: dict[str, tuple[int, int]]
    visited: bool = False
    cleared: bool = False
    state: RoomState = RoomState.UNVISITED
    enemies: list[dict] = field(default_factory=list)
    secret_walls: list[str] = field(default_factory=list)


@dataclass
class Dungeon:
    """Complete dungeon layout."""
    rooms: dict[tuple[int, int], DungeonRoom] = field(default_factory=dict)
    start_position: Optional[tuple[int, int]] = None
    boss_position: Optional[tuple[int, int]] = None
    miniboss_position: Optional[tuple[int, int]] = None
    main_path: list[tuple[int, int]] = field(default_factory=list)
    treasure_rooms: list[tuple[int, int]] = field(default_factory=list)
    shop_rooms: list[tuple[int, int]] = field(default_factory=list)
    secret_rooms: list[tuple[int, int]] = field(default_factory=list)


def get_direction(from_pos: tuple[int, int], to_pos: tuple[int, int]) -> str:
    """Get direction from one position to adjacent position.

    Args:
        from_pos: Starting position (x, y)
        to_pos: Target position (x, y)

    Returns:
        Direction string: "north", "south", "east", or "west"

    Raises:
        ValueError: If positions are not adjacent
    """
    fx, fy = from_pos
    tx, ty = to_pos

    if tx == fx and ty == fy - 1:
        return "north"
    elif tx == fx and ty == fy + 1:
        return "south"
    elif tx == fx + 1 and ty == fy:
        return "east"
    elif tx == fx - 1 and ty == fy:
        return "west"
    else:
        raise ValueError(f"Positions not adjacent: {from_pos} -> {to_pos}")


def get_opposite_direction(direction: str) -> str:
    """Get opposite direction.

    Args:
        direction: Direction string ("north", "south", "east", or "west")

    Returns:
        Opposite direction

    Raises:
        ValueError: If direction is not valid
    """
    opposites = {
        "north": "south",
        "south": "north",
        "east": "west",
        "west": "east"
    }
    if direction not in opposites:
        raise ValueError(f"Invalid direction: {direction}. Must be one of: north, south, east, west")
    return opposites[direction]


def generate_dungeon(target_size: int = 15, floor: int = 1) -> Dungeon:
    """Generate dungeon using main path first algorithm.

    Args:
        target_size: Target number of rooms (12-18)
        floor: Floor number for enemy difficulty scaling

    Returns:
        Complete dungeon with guaranteed path to boss

    Raises:
        RuntimeError: If unable to generate valid dungeon after 10 attempts
    """
    max_attempts = 10
    for attempt in range(max_attempts):
        try:
            return _generate_dungeon_attempt(target_size, floor)
        except RuntimeError as e:
            if attempt == max_attempts - 1:
                raise RuntimeError(f"Failed to generate dungeon after {max_attempts} attempts") from e
            # Try again with fresh random walk
            continue


def _generate_dungeon_attempt(target_size: int = 15, floor: int = 1) -> Dungeon:
    """Single attempt to generate a dungeon.

    Args:
        target_size: Target number of rooms (12-18)

    Returns:
        Complete dungeon with guaranteed path to boss

    Raises:
        RuntimeError: If random walk gets stuck
    """
    dungeon = Dungeon()

    # Step 1: Place start room at (0, 0)
    start_pos = (0, 0)
    start_room = DungeonRoom(
        position=start_pos,
        room_type=RoomType.START,
        doors={},
        visited=False,
        cleared=True,
        state=RoomState.PEACEFUL
    )
    dungeon.rooms[start_pos] = start_room
    dungeon.start_position = start_pos
    dungeon.main_path.append(start_pos)

    # Step 2: Generate main path (10-12 rooms including start)
    current_pos = start_pos
    main_path_length = random.randint(10, 12)

    for i in range(main_path_length - 1):  # -1 because start already placed
        # Choose next position (random walk)
        next_pos = _choose_next_position(current_pos, dungeon.rooms)

        # Determine room type
        if i == int((main_path_length - 1) * 0.4):
            room_type = RoomType.MINIBOSS
            dungeon.miniboss_position = next_pos
        elif i == main_path_length - 2:
            room_type = RoomType.BOSS
            dungeon.boss_position = next_pos
        else:
            room_type = RoomType.COMBAT

        # Create room
        room = DungeonRoom(
            position=next_pos,
            room_type=room_type,
            doors={},
            enemies=_generate_enemy_config(room_type, floor) if room_type in [RoomType.COMBAT, RoomType.MINIBOSS] else []
        )
        dungeon.rooms[next_pos] = room

        # Create bidirectional door connection
        direction = get_direction(current_pos, next_pos)
        opposite = get_opposite_direction(direction)
        dungeon.rooms[current_pos].doors[direction] = next_pos
        dungeon.rooms[next_pos].doors[opposite] = current_pos

        dungeon.main_path.append(next_pos)
        current_pos = next_pos

    # Step 3: Add special room branches (4-6 rooms total)
    max_special = random.randint(4, 6)
    num_treasure = random.randint(2, 3)
    num_shops = random.randint(1, 2)

    # Ensure we don't exceed max_special
    total_desired = num_treasure + num_shops
    if total_desired > max_special:
        # Reduce shops first since treasure rooms are more valuable
        num_shops = max(1, max_special - num_treasure)
        if num_treasure + num_shops > max_special:
            num_treasure = max_special - num_shops

    # Add treasure rooms
    for _ in range(num_treasure):
        branch_pos = _add_branch_room(dungeon, RoomType.TREASURE)
        if branch_pos:
            dungeon.treasure_rooms.append(branch_pos)

    # Add shops
    for _ in range(num_shops):
        branch_pos = _add_branch_room(dungeon, RoomType.SHOP)
        if branch_pos:
            dungeon.shop_rooms.append(branch_pos)

    # Step 4: Add secret rooms (1-2 rooms)
    num_secrets = random.randint(Config.SECRET_COUNT_MIN, Config.SECRET_COUNT_MAX)
    for _ in range(num_secrets):
        secret_pos = _add_secret_room(dungeon)
        if secret_pos:
            dungeon.secret_rooms.append(secret_pos)

    return dungeon


def _choose_next_position(current: tuple[int, int], existing_rooms: dict[tuple[int, int], DungeonRoom]) -> tuple[int, int]:
    """Choose next position for main path.

    Args:
        current: Current position
        existing_rooms: Already placed rooms

    Returns:
        Next position for path

    Raises:
        RuntimeError: If no available positions
    """
    x, y = current
    directions = [
        (x, y + 1),  # South
        (x, y - 1),  # North
        (x + 1, y),  # East
        (x - 1, y),  # West
    ]

    # Filter out positions that already have rooms
    available = [pos for pos in directions if pos not in existing_rooms]

    if not available:
        raise RuntimeError("No available positions - dungeon generation stuck")

    return random.choice(available)


def _generate_enemy_config(room_type: RoomType, floor: int = 1) -> list[dict]:
    """Generate enemy spawn configuration for room.

    Args:
        room_type: Type of room
        floor: Current floor number for difficulty scaling

    Returns:
        List of enemy spawn configs
    """
    if room_type == RoomType.COMBAT:
        low, high = Config.FLOOR_ENEMY_COUNT_RANGES.get(floor, (1, 2))
        num_enemies = random.randint(low, high)

        # Weighted pools: dangerous enemies appear more often on deeper floors
        if floor <= 1:
            pool = ["chaser", "chaser", "shooter", "shooter", "orbiter", "turret"]
        elif floor == 2:
            pool = ["chaser", "shooter", "shooter", "orbiter", "turret", "tank"]
        else:
            pool = ["chaser", "shooter", "orbiter", "orbiter", "turret", "tank"]

        return [
            {"type": random.choice(pool), "count": 1}
            for _ in range(num_enemies)
        ]
    elif room_type == RoomType.MINIBOSS:
        miniboss_type = random.choice(["glutton", "hoarder", "sentinel"])
        return [{"type": miniboss_type, "count": 1}]
    else:
        return []


def _add_branch_room(dungeon: Dungeon, room_type: RoomType) -> tuple[int, int] | None:
    """Add a branch room off the main path.

    Args:
        dungeon: Dungeon being generated
        room_type: Type of room to add

    Returns:
        Position of new room, or None if couldn't place
    """
    # Select random room on main path as branch point (exclude last 3 rooms near boss)
    eligible_rooms = dungeon.main_path[:-3]
    if not eligible_rooms:
        return None

    branch_point = random.choice(eligible_rooms)

    # Find available adjacent position
    x, y = branch_point
    candidates = [
        (x, y + 1), (x, y - 1), (x + 1, y), (x - 1, y)
    ]

    available = [pos for pos in candidates if pos not in dungeon.rooms]
    if not available:
        return None

    new_pos = random.choice(available)

    # Create room
    room = DungeonRoom(
        position=new_pos,
        room_type=room_type,
        doors={},
        enemies=_generate_enemy_config(room_type) if room_type == RoomType.COMBAT else []
    )
    dungeon.rooms[new_pos] = room

    # Create door connection
    direction = get_direction(branch_point, new_pos)
    opposite = get_opposite_direction(direction)
    dungeon.rooms[branch_point].doors[direction] = new_pos
    dungeon.rooms[new_pos].doors[opposite] = branch_point

    return new_pos


def _add_secret_room(dungeon: Dungeon) -> tuple[int, int] | None:
    """Add a secret room accessible via secret wall.

    Args:
        dungeon: Dungeon being generated

    Returns:
        Position of new secret room, or None if couldn't place
    """
    # Select random room from main path (exclude start and last 3 rooms)
    eligible_rooms = dungeon.main_path[1:-3]
    if not eligible_rooms:
        return None

    # Try up to 10 times to find a valid placement
    for _ in range(10):
        anchor_room_pos = random.choice(eligible_rooms)

        # Find available adjacent position
        x, y = anchor_room_pos
        candidates = [
            (x, y + 1), (x, y - 1), (x + 1, y), (x - 1, y)
        ]

        available = [pos for pos in candidates if pos not in dungeon.rooms]
        if not available:
            continue

        secret_pos = random.choice(available)

        # Create secret room with no doors
        secret_room = DungeonRoom(
            position=secret_pos,
            room_type=RoomType.SECRET,
            doors={},
            enemies=[]
        )
        dungeon.rooms[secret_pos] = secret_room

        # Add secret wall to anchor room
        direction = get_direction(anchor_room_pos, secret_pos)
        dungeon.rooms[anchor_room_pos].secret_walls.append(direction)

        return secret_pos

    return None
