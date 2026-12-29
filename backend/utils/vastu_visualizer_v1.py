
"""
HousePlan AI - Vastu Visualizer V1

Independent directional analysis visualization.
Does not modify the architectural floor plan.
"""

import json

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from matplotlib.patches import Rectangle, Patch

from utils.vastu_evaluator_v1 import (
    load_vastu_floorplan,
    extract_plot_reference,
    extract_building_reference,
    evaluate_floorplan_vastu,
    save_vastu_report,
)


VISUALIZER_VERSION = "1.0"


ROOM_LABELS = {
    "LivingRoom": "Living Room",
    "MasterRoom": "Master Bedroom",
    "CommonRoom": "Bedroom",
    "Kitchen": "Kitchen",
    "Bathroom": "Bathroom",
    "DiningRoom": "Dining Room",
    "PoojaRoom": "Pooja Room",
    "Storage": "Storage",
    "Garden": "Garden",
    "Parking": "Parking",
}


COMPATIBILITY_COLORS = {
    "excellent_match": "#BBF7D0",
    "good_match": "#DBEAFE",
    "partial_match": "#FEF3C7",
    "low_match": "#FECACA",
    "not_evaluated": "#E5E7EB",
}


# =========================================================
# 1. UNIT CONVERSION
# =========================================================

def inches_to_feet(value):

    return value / 12.0


def rectangle_to_feet(rectangle):

    return {
        "x": inches_to_feet(rectangle["x"]),
        "y": inches_to_feet(rectangle["y"]),
        "width": inches_to_feet(rectangle["width"]),
        "length": inches_to_feet(rectangle["length"]),
    }


# =========================================================
# 2. COMPATIBILITY COLOUR
# =========================================================

def get_compatibility_color(score):

    if score is None:

        return COMPATIBILITY_COLORS[
            "not_evaluated"
        ]

    if score >= 90:

        return COMPATIBILITY_COLORS[
            "excellent_match"
        ]

    if score >= 75:

        return COMPATIBILITY_COLORS[
            "good_match"
        ]

    if score >= 50:

        return COMPATIBILITY_COLORS[
            "partial_match"
        ]

    return COMPATIBILITY_COLORS[
        "low_match"
    ]


# =========================================================
# 3. PLOT AND BUILDING BOUNDARIES
# =========================================================

def draw_boundary(
    ax,
    rectangle,
    color,
    linewidth=2,
    linestyle="-",
):

    rect = rectangle_to_feet(rectangle)

    patch = Rectangle(
        (rect["x"], rect["y"]),
        rect["width"],
        rect["length"],
        fill=False,
        edgecolor=color,
        linewidth=linewidth,
        linestyle=linestyle,
        zorder=5,
    )

    ax.add_patch(patch)

    return patch


# =========================================================
# 4. DRAW ROOM COMPATIBILITY
# =========================================================

def draw_room(
    ax,
    room,
    evaluation,
):

    rect = rectangle_to_feet(
        room["geometry_inches"]
    )

    score = evaluation.get(
        "compatibility_score",
        evaluation.get("score"),
    )

    color = get_compatibility_color(score)

    patch = Rectangle(
        (rect["x"], rect["y"]),
        rect["width"],
        rect["length"],
        facecolor=color,
        edgecolor="#334155",
        linewidth=1.8,
        zorder=2,
    )

    ax.add_patch(patch)

    center_x = (
        rect["x"] + rect["width"] / 2
    )

    center_y = (
        rect["y"] + rect["length"] / 2
    )

    room_type = room["room_type"]

    name = ROOM_LABELS.get(
        room_type,
        room_type,
    )

    direction = evaluation.get(
        "center_direction",
        "N/A",
    )

    score_text = (
        f"{score:.1f}%"
        if score is not None
        else "Not evaluated"
    )

    if room_type == "MasterRoom":

        name = "Master\nBedroom"

    elif room_type == "LivingRoom":

        name = "Living\nRoom"

    elif room_type == "DiningRoom":

        name = "Dining\nRoom"

    label = (
        f"{name}\n"
        f"{direction} | {score_text}"
    )

    font_size = max(
        5,
        min(
            9,
            min(
                rect["width"],
                rect["length"],
            ) * 0.9,
        ),
    )

    text = ax.text(
        center_x,
        center_y,
        label,
        ha="center",
        va="center",
        fontsize=font_size,
        color="#0F172A",
        fontweight="normal",
        bbox={
            "facecolor": color,
            "edgecolor": "none",
            "alpha": 0.95,
            "pad": 2,
        },
        zorder=12,
    )

    text.set_clip_path(patch)
    text.set_clip_on(True)


# =========================================================
# 5. DIRECTIONAL GRID
# =========================================================

def draw_direction_zones(
    ax,
    zones,
    color="#64748B",
    alpha=0.6,
):

    for zone in zones:

        rect = rectangle_to_feet(zone)

        patch = Rectangle(
            (rect["x"], rect["y"]),
            rect["width"],
            rect["length"],
            fill=False,
            edgecolor=color,
            linestyle="--",
            linewidth=1,
            alpha=alpha,
            zorder=6,
        )

        ax.add_patch(patch)

        ax.text(
            rect["x"] + rect["width"] * 0.05,
            rect["y"] + rect["length"] * 0.06,
            zone["direction"],
            ha="left",
            va="top",
            fontsize=9,
            fontweight="bold",
            color=color,
            bbox={
                "facecolor": "white",
                "edgecolor": "none",
                "alpha": 0.85,
                "pad": 1.5,
            },
            zorder=8,
        )


# =========================================================
# 6. ORIENTATION-AWARE COMPASS
# =========================================================

def draw_compass(ax, compass):

    compass_ax = ax.inset_axes(
        [0.79, 0.80, 0.20, 0.20]
    )

    compass_ax.set_xlim(-1.3, 1.3)

    compass_ax.set_ylim(-1.3, 1.3)

    compass_ax.set_aspect("equal")

    compass_ax.axis("off")

    compass_ax.set_facecolor("white")

    positions = {
        "top": (0, 0.75),
        "bottom": (0, -0.75),
        "left": (-0.75, 0),
        "right": (0.75, 0),
    }

    for side, (x, y) in positions.items():

        direction = compass[side]

        color = (
            "#DC2626"
            if direction == "N"
            else "#334155"
        )

        compass_ax.annotate(
            "",
            xy=(x, y),
            xytext=(0, 0),
            arrowprops={
                "arrowstyle": "-|>",
                "color": color,
                "linewidth": 1.8,
            },
        )

        compass_ax.text(
            x * 1.35,
            y * 1.35,
            direction,
            ha="center",
            va="center",
            fontsize=10,
            fontweight="bold",
            color=color,
        )

    compass_ax.scatter(
        [0],
        [0],
        color="#334155",
        s=10,
    )


# =========================================================
# 7. LEGEND
# =========================================================

def draw_compatibility_legend(ax):

    entries = [

        Patch(
            facecolor=COMPATIBILITY_COLORS[
                "excellent_match"
            ],
            label="Excellent: 90-100",
        ),

        Patch(
            facecolor=COMPATIBILITY_COLORS[
                "good_match"
            ],
            label="Good: 75-<90",
        ),

        Patch(
            facecolor=COMPATIBILITY_COLORS[
                "partial_match"
            ],
            label="Partial: 50-<75",
        ),

        Patch(
            facecolor=COMPATIBILITY_COLORS[
                "low_match"
            ],
            label="Low: 0-<50",
        ),

        Patch(
            facecolor=COMPATIBILITY_COLORS[
                "not_evaluated"
            ],
            label="Not evaluated",
        ),

    ]

    ax.legend(
        handles=entries,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.08),
        ncol=3,
        fontsize=8,
        frameon=False,
    )


# =========================================================
# 8. SUMMARY AND ROOM-WISE REPORT
# =========================================================

def draw_summary_panel(
    ax,
    report,
):

    ax.axis("off")

    summary = report["summary"]

    score = summary["overall_score"]

    ax.text(
        0.02,
        0.97,
        "VASTU COMPATIBILITY",
        fontsize=15,
        fontweight="bold",
        transform=ax.transAxes,
    )

    ax.text(
        0.02,
        0.87,
        f"{score:.2f} / 100",
        fontsize=30,
        fontweight="bold",
        color="#0F172A",
        transform=ax.transAxes,
    )

    level = summary[
        "compliance_level"
    ].replace("_", " ").title()

    ax.text(
        0.02,
        0.81,
        level,
        fontsize=12,
        transform=ax.transAxes,
    )

    ax.text(
        0.02,
        0.75,
        "Plot facing: "
        + report["plot_facing"].title(),
        fontsize=11,
        transform=ax.transAxes,
    )

    ax.text(
        0.02,
        0.70,
        (
            f"Evaluated rooms: "
            f"{summary['evaluated_rooms']}"
            f"/{summary['total_rooms']}"
        ),
        fontsize=10,
        transform=ax.transAxes,
    )

    ax.text(
        0.02,
        0.65,
        (
            "Rooms needing improvement: "
            f"{summary['rooms_needing_improvement']}"
        ),
        fontsize=10,
        transform=ax.transAxes,
    )

    ax.text(
        0.02,
        0.59,
        "ROOM-WISE COMPATIBILITY",
        fontsize=11,
        fontweight="bold",
        transform=ax.transAxes,
    )

    evaluations = report["room_evaluations"]

    row_height = min(
        0.065,
        0.50 / max(1, len(evaluations)),
    )

    y = 0.53

    for room in evaluations:

        name = ROOM_LABELS.get(
            room["room_type"],
            room["room_type"],
        )

        score = room.get(
            "compatibility_score",
            room.get("score"),
        )

        direction = room.get(
            "center_direction",
            "N/A",
        )

        score_text = (
            f"{score:.1f}%"
            if score is not None
            else "N/A"
        )

        ax.add_patch(
            Rectangle(
                (0.02, y - 0.008),
                0.035,
                0.025,
                transform=ax.transAxes,
                facecolor=get_compatibility_color(
                    score
                ),
                edgecolor="#64748B",
                linewidth=0.5,
            )
        )

        ax.text(
            0.08,
            y,
            f"{name} ({room['room_id']})",
            fontsize=8,
            transform=ax.transAxes,
        )

        ax.text(
            0.77,
            y,
            direction,
            fontsize=9,
            ha="center",
            transform=ax.transAxes,
        )

        ax.text(
            0.98,
            y,
            score_text,
            fontsize=9,
            fontweight="bold",
            ha="right",
            transform=ax.transAxes,
        )

        y -= row_height


# =========================================================
# 9. MAIN VISUALIZATION
# =========================================================

def generate_vastu_visualization(
    floorplan,
    output_directory,
    plot_facing=None,
    show_direction_grid=False,
):

    floorplan_data = load_vastu_floorplan(
        floorplan
    )

    geometry = floorplan_data["geometry"]

    report = evaluate_floorplan_vastu(
        floorplan_data,
        plot_facing=plot_facing,
    )

    if not report["success"]:

        raise ValueError(
            "Vastu evaluation unsuccessful."
        )

    output_directory = Path(
        output_directory
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    plot = extract_plot_reference(
        geometry["plot"]
    )

    building = extract_building_reference(
        geometry["building_footprint"]
    )

    mapping = report["direction_mapping"]

    evaluations = {

        room["room_id"]: room

        for room in report[
            "room_evaluations"
        ]
    }

    fig, (plan_ax, summary_ax) = (
        plt.subplots(
            1,
            2,
            figsize=(16, 10),
            gridspec_kw={
                "width_ratios": [1.6, 1]
            },
        )
    )

    try:

        fig.patch.set_facecolor("white")

        fig.suptitle(
            "HOUSEPLAN AI - VASTU ANALYSIS",
            fontsize=21,
            fontweight="bold",
            color="#0F172A",
        )

        plot_ft = rectangle_to_feet(plot)

        plot_width = plot_ft["width"]

        plot_length = plot_ft["length"]

        margin = max(
            plot_width,
            plot_length,
        ) * 0.08

        plan_ax.add_patch(
            Rectangle(
                (
                    plot_ft["x"],
                    plot_ft["y"],
                ),
                plot_width,
                plot_length,
                facecolor="#F8FAFC",
                edgecolor="none",
                zorder=0,
            )
        )

        # Draw original room geometry.

        for room in geometry["rooms"]:

            evaluation = evaluations.get(
                room["room_id"],
                {},
            )

            draw_room(
                plan_ax,
                room,
                evaluation,
            )

        # Building boundary.

        draw_boundary(
            plan_ax,
            building,
            color="#0F172A",
            linewidth=2.5,
        )

        # Plot boundary.

        draw_boundary(
            plan_ax,
            plot,
            color="#64748B",
            linewidth=1.5,
            linestyle="--",
        )

        # Indoor directional reference frame.

        if show_direction_grid:

            draw_direction_zones(
                plan_ax,
                mapping["building_zones"],
            )

        # Plot coordinates: y increases downwards.

        plan_ax.set_xlim(
            plot_ft["x"] - margin,
            plot_ft["x"]
            + plot_width
            + margin,
        )

        plan_ax.set_ylim(
            plot_ft["y"]
            + plot_length
            + margin,
            plot_ft["y"] - margin,
        )

        plan_ax.set_aspect("equal")

        plan_ax.set_xlabel(
            "Width (ft)"
        )

        plan_ax.set_ylabel(
            "Length (ft)"
        )

        plan_ax.set_title(
            "Building directional zones"
            if show_direction_grid
            else "Room-wise Vastu compatibility",
            fontsize=12,
            pad=12,
        )

        # Compass uses actual plot orientation.

        draw_compass(
            plan_ax,
            report["compass"],
        )

        # Front of the plot is at the bottom.

        plan_ax.text(
            plot_ft["x"] + plot_width / 2,
            plot_ft["y"]
            + plot_length
            + margin * 0.45,
            (
                report["plot_facing"].upper()
                + "-FACING PLOT FRONT"
            ),
            ha="center",
            va="center",
            fontsize=9,
            fontweight="bold",
        )

        draw_compatibility_legend(
            plan_ax
        )

        draw_summary_panel(
            summary_ax,
            report,
        )

        fig.text(
            0.5,
            0.025,
            (
                "Traditional directional guidelines "
                "only. Not scientifically validated "
                "or engineering verified."
            ),
            ha="center",
            fontsize=9,
            color="#64748B",
        )

        fig.text(
            0.5,
            0.045,
            (
                "Analysis schematic: doors, windows "
                "and structural details are omitted. "
                "Outdoor spaces use plot-based scoring."
            ),
            ha="center",
            fontsize=9,
            color="#64748B",
        )

        fig.subplots_adjust(
            top=0.88,
            bottom=0.23,
            wspace=0.20,
        )

        filename = (
            "vastu_floorplan_grid"
            if show_direction_grid
            else "vastu_floorplan"
        )

        png_path = (
            output_directory
            / f"{filename}.png"
        )

        svg_path = (
            output_directory
            / f"{filename}.svg"
        )

        json_path = (
            output_directory
            / (
                "vastu_report_grid.json"
                if show_direction_grid
                else "vastu_report.json"
            )
        )

        with png_path.open("wb") as png_file:

            fig.savefig(
                png_file,
                format="png",
                dpi=220,
                bbox_inches="tight",
                facecolor="white",
            )

        with svg_path.open("wb") as svg_file:

            fig.savefig(
                svg_file,
                format="svg",
                bbox_inches="tight",
                facecolor="white",
            )

        report["visualization"] = {

            "version": VISUALIZER_VERSION,

            "original_geometry_modified": False,

            "building_zones_displayed": show_direction_grid,

            "plot_zones_displayed": False,

            "outdoor_scoring_reference":
                "plot_boundary",

            "compass_displayed": True,

            "room_scores_displayed": True,

            "doors_and_windows_displayed": False,

            "files": {
                "png": str(png_path.resolve()),
                "svg": str(svg_path.resolve()),
                "json": str(json_path.resolve()),
            },
        }

        save_vastu_report(
            report,
            json_path,
        )

        return {

            "version": VISUALIZER_VERSION,

            "success": True,

            "status": "SUCCESS",

            "overall_score": report[
                "summary"
            ]["overall_score"],

            "plot_facing": report[
                "plot_facing"
            ],

            "files": report[
                "visualization"
            ]["files"],

            "report": report,

            "original_geometry_modified": False,

            "engineering_verified": False,

            "construction_ready": False,
        }

    finally:

        plt.close(fig)


# =========================================================
# 10. GENERATE BOTH VISUALIZATION VARIANTS
# =========================================================

def generate_vastu_visualization_bundle(
    floorplan,
    output_directory,
    plot_facing=None,
):

    clean_result = generate_vastu_visualization(
        floorplan=floorplan,
        output_directory=output_directory,
        plot_facing=plot_facing,
        show_direction_grid=False,
    )

    grid_result = generate_vastu_visualization(
        floorplan=floorplan,
        output_directory=output_directory,
        plot_facing=plot_facing,
        show_direction_grid=True,
    )

    if not (
        clean_result["success"]
        and grid_result["success"]
    ):

        raise ValueError(
            "Vastu visualization bundle failed."
        )

    if (
        clean_result["overall_score"]
        != grid_result["overall_score"]
    ):

        raise ValueError(
            "Vastu visualization scores do not match."
        )

    return {

        "success": True,

        "status": "SUCCESS",

        "overall_score": (
            clean_result["overall_score"]
        ),

        "plot_facing": (
            clean_result["plot_facing"]
        ),

        "default_view": "clean",

        "direction_grid_optional": True,

        "files": {

            "png": clean_result["files"]["png"],

            "svg": clean_result["files"]["svg"],

            "grid_png": grid_result["files"]["png"],

            "grid_svg": grid_result["files"]["svg"],

            "json": clean_result["files"]["json"],

            "grid_json": grid_result["files"]["json"],
        },

        "report": clean_result["report"],

        "original_geometry_modified": False,

        "engineering_verified": False,

        "construction_ready": False,
    }

