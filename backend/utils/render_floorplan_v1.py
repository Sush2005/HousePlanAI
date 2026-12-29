
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


ROOM_NAMES = [
    "Living Room",
    "Master Room",
    "Kitchen",
    "Bathroom",
    "Common Room",
    "Balcony",
    "Dining Room",
    "Storage",
]


def render_floorplan(
    layout,
    room_mask,
    title="Generated Floor Plan",
    figsize=(8, 8),
    show_room_index=False,
):
    """
    Render a V2/V2.1 room-vector layout.

    Representation:
        [cx, cy, w, h, cos, sin, 8 room-type values]

    This renderer is intentionally deterministic.

    It does NOT use:
        - ground truth
        - Structural V1
        - reference adjacency
        - reference polygons

    It visualizes only information available in the
    generated final layout.
    """

    # Allow [1, R, 14] or [R, 14]
    if layout.ndim == 3:

        if layout.shape[0] != 1:
            raise ValueError(
                "Renderer expects one house at a time."
            )

        layout = layout[0]


    if room_mask.ndim == 2:

        if room_mask.shape[0] != 1:
            raise ValueError(
                "Renderer expects one house at a time."
            )

        room_mask = room_mask[0]


    valid_indices = (
        room_mask
        .bool()
        .nonzero(
            as_tuple=False
        )
        .flatten()
        .tolist()
    )


    fig, ax = plt.subplots(
        figsize=figsize
    )


    # ========================================================
    # HOUSE CANVAS
    # ========================================================

    outer = Rectangle(
        (0, 0),
        1,
        1,
        fill=False,
        linewidth=4,
    )

    ax.add_patch(outer)


    # ========================================================
    # ROOMS
    # ========================================================

    for idx in valid_indices:

        room = layout[idx]

        cx = float(room[0])
        cy = float(room[1])
        w = float(room[2])
        h = float(room[3])

        type_idx = int(
            room[6:14]
            .argmax()
            .item()
        )

        room_name = ROOM_NAMES[
            type_idx
        ]

        x = cx - w / 2
        y = cy - h / 2


        rect = Rectangle(
            (x, y),
            w,
            h,
            fill=False,
            linewidth=2,
        )

        ax.add_patch(rect)


        if show_room_index:

            label = (
                f"{idx}\n"
                f"{room_name}"
            )

        else:

            label = room_name


        ax.text(
            cx,
            cy,
            label,
            horizontalalignment="center",
            verticalalignment="center",
            fontsize=9,
            wrap=True,
        )


    # ========================================================
    # DISPLAY
    # ========================================================

    ax.set_xlim(
        -0.03,
        1.03
    )

    ax.set_ylim(
        1.03,
        -0.03
    )

    ax.set_aspect(
        "equal"
    )

    ax.set_title(
        title,
        fontsize=14,
        pad=12,
    )

    ax.set_xticks([])
    ax.set_yticks([])

    for spine in ax.spines.values():
        spine.set_visible(False)

    plt.tight_layout()

    return fig, ax
