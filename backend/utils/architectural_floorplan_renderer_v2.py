
"""
HousePlan AI - Architectural Floor Plan Renderer V2
"""

import json
import math

from pathlib import Path
from copy import deepcopy

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D

from utils.architectural_wall_generator_v2 import (
    generate_architectural_walls,
)

from utils.floorplan_visualizer_v1 import (
    prepare_visualization_geometry,
    get_room_display_label,
    draw_plot_boundary,
    draw_orientation_labels,
    draw_plot_dimensions,
    ROOM_COLORS,
)

RENDERER_VERSION = "2.0"


def draw_architectural_room(ax, room):

    r = room["rectangle"]

    x, y = r["x"], r["y"]
    width, length = r["width"], r["length"]

    outdoor = room["is_outdoor_space"]

    patch = Rectangle(
        (x, y),
        width,
        length,
        facecolor=ROOM_COLORS.get(
            room["room_type"], "#F1F5F9"
        ),
        edgecolor="#64748B" if outdoor else "none",
        linewidth=1.0 if outdoor else 0,
        linestyle="--" if outdoor else "-",
        hatch=".." if room["room_type"] == "Garden" else None,
        alpha=0.65,
        zorder=2,
    )

    ax.add_patch(patch)

    label = get_room_display_label(room)

    font_size = max(
        5,
        min(10, min(width, length) * 0.8)
    )

    label_text = (
        f"{label}\n"
        f"{width:.1f} x {length:.1f} ft\n"
        f"{room['area_sqft']:.1f} sq ft"
    )

    text = ax.text(
        x + width / 2,
        y + length / 2,
        label_text,
        ha="center",
        va="center",
        fontsize=font_size,
        color="#0F172A",
        zorder=8,
        bbox={
            "facecolor": "white",
            "alpha": 0.75,
            "edgecolor": "none",
            "pad": 1.5,
        } if outdoor else None,
    )

    text.set_clip_path(patch)


def draw_wall_segment(ax, wall):

    coordinate = wall["coordinate"] / 12
    start = wall["start"] / 12
    end = wall["end"] / 12

    thickness = wall["thickness_inches"] / 12

    # Wall thickness is represented in drawing coordinates,
    # not in screen pixels.

    if wall["orientation"] == "horizontal":

        position = (
            start,
            coordinate - thickness / 2,
        )

        width = end - start
        height = thickness

    else:

        position = (
            coordinate - thickness / 2,
            start,
        )

        width = thickness
        height = end - start

    ax.add_patch(
        Rectangle(
            position,
            width,
            height,
            facecolor="#263238",
            edgecolor="none",
            zorder=5,
        )
    )


def draw_window(ax, window):

    c = window["coordinate"] / 12
    start = window["opening_start"] / 12
    end = window["opening_end"] / 12

    if window["orientation"] == "horizontal":

        ax.plot(
            [start, end], [c, c],
            color="#0284C7",
            linewidth=2.5,
            solid_capstyle="butt",
            zorder=7,
        )

        ax.plot(
            [start, end], [c + 0.12, c + 0.12],
            color="#7DD3FC",
            linewidth=1,
            zorder=7,
        )

    else:

        ax.plot(
            [c, c], [start, end],
            color="#0284C7",
            linewidth=2.5,
            solid_capstyle="butt",
            zorder=7,
        )

        ax.plot(
            [c + 0.12, c + 0.12], [start, end],
            color="#7DD3FC",
            linewidth=1,
            zorder=7,
        )


def choose_swing_room(door, room_lookup):

    candidates = [
        room_lookup[room_id]
        for room_id in (door["room_a"], door["room_b"])
        if room_id in room_lookup
    ]

    if not candidates:
        raise ValueError("Door has no indoor room")

    preference = {
        "Bathroom": 1,
        "MasterRoom": 2,
        "CommonRoom": 2,
        "Kitchen": 3,
        "PoojaRoom": 3,
        "Storage": 3,
        "DiningRoom": 4,
        "LivingRoom": 5,
    }

    return min(
        candidates,
        key=lambda room: preference.get(
            room["room_type"], 6
        ),
    )


def draw_door(ax, door, room_lookup):

    coordinate = door["coordinate"] / 12
    start = door["opening_start"] / 12
    end = door["opening_end"] / 12

    radius = end - start

    room = choose_swing_room(door, room_lookup)

    r = room["rectangle"]

    center_x = r["x"] + r["width"] / 2
    center_y = r["y"] + r["length"] / 2

    if door["orientation"] == "horizontal":

        hinge_x, hinge_y = start, coordinate

        sign = 1 if center_y > coordinate else -1

        angles = [
            sign * math.pi / 2 * i / 40
            for i in range(41)
        ]

        leaf_x = hinge_x
        leaf_y = hinge_y + sign * radius

    else:

        hinge_x, hinge_y = coordinate, start

        sign = 1 if center_x > coordinate else -1

        angles = [
            math.pi / 2 - sign * math.pi / 2 * i / 40
            for i in range(41)
        ]

        leaf_x = hinge_x + sign * radius
        leaf_y = hinge_y

    arc_x = [
        hinge_x + radius * math.cos(a)
        for a in angles
    ]

    arc_y = [
        hinge_y + radius * math.sin(a)
        for a in angles
    ]

    color = (
        "#15803D"
        if door["door_type"] == "main_entrance"
        else "#475569"
    )

    ax.plot(
        [hinge_x, leaf_x],
        [hinge_y, leaf_y],
        color=color,
        linewidth=1.3,
        zorder=7,
    )

    ax.plot(
        arc_x,
        arc_y,
        color=color,
        linewidth=0.8,
        zorder=7,
    )

    # Door swing is illustrative, not clearance verified.


def draw_main_entrance_label(ax, door, room_lookup):

    c = door["coordinate"] / 12

    middle = (
        door["opening_start"] + door["opening_end"]
    ) / 24

    room = choose_swing_room(door, room_lookup)

    r = room["rectangle"]

    if door["orientation"] == "horizontal":

        x, y = middle, c

        sign = 1 if r["y"] < c else -1

        label_position = (x, y + sign * 3)

    else:

        x, y = c, middle

        sign = 1 if r["x"] < c else -1

        label_position = (x + sign * 3, y)

    ax.annotate(
        "Main entrance",
        xy=(x, y),
        xytext=label_position,
        ha="center",
        va="center",
        fontsize=8,
        fontweight="bold",
        color="#15803D",
        arrowprops={
            "arrowstyle": "->",
            "color": "#15803D",
        },
        zorder=9,
    )


def draw_architectural_floorplan(
    ax,
    geometry,
    wall_response,
):

    data = prepare_visualization_geometry(geometry)

    room_lookup = {
        room["room_id"]: room
        for room in data["rooms"]
        if not room["is_outdoor_space"]
    }

    draw_plot_boundary(ax, data)

    for room in data["rooms"]:
        draw_architectural_room(ax, room)

    for segment in wall_response["wall_segments"]:
        draw_wall_segment(ax, segment)

    for window in wall_response["windows"]:
        draw_window(ax, window)

    for door in wall_response["doors"]:

        draw_door(ax, door, room_lookup)

        if door["door_type"] == "main_entrance":

            draw_main_entrance_label(
                ax, door, room_lookup
            )

    draw_orientation_labels(ax, data)
    draw_plot_dimensions(ax, data)

    width = data["plot_width"]
    length = data["plot_length"]

    margin = max(width, length) * 0.16

    ax.set_xlim(-margin, width + margin)
    ax.set_ylim(length + margin, -margin)

    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    ax.set_title(
        "HousePlan AI - Architectural Floor Plan",
        fontsize=16,
        fontweight="bold",
        pad=15,
    )

    handles = [
        Line2D(
            [0], [0],
            color="#263238",
            linewidth=5,
            label="Wall",
        ),
        Line2D(
            [0], [0],
            color="#475569",
            linewidth=1.5,
            label="Door swing symbol",
        ),
        Line2D(
            [0], [0],
            color="#0284C7",
            linewidth=3,
            label="Window candidate",
        ),
        Line2D(
            [0], [0],
            color="#15803D",
            linewidth=2,
            label="Main entrance",
        ),
    ]

    ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.02),
        ncol=2,
        frameon=False,
        fontsize=9,
    )

    return ax


def generate_architectural_floorplan(
    response,
    output_directory,
    include_windows=True,
):

    if not response.get("success"):
        raise ValueError("Unsuccessful solver response")

    if not response.get("verification", {}).get("success"):
        raise ValueError("Unverified solver geometry")

    original = deepcopy(response)

    geometry = response["geometry"]
    door_plan = response["door_plan"]

    wall_response = generate_architectural_walls(
        geometry,
        door_plan,
        include_windows=include_windows,
    )

    output_directory = Path(output_directory)

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    files = {}

    fig, ax = plt.subplots(
        figsize=(12, 14),
        facecolor="white",
    )

    try:

        draw_architectural_floorplan(
            ax,
            geometry,
            wall_response,
        )

        fig.text(
            0.5,
            0.025,
            "Conceptual architectural plan | "
            "Nominal dimensions | "
            "Clearances and structural design not verified",
            ha="center",
            fontsize=9,
            color="#64748B",
        )

        for extension in ("png", "svg"):

            path = (
                output_directory
                / f"architectural_floorplan.{extension}"
            )

            fig.savefig(
                path,
                dpi=250,
                bbox_inches="tight",
                facecolor="white",
            )

            files[extension] = str(path)

    finally:

        plt.close(fig)

    if response != original:
        raise RuntimeError("Original geometry was modified")

    json_path = (
        output_directory
        / "architectural_floorplan.json"
    )

    files["json"] = str(json_path)

    result = {
        "version": RENDERER_VERSION,
        "success": True,
        "geometry_modified": False,
        "geometry": deepcopy(geometry),
        "door_plan": deepcopy(door_plan),
        "architectural_walls": wall_response,
        "verification": deepcopy(response["verification"]),
        "walls_rendered": True,
        "doors_rendered": True,
        "window_candidates_rendered": include_windows,
        "swing_clearance_verified": False,
        "outdoor_access_verified": False,
        "architectural_usability_verified": False,
        "files": files,
        "warnings": wall_response["warnings"],
    }

    with json_path.open("w", encoding="utf-8") as file:

        json.dump(result, file, indent=4)

    return result
