"""Render a list of RoomBox objects (from Stage 1 or Stage 2 output) as a
floor plan image using matplotlib. Deliberately simple/schematic — swap for a
real rendering pipeline (SVG with wall thickness, doors, etc.) once you're
past the pipeline-correctness phase and into the UI phase."""
from __future__ import annotations

import matplotlib.patches as patches
import matplotlib.pyplot as plt

from utils.vectorize import RoomBox

ROOM_COLORS = {
    "LivingRoom": "#ffe080", "MasterRoom": "#80c0ff", "Kitchen": "#ffa0a0",
    "Bathroom": "#a0ffa0", "Bedroom": "#c8a0ff", "Balcony": "#ffffa0",
    "DiningRoom": "#a0ffff", "Storage": "#c0c0c0", "Hallway": "#e0e0e0", "Unknown": "#f0f0f0",
}


def render_floorplan(rooms: list[RoomBox], out_path: str, title: str | None = None):
    fig, ax = plt.subplots(figsize=(6, 6))
    for r in rooms:
        color = ROOM_COLORS.get(r.room_type, "#f0f0f0")
        x = r.center_x - r.width / 2
        y = r.center_y - r.height / 2
        rect = patches.Rectangle(
            (x, y), r.width, r.height,
            linewidth=1.2, edgecolor="black", facecolor=color, alpha=0.85,
        )
        ax.add_patch(rect)
        ax.text(r.center_x, r.center_y, r.room_type, ha="center", va="center", fontsize=8)

    ax.set_xlim(0, 1)
    ax.set_ylim(1, 0)  # image-style coordinates: y grows downward
    ax.set_aspect("equal")
    ax.axis("off")
    if title:
        ax.set_title(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
