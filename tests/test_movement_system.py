"""Tests for movement system."""
import pytest
import esper
from src.systems.movement import MovementSystem
from src.components.core import Position, Velocity


def test_movement_system_moves_entities():
    """Test that MovementSystem updates entity positions based on velocity."""
    world_name = "test_movement_1"
    esper.switch_world(world_name)
    esper.clear_database()

    system = MovementSystem()
    esper.add_processor(system)

    # Create entity with position and velocity
    entity = esper.create_entity()
    esper.add_component(entity, Position(10.0, 10.0))
    esper.add_component(entity, Velocity(2.0, -1.0))

    # Set delta time and process
    system.dt = 1.0
    esper.process()

    # Check position updated
    pos = esper.component_for_entity(entity, Position)
    assert pos.x == 12.0
    assert pos.y == 9.0


def test_movement_system_respects_delta_time():
    """Test that MovementSystem correctly scales velocity by delta time."""
    world_name = "test_movement_2"
    esper.switch_world(world_name)
    esper.clear_database()

    system = MovementSystem()
    esper.add_processor(system)

    entity = esper.create_entity()
    esper.add_component(entity, Position(0.0, 0.0))
    esper.add_component(entity, Velocity(10.0, 0.0))

    # Half-second frame
    system.dt = 0.5
    esper.process()

    pos = esper.component_for_entity(entity, Position)
    assert pos.x == 5.0


def test_movement_clamps_collider_entity_to_room_bounds():
    """Test entities with a Collider are clamped to the playable interior."""
    from src.components.combat import Collider
    from src.config import Config

    world_name = "test_movement_bounds"
    esper.switch_world(world_name)
    esper.clear_database()

    system = MovementSystem()
    esper.add_processor(system)

    entity = esper.create_entity()
    esper.add_component(entity, Position(5.0, 5.0))
    esper.add_component(entity, Velocity(-100.0, -100.0))
    esper.add_component(entity, Collider(0.3))

    system.dt = 1.0
    esper.process()

    pos = esper.component_for_entity(entity, Position)
    assert pos.x == 1.0
    assert pos.y == 1.0

    pos.x = Config.ROOM_WIDTH - 3
    pos.y = Config.ROOM_HEIGHT - 3
    vel = esper.component_for_entity(entity, Velocity)
    vel.dx = 100.0
    vel.dy = 100.0

    esper.process()

    pos = esper.component_for_entity(entity, Position)
    assert pos.x == Config.ROOM_WIDTH - 2
    assert pos.y == Config.ROOM_HEIGHT - 2


def test_movement_deletes_projectiles_leaving_room_bounds():
    """Test projectiles are removed when they leave the interior."""
    from src.components.combat import Collider, Projectile

    world_name = "test_movement_projectile_bounds"
    esper.switch_world(world_name)
    esper.clear_database()

    system = MovementSystem()
    esper.add_processor(system)

    projectile = esper.create_entity()
    esper.add_component(projectile, Position(2.0, 5.0))
    esper.add_component(projectile, Velocity(-10.0, 0.0))
    esper.add_component(projectile, Projectile(1.0, -1))
    esper.add_component(projectile, Collider(0.2))

    inside = esper.create_entity()
    esper.add_component(inside, Position(10.0, 10.0))
    esper.add_component(inside, Velocity(1.0, 0.0))
    esper.add_component(inside, Projectile(1.0, -1))
    esper.add_component(inside, Collider(0.2))

    system.dt = 1.0
    esper.process()

    assert not esper.entity_exists(projectile)
    assert esper.entity_exists(inside)


def test_movement_entities_without_collider_are_not_clamped():
    """Test entities without Collider keep the old unbounded behavior."""
    world_name = "test_movement_no_collider"
    esper.switch_world(world_name)
    esper.clear_database()

    system = MovementSystem()
    esper.add_processor(system)

    entity = esper.create_entity()
    esper.add_component(entity, Position(2.0, 2.0))
    esper.add_component(entity, Velocity(-10.0, -10.0))

    system.dt = 1.0
    esper.process()

    pos = esper.component_for_entity(entity, Position)
    assert pos.x == -8.0
    assert pos.y == -8.0
