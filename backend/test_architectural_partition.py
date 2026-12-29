import os

import torch
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Patch

from utils.architectural_partition_v1 import (
    construct_architectural_partition_v1,
)


# ============================================================
# SETTINGS
# ============================================================

VALIDATED_PATH = os.path.join(
    "generated",
    "validated_geometry_v21.pt",
)

OUTPUT_PATH = os.path.join(
    "generated",
    "architectural_partition_v1_preview.png",
)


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

def room_map(complete_spec):

    return {
        room["id"]: room
        for room in complete_spec.get(
            "rooms",
            [],
        )
    }


def physical_size(
    rect,
    plot,
):

    width = (
        rect["x1"]
        -
        rect["x0"]
    ) * float(
        plot["width"]
    )

    length = (
        rect["y1"]
        -
        rect["y0"]
    ) * float(
        plot["length"]
    )

    return width, length


def draw_rect(
    ax,
    rect,
    facecolor,
    edgecolor="black",
    linewidth=2.0,
    alpha=1.0,
):

    patch = Rectangle(
        (
            rect["x0"],
            rect["y0"],
        ),
        rect["x1"]
        -
        rect["x0"],
        rect["y1"]
        -
        rect["y0"],
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=linewidth,
        alpha=alpha,
    )

    ax.add_patch(
        patch
    )


# ============================================================
# START
# ============================================================

print()
print("=" * 90)
print(
    "ARCHITECTURAL PARTITION V1 TEST"
)
print("=" * 90)


# ============================================================
# 1. LOAD VALIDATED GEOMETRY
# ============================================================

print()
print(
    "[1/5] Loading validated geometry..."
)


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

plot = data[
    "plot"
]

complete_spec = data[
    "complete_spec"
]

architectural_spaces = data.get(
    "architectural_spaces",
    [],
)


print(
    "Geometry:",
    tuple(
        final_geometry.shape
    ),
)

print(
    "Active learned rooms:",
    int(
        room_mask.sum().item()
    ),
)

print(
    "Plot:",
    plot,
)


# ============================================================
# 2. CONSTRUCT ARCHITECTURAL PARTITION
# ============================================================

print()
print(
    "[2/5] Constructing architectural partition..."
)


result = (
    construct_architectural_partition_v1(
        final_geometry=
            final_geometry,

        room_mask=
            room_mask,

        complete_spec=
            complete_spec,

        slot_to_room=
            slot_to_room,

        architectural_spaces=
            architectural_spaces,
    )
)


print(
    "Construction success:",
    result[
        "success"
    ],
)


print(
    "Building footprint:",
    result[
        "footprint"
    ],
)


# ============================================================
# 3. VALIDATION
# ============================================================

print()
print(
    "[3/5] Validation..."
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


print()
print(
    "Warnings:"
)

if validation[
    "warnings"
]:

    for warning in validation[
        "warnings"
    ]:
        print(
            " ",
            warning,
        )

else:

    print(
        "  None"
    )


# ============================================================
# 4. ROOM SUMMARY
# ============================================================

print()
print(
    "[4/5] Room summary..."
)

print(
    "-" * 90
)


rooms = room_map(
    complete_spec
)


for room_id, rect in result[
    "partitions"
].items():

    room = rooms.get(
        room_id,
        {},
    )

    room_type = room.get(
        "type",
        "Unknown",
    )

    width, length = physical_size(
        rect,
        plot,
    )

    print(
        f"{room_id:18s} "
        f"{room_type:12s} "
        f"{width:6.2f} x "
        f"{length:6.2f} "
        f"{plot['unit']}"
    )


print()
print(
    "Parking:"
)

if result[
    "parking"
]:

    for item in result[
        "parking"
    ]:

        width, length = physical_size(
            item[
                "rect"
            ],
            plot,
        )

        print(
            f"{item['id']:18s} "
            f"{item['type']:12s} "
            f"{width:6.2f} x "
            f"{length:6.2f} "
            f"{plot['unit']}"
        )

else:

    print(
        "  None"
    )


# ============================================================
# CHECK EFFECTIVE MASTER SUITE
# ============================================================

print()
print(
    "Effective room regions:"
)

for room_id, pieces in result[
    "effective_regions"
].items():

    print(
        f"  {room_id}: "
        f"{len(pieces)} region(s)"
    )


# ============================================================
# 5. DRAW PREVIEW
# ============================================================

print()
print(
    "[5/5] Creating preview..."
)


os.makedirs(
    "generated",
    exist_ok=True,
)


fig, ax = plt.subplots(
    figsize=(9, 11)
)


# ------------------------------------------------------------
# SITE
# ------------------------------------------------------------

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


# ------------------------------------------------------------
# BUILDING FOOTPRINT
# ------------------------------------------------------------

footprint = result[
    "footprint"
]

footprint_patch = Rectangle(
    (
        footprint["x0"],
        footprint["y0"],
    ),
    footprint["x1"]
    -
    footprint["x0"],
    footprint["y1"]
    -
    footprint["y0"],
    facecolor="none",
    edgecolor="black",
    linewidth=4.0,
)

ax.add_patch(
    footprint_patch
)


# ------------------------------------------------------------
# DRAW EFFECTIVE ROOM REGIONS
# ------------------------------------------------------------

for room_id, pieces in result[
    "effective_regions"
].items():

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

        draw_rect(
            ax,
            piece,
            color,
            edgecolor="black",
            linewidth=1.8,
        )


# ------------------------------------------------------------
# ROOM LABELS
# ------------------------------------------------------------

for room_id, rect in result[
    "partitions"
].items():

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


    # Attached bathroom labels should remain
    # inside the carved bathroom.
    label = room_type

    if room_type == "MasterRoom":
        label = "MASTER\nBEDROOM"

    elif room_type == "CommonRoom":
        label = "BEDROOM"

    elif room_type == "Bathroom":

        if room.get(
            "attached_to"
        ):
            label = "ATTACHED\nBATH"

        else:
            label = "COMMON\nBATH"

    elif room_type == "LivingRoom":
        label = "LIVING"

    elif room_type == "DiningRoom":
        label = "DINING"

    elif room_type == "Kitchen":
        label = "KITCHEN"

    elif room_type == "PoojaRoom":
        label = "POOJA"

    elif room_type == "Balcony":
        label = "BALCONY"


    # Master suite envelope contains the bathroom.
    # Move Master label away from bathroom corner.
    if room_type == "MasterRoom":

        cx = (
            rect["x0"]
            +
            rect["x1"]
        ) / 2.0

        cy = (
            rect["y0"]
            +
            (
                rect["y0"]
                +
                (
                    rect["y1"]
                    -
                    rect["y0"]
                )
                * 0.60
            )
        ) / 2.0


    ax.text(
        cx,
        cy,
        label,
        ha="center",
        va="center",
        fontsize=9,
        fontweight="bold",
    )


# ------------------------------------------------------------
# PARKING
# ------------------------------------------------------------

for item in result[
    "parking"
]:

    rect = item[
        "rect"
    ]

    draw_rect(
        ax,
        rect,
        ROOM_COLORS[
            "Parking"
        ],
        edgecolor="black",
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


# ------------------------------------------------------------
# PLOT DIMENSIONS
# ------------------------------------------------------------

ax.text(
    0.5,
    -0.025,
    f"{plot['width']} {plot['unit']}",
    ha="center",
    va="top",
    fontsize=10,
    fontweight="bold",
)

ax.text(
    -0.025,
    0.5,
    f"{plot['length']} {plot['unit']}",
    ha="right",
    va="center",
    rotation=90,
    fontsize=10,
    fontweight="bold",
)


# ------------------------------------------------------------
# LEGEND
# ------------------------------------------------------------

used_types = []

for room in rooms.values():

    room_type = room.get(
        "type"
    )

    if (
        room_type
        and
        room_type
        not in used_types
    ):
        used_types.append(
            room_type
        )


legend_handles = []

for room_type in used_types:

    color = ROOM_COLORS.get(
        room_type,
        "#DDDDDD",
    )

    legend_handles.append(
        Patch(
            facecolor=color,
            edgecolor="black",
            label=room_type,
        )
    )


ax.legend(
    handles=legend_handles,
    loc="upper left",
    bbox_to_anchor=(
        1.02,
        1.0,
    ),
    fontsize=8,
)


# ------------------------------------------------------------
# DISPLAY SETTINGS
# ------------------------------------------------------------

ax.set_xlim(
    -0.08,
    1.25,
)

ax.set_ylim(
    1.05,
    -0.07,
)

ax.set_aspect(
    "equal"
)

ax.set_title(
    "Architectural Partition V1\n"
    f"{plot['width']} x "
    f"{plot['length']} "
    f"{plot['unit']} Plot",
    fontsize=14,
    fontweight="bold",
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
        "ARCHITECTURAL PARTITION V1: PASS"
    )

    print(
        "OPEN THE PREVIEW IMAGE AND "
        "CHECK THE ACTUAL FLOOR PLAN."
    )

else:

    print(
        "ARCHITECTURAL PARTITION V1: FAIL"
    )

    print(
        "DO NOT CONTINUE TO WALLS OR DOORS."
    )


print(
    "=" * 90
)