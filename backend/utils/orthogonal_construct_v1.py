
import numpy as np
import torch


def construct_orthogonal_regions(
    layout,
    room_mask,
):
    """
    Construct mutually-exclusive orthogonal room regions
    from final predicted room rectangles.

    Uses ONLY generated geometry.

    No GT.
    No Structural V1.
    No reference polygons.

    Returns
    -------
    dict containing:

        x_edges
        y_edges
        ownership
        room_cells

    ownership[r, c]:
        -1 = background
        >=0 = room index
    """

    if layout.ndim == 3:

        if layout.shape[0] != 1:
            raise ValueError(
                "One house expected."
            )

        layout = layout[0]


    if room_mask.ndim == 2:

        if room_mask.shape[0] != 1:
            raise ValueError(
                "One house expected."
            )

        room_mask = room_mask[0]


    layout = (
        layout
        .detach()
        .cpu()
    )

    room_mask = (
        room_mask
        .detach()
        .cpu()
        .bool()
    )


    valid = torch.where(
        room_mask
    )[0].tolist()


    # ========================================================
    # 1. COLLECT RECTANGLE EDGES
    # ========================================================

    x_edges = []
    y_edges = []


    room_boxes = {}


    for idx in valid:

        cx = float(
            layout[idx, 0]
        )

        cy = float(
            layout[idx, 1]
        )

        w = float(
            layout[idx, 2]
        )

        h = float(
            layout[idx, 3]
        )


        x1 = max(
            0.0,
            cx - w / 2
        )

        x2 = min(
            1.0,
            cx + w / 2
        )

        y1 = max(
            0.0,
            cy - h / 2
        )

        y2 = min(
            1.0,
            cy + h / 2
        )


        room_boxes[idx] = (
            x1,
            y1,
            x2,
            y2,
            cx,
            cy,
            w,
            h,
        )


        x_edges.extend(
            [x1, x2]
        )

        y_edges.extend(
            [y1, y2]
        )


    # ========================================================
    # 2. UNIQUE SORTED GRID LINES
    # ========================================================

    x_edges = np.asarray(
        sorted(
            set(
                round(x, 6)
                for x in x_edges
            )
        ),
        dtype=np.float32,
    )

    y_edges = np.asarray(
        sorted(
            set(
                round(y, 6)
                for y in y_edges
            )
        ),
        dtype=np.float32,
    )


    rows = len(
        y_edges
    ) - 1

    cols = len(
        x_edges
    ) - 1


    ownership = np.full(
        (
            rows,
            cols
        ),
        -1,
        dtype=np.int16,
    )


    # ========================================================
    # 3. ASSIGN EACH RECTANGULAR CELL
    # ========================================================

    for r in range(rows):

        y1 = float(
            y_edges[r]
        )

        y2 = float(
            y_edges[r + 1]
        )

        cell_y = (
            y1 + y2
        ) / 2


        for c in range(cols):

            x1 = float(
                x_edges[c]
            )

            x2 = float(
                x_edges[c + 1]
            )

            cell_x = (
                x1 + x2
            ) / 2


            candidates = []


            for idx in valid:

                (
                    rx1,
                    ry1,
                    rx2,
                    ry2,
                    rcx,
                    rcy,
                    rw,
                    rh,
                ) = room_boxes[idx]


                # Cell center lies inside
                # this predicted room box.
                if (
                    cell_x >= rx1
                    and
                    cell_x <= rx2
                    and
                    cell_y >= ry1
                    and
                    cell_y <= ry2
                ):

                    # Normalized Manhattan score.
                    #
                    # Only used to resolve overlapping
                    # room proposals.
                    score = (
                        abs(
                            cell_x - rcx
                        )
                        /
                        max(
                            rw / 2,
                            1e-8
                        )
                        +
                        abs(
                            cell_y - rcy
                        )
                        /
                        max(
                            rh / 2,
                            1e-8
                        )
                    )


                    candidates.append(
                        (
                            score,
                            idx
                        )
                    )


            if candidates:

                candidates.sort(
                    key=lambda x: (
                        x[0],
                        x[1]
                    )
                )

                ownership[
                    r,
                    c
                ] = candidates[0][1]


    # ========================================================
    # 4. EXTRACT CELLS PER ROOM
    # ========================================================

    room_cells = {
        idx: []
        for idx in valid
    }


    for r in range(rows):

        for c in range(cols):

            owner = int(
                ownership[
                    r,
                    c
                ]
            )

            if owner < 0:
                continue


            room_cells[
                owner
            ].append(
                (
                    float(
                        x_edges[c]
                    ),

                    float(
                        y_edges[r]
                    ),

                    float(
                        x_edges[c + 1]
                    ),

                    float(
                        y_edges[r + 1]
                    ),
                )
            )


    return {
        "x_edges":
            x_edges,

        "y_edges":
            y_edges,

        "ownership":
            ownership,

        "room_cells":
            room_cells,

        "room_boxes":
            room_boxes,
    }
