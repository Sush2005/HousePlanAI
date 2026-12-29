import os

import torch
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Arc

from utils.architectural_partition_v1 import (
    construct_architectural_partition_v1,
)

from utils.entrance_aware_partition_v1 import (
    construct_entrance_aware_partition_v1,
)


# ============================================================
# PATHS
# ============================================================

VALIDATED_PATH = os.path.join(
    "generated",
    "validated_geometry_v21.pt",
)

OUTPUT_PATH = os.path.join(
    "generated",
    "entrance_aware_partition_v1_preview.png",
)


# ============================================================
# COLORS
# ============================================================

ROOM_COLORS = {
    "LivingRoom": "#EEE8AA",
    "MasterRoom": "#FFA500",
    "CommonRoom": "#FFD700",
    "Kitchen": "#F08080",
    "Bathroom": "#ADD8E6",
    "Balcony": "#6B8E23",
    "DiningRoom": "#DA70D6",
    "Storage": "#DDA0DD",
    "PoojaRoom": "#E6E6FA",
    "Parking": "#D3D3D3",
}


# ============================================================
# HELPERS
# ============================================================

def get_room_map(complete_spec):
    return {
        room["id"]: room
        for room in complete_spec.get("rooms", [])
        if isinstance(room, dict) and room.get("id")
    }


def draw_rectangle(
    ax,
    rect,
    color,
    linewidth=2.0,
):
    patch = Rectangle(
        (
            rect["x0"],
            rect["y0"],
        ),
        rect["x1"] - rect["x0"],
        rect["y1"] - rect["y0"],
        facecolor=color,
        edgecolor="black",
        linewidth=linewidth,
    )

    ax.add_patch(patch)


def room_label(room):
    room_type = room.get(
        "type",
        "Unknown",
    )

    if room_type == "LivingRoom":
        return "LIVING"

    if room_type == "MasterRoom":
        return "MASTER\nBEDROOM"

    if room_type == "CommonRoom":
        return "BEDROOM"

    if room_type == "Kitchen":
        return "KITCHEN"

    if room_type == "DiningRoom":
        return "DINING"

    if room_type == "PoojaRoom":
        return "POOJA"

    if room_type == "Balcony":
        return "BALCONY"

    if room_type == "Bathroom":
        if room.get("attached_to"):
            return "ATTACHED\nBATH"

        return "COMMON\nBATH"

    return room_type.upper()


def _door_opening_width(door):
    """
    Return normalized opening width from a placed internal door.
    """
    if door.get("orientation") == "horizontal":
        return float(door["x1"] - door["x0"])

    return float(door["y1"] - door["y0"])


def draw_internal_door(ax, door):
    """
    Draw D1-D9 from the exact validated door geometry.

    Horizontal wall:
        opening varies in x, y is constant.

    Vertical wall:
        opening varies in y, x is constant.

    The white stroke creates the wall opening. The black line is
    the door leaf and the Arc shows the 90-degree swing.
    """

    if not door.get("placed", False):
        return

    orientation = door.get("orientation")
    code = door.get("door_code", "D?")

    if orientation == "horizontal":
        x0 = float(door["x0"])
        x1 = float(door["x1"])
        y = float(door["y"])

        width = x1 - x0

        # Hide the wall under the opening.
        ax.plot(
            [x0, x1],
            [y, y],
            linewidth=6,
            color="white",
            solid_capstyle="butt",
            zorder=20,
        )

        # Hinge at left end. Leaf swings downward on the page.
        # Because the display uses an inverted y-axis, +y appears
        # visually downward/front.
        ax.plot(
            [x0, x0],
            [y, y + width],
            color="black",
            linewidth=2.0,
            zorder=21,
        )

        arc = Arc(
            (x0, y),
            width=width * 2.0,
            height=width * 2.0,
            angle=0,
            theta1=0,
            theta2=90,
            linewidth=1.2,
            zorder=21,
        )

        ax.add_patch(arc)

        ax.text(
            (x0 + x1) / 2.0,
            y - 0.010,
            code,
            ha="center",
            va="bottom",
            fontsize=7,
            fontweight="bold",
            zorder=22,
        )

    elif orientation == "vertical":
        x = float(door["x"])
        y0 = float(door["y0"])
        y1 = float(door["y1"])

        width = y1 - y0

        # Hide the wall under the opening.
        ax.plot(
            [x, x],
            [y0, y1],
            linewidth=6,
            color="white",
            solid_capstyle="butt",
            zorder=20,
        )

        # Hinge at upper end. Leaf swings to the right.
        ax.plot(
            [x, x + width],
            [y0, y0],
            color="black",
            linewidth=2.0,
            zorder=21,
        )

        arc = Arc(
            (x, y0),
            width=width * 2.0,
            height=width * 2.0,
            angle=0,
            theta1=0,
            theta2=90,
            linewidth=1.2,
            zorder=21,
        )

        ax.add_patch(arc)

        ax.text(
            x + 0.010,
            (y0 + y1) / 2.0,
            code,
            ha="left",
            va="center",
            fontsize=7,
            fontweight="bold",
            zorder=22,
        )


def draw_main_entrance(ax, main_entrance):
    door_x0 = float(main_entrance["x0"])
    door_x1 = float(main_entrance["x1"])
    door_y = float(main_entrance["y"])

    door_width = door_x1 - door_x0

    # White line hides the wall underneath.
    ax.plot(
        [door_x0, door_x1],
        [door_y, door_y],
        linewidth=6,
        color="white",
        solid_capstyle="butt",
        zorder=20,
    )

    # Door leaf.
    ax.plot(
        [door_x0, door_x0],
        [door_y, door_y + door_width],
        color="black",
        linewidth=2.2,
        zorder=21,
    )

    # Swing arc.
    door_arc = Arc(
        (
            door_x0,
            door_y,
        ),
        width=door_width * 2.0,
        height=door_width * 2.0,
        angle=0,
        theta1=0,
        theta2=90,
        linewidth=1.4,
        zorder=21,
    )

    ax.add_patch(door_arc)

    # Door code.
    ax.text(
        (door_x0 + door_x1) / 2.0,
        door_y - 0.018,
        "D0\nMAIN ENTRANCE",
        ha="center",
        va="bottom",
        fontsize=8,
        fontweight="bold",
        zorder=22,
    )


# ============================================================
# LOAD VALIDATED RESULT
# ============================================================

print()
print("=" * 90)
print("ENTRANCE-AWARE ARCHITECTURAL PARTITION TEST")
print("=" * 90)

print()
print("[1/5] Loading validated geometry...")

if not os.path.exists(
    VALIDATED_PATH
):
    raise FileNotFoundError(
        f"Cannot find {VALIDATED_PATH}. "
        "Run test_plot_v21.py first."
    )

data = torch.load(
    VALIDATED_PATH,
    map_location="cpu",
    weights_only=False,
)

final_geometry = data[
    "final_geometry"
]

room_mask = data[
    "room_mask"
]

slot_to_room = data[
    "slot_to_room"
]

complete_spec = data[
    "complete_spec"
]

architectural_spaces = data.get(
    "architectural_spaces",
    [],
)

plot = data[
    "plot"
]

print(
    "Plot:",
    plot,
)

print(
    "Active learned rooms:",
    int(
        room_mask.sum().item()
    ),
)


# ============================================================
# ARCHITECTURAL PARTITION
# ============================================================

print()
print(
    "[2/5] Constructing base architectural partition..."
)

base_result = (
    construct_architectural_partition_v1(
        final_geometry=final_geometry,
        room_mask=room_mask,
        complete_spec=complete_spec,
        slot_to_room=slot_to_room,
        architectural_spaces=architectural_spaces,
    )
)

print(
    "Base partition success:",
    base_result[
        "success"
    ],
)

if not base_result[
    "success"
]:
    raise RuntimeError(
        "Base architectural partition failed."
    )


# ============================================================
# ENTRANCE-AWARE ADJUSTMENT
# ============================================================

print()
print(
    "[3/5] Applying entrance-aware adjustment..."
)

result = (
    construct_entrance_aware_partition_v1(
        partition_result=base_result,
        complete_spec=complete_spec,
        main_door_width_ft=3.5,
    )
)

print(
    "Entrance-aware success:",
    result[
        "success"
    ],
)

print()
print(
    "Orientation:"
)

for key, value in result[
    "orientation"
].items():
    print(
        f"  {key}: {value}"
    )


# ============================================================
# MAIN ENTRANCE
# ============================================================

main_entrance = result[
    "main_entrance"
]

print()
print(
    "MAIN ENTRANCE"
)

print(
    "-" * 90
)

print(
    "Door code:",
    main_entrance[
        "door_code"
    ],
)

print(
    "From:",
    main_entrance[
        "from"
    ],
)

print(
    "To:",
    main_entrance[
        "to"
    ],
)

print(
    "Room ID:",
    main_entrance[
        "to_room_id"
    ],
)

print(
    "Wall:",
    main_entrance[
        "wall"
    ],
)

print(
    "Physical width:",
    round(
        main_entrance[
            "physical_width"
        ],
        2,
    ),
    main_entrance[
        "unit"
    ],
)

print(
    "Swing:",
    main_entrance[
        "swing"
    ],
)

print(
    "Direct to Living:",
    main_entrance[
        "direct_to_living"
    ],
)

print(
    "Touches front boundary:",
    main_entrance[
        "touches_front_boundary"
    ],
)


# ============================================================
# VALIDATION
# ============================================================

print()
print(
    "[4/5] Entrance validation..."
)

validation = result[
    "validation"
]

print(
    "Validation success:",
    validation[
        "success"
    ],
)

print()
print(
    "Checks:"
)

for check in validation[
    "checks"
]:
    print(
        " ",
        check,
    )

print()
print(
    "Failures:"
)

if validation[
    "failures"
]:
    for failure in validation[
        "failures"
    ]:
        print(
            " ",
            failure,
        )
else:
    print(
        "  None"
    )


# ============================================================
# DOOR REQUIREMENTS
# ============================================================

print()
print(
    "PLANNED DOOR REQUIREMENTS"
)

print(
    "-" * 90
)

for door in result[
    "door_requirements"
]:
    print(
        f"{door['door_code']:4s} "
        f"{door['from']:18s} -> "
        f"{door['to']:18s} "
        f"| {door['physical_width']:.1f} ft "
        f"| {door['purpose']} "
        f"| placed={door.get('placed', False)}"
    )


# ============================================================
# PREVIEW
# ============================================================

print()
print(
    "[5/5] Creating entrance-aware preview..."
)

rooms = get_room_map(
    complete_spec
)

partitions = result[
    "partitions"
]

effective_regions = result[
    "effective_regions"
]

os.makedirs(
    "generated",
    exist_ok=True,
)

fig, ax = plt.subplots(
    figsize=(10, 11)
)


# ============================================================
# SITE BOUNDARY
# ============================================================

site = Rectangle(
    (0.0, 0.0),
    1.0,
    1.0,
    facecolor="white",
    edgecolor="black",
    linewidth=3.0,
)

ax.add_patch(
    site
)


# ============================================================
# ROOM REGIONS
# ============================================================

for room_id, pieces in effective_regions.items():

    room = rooms.get(
        room_id,
        {},
    )

    room_type = room.get(
        "type",
        "Unknown",
    )

    color = ROOM_COLORS.get(
        room_type,
        "#DDDDDD",
    )

    for piece in pieces:
        draw_rectangle(
            ax,
            piece,
            color,
            linewidth=1.8,
        )


# ============================================================
# ROOM LABELS
# ============================================================

for room_id, rect in partitions.items():

    room = rooms.get(
        room_id,
        {},
    )

    room_type = room.get(
        "type",
        "Unknown",
    )

    cx = (
        rect["x0"]
        +
        rect["x1"]
    ) / 2.0

    cy = (
        rect["y0"]
        +
        rect["y1"]
    ) / 2.0

    # Move Master label upward because attached bathroom
    # occupies the lower/right corner of the suite.
    if room_type == "MasterRoom":
        cy = (
            rect["y0"]
            +
            (
                rect["y1"]
                -
                rect["y0"]
            )
            * 0.32
        )

    ax.text(
        cx,
        cy,
        room_label(
            room
        ),
        ha="center",
        va="center",
        fontsize=9,
        fontweight="bold",
        zorder=5,
    )


# ============================================================
# PARKING
# ============================================================

for parking in result[
    "parking"
]:

    rect = parking[
        "rect"
    ]

    draw_rectangle(
        ax,
        rect,
        ROOM_COLORS[
            "Parking"
        ],
        linewidth=2.0,
    )

    cx = (
        rect["x0"]
        +
        rect["x1"]
    ) / 2.0

    cy = (
        rect["y0"]
        +
        rect["y1"]
    ) / 2.0

    ax.text(
        cx,
        cy,
        "CAR\nPARKING",
        ha="center",
        va="center",
        fontsize=9,
        fontweight="bold",
    )


# ============================================================
# DRAW D0 MAIN ENTRANCE
# ============================================================

draw_main_entrance(
    ax,
    main_entrance,
)


# ============================================================
# DRAW D1-D9 INTERNAL DOORS
# ============================================================

for door in result[
    "door_requirements"
]:
    draw_internal_door(
        ax,
        door,
    )


# ============================================================
# FRONT ARROW
# ============================================================

entrance_center_x = (
    main_entrance["x0"]
    +
    main_entrance["x1"]
) / 2.0

door_y = main_entrance[
    "y"
]

ax.annotate(
    "FRONT\nENTRANCE",
    xy=(
        entrance_center_x,
        door_y + 0.005,
    ),
    xytext=(
        entrance_center_x,
        0.98,
    ),
    ha="center",
    va="center",
    fontsize=10,
    fontweight="bold",
    arrowprops={
        "arrowstyle": "->",
        "linewidth": 1.8,
    },
)


# ============================================================
# BACK LABEL
# ============================================================

footprint = result[
    "footprint"
]

ax.text(
    0.5,
    max(
        0.015,
        footprint["y0"] - 0.025,
    ),
    "BACK",
    ha="center",
    va="center",
    fontsize=10,
    fontweight="bold",
)


# ============================================================
# PLOT DIMENSIONS
# ============================================================

ax.text(
    0.5,
    1.035,
    f"{plot['width']} {plot['unit']}",
    ha="center",
    va="center",
    fontsize=9,
)

ax.text(
    -0.045,
    0.5,
    f"{plot['length']} {plot['unit']}",
    ha="center",
    va="center",
    rotation=90,
    fontsize=9,
)


# ============================================================
# TITLE
# ============================================================

ax.set_title(
    "Entrance-Aware Architectural Plan with D0-D9 Doors\n"
    "FRONT/BOTTOM → LIVING | BALCONY → LEFT BEDROOM SIDE",
    fontsize=13,
    fontweight="bold",
)


# ============================================================
# DISPLAY
# ============================================================

ax.set_xlim(
    -0.10,
    1.05,
)

# Invert y-axis so smaller y is visually TOP/BACK
# and larger y is visually BOTTOM/FRONT.
ax.set_ylim(
    1.08,
    -0.08,
)

ax.set_aspect(
    "equal"
)

ax.set_xlabel(
    "Plot Width"
)

ax.set_ylabel(
    "Plot Length"
)

ax.grid(
    False
)

plt.tight_layout()

plt.savefig(
    OUTPUT_PATH,
    dpi=220,
    bbox_inches="tight",
)

plt.close(
    fig
)

print()
print(
    "Preview saved:",
    OUTPUT_PATH,
)


# ============================================================
# FINAL RESULT
# ============================================================

print()
print(
    "=" * 90
)

if result[
    "success"
]:
    print(
        "ENTRANCE-AWARE PARTITION: PASS"
    )

    print(
        "D0-D9 ARE VALIDATED AND DRAWN "
        "ON THE PREVIEW."
    )
else:
    print(
        "ENTRANCE-AWARE PARTITION: FAIL"
    )

    print(
        "DO NOT CONTINUE TO WALL GENERATION."
    )

print(
    "=" * 90
)
