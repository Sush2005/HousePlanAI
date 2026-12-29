import os
import numpy as np
import torch
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from utils.orthogonal_construct_v4 import (
    construct_orthogonal_regions_v4,
)


# ============================================================
# PATHS
# ============================================================

INPUT_PATH = os.path.join(
    "generated",
    "validated_geometry_v21.pt",
)

OUTPUT_PATH = os.path.join(
    "generated",
    "plot_v4_preview.png",
)


# ============================================================
# LOAD VALIDATED GEOMETRY
# ============================================================

print()
print("=" * 90)
print("V4 ORTHOGONAL CONSTRUCTION TEST")
print("=" * 90)

if not os.path.exists(INPUT_PATH):
    raise FileNotFoundError(
        f"{INPUT_PATH} not found.\n"
        "Run test_plot_v21.py first."
    )


data = torch.load(
    INPUT_PATH,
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

architectural_spaces = data.get(
    "architectural_spaces",
    [],
)


print(
    "Geometry shape:",
    tuple(final_geometry.shape)
)

print(
    "Mask shape:",
    tuple(room_mask.shape)
)

print(
    "Plot:",
    f"{plot['width']} x "
    f"{plot['length']} "
    f"{plot['unit']}",
)

print(
    "Active learned rooms:",
    int(room_mask.sum().item())
)


# ============================================================
# RUN V4
# ============================================================

print()
print(
    "[1/3] Running "
    "Orthogonal Constructor V4..."
)


v4 = construct_orthogonal_regions_v4(
    final_geometry,
    room_mask,
    target_area_ratio=0.50,
)


print(
    "Grid rows:",
    v4["ownership"].shape[0]
)

print(
    "Grid columns:",
    v4["ownership"].shape[1]
)

print(
    "X edges:",
    len(v4["x_edges"])
)

print(
    "Y edges:",
    len(v4["y_edges"])
)

print(
    "Unassigned eligible cells:",
    v4[
        "unassigned_eligible_cells"
    ]
)

print(
    "Unassigned eligible area:",
    v4[
        "unassigned_eligible_area"
    ]
)


# ============================================================
# ROOM CELL CHECK
# ============================================================

print()
print(
    "[2/3] Checking V4 room regions..."
)

all_rooms_have_cells = True

room_areas = {}


for slot, room in slot_to_room.items():

    if not bool(
        room_mask[0, slot]
    ):
        continue

    room_id = room[
        "id"
    ]

    room_type = room[
        "type"
    ]

    cells = v4[
        "room_cells"
    ].get(
        slot,
        [],
    )

    area = 0.0

    for (
        x1,
        y1,
        x2,
        y2,
    ) in cells:

        area += (
            (x2 - x1)
            *
            (y2 - y1)
        )

    room_areas[
        room_id
    ] = area

    if len(cells) == 0:
        all_rooms_have_cells = False

    print(
        f"{slot:2d} "
        f"{room_id:18s} "
        f"{room_type:12s} "
        f"cells={len(cells):3d} "
        f"area={area:.6f}"
    )


print()
print(
    "Every learned room has V4 cells:",
    all_rooms_have_cells
)


# ============================================================
# SIMPLE PREVIEW
# ============================================================

print()
print(
    "[3/3] Creating V4 preview..."
)


os.makedirs(
    "generated",
    exist_ok=True,
)


fig, ax = plt.subplots(
    figsize=(9, 10)
)


# ------------------------------------------------------------
# ROOM COLORS
# ------------------------------------------------------------

room_colors = {
    "LivingRoom": "#EEE8AA",
    "MasterRoom": "#FFA500",
    "CommonRoom": "#FFD700",
    "Kitchen": "#F08080",
    "Bathroom": "#ADD8E6",
    "Balcony": "#6B8E23",
    "DiningRoom": "#DA70D6",
    "Storage": "#DDA0DD",
}


# ------------------------------------------------------------
# DRAW V4 CELLS
# ------------------------------------------------------------

for slot, room in slot_to_room.items():

    if not bool(
        room_mask[0, slot]
    ):
        continue

    room_id = room[
        "id"
    ]

    room_type = room[
        "type"
    ]

    color = room_colors.get(
        room_type,
        "#DDDDDD",
    )

    cells = v4[
        "room_cells"
    ].get(
        slot,
        [],
    )

    for (
        x1,
        y1,
        x2,
        y2,
    ) in cells:

        rect = Rectangle(
            (x1, y1),
            x2 - x1,
            y2 - y1,
            facecolor=color,
            edgecolor="black",
            linewidth=1.2,
        )

        ax.add_patch(
            rect
        )


# ------------------------------------------------------------
# LABEL ROOMS
# ------------------------------------------------------------

layout = (
    final_geometry[0]
    .detach()
    .cpu()
)


for slot, room in slot_to_room.items():

    if not bool(
        room_mask[0, slot]
    ):
        continue

    room_id = room[
        "id"
    ]

    cx = float(
        layout[
            slot,
            0
        ]
    )

    cy = float(
        layout[
            slot,
            1
        ]
    )

    ax.text(
        cx,
        cy,
        room_id,
        ha="center",
        va="center",
        fontsize=8,
        fontweight="bold",
    )


# ------------------------------------------------------------
# PLOT BOUNDARY
# ------------------------------------------------------------

plot_boundary = Rectangle(
    (0, 0),
    1,
    1,
    fill=False,
    edgecolor="black",
    linewidth=2.5,
    linestyle="--",
)

ax.add_patch(
    plot_boundary
)


# ------------------------------------------------------------
# SETTINGS
# ------------------------------------------------------------

ax.set_xlim(
    0,
    1
)

ax.set_ylim(
    1,
    0
)

ax.set_aspect(
    float(plot["length"])
    /
    float(plot["width"])
)


ax.set_title(
    "V4 Orthogonal Construction Preview\n"
    f"{plot['width']} x "
    f"{plot['length']} "
    f"{plot['unit']}"
)


ax.set_xlabel(
    "Normalized Plot Width"
)

ax.set_ylabel(
    "Normalized Plot Length"
)

ax.grid(
    False
)


plt.tight_layout()

plt.savefig(
    OUTPUT_PATH,
    dpi=180,
    bbox_inches="tight",
)

plt.close()


print(
    "Preview saved:",
    OUTPUT_PATH
)


# ============================================================
# FINAL RESULT
# ============================================================

print()
print("=" * 90)
print("V4 TEST RESULT")
print("=" * 90)

v4_pass = (
    all_rooms_have_cells
    and
    v4[
        "unassigned_eligible_cells"
    ]
    == 0
)


print(
    "Every room has cells:",
    all_rooms_have_cells
)

print(
    "Unassigned eligible cells:",
    v4[
        "unassigned_eligible_cells"
    ]
)

print(
    "V4 technical pass:",
    v4_pass
)


print()
print(
    "Architectural-only spaces "
    "not yet inserted into V4:"
)

for room in architectural_spaces:

    print(
        f"  {room['id']} "
        f"({room['type']})"
    )


print()
print("=" * 90)

if v4_pass:

    print(
        "V4 ORTHOGONAL CONSTRUCTION: PASS"
    )

    print(
        "NEXT: VISUALLY INSPECT "
        "plot_v4_preview.png"
    )

else:

    print(
        "V4 ORTHOGONAL CONSTRUCTION: "
        "CHECK REQUIRED"
    )

print("=" * 90)