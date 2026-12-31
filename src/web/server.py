# src/web/server.py
"""WebSocket server for game state streaming."""
import asyncio
import json
import websockets
import websockets.asyncio.server
from typing import Optional
from src.web.session_manager import SessionManager, GameSession
from src.game.state import GameState
from src.web.protocol import parse_message, ConnectMessage, InputMessage, serialize_message, GameStateMessage, ListSessionsMessage, SessionListMessage


class GameServer:
    """WebSocket server that manages game sessions."""

    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.session_manager = SessionManager()
        self.running = False

    async def run_session_game_loop(self, session: GameSession):
        """Run the game loop for a session."""
        # Initialize game
        await session.initialize_game()

        frame_time = 1.0 / 30  # 30 FPS

        while session.running and self.running:
            try:
                # Stop simulating once the run is over, but keep sending the final state
                if session.engine is not None and session.engine.game_state_system.current_state not in (
                    GameState.VICTORY, GameState.GAME_OVER
                ):
                    await session.update_game(frame_time)

                # Get game state
                state = session.get_game_state()
                state_json = json.dumps(state)

                # Broadcast to all clients
                clients = session.get_all_clients()
                if clients:
                    await asyncio.gather(
                        *[client.send(state_json) for client in clients],
                        return_exceptions=True
                    )
            except Exception as exc:
                print(f"Session {session.session_id} loop error: {exc!r}")

            await asyncio.sleep(frame_time)

    async def handle_client(self, websocket: websockets.asyncio.server.ServerConnection):
        """Handle a client connection."""
        session: Optional[GameSession] = None
        role = None
        game_task = None

        try:
            # Wait for connection message
            message_str = await websocket.recv()
            try:
                message = parse_message(message_str)
            except ValueError as exc:
                await websocket.send(json.dumps({"type": "error", "message": str(exc)}))
                return

            if isinstance(message, ListSessionsMessage):
                # Handle list_sessions request without requiring connect first
                sessions = self.session_manager.get_session_list()
                response = SessionListMessage(sessions=sessions)
                await websocket.send(serialize_message(response))
                return  # Close connection after sending list

            if isinstance(message, ConnectMessage):
                if message.role == "player":
                    # Create new session for player
                    session = self.session_manager.create_session()
                    session.set_player(websocket)
                    role = "player"

                    # Start game loop for this session
                    game_task = asyncio.create_task(self.run_session_game_loop(session))

                elif message.role == "spectator" and message.session_id:
                    # Join existing session as spectator
                    session = self.session_manager.get_session(message.session_id)
                    if session:
                        session.add_spectator(websocket)
                        role = "spectator"
                    else:
                        # Session not found - send error and close
                        error_msg = {"type": "error", "message": "Session not found"}
                        await websocket.send(json.dumps(error_msg))
                        return  # Close connection

                if session:
                    # Send session info
                    response = GameStateMessage(
                        session_id=session.session_id,
                        role=role,
                        status="ready"
                    )
                    await websocket.send(serialize_message(response))

                    # Keep connection alive and handle messages
                    async for msg_str in websocket:
                        try:
                            msg = parse_message(msg_str)
                        except ValueError:
                            continue
                        # Handle input messages from players
                        if isinstance(msg, InputMessage) and role == "player":
                            session.handle_input(msg.key, msg.action)

        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            # Cleanup on disconnect
            if session:
                if role == "spectator":
                    session.remove_spectator(websocket)
                elif role == "player":
                    # Clean up player session
                    session.running = False
                    if game_task:
                        game_task.cancel()
                    self.session_manager.remove_session(session.session_id)

    async def start(self):
        """Start the WebSocket server."""
        self.running = True
        async with websockets.serve(self.handle_client, self.host, self.port):
            print(f"WebSocket server running on ws://{self.host}:{self.port}")
            # Keep server running
            while self.running:
                await asyncio.sleep(0.1)
