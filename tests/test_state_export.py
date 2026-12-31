"""Tests for game state export entity typing."""
import esper
from example_state_export import export_game_state, _get_entity_type
from src.components.core import Position, Sprite
from src.components.combat import Projectile
from src.components.game import Player, Enemy, Item
from src.components.boss import Boss, Trapdoor
from src.components.dungeon import Door, Bomb
from src.components.currency import Coin, HeartPickup, BombPickup
from src.entities.currency import spawn_coin, spawn_heart, spawn_bomb_pickup
from src.entities.doors import spawn_door
from src.entities.items import create_item
from src.entities.trapdoor import create_trapdoor
from src.entities.bosses import create_boss


def _world(name):
    esper.switch_world(name)
    return name


def test_export_entity_types_contract():
    world = _world("test_export_types")

    player = esper.create_entity()
    esper.add_component(player, Player())
    esper.add_component(player, Position(10, 10))

    chaser = esper.create_entity()
    esper.add_component(chaser, Enemy("chaser"))
    esper.add_component(chaser, Position(5, 5))

    boss = create_boss(world, "boss_b", 30, 10)
    door = spawn_door(world, "north", (0, -1), locked=False)
    trapdoor = create_trapdoor(world, 30, 10, 2)
    item = create_item(world, "magic_mushroom", 20, 10)
    coin = spawn_coin(world, 15, 10)
    heart = spawn_heart(world, 16, 10)
    bomb_pickup = spawn_bomb_pickup(world, 17, 10)

    bomb = esper.create_entity()
    esper.add_component(bomb, Bomb())
    esper.add_component(bomb, Position(18, 10))

    player_projectile = esper.create_entity()
    esper.add_component(player_projectile, Projectile(1.0, player))
    esper.add_component(player_projectile, Position(11, 10))

    enemy_projectile = esper.create_entity()
    esper.add_component(enemy_projectile, Projectile(1.0, -1))
    esper.add_component(enemy_projectile, Position(12, 10))

    sprite_fallback = esper.create_entity()
    esper.add_component(sprite_fallback, Sprite("*", "yellow"))
    esper.add_component(sprite_fallback, Position(13, 10))

    state = export_game_state(world)

    by_id = {e["id"]: e for e in state["entities"]}
    assert by_id[player]["type"] == "player"
    assert by_id[chaser]["type"] == "enemy_chaser"
    assert by_id[boss]["type"] == "boss_B"
    assert by_id[door]["type"] == "door"
    assert by_id[trapdoor]["type"] == "trapdoor"
    assert by_id[item]["type"] == "item"
    assert by_id[coin]["type"] == "coin"
    assert by_id[heart]["type"] == "heart"
    assert by_id[bomb_pickup]["type"] == "bomb"
    assert by_id[bomb]["type"] == "bomb"
    assert by_id[player_projectile]["type"] == "projectile"
    assert by_id[enemy_projectile]["type"] == "enemy_projectile"
    assert by_id[sprite_fallback]["type"] == "enemy_projectile"

    assert by_id[boss]["components"]["boss"] == {
        "boss_type": "boss_b",
        "current_phase": 1,
    }

    assert len(state["room"]["doors"]) == 1
    door_entry = state["room"]["doors"][0]
    assert door_entry["id"] == door
    assert door_entry["type"] == "door_north"
    assert door_entry["components"]["door"]["direction"] == "north"


def test_export_world_with_enemy_does_not_raise():
    world = _world("test_export_enemy")

    enemy = esper.create_entity()
    esper.add_component(enemy, Enemy("shooter"))
    esper.add_component(enemy, Position(5, 5))

    state = export_game_state(world)
    assert _get_entity_type(enemy) == "enemy_shooter"
    assert any(e["id"] == enemy and e["type"] == "enemy_shooter" for e in state["entities"])


def test_export_collected_items_are_json_serializable_names():
    import json
    from src.entities.player import create_player
    from src.components.game import CollectedItems

    world = _world("test_export_items_json")
    player = create_player(world, 10, 10)
    collected = esper.component_for_entity(player, CollectedItems)
    collected.items.append(Item("magic_mushroom", {"damage": 1.0}, []))

    state = export_game_state(world)
    assert state["ui"]["items"] == ["magic_mushroom"]
    json.dumps(state)  # must not raise on Item objects


def test_export_skips_non_visual_entities():
    from src.components.dungeon import MiniMap

    world = _world("test_export_non_visual")
    marker = esper.create_entity()
    esper.add_component(marker, MiniMap())

    state = export_game_state(world)
    assert all(e["id"] != marker for e in state["entities"])
