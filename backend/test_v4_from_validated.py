import os

import torch
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from utils.orthogonal_construct_v4 import (
    construct_orthogonal_regions_v4,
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
    "v4_validated_preview.png",
)


# Same colors used for the learned room classes
ROOM_COLORS = {
    "LivingRoom": "#EEE8AA",
    "MasterRoom": "#FFA500",
    "Kitchen": "#F08080",
    "Bathroom": "#ADD8E6",
    "CommonRoom": "#FFD700",
    "Balcony": "#6B8E23",
    "DiningRoom": "#DA70D6",
    "Storage": "#DDA0DD",
}


# ============================================================
# HELPER
# ============================================================

def get_room_info(slot_to_room, slot):
    room = slot_to_room.get(slot)

    if room is None:
        room = slot_to_room.get(str(slot))

    if room is None:
        return {
            "id": f"slot_{slot}",
            "type": "Unknown",
        }

    return room


# ============================================================
# START
# ============================================================

print()
print("=" * 90)
print("V4 CONSTRUCTION TEST FROM VALIDATED V2.1 GEOMETRY")
print("=" * 90)


# ============================================================
# 1. LOAD VALIDATED GEOMETRY
# ============================================================

print()
print("[1/4] Loading validated geometry...")


if not os.path.exists(VALIDATED_PATH):
    raise FileNotFoundError(
        f"Validated geometry not found: {VALIDATED_PATH}\n"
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

architectural_spaces = data.get(
    "architectural_spaces",
    [],
)

complete_spec = data.get(
    "complete_spec",
    {},
)


print(
    "Geometry shape:",
    tuple(final_geometry.shape),
)

print(
    "Room mask shape:",
    tuple(room_mask.shape),
)

print(
    "Active learned rooms:",
    int(room_mask.sum().item()),
)

print(
    "Plot:",
    plot,
)

print(
    "Architectural-only spaces:",
    [
        room["id"]
        for room in architectural_spaces
    ],
)


# ============================================================
# 2. PREPARE UNBATCHED GEOMETRY FOR V4
# ============================================================

print()
print("[2/4] Preparing geometry for V4...")


if final_geometry.ndim != 3:
    raise ValueError(
        "Expected final_geometry shape [B, N, 14]."
    )

if room_mask.ndim != 2:
    raise ValueError(
        "Expected room_mask shape [B, N]."
    )

if final_geometry.shape[0] != 1:
    raise ValueError(
        "This test currently supports batch size 1."
    )


layout = final_geometry[0].clone()

mask = room_mask[0].clone()


print(
    "Unbatched layout:",
    tuple(layout.shape),
)

print(
    "Unbatched mask:",
    tuple(mask.shape),
)


print()
print("Rooms entering V4:")
print("-" * 90)


for slot in range(
    layout.shape[0]
):

    if not bool(mask[slot]):
        continue

    room = get_room_info(
        slot_to_room,
        slot,
    )

    print(
        f"{slot:2d} "
        f"{room.get('id', f'slot_{slot}'):18s} "
        f"{room.get('type', 'Unknown'):12s} "
        f"cx={float(layout[slot, 0]):.4f} "
        f"cy={float(layout[slot, 1]):.4f} "
        f"w={float(layout[slot, 2]):.4f} "
        f"h={float(layout[slot, 3]):.4f}"
    )


# ============================================================
# 3. RUN ORTHOGONAL CONSTRUCT V4
# ============================================================

print()
print("=" * 90)
print("[3/4] RUNNING ORTHOGONAL CONSTRUCT V4")
print("=" * 90)


v4 = construct_orthogonal_regions_v4(
    layout,
    mask,
    target_area_ratio=0.50,
)


required_keys = [
    "x_edges",
    "y_edges",
    "ownership",
    "room_cells",
    "room_boxes",
    "protected_cells",
    "core_area",
    "target_area_ratio",
    "unassigned_eligible_cells",
    "unassigned_eligible_area",
]


print()
print("V4 output keys:")

for key in v4.keys():
    print(
        " ",
        key,
    )


missing_keys = [
    key
    for key in required_keys
    if key not in v4
]


if missing_keys:
    raise RuntimeError(
        "V4 is missing expected keys: "
        + str(missing_keys)
    )


x_edges = v4[
    "x_edges"
]

y_edges = v4[
    "y_edges"
]

ownership = v4[
    "ownership"
]

room_cells = v4[
    "room_cells"
]

room_boxes = v4[
    "room_boxes"
]


print()
print(
    "X edges:",
    len(x_edges),
)

print(
    "Y edges:",
    len(y_edges),
)

print(
    "Ownership shape:",
    tuple(ownership.shape),
)

print(
    "Target area ratio:",
    v4[
        "target_area_ratio"
    ],
)

print(
    "Unassigned eligible cells:",
    v4[
        "unassigned_eligible_cells"
    ],
)

print(
    "Unassigned eligible area:",
    v4[
        "unassigned_eligible_area"
    ],
)


# ============================================================
# ROOM CELL SUMMARY
# ============================================================

print()
print("V4 ROOM CELL SUMMARY")
print("-" * 90)


missing_room_cells = []


for slot in range(
    layout.shape[0]
):

    if not bool(mask[slot]):
        continue

    room = get_room_info(
        slot_to_room,
        slot,
    )

    cells = room_cells.get(
        slot,
        [],
    )

    if not cells:
        cells = room_cells.get(
            str(slot),
            [],
        )

    cell_count = len(cells)

    print(
        f"{slot:2d} "
        f"{room.get('id', f'slot_{slot}'):18s} "
        f"{room.get('type', 'Unknown'):12s} "
        f"cells={cell_count}"
    )

    if cell_count == 0:
        missing_room_cells.append(
            room.get(
                "id",
                f"slot_{slot}",
            )
        )


print()
print(
    "Rooms with zero V4 cells:",
    missing_room_cells,
)


# ============================================================
# BASIC V4 VALIDATION
# ============================================================

v4_pass = (
    len(missing_room_cells) == 0
    and
    v4[
        "unassigned_eligible_cells"
    ]
    == 0
)


print()
print(
    "Basic V4 validation:",
    v4_pass,
)


# ============================================================
# 4. CREATE OWNERSHIP PREVIEW
# ============================================================

print()
print("=" * 90)
print("[4/4] CREATING V4 OWNERSHIP PREVIEW")
print("=" * 90)


os.makedirs(
    "generated",
    exist_ok=True,
)


fig, ax = plt.subplots(
    figsize=(10, 10)
)


# ------------------------------------------------------------
# DRAW V4 CELLS
# ------------------------------------------------------------

ny = len(y_edges) - 1
nx = len(x_edges) - 1


for iy in range(ny):

    for ix in range(nx):

        owner = int(
            ownership[
                iy,
                ix
            ]
        )

        if owner < 0:
            continue

        if not bool(
            mask[
                owner
            ]
        ):
            continue

        room = get_room_info(
            slot_to_room,
            owner,
        )

        room_type = room.get(
            "type",
            "Unknown",
        )

        color = ROOM_COLORS.get(
            room_type,
            "#D3D3D3",
        )

        x0 = float(
            x_edges[ix]
        )

        x1 = float(
            x_edges[
                ix + 1
            ]
        )

        y0 = float(
            y_edges[iy]
        )

        y1 = float(
            y_edges[
                iy + 1
            ]
        )

        rect = Rectangle(
            (
                x0,
                y0,
            ),
            x1 - x0,
            y1 - y0,
            facecolor=color,
            edgecolor="black",
            linewidth=1.0,
        )

        ax.add_patch(
            rect
        )


# ------------------------------------------------------------
# ADD ROOM LABELS
# ------------------------------------------------------------

for slot in range(
    layout.shape[0]
):

    if not bool(mask[slot]):
        continue

    room = get_room_info(
        slot_to_room,
        slot,
    )

    room_id = room.get(
        "id",
        f"slot_{slot}",
    )

    room_type = room.get(
        "type",
        "Unknown",
    )

    cells = room_cells.get(
        slot,
        [],
    )

    if not cells:
        cells = room_cells.get(
            str(slot),
            [],
        )

    if not cells:
        continue

    centers_x = []
    centers_y = []

    for cell in cells:

        # V4 cell may be stored as:
        # (iy, ix)
        if (
            isinstance(
                cell,
                (tuple, list)
            )
            and len(cell) >= 2
        ):

            iy = int(
                cell[0]
            )

            ix = int(
                cell[1]
            )

            if (
                0 <= ix < nx
                and
                0 <= iy < ny
            ):

                centers_x.append(
                    (
                        float(
                            x_edges[ix]
                        )
                        +
                        float(
                            x_edges[
                                ix + 1
                            ]
                        )
                    )
                    / 2.0
                )

                centers_y.append(
                    (
                        float(
                            y_edges[iy]
                        )
                        +
                        float(
                            y_edges[
                                iy + 1
                            ]
                        )
                    )
                    / 2.0
                )

    if centers_x:

        label_x = (
            sum(centers_x)
            /
            len(centers_x)
        )

        label_y = (
            sum(centers_y)
            /
            len(centers_y)
        )

    else:

        label_x = float(
            layout[
                slot,
                0
            ]
        )

        label_y = float(
            layout[
                slot,
                1
            ]
        )

    ax.text(
        label_x,
        label_y,
        room_type,
        ha="center",
        va="center",
        fontsize=8,
        fontweight="bold",
    )


# ------------------------------------------------------------
# DRAW NORMALIZED PLOT BOUNDARY
# ------------------------------------------------------------

plot_boundary = Rectangle(
    (0.0, 0.0),
    1.0,
    1.0,
    fill=False,
    edgecolor="black",
    linewidth=3.0,
)

ax.add_patch(
    plot_boundary
)


# ------------------------------------------------------------
# FINAL PLOT SETTINGS
# ------------------------------------------------------------

ax.set_xlim(
    -0.03,
    1.03,
)

ax.set_ylim(
    1.03,
    -0.03,
)

ax.set_aspect(
    "equal"
)

ax.set_title(
    "V4 Ownership Preview - Validated Geometry\n"
    f"Plot: {plot['width']} x {plot['length']} {plot['unit']}"
)

ax.set_xlabel(
    "Normalized Plot Width"
)

ax.set_ylabel(
    "Normalized Plot Length"
)

plt.tight_layout()


plt.savefig(
    OUTPUT_PATH,
    dpi=200,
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
print("=" * 90)


if v4_pass:

    print(
        "V4 CONSTRUCTION TEST: PASS"
    )

    print(
        "NOW INSPECT THE PREVIEW IMAGE BEFORE "
        "RUNNING WALLS OR DOORS."
    )

else:

    print(
        "V4 CONSTRUCTION TEST: FAIL"
    )

    print(
        "DO NOT CONTINUE TO WALLS OR DOORS."
    )


print("=" * 90)

print()
print(
    "Architectural-only spaces such as PoojaRoom "
    "and Parking are intentionally NOT inserted into "
    "the learned V4 ownership grid in this test."
)

print(
    "This test is checking only the 9 validated "
    "learned-room regions first."
)