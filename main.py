"""Main game loop for Texting of Isaac."""
import time
import sys
import select
import termios
import tty
import esper
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.layout import Layout
from rich.text import Text

from src.game.engine import GameEngine
from src.game.state import GameState
from src.game.dungeon import generate_dungeon
from src.entities.player import create_player
from src.systems.room_manager import RoomManager
from src.config import Config
from src.components.core import Health
from src.components.game import Player, CollectedItems
from src.components.dungeon import Currency
from src.systems.boss_health_bar import BossHealthBarSystem
from src.systems.menu import MenuResult, MenuSystem


def create_game_display(
    engine: GameEngine,
    boss_health_bar_system: BossHealthBarSystem,
    room_manager: RoomManager | None = None,
) -> Layout:
    """Create a Rich display showing the game grid and HUD.

    Args:
        engine: The game engine
        boss_health_bar_system: System for boss health bar display
        room_manager: Optional room manager for floor/room info

    Returns:
        Rich Layout with game and HUD
    """
    # Get boss health bar text (if boss exists)
    boss_health_text = boss_health_bar_system.get_health_bar_text()

    # Get render grid from render system
    grid = engine.render_system.render(engine.world_name)

    # Create table for game grid
    table = Table(show_header=False, show_edge=False, padding=0, box=None)
    for _ in range(Config.ROOM_WIDTH):
        table.add_column(width=1)

    # Add rows to table
    for row in grid:
        cells = []
        for cell in row:
            cells.append(Text(cell['char'], style=cell['color']))
        table.add_row(*cells)

    # Wrap in panel
    game_panel = Panel(table, title="Texting of Isaac", border_style="cyan")

    # Gather live player stats
    esper.switch_world(engine.world_name)
    health_current, health_max = 0, Config.PLAYER_MAX_HP
    coins, bombs = 0, 0
    item_names: list[str] = []
    player_entities = list(esper.get_components(Player, Health))
    if player_entities:
        _, (_, health) = player_entities[0]
        health_current = max(0, int(health.current))
        health_max = int(health.max)
    for _, (player, currency) in esper.get_components(Player, Currency):
        coins = currency.coins
        bombs = currency.bombs
        break
    for _, (player, collected) in esper.get_components(Player, CollectedItems):
        item_names = [item.name for item in collected.items]
        break

    # Create HUD
    hud_text = Text()
    hud_text.append("Controls: ", style="bold")
    hud_text.append("WASD=Move  Arrows=Shoot  E=Bomb  P=Pause  Q=Quit\n", style="white")
    hud_text.append("Health: ", style="bold red")
    hud_text.append("♥" * health_current, style="red")
    hud_text.append("♡" * max(0, health_max - health_current), style="bright_black")
    hud_text.append(f"  Coins: {coins}", style="yellow")
    hud_text.append(f"  Bombs: {bombs}", style="cyan")
    if room_manager is not None:
        room_type = room_manager.current_room.room_type.value
        hud_text.append(f"  Floor: {room_manager.current_floor}  Room: {room_type}", style="magenta")
    if item_names:
        hud_text.append("\nItems: ", style="bold")
        hud_text.append(", ".join(item_names), style="green")

    hud_panel = Panel(hud_text, title="HUD", border_style="yellow")

    # Create layout with optional boss health bar
    if boss_health_text:
        # Display boss health bar above the game grid
        boss_health_display = Text(boss_health_text, style="bold red")
        boss_panel = Panel(boss_health_display, border_style="red", padding=0)

        layout = Layout()
        layout.split_column(
            Layout(boss_panel, size=3),
            Layout(game_panel, size=Config.ROOM_HEIGHT + 2),
            Layout(hud_panel, size=6)
        )
    else:
        # No boss, standard layout
        layout = Layout()
        layout.split_column(
            Layout(game_panel, size=Config.ROOM_HEIGHT + 2),
            Layout(hud_panel, size=6)
        )

    return layout


class InputHandler:
    """Handle keyboard input using non-blocking terminal input."""

    def __init__(self):
        """Initialize input handler."""
        self.move_x = 0
        self.move_y = 0
        self.shoot_x = 0
        self.shoot_y = 0
        self.bomb_pressed = False
        self.quit_pressed = False
        self.pause_pressed = False
        self.restart_pressed = False
        self.pressed_keys = set()

        # Save terminal settings (only if stdin is a terminal)
        self.fd = sys.stdin.fileno()
        self.old_settings = None
        if sys.stdin.isatty():
            self.old_settings = termios.tcgetattr(self.fd)

    def start(self):
        """Set up terminal for raw input."""
        if self.old_settings:
            tty.setcbreak(self.fd)

    def stop(self):
        """Restore terminal settings."""
        if self.old_settings:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_settings)

    def read_input(self):
        """Read available input without blocking."""
        while select.select([sys.stdin], [], [], 0)[0]:
            ch = sys.stdin.read(1)

            # Handle escape sequences (arrow keys)
            if ch == '\x1b':
                # Read the rest of the escape sequence
                if select.select([sys.stdin], [], [], 0.01)[0]:
                    ch2 = sys.stdin.read(1)
                    if ch2 == '[' and select.select([sys.stdin], [], [], 0.01)[0]:
                        ch3 = sys.stdin.read(1)
                        if ch3 == 'A':  # Up arrow
                            self.pressed_keys.add('arrow_up')
                        elif ch3 == 'B':  # Down arrow
                            self.pressed_keys.add('arrow_down')
                        elif ch3 == 'C':  # Right arrow
                            self.pressed_keys.add('arrow_right')
                        elif ch3 == 'D':  # Left arrow
                            self.pressed_keys.add('arrow_left')
                    else:
                        self.pressed_keys.add('\x1b')
                else:
                    self.pressed_keys.add('\x1b')
            else:
                self.pressed_keys.add(ch.lower())

    def update(self):
        """Update input state based on currently pressed keys."""
        # Read new input
        self.read_input()

        # Reset one-shot flags
        self.pause_pressed = False
        self.bomb_pressed = False
        self.restart_pressed = False

        # Check quit
        if 'q' in self.pressed_keys:
            self.quit_pressed = True

        # Check pause
        if 'p' in self.pressed_keys or '\x1b' in self.pressed_keys:
            self.pause_pressed = True

        # Check restart (used on game over / victory screens)
        if 'r' in self.pressed_keys:
            self.restart_pressed = True

        # Check bomb placement
        if 'e' in self.pressed_keys or ' ' in self.pressed_keys:
            self.bomb_pressed = True

        # Reset movement
        self.move_x = 0
        self.move_y = 0
        self.shoot_x = 0
        self.shoot_y = 0

        # WASD movement
        if 'w' in self.pressed_keys:
            self.move_y = -1
        if 's' in self.pressed_keys:
            self.move_y = 1
        if 'a' in self.pressed_keys:
            self.move_x = -1
        if 'd' in self.pressed_keys:
            self.move_x = 1

        # Arrow keys for shooting
        if 'arrow_up' in self.pressed_keys:
            self.shoot_y = -1
        if 'arrow_down' in self.pressed_keys:
            self.shoot_y = 1
        if 'arrow_left' in self.pressed_keys:
            self.shoot_x = -1
        if 'arrow_right' in self.pressed_keys:
            self.shoot_x = 1

        # Clear keys for next frame
        self.pressed_keys.clear()


def build_game(world_name: str):
    """Create a fresh dungeon, engine, player, and room contents."""
    dungeon = generate_dungeon()
    engine = GameEngine(dungeon=dungeon, world_name=world_name)
    esper.switch_world(engine.world_name)

    room_manager = RoomManager(dungeon, current_floor=1)
    esper.add_processor(room_manager, priority=4.8)
    engine.collision_system.room_manager = room_manager
    engine.room_manager = room_manager

    create_player(
        engine.world_name,
        Config.ROOM_WIDTH / 2,
        Config.ROOM_HEIGHT / 2
    )
    room_manager.spawn_room_contents()

    boss_health_bar_system = BossHealthBarSystem(engine.world_name)
    return engine, room_manager, boss_health_bar_system


def main():
    """Run the main game loop."""
    console = Console()
    menu_system = MenuSystem(console)

    # Show main menu before starting
    result = menu_system.show_main_menu()
    if result == MenuResult.QUIT:
        console.print("[green]Thanks for playing![/green]")
        return

    # Create engine and entities
    world_counter = 0
    engine, room_manager, boss_health_bar_system = build_game("tui_world_0")

    # Create input handler
    input_handler = InputHandler()
    input_handler.start()

    # Game loop
    frame_time = 1.0 / Config.FPS
    last_time = time.time()

    paused = False

    try:
        # Use Live display to prevent flashing
        with Live(console=console, auto_refresh=False) as live:
            while engine.running and not input_handler.quit_pressed:
                # Calculate delta time (clamp after pauses/menus)
                current_time = time.time()
                dt = min(current_time - last_time, 0.1)
                last_time = current_time

                # Update input
                input_handler.update()

                # Handle pause toggle
                if input_handler.pause_pressed and not paused:
                    paused = True
                    # Close Live context to let the menu render cleanly
                    live.stop()
                    pause_result = menu_system.show_pause_menu()
                    if pause_result == MenuResult.QUIT:
                        break
                    paused = False
                    input_handler.start()
                    live.start()
                    last_time = time.time()
                    continue

                # Check for game state transitions (victory or game over)
                current_state = engine.game_state_system.current_state

                if current_state in (GameState.VICTORY, GameState.GAME_OVER):
                    # Restart on R
                    if input_handler.restart_pressed:
                        world_counter += 1
                        engine, room_manager, boss_health_bar_system = build_game(
                            f"tui_world_{world_counter}"
                        )
                        last_time = time.time()
                        continue

                    # Display state screen
                    state_text = engine.game_state_system.get_state_screen_text()
                    state_panel = Panel(
                        Text(state_text, style="bold yellow" if current_state == GameState.VICTORY else "bold red"),
                        border_style="yellow" if current_state == GameState.VICTORY else "red",
                        padding=1
                    )
                    live.update(state_panel, refresh=True)
                else:
                    # Normal gameplay
                    # Set input on systems
                    engine.input_system.set_input(
                        input_handler.move_x,
                        input_handler.move_y,
                        input_handler.shoot_x,
                        input_handler.shoot_y,
                        bomb_pressed=input_handler.bomb_pressed,
                    )
                    engine.shooting_system.shoot_x = input_handler.shoot_x
                    engine.shooting_system.shoot_y = input_handler.shoot_y

                    # Update game (engine handles floor transitions internally)
                    engine.update(dt)

                    # Render using Live display (no flashing)
                    layout = create_game_display(engine, boss_health_bar_system, room_manager)
                    live.update(layout, refresh=True)

                # Sleep to maintain FPS
                elapsed = time.time() - current_time
                if elapsed < frame_time:
                    time.sleep(frame_time - elapsed)

    except KeyboardInterrupt:
        console.clear()
        console.print("[yellow]Game stopped by user[/yellow]")

    finally:
        input_handler.stop()
        console.print("[green]Thanks for playing![/green]")


if __name__ == "__main__":
    main()
