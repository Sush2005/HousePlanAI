
import numpy as np
import torch
import heapq


def construct_orthogonal_regions_v3(
    layout,
    room_mask,
    target_area_ratio=0.50,
):
    """
    Orthogonal Constructor V3

    Goals
    -----
    1. Every room survives.
    2. Room ownership grows from a protected seed.
    3. Core growth is 4-neighbour connected.
    4. Try to preserve at least target_area_ratio
       of each predicted room proposal.
    5. Remaining cells are assigned competitively.

    Does NOT use:
        Ground truth
        Structural V1
        Reference polygons
        Reference adjacency

    Does NOT modify:
        predicted centers
        predicted sizes
        room semantics
    """

    # ========================================================
    # INPUT NORMALIZATION
    # ========================================================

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
    # ROOM BOXES + GRID
    # ========================================================

    room_boxes = {}

    x_edges = []
    y_edges = []


    for idx in valid:

        cx = float(layout[idx, 0])
        cy = float(layout[idx, 1])

        w = float(layout[idx, 2])
        h = float(layout[idx, 3])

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


        room_boxes[idx] = {
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "cx": cx,
            "cy": cy,
            "w": w,
            "h": h,
            "area": w * h,
        }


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


    rows = len(y_edges) - 1
    cols = len(x_edges) - 1


    ownership = np.full(
        (rows, cols),
        -1,
        dtype=np.int16,
    )


    # ========================================================
    # CELL INFORMATION
    # ========================================================

    centers = {}

    areas = {}


    for r in range(rows):

        for c in range(cols):

            x1 = float(x_edges[c])
            x2 = float(x_edges[c + 1])

            y1 = float(y_edges[r])
            y2 = float(y_edges[r + 1])


            centers[(r, c)] = (
                (x1 + x2) / 2,
                (y1 + y2) / 2,
            )


            areas[(r, c)] = (
                (x2 - x1)
                *
                (y2 - y1)
            )


    # ========================================================
    # ELIGIBLE CELLS PER ROOM
    # ========================================================

    eligible = {
        idx: set()
        for idx in valid
    }


    for idx in valid:

        box = room_boxes[idx]


        for r in range(rows):

            for c in range(cols):

                x, y = centers[(r, c)]


                if (
                    x >= box["x1"]
                    and
                    x <= box["x2"]
                    and
                    y >= box["y1"]
                    and
                    y <= box["y2"]
                ):

                    eligible[idx].add(
                        (r, c)
                    )


    # ========================================================
    # NORMALIZED ROOM-CENTER SCORE
    # ========================================================

    def score(
        idx,
        cell
    ):

        r, c = cell

        x, y = centers[
            (r, c)
        ]

        box = room_boxes[idx]


        return (
            abs(
                x - box["cx"]
            )
            /
            max(
                box["w"] / 2,
                1e-8
            )
            +
            abs(
                y - box["cy"]
            )
            /
            max(
                box["h"] / 2,
                1e-8
            )
        )


    # ========================================================
    # 1. PROTECTED SEEDS
    #
    # Small rooms first.
    # ========================================================

    room_order = sorted(
        valid,
        key=lambda idx:
            room_boxes[idx]["area"]
    )


    protected_cells = {}


    for idx in room_order:

        candidates = []


        for cell in eligible[idx]:

            r, c = cell

            if ownership[
                r,
                c
            ] >= 0:

                continue


            candidates.append(
                (
                    score(
                        idx,
                        cell
                    ),

                    -areas[cell],

                    r,
                    c,
                )
            )


        if not candidates:

            continue


        candidates.sort()

        _, _, r, c = (
            candidates[0]
        )


        ownership[
            r,
            c
        ] = idx


        protected_cells[idx] = (
            r,
            c
        )


    # ========================================================
    # 2. CONNECTED CORE GROWTH
    #
    # Grow each room outward from its protected seed until
    # target_area_ratio of predicted area is reached,
    # or no eligible free neighbour remains.
    # ========================================================

    core_area = {
        idx: 0.0
        for idx in valid
    }


    for idx, cell in (
        protected_cells.items()
    ):

        core_area[idx] += (
            areas[cell]
        )


    def neighbours(
        cell
    ):

        r, c = cell

        for nr, nc in (
            (r - 1, c),
            (r + 1, c),
            (r, c - 1),
            (r, c + 1),
        ):

            if (
                0 <= nr < rows
                and
                0 <= nc < cols
            ):

                yield (
                    nr,
                    nc
                )


    # Grow smaller rooms first because they are the ones
    # most vulnerable to complete containment.
    for idx in room_order:

        if idx not in protected_cells:
            continue


        target_area = (
            room_boxes[idx]["area"]
            *
            target_area_ratio
        )


        if core_area[idx] >= target_area:
            continue


        frontier = []

        seen = set()


        seed = protected_cells[idx]


        for nb in neighbours(
            seed
        ):

            if (
                nb in eligible[idx]
                and
                ownership[
                    nb[0],
                    nb[1]
                ] < 0
            ):

                heapq.heappush(
                    frontier,
                    (
                        score(
                            idx,
                            nb
                        ),
                        -areas[nb],
                        nb,
                    )
                )

                seen.add(nb)


        while (
            frontier
            and
            core_area[idx]
            <
            target_area
        ):

            _, _, cell = (
                heapq.heappop(
                    frontier
                )
            )

            r, c = cell


            if ownership[
                r,
                c
            ] >= 0:

                continue


            if cell not in eligible[idx]:
                continue


            ownership[
                r,
                c
            ] = idx


            core_area[idx] += (
                areas[cell]
            )


            for nb in neighbours(
                cell
            ):

                if nb in seen:
                    continue


                if nb not in eligible[idx]:
                    continue


                nr, nc = nb


                if ownership[
                    nr,
                    nc
                ] >= 0:

                    continue


                heapq.heappush(
                    frontier,
                    (
                        score(
                            idx,
                            nb
                        ),
                        -areas[nb],
                        nb,
                    )
                )

                seen.add(nb)


    # ========================================================
    # 3. ASSIGN REMAINING CELLS
    #
    # Any unclaimed cell covered by at least one proposal
    # is assigned to the best-scoring room.
    # ========================================================

    for r in range(rows):

        for c in range(cols):

            if ownership[
                r,
                c
            ] >= 0:

                continue


            cell = (
                r,
                c
            )


            candidates = []


            for idx in valid:

                if cell not in eligible[idx]:
                    continue


                candidates.append(
                    (
                        score(
                            idx,
                            cell
                        ),
                        idx,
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
                ] = (
                    candidates[
                        0
                    ][1]
                )


    # ========================================================
    # 4. ROOM CELLS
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

        "core_area":
            core_area,

        "target_area_ratio":
            target_area_ratio,
    }
