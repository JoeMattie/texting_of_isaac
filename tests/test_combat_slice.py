"""Targeted tests for combat, boss, room manager, engine, and render fixes."""
import pytest
import esper
from src.systems.collision import CollisionSystem
from src.systems.bomb import BombSystem
from src.systems.input import InputSystem
from src.systems.room_manager import RoomManager
from src.components.core import Position, Health, Sprite
from src.components.combat import Collider, Projectile
from src.components.game import Player, Enemy, Item, Invincible
from src.components.boss import Boss, BossAI, Trapdoor
from src.components.dungeon import Door, MiniMap, Bomb, Currency
from src.components.currency import Coin, HeartPickup, BombPickup
from src.game.dungeon import Dungeon, DungeonRoom, RoomType, RoomState
from src.config import Config


def _new_world(name):
    esper.switch_world(name)
    esper.clear_database()
    return name


def _single_room_dungeon(room_type, cleared=False, position=(0, 0), doors=None):
    dungeon = Dungeon()
    dungeon.rooms[position] = DungeonRoom(
        position=position,
        room_type=room_type,
        doors=doors or {},
        cleared=cleared,
    )
    dungeon.start_position = position
    return dungeon


def test_player_projectile_kills_boss_and_spawns_trapdoor():
    world = _new_world("test_boss_kill")
    dungeon = _single_room_dungeon(RoomType.BOSS)
    manager = RoomManager(dungeon)
    manager.spawn_room_contents()

    bosses = list(esper.get_components(Boss, Position, Health))
    assert len(bosses) == 1
    boss_ent, (boss, boss_pos, boss_health) = bosses[0]

    player = esper.create_entity()
    esper.add_component(player, Player())
    esper.add_component(player, Position(boss_pos.x, boss_pos.y))
    esper.add_component(player, Health(6, 6))

    proj = esper.create_entity()
    esper.add_component(proj, Position(boss_pos.x, boss_pos.y))
    esper.add_component(proj, Collider(Config.PROJECTILE_HITBOX))
    esper.add_component(proj, Projectile(damage=boss_health.max + 1, owner=player))

    CollisionSystem(room_manager=manager).process()

    assert not esper.entity_exists(boss_ent)
    assert manager.current_room.cleared is True
    assert len(list(esper.get_components(Trapdoor))) == 1


def test_boss_projectile_damages_player_with_boss_owner():
    world = _new_world("test_boss_proj_owner")
    player = esper.create_entity()
    esper.add_component(player, Player())
    esper.add_component(player, Position(10.0, 10.0))
    esper.add_component(player, Health(6, 6))
    esper.add_component(player, Collider(0.3))

    boss_ent = esper.create_entity()
    esper.add_component(boss_ent, Boss("boss_a"))
    esper.add_component(boss_ent, Position(40.0, 10.0))

    proj = esper.create_entity()
    esper.add_component(proj, Position(10.0, 10.0))
    esper.add_component(proj, Collider(Config.PROJECTILE_HITBOX))
    esper.add_component(proj, Projectile(damage=1.0, owner=boss_ent))

    CollisionSystem().process()

    health = esper.component_for_entity(player, Health)
    assert health.current == 5
    assert esper.has_component(player, Invincible)
    assert not esper.entity_exists(proj)


def test_invincible_boss_ignores_player_projectile():
    world = _new_world("test_boss_invincible")
    dungeon = _single_room_dungeon(RoomType.BOSS)
    manager = RoomManager(dungeon)

    boss_ent = esper.create_entity()
    esper.add_component(boss_ent, Boss("boss_a"))
    esper.add_component(boss_ent, Position(20.0, 10.0))
    esper.add_component(boss_ent, Health(20, 20))
    esper.add_component(boss_ent, Collider(0.5))
    esper.add_component(boss_ent, Invincible(1.0))

    player = esper.create_entity()
    esper.add_component(player, Player())
    esper.add_component(player, Position(20.0, 10.0))

    proj = esper.create_entity()
    esper.add_component(proj, Position(20.0, 10.0))
    esper.add_component(proj, Collider(0.2))
    esper.add_component(proj, Projectile(damage=5.0, owner=player))

    CollisionSystem(room_manager=manager).process()

    assert esper.component_for_entity(boss_ent, Health).current == 20
    assert not esper.entity_exists(proj)


def test_bomb_kill_triggers_enemy_death_and_room_clear():
    world = _new_world("test_bomb_room_clear")
    dungeon = _single_room_dungeon(RoomType.COMBAT)
    manager = RoomManager(dungeon)
    manager.current_room.state = RoomState.COMBAT

    enemy = esper.create_entity()
    esper.add_component(enemy, Position(10.0, 10.0))
    esper.add_component(enemy, Health(1, 1))
    esper.add_component(enemy, Enemy("chaser"))

    input_system = InputSystem()
    bomb_system = BombSystem(input_system)
    bomb_system.damage_entities_in_radius(Position(10.0, 10.0), 2.0)

    assert esper.component_for_entity(enemy, Health).current <= 0
    CollisionSystem(room_manager=manager, bomb_system=bomb_system).process()

    assert not esper.entity_exists(enemy)
    assert manager.current_room.cleared is True


def test_bomb_damage_grants_player_invincibility():
    world = _new_world("test_bomb_invincible")
    player = esper.create_entity()
    esper.add_component(player, Player())
    esper.add_component(player, Position(10.0, 10.0))
    esper.add_component(player, Health(6, 6))

    bomb_system = BombSystem(InputSystem())
    bomb_system.damage_entities_in_radius(Position(10.0, 10.0), 2.0)

    assert esper.component_for_entity(player, Health).current == 5.0
    assert esper.has_component(player, Invincible)
    assert esper.component_for_entity(player, Invincible).remaining == pytest.approx(
        Config.INVINCIBILITY_DURATION
    )


def test_transition_despawns_pickups():
    world = _new_world("test_transition_pickups")
    dungeon = Dungeon()
    dungeon.rooms[(0, 0)] = DungeonRoom(
        position=(0, 0), room_type=RoomType.START,
        doors={"east": (1, 0)}, state=RoomState.PEACEFUL,
    )
    dungeon.rooms[(1, 0)] = DungeonRoom(
        position=(1, 0), room_type=RoomType.TREASURE,
        doors={"west": (0, 0)}, state=RoomState.PEACEFUL,
    )
    dungeon.start_position = (0, 0)
    manager = RoomManager(dungeon)

    coin = esper.create_entity()
    esper.add_component(coin, Position(5, 5))
    esper.add_component(coin, Coin(1))
    heart = esper.create_entity()
    esper.add_component(heart, Position(6, 5))
    esper.add_component(heart, HeartPickup(1))
    bomb_pickup = esper.create_entity()
    esper.add_component(bomb_pickup, Position(7, 5))
    esper.add_component(bomb_pickup, BombPickup(1))
    item = esper.create_entity()
    esper.add_component(item, Position(8, 5))
    esper.add_component(item, Item("test", {}, []))
    bomb = esper.create_entity()
    esper.add_component(bomb, Position(9, 5))
    esper.add_component(bomb, Bomb(1.0, 2.0, 0))
    trapdoor = esper.create_entity()
    esper.add_component(trapdoor, Position(10, 5))
    esper.add_component(trapdoor, Trapdoor(2))

    manager.transition_to_room((1, 0), "east")

    for comp in (Coin, HeartPickup, BombPickup, Item, Bomb, Trapdoor):
        assert list(esper.get_components(comp)) == []
    for ent in (coin, heart, bomb_pickup, item, bomb, trapdoor):
        assert not esper.entity_exists(ent)


def test_floor_advance_resets_dungeon_and_removes_old_entities():
    world = _new_world("test_floor_advance")
    dungeon = _single_room_dungeon(RoomType.COMBAT)
    manager = RoomManager(dungeon)

    player = esper.create_entity()
    esper.add_component(player, Player())
    esper.add_component(player, Position(10, 10))
    esper.add_component(player, Health(6, 6))

    enemy = esper.create_entity()
    esper.add_component(enemy, Position(20, 10))
    esper.add_component(enemy, Enemy("chaser"))

    coin = esper.create_entity()
    esper.add_component(coin, Position(5, 5))
    esper.add_component(coin, Coin(1))

    trapdoor = esper.create_entity()
    esper.add_component(trapdoor, Position(30, 10))
    esper.add_component(trapdoor, Trapdoor(2))

    old_dungeon = manager.dungeon
    manager.advance_to_next_floor(2)

    assert manager.current_floor == 2
    assert manager.dungeon is not old_dungeon
    assert esper.entity_exists(player)
    assert not esper.entity_exists(enemy)
    assert not esper.entity_exists(coin)
    assert not esper.entity_exists(trapdoor)
    assert list(esper.get_components(Coin)) == []

    minimap_entities = list(esper.get_components(MiniMap))
    assert len(minimap_entities) == 1
    _, (minimap,) = minimap_entities[0]
    assert minimap.current_position == manager.current_position
    assert manager.current_position in minimap.visible_rooms


def test_minimap_created_and_start_revealed_on_init():
    world = _new_world("test_minimap_init")
    dungeon = _single_room_dungeon(RoomType.START)

    assert list(esper.get_components(MiniMap)) == []
    manager = RoomManager(dungeon)

    assert manager.current_room.visited is True
    minimap_entities = list(esper.get_components(MiniMap))
    assert len(minimap_entities) == 1
    _, (minimap,) = minimap_entities[0]
    assert (0, 0) in minimap.visible_rooms
    assert minimap.current_position == (0, 0)


def test_render_system_draws_border_walls():
    from src.systems.render import RenderSystem

    world = _new_world("test_render_walls")
    grid = RenderSystem().render(world)

    assert all(cell['char'] == '#' for cell in grid[0])
    assert all(cell['char'] == '#' for cell in grid[Config.ROOM_HEIGHT - 1])
    assert all(grid[y][0]['char'] == '#' for y in range(Config.ROOM_HEIGHT))
    assert all(grid[y][Config.ROOM_WIDTH - 1]['char'] == '#' for y in range(Config.ROOM_HEIGHT))
