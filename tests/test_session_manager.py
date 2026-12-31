# tests/test_session_manager.py
import pytest
import esper
from src.web.session_manager import GameSession, SessionManager
from src.game.engine import GameEngine


def test_create_new_session():
    """Test creating a new game session."""
    manager = SessionManager()

    session = manager.create_session()

    assert session.session_id is not None
    assert len(session.session_id) > 0
    assert session.player_client is None
    assert len(session.spectator_clients) == 0
    assert session.running is True


def test_get_session_by_id():
    """Test retrieving session by ID."""
    manager = SessionManager()
    session = manager.create_session()

    retrieved = manager.get_session(session.session_id)

    assert retrieved == session


def test_get_nonexistent_session_returns_none():
    """Test getting nonexistent session returns None."""
    manager = SessionManager()

    result = manager.get_session("nonexistent")

    assert result is None


def test_add_player_to_session():
    """Test adding player client to session."""
    manager = SessionManager()
    session = manager.create_session()

    mock_websocket = object()
    session.set_player(mock_websocket)

    assert session.player_client == mock_websocket


def test_add_spectator_to_session():
    """Test adding spectator client to session."""
    manager = SessionManager()
    session = manager.create_session()

    mock_websocket = object()
    session.add_spectator(mock_websocket)

    assert mock_websocket in session.spectator_clients


def test_remove_spectator_from_session():
    """Test removing spectator client."""
    manager = SessionManager()
    session = manager.create_session()
    mock_websocket = object()
    session.add_spectator(mock_websocket)

    session.remove_spectator(mock_websocket)

    assert mock_websocket not in session.spectator_clients


def test_session_cleanup():
    """Test session cleanup removes from manager."""
    manager = SessionManager()
    session = manager.create_session()
    session_id = session.session_id

    manager.remove_session(session_id)

    assert manager.get_session(session_id) is None


@pytest.mark.asyncio
async def test_session_player_can_shoot():
    """Pressed shoot keys must reach ShootingSystem (regression: web player couldn't shoot)."""
    from src.components.combat import Projectile

    session = GameSession("shoot_test")
    await session.initialize_game()
    session.handle_input("ArrowRight", "press")
    await session.update_game(1.0 / 30.0)

    esper.switch_world(session.world_name)
    projectiles = list(esper.get_components(Projectile))
    assert len(projectiles) >= 1


@pytest.mark.asyncio
async def test_session_holding_bomb_key_places_only_one_bomb():
    """Holding the bomb key should consume exactly one bomb (edge-triggered)."""
    from src.components.dungeon import Currency
    from src.components.core import Position
    from src.components.game import Player

    session = GameSession("bomb_test")
    await session.initialize_game()
    session.handle_input("e", "press")
    for _ in range(4):
        await session.update_game(1.0 / 30.0)

    esper.switch_world(session.world_name)
    currency = None
    for _, (player, cur) in esper.get_components(Player, Currency):
        currency = cur
        break
    assert currency is not None
    assert currency.bombs == 2  # started with 3, exactly one consumed


@pytest.mark.asyncio
async def test_session_state_has_start_minimap_and_room_position():
    session = GameSession("minimap_test")
    await session.initialize_game()
    state = session.get_game_state()

    assert state["room"]["position"] == [0, 0]
    assert state["session"]["roomPosition"] == [0, 0]
    assert any(r["type"] == "start" and r["x"] == 0 and r["y"] == 0 for r in state["session"]["minimap"])
