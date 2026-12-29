
import matplotlib.pyplot as plt
import torch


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


def render_orthogonal_regions(
    construction,
    layout,
    room_mask,
    title="Orthogonal Floor Plan",
    figsize=(7, 7),
    linewidth=2.0,
):
    """
    Render orthogonal construction while suppressing
    internal grid edges between cells owned by the
    same room.

    This does not modify geometry or ownership.
    """

    if layout.ndim == 3:
        layout = layout[0]

    if room_mask.ndim == 2:
        room_mask = room_mask[0]

    ownership = construction["ownership"]

    x_edges = construction["x_edges"]
    y_edges = construction["y_edges"]

    rows, cols = ownership.shape

    fig, ax = plt.subplots(
        figsize=figsize
    )


    # ========================================================
    # DRAW ONLY TRUE REGION BOUNDARIES
    # ========================================================

    for r in range(rows):

        for c in range(cols):

            owner = int(
                ownership[r, c]
            )

            if owner < 0:
                continue

            x1 = float(x_edges[c])
            x2 = float(x_edges[c + 1])

            y1 = float(y_edges[r])
            y2 = float(y_edges[r + 1])


            # ------------------------------------------------
            # TOP
            # ------------------------------------------------

            top_owner = (
                int(ownership[r - 1, c])
                if r > 0
                else -1
            )

            if top_owner != owner:

                ax.plot(
                    [x1, x2],
                    [y1, y1],
                    linewidth=linewidth,
                )


            # ------------------------------------------------
            # BOTTOM
            # ------------------------------------------------

            bottom_owner = (
                int(ownership[r + 1, c])
                if r < rows - 1
                else -1
            )

            if bottom_owner != owner:

                ax.plot(
                    [x1, x2],
                    [y2, y2],
                    linewidth=linewidth,
                )


            # ------------------------------------------------
            # LEFT
            # ------------------------------------------------

            left_owner = (
                int(ownership[r, c - 1])
                if c > 0
                else -1
            )

            if left_owner != owner:

                ax.plot(
                    [x1, x1],
                    [y1, y2],
                    linewidth=linewidth,
                )


            # ------------------------------------------------
            # RIGHT
            # ------------------------------------------------

            right_owner = (
                int(ownership[r, c + 1])
                if c < cols - 1
                else -1
            )

            if right_owner != owner:

                ax.plot(
                    [x2, x2],
                    [y1, y2],
                    linewidth=linewidth,
                )


    # ========================================================
    # ROOM LABELS
    #
    # Use mean center of OWNED CELLS instead of predicted
    # bbox center. This keeps labels inside constructed region.
    # ========================================================

    valid = torch.where(
        room_mask.bool()
    )[0].tolist()


    for idx in valid:

        cells = construction[
            "room_cells"
        ].get(
            idx,
            []
        )

        if not cells:
            continue


        total_area = 0.0
        weighted_x = 0.0
        weighted_y = 0.0


        for (
            x1,
            y1,
            x2,
            y2,
        ) in cells:

            area = (
                (x2 - x1)
                *
                (y2 - y1)
            )

            cx = (
                x1 + x2
            ) / 2

            cy = (
                y1 + y2
            ) / 2

            total_area += area

            weighted_x += (
                cx * area
            )

            weighted_y += (
                cy * area
            )


        if total_area <= 0:
            continue


        label_x = (
            weighted_x
            /
            total_area
        )

        label_y = (
            weighted_y
            /
            total_area
        )


        type_idx = int(
            torch.argmax(
                layout[
                    idx,
                    6:14
                ]
            ).item()
        )


        ax.text(
            label_x,
            label_y,
            f"{idx}\n{ROOM_NAMES[type_idx]}",
            ha="center",
            va="center",
            fontsize=8,
        )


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

    ax.set_xticks([])
    ax.set_yticks([])

    ax.set_title(
        title
    )

    for spine in ax.spines.values():
        spine.set_visible(False)

    plt.tight_layout()

    return fig, ax
