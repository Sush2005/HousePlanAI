"""
HousePlan AI - Floor Plan Visualizer V1

Renders solver-generated geometry without modifying
room positions or dimensions.
"""

import json
import math

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from matplotlib.patches import Rectangle, Patch


VISUALIZER_VERSION = "1.0"

INCHES_PER_FOOT = 12

ROOM_COLORS = {
    "LivingRoom": "#BAE6FD",
    "MasterRoom": "#FECACA",
    "CommonRoom": "#C7D2FE",
    "Kitchen": "#FED7AA",
    "Bathroom": "#BFDBFE",
    "DiningRoom": "#FEF08A",
    "Storage": "#E5E7EB",
    "PoojaRoom": "#E9D5FF",
    "Garden": "#BBF7D0",
    "Parking": "#D1D5DB",
}

ROOM_LABELS = {
    "LivingRoom": "Living Room",
    "MasterRoom": "Master Bedroom",
    "CommonRoom": "Bedroom",
    "Kitchen": "Kitchen",
    "Bathroom": "Bathroom",
    "DiningRoom": "Dining Room",
    "Storage": "Storage",
    "PoojaRoom": "Pooja Room",
    "Garden": "Garden",
    "Parking": "Parking",
}


def load_geometry_response(file_path):

    path = Path(file_path)

    if not path.is_file():

        raise FileNotFoundError(
            f"Geometry file not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:

        response = json.load(file)

    if response.get("success") is not True:

        raise ValueError(
            "Cannot visualize an unsuccessful solver response."
        )

    if not response.get("geometry"):

        raise ValueError(
            "Geometry is missing from the response."
        )

    return response


def extract_rectangle(record):

    geometry = record.get(
        "geometry_inches",
        record,
    )

    required = ("x", "y", "width", "length")

    for key in required:

        if key not in geometry:

            raise ValueError(
                f"Missing geometry field: {key}"
            )

        value = geometry[key]

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):

            raise ValueError(
                f"Invalid geometry value: {key}"
            )

    x = geometry["x"]
    y = geometry["y"]
    width = geometry["width"]
    length = geometry["length"]

    if x < 0 or y < 0:

        raise ValueError(
            "Negative room coordinates are not allowed."
        )

    if width <= 0 or length <= 0:

        raise ValueError(
            "Room dimensions must be positive."
        )

    return {
        "x": x,
        "y": y,
        "width": width,
        "length": length,
        "x_end": x + width,
        "y_end": y + length,
    }


def rectangle_to_feet(rectangle):

    return {
        key: value / INCHES_PER_FOOT
        for key, value in rectangle.items()
    }


def extract_plot_dimensions(geometry):

    plot = geometry["plot"]

    if "geometry_inches" in plot:

        plot = plot["geometry_inches"]

    elif "dimensions_inches" in plot:

        plot = plot["dimensions_inches"]

    if "width_inches" in plot:

        width = plot["width_inches"]
        length = plot["length_inches"]

    elif "width_ft" in plot:

        width = plot["width_ft"] * 12
        length = plot["length_ft"] * 12

    else:

        width = plot["width"]
        length = plot["length"]

        unit = plot.get(
            "unit",
            geometry.get("unit", "inch"),
        )

        if unit in ("ft", "feet"):

            width *= 12
            length *= 12

        elif unit not in ("inch", "inches", "in"):

            raise ValueError(
                f"Unsupported plot unit: {unit}"
            )

    if width <= 0 or length <= 0:

        raise ValueError(
            "Invalid plot dimensions."
        )

    return width / 12, length / 12


def extract_building_rectangle(geometry):

    building = geometry.get(
        "building_footprint"
    )

    if building is None:

        building = geometry.get("building")

    if building is None:

        raise ValueError(
            "Building footprint is missing."
        )

    return rectangle_to_feet(
        extract_rectangle(building)
    )


def prepare_visualization_geometry(geometry):

    plot_width, plot_length = (
        extract_plot_dimensions(geometry)
    )

    building = extract_building_rectangle(
        geometry
    )

    rooms = []

    room_ids = set()

    for room in geometry["rooms"]:

        room_id = room["room_id"]

        if room_id in room_ids:

            raise ValueError(
                f"Duplicate room ID: {room_id}"
            )

        room_ids.add(room_id)

        room_type = room.get(
            "room_type",
            room.get("type"),
        )

        if room_type is None:

            raise ValueError(
                f"Room type missing: {room_id}"
            )

        rectangle = rectangle_to_feet(
            extract_rectangle(room)
        )

        if (
            rectangle["x_end"] > plot_width + 1e-6
            or rectangle["y_end"] > plot_length + 1e-6
        ):

            raise ValueError(
                f"Room outside plot: {room_id}"
            )

        rooms.append({
            "room_id": room_id,
            "room_type": room_type,
            "is_outdoor_space": room.get(
                "is_outdoor_space",
                room_type in ("Garden", "Parking"),
            ),
            "attached_to": room.get("attached_to"),
            "rectangle": rectangle,
            "area_sqft": (
                rectangle["width"]
                * rectangle["length"]
            ),
        })

    if not rooms:

        raise ValueError(
            "No rooms available for visualization."
        )

    return {
        "plot_width": plot_width,
        "plot_length": plot_length,
        "building": building,
        "rooms": rooms,
        "area_summary": geometry.get(
            "area_summary",
            {},
        ),
    }
# ============================================================
# FLOOR PLAN DRAWING
# ============================================================

def format_room_dimensions(width, length):

    return f"{width:.1f} x {length:.1f} ft"


def get_room_display_label(room):

    room_type = room["room_type"]

    if room_type == "Bathroom":

        if room.get("attached_to"):

            return "Attached Bath"

    return ROOM_LABELS.get(
        room_type,
        room_type,
    )


def draw_plot_boundary(ax, data):

    width = data["plot_width"]
    length = data["plot_length"]

    patch = Rectangle(
        (0, 0),
        width,
        length,
        facecolor="#F8FAFC",
        edgecolor="#475569",
        linewidth=1.8,
        linestyle="--",
        zorder=1,
    )

    ax.add_patch(patch)


def draw_building_footprint(ax, data):

    building = data["building"]

    patch = Rectangle(
        (
            building["x"],
            building["y"],
        ),
        building["width"],
        building["length"],
        facecolor="#F1F5F9",
        edgecolor="#334155",
        linewidth=2.2,
        zorder=2,
    )

    ax.add_patch(patch)


def draw_room(ax, room):

    rectangle = room["rectangle"]

    x = rectangle["x"]
    y = rectangle["y"]

    width = rectangle["width"]
    length = rectangle["length"]

    room_type = room["room_type"]

    color = ROOM_COLORS.get(
        room_type,
        "#E2E8F0",
    )

    patch = Rectangle(
        (x, y),
        width,
        length,
        facecolor=color,
        edgecolor="#334155",
        linewidth=1.4,
        linestyle=(
            "--"
            if room["is_outdoor_space"]
            else "-"
        ),
        hatch=(
            ".."
            if room_type == "Garden"
            else None
        ),
        zorder=3,
    )

    ax.add_patch(patch)

    label = get_room_display_label(room)

    dimensions = format_room_dimensions(
        width,
        length,
    )

    area = room["area_sqft"]

    # Smaller rooms receive smaller labels.

    font_size = max(
        4,
        min(
            9,
            min(width, length) * 0.65,
        ),
    )

    if min(width, length) < 6:

        label_text = (
            f"{label}\n"
            f"{dimensions}"
        )

    else:

        label_text = (
            f"{label}\n"
            f"{dimensions}\n"
            f"{area:.1f} sq ft"
        )

    text = ax.text(
        x + width / 2,
        y + length / 2,
        label_text,
        ha="center",
        va="center",
        fontsize=font_size,
        color="#0F172A",
        fontweight="normal",
        zorder=4,
    )

    text.set_clip_path(patch)


def draw_orientation_labels(ax, data):

    width = data["plot_width"]
    length = data["plot_length"]

    margin = max(width, length) * 0.035

    labels = [
        (
            width / 2,
            -margin,
            "REAR",
            0,
        ),
        (
            width / 2,
            length + margin,
            "FRONT",
            0,
        ),
        (
            -margin,
            length / 2,
            "LEFT",
            90,
        ),
        (
            width + margin,
            length / 2,
            "RIGHT",
            -90,
        ),
    ]

    for x, y, label, rotation in labels:

        ax.text(
            x,
            y,
            label,
            rotation=rotation,
            ha="center",
            va="center",
            fontsize=10,
            fontweight="bold",
            color="#334155",
        )


def draw_plot_dimensions(ax, data):

    width = data["plot_width"]
    length = data["plot_length"]

    offset = max(width, length) * 0.09

    ax.annotate(
        "",
        xy=(width, -offset),
        xytext=(0, -offset),
        arrowprops={
            "arrowstyle": "<->",
            "color": "#64748B",
            "linewidth": 1,
        },
    )

    ax.text(
        width / 2,
        -offset * 1.2,
        f"{width:.1f} ft",
        ha="center",
        va="center",
        fontsize=9,
    )

    ax.annotate(
        "",
        xy=(width + offset, length),
        xytext=(width + offset, 0),
        arrowprops={
            "arrowstyle": "<->",
            "color": "#64748B",
            "linewidth": 1,
        },
    )

    ax.text(
        width + offset * 1.2,
        length / 2,
        f"{length:.1f} ft",
        rotation=-90,
        ha="center",
        va="center",
        fontsize=9,
    )


def create_room_legend(ax, data):

    room_types = sorted({
        room["room_type"]
        for room in data["rooms"]
    })

    handles = [
        Patch(
            facecolor=ROOM_COLORS.get(
                room_type,
                "#E2E8F0",
            ),
            edgecolor="#334155",
            label=ROOM_LABELS.get(
                room_type,
                room_type,
            ),
        )
        for room_type in room_types
    ]

    ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.03),
        ncol=3,
        fontsize=8,
        frameon=False,
    )


def draw_floorplan(
    ax,
    data,
    title="HousePlan AI",
    show_legend=True,
):

    draw_plot_boundary(ax, data)

    draw_building_footprint(ax, data)

    for room in data["rooms"]:

        draw_room(ax, room)

    draw_orientation_labels(ax, data)

    draw_plot_dimensions(ax, data)

    width = data["plot_width"]
    length = data["plot_length"]

    margin = max(width, length) * 0.16

    ax.set_xlim(
        -margin,
        width + margin,
    )

    # Preserve solver coordinate system:
    # origin at top-left, y increasing downwards.

    ax.set_ylim(
        length + margin,
        -margin,
    )

    ax.set_aspect(
        "equal",
        adjustable="box",
    )

    ax.set_title(
        title,
        fontsize=14,
        fontweight="bold",
        pad=15,
    )

    ax.axis("off")

    if show_legend:

        create_room_legend(ax, data)

    return ax
# ============================================================
# FLOOR PLAN EXPORT
# ============================================================

def save_floorplan(
    geometry,
    output_path,
    title="HousePlan AI",
):

    data = prepare_visualization_geometry(
        geometry
    )

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    fig, ax = plt.subplots(
        figsize=(10, 12),
        facecolor="white",
    )

    try:

        draw_floorplan(
            ax,
            data,
            title=title,
        )

        fig.text(
            0.5,
            0.025,
            "Solver geometry preview - "
            "walls, doors and circulation pending",
            ha="center",
            fontsize=9,
            color="#64748B",
        )

        fig.savefig(
            output_path,
            dpi=200,
            bbox_inches="tight",
            facecolor="white",
        )

    finally:

        plt.close(fig)

    return str(output_path)


def save_floorplan_comparison(
    baseline_geometry,
    optimized_geometry,
    output_path,
    optimization=None,
):

    baseline = prepare_visualization_geometry(
        baseline_geometry
    )

    optimized = prepare_visualization_geometry(
        optimized_geometry
    )

    if (
        baseline["plot_width"]
        != optimized["plot_width"]
        or baseline["plot_length"]
        != optimized["plot_length"]
    ):

        raise ValueError(
            "Comparison requires identical plot dimensions."
        )

    output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    fig, axes = plt.subplots(
        1,
        2,
        figsize=(18, 10),
        facecolor="white",
    )

    try:

        draw_floorplan(
            axes[0],
            baseline,
            title="Baseline Layout",
            show_legend=False,
        )

        draw_floorplan(
            axes[1],
            optimized,
            title="Optimized Layout",
            show_legend=False,
        )

        fig.suptitle(
            "HousePlan AI - Geometry Comparison",
            fontsize=18,
            fontweight="bold",
        )

        baseline_area = baseline[
            "area_summary"
        ]

        optimized_area = optimized[
            "area_summary"
        ]

        baseline_utilization = baseline_area.get(
            "room_utilization_percentage",
            0,
        )

        optimized_utilization = optimized_area.get(
            "room_utilization_percentage",
            0,
        )

        axes[0].text(
            0.5,
            -0.025,
            f"Plot utilization: "
            f"{baseline_utilization:.2f}%",
            transform=axes[0].transAxes,
            ha="center",
            fontsize=11,
        )

        axes[1].text(
            0.5,
            -0.025,
            f"Plot utilization: "
            f"{optimized_utilization:.2f}%",
            transform=axes[1].transAxes,
            ha="center",
            fontsize=11,
        )

        if optimization:

            baseline_penalty = optimization[
                "baseline_penalty"
            ]

            final_penalty = optimization[
                "final_penalty"
            ]

            improvement = optimization[
                "improvement_percentage"
            ]

            summary = (
                f"Objective penalty: "
                f"{baseline_penalty:,} -> "
                f"{final_penalty:,} | "
                f"Reduction: {improvement:.2f}%"
            )

            fig.text(
                0.5,
                0.045,
                summary,
                ha="center",
                fontsize=12,
                fontweight="bold",
                color="#166534",
            )

        fig.text(
            0.5,
            0.015,
            "Geometry preview only - "
            "not a construction-ready floor plan",
            ha="center",
            fontsize=9,
            color="#64748B",
        )

        fig.subplots_adjust(
            top=0.88,
            bottom=0.13,
            wspace=0.08,
        )

        fig.savefig(
            output_path,
            dpi=200,
            bbox_inches="tight",
            facecolor="white",
        )

    finally:

        plt.close(fig)

    return str(output_path)


def generate_floorplan_visualizations(
    response,
    output_directory,
):

    if response.get("success") is not True:

        raise ValueError(
            "Solver response was unsuccessful."
        )

    if not response.get(
        "verification", {}
    ).get("success"):

        raise ValueError(
            "Solver geometry is not verified."
        )

    output_directory = Path(
        output_directory
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    optimized = response["geometry"]

    baseline = response.get(
        "baseline_geometry"
    )

    files = {}

    for extension in ("png", "svg"):

        files[f"optimized_{extension}"] = (
            save_floorplan(
                optimized,
                output_directory
                / f"optimized_floorplan.{extension}",
                title="HousePlan AI - Optimized Layout",
            )
        )

        if baseline is not None:

            files[f"baseline_{extension}"] = (
                save_floorplan(
                    baseline,
                    output_directory
                    / f"baseline_floorplan.{extension}",
                    title="HousePlan AI - Baseline Layout",
                )
            )

            files[f"comparison_{extension}"] = (
                save_floorplan_comparison(
                    baseline,
                    optimized,
                    output_directory
                    / f"floorplan_comparison.{extension}",
                    optimization=response.get(
                        "optimization"
                    ),
                )
            )

    return {
        "version": VISUALIZER_VERSION,
        "success": True,
        "geometry_modified": False,
        "doors_rendered": False,
        "files": files,
        "total_files": len(files),
    }