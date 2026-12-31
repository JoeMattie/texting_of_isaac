"""Movement system for applying velocity to positions."""
import esper
from src.components.core import Position, Velocity
from src.components.combat import Collider, Projectile
from src.config import Config


class MovementSystem(esper.Processor):
    """Applies velocity to position based on delta time."""

    def __init__(self):
        """Initialize the movement system."""
        super().__init__()
        self.dt = 0.0

    def process(self):
        """Update positions based on velocities and enforce room bounds."""
        min_x = 1.0
        max_x = float(Config.ROOM_WIDTH - 2)
        min_y = 1.0
        max_y = float(Config.ROOM_HEIGHT - 2)

        to_delete = []

        for ent, (pos, vel) in list(esper.get_components(Position, Velocity)):
            pos.x += vel.dx * self.dt
            pos.y += vel.dy * self.dt

            if not esper.has_component(ent, Collider):
                continue

            out_of_bounds = (
                pos.x < min_x or pos.x > max_x or
                pos.y < min_y or pos.y > max_y
            )
            if not out_of_bounds:
                continue

            if esper.has_component(ent, Projectile):
                to_delete.append(ent)
            else:
                pos.x = max(min_x, min(max_x, pos.x))
                pos.y = max(min_y, min(max_y, pos.y))

        for ent in to_delete:
            if esper.entity_exists(ent):
                esper.delete_entity(ent)
