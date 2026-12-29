
import numpy as np
import torch


def construct_orthogonal_regions_v2(
    layout,
    room_mask,
):
    """
    Orthogonal room construction V2.

    Improvements over V1:
    ---------------------
    1. Every room receives a protected seed cell.
    2. Remaining cells use normalized Manhattan ownership.
    3. No GT / Structural V1 information is used.
    4. Geometry itself is not modified.

    Goal:
        Prevent completely contained rooms from disappearing.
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
    # 1. ROOM BOXES + GRID EDGES
    # ========================================================

    room_boxes = {}

    x_edges = []
    y_edges = []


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
        (rows, cols),
        -1,
        dtype=np.int16,
    )


    # ========================================================
    # 2. PRECOMPUTE CELL CENTERS
    # ========================================================

    cell_centers = {}

    for r in range(rows):

        for c in range(cols):

            cell_centers[
                (r, c)
            ] = (
                (
                    float(x_edges[c])
                    +
                    float(x_edges[c + 1])
                )
                / 2,

                (
                    float(y_edges[r])
                    +
                    float(y_edges[r + 1])
                )
                / 2,
            )


    # ========================================================
    # 3. FIND PROTECTED SEED CELL FOR EACH ROOM
    #
    # Process smaller rooms first.
    # This prevents a large containing room from stealing
    # the only central cell available to a small room.
    # ========================================================

    room_order = sorted(
        valid,
        key=lambda idx:
            float(
                layout[idx, 2]
                *
                layout[idx, 3]
            )
    )


    protected_cells = {}


    for idx in room_order:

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


        candidates = []


        for r in range(rows):

            for c in range(cols):

                # Already reserved by another room.
                if ownership[
                    r,
                    c
                ] >= 0:

                    continue


                cell_x, cell_y = (
                    cell_centers[
                        (r, c)
                    ]
                )


                if not (
                    cell_x >= rx1
                    and
                    cell_x <= rx2
                    and
                    cell_y >= ry1
                    and
                    cell_y <= ry2
                ):
                    continue


                # Distance to predicted room center.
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


                # Prefer larger cells when two cells have
                # almost identical center score.
                area = (
                    float(
                        x_edges[c + 1]
                        -
                        x_edges[c]
                    )
                    *
                    float(
                        y_edges[r + 1]
                        -
                        y_edges[r]
                    )
                )


                candidates.append(
                    (
                        score,
                        -area,
                        r,
                        c,
                    )
                )


        if candidates:

            candidates.sort()

            _, _, r, c = (
                candidates[0]
            )

            ownership[
                r,
                c
            ] = idx

            protected_cells[
                idx
            ] = (
                r,
                c
            )


    # ========================================================
    # 4. ASSIGN REMAINING CELLS
    # ========================================================

    for r in range(rows):

        for c in range(cols):

            # Protected seed.
            if ownership[
                r,
                c
            ] >= 0:

                continue


            cell_x, cell_y = (
                cell_centers[
                    (r, c)
                ]
            )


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


                if not (
                    cell_x >= rx1
                    and
                    cell_x <= rx2
                    and
                    cell_y >= ry1
                    and
                    cell_y <= ry2
                ):
                    continue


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
                        idx,
                    )
                )


            if candidates:

                candidates.sort(
                    key=lambda x: (
                        x[0],
                        x[1],
                    )
                )

                ownership[
                    r,
                    c
                ] = candidates[
                    0
                ][1]


    # ========================================================
    # 5. ROOM CELLS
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

        "protected_cells":
            protected_cells,
    }
