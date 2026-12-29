
import numpy as np
import torch
import heapq


def construct_orthogonal_regions_v4(
    layout,
    room_mask,
    target_area_ratio=0.50,
):
    """
    Orthogonal Constructor V4

    V4 keeps the successful V3 strategy:
      1. Every room receives a protected seed.
      2. Every room grows a connected core.
      3. Remaining cells are assigned only through
         connected expansion.

    This prevents disconnected room islands from being
    created during the final competitive assignment.

    This constructor:
      - does NOT use ground truth
      - does NOT use Structural V1
      - does NOT change predicted geometry
      - does NOT change room semantics
    """

    # --------------------------------------------------------
    # INPUT NORMALIZATION
    # --------------------------------------------------------

    if layout.ndim == 3:
        if layout.shape[0] != 1:
            raise ValueError("Expected one house.")
        layout = layout[0]

    if room_mask.ndim == 2:
        if room_mask.shape[0] != 1:
            raise ValueError("Expected one house.")
        room_mask = room_mask[0]

    layout = layout.detach().cpu()
    room_mask = room_mask.detach().cpu().bool()

    valid_rooms = torch.where(room_mask)[0].tolist()

    if len(valid_rooms) == 0:
        raise ValueError("No valid rooms found.")

    # --------------------------------------------------------
    # ROOM RECTANGLES
    # --------------------------------------------------------

    room_boxes = {}

    x_edges = []
    y_edges = []

    for idx in valid_rooms:

        cx = float(layout[idx, 0])
        cy = float(layout[idx, 1])

        w = float(layout[idx, 2])
        h = float(layout[idx, 3])

        x1 = max(0.0, cx - w / 2.0)
        x2 = min(1.0, cx + w / 2.0)

        y1 = max(0.0, cy - h / 2.0)
        y2 = min(1.0, cy + h / 2.0)

        room_boxes[idx] = {
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "cx": cx,
            "cy": cy,
            "w": w,
            "h": h,
            "area": max(0.0, (x2 - x1) * (y2 - y1)),
        }

        x_edges.extend([x1, x2])
        y_edges.extend([y1, y2])

    # Rounded edges avoid tiny floating-point duplicate lines.
    x_edges = np.asarray(
        sorted(set(round(float(x), 6) for x in x_edges)),
        dtype=np.float64,
    )

    y_edges = np.asarray(
        sorted(set(round(float(y), 6) for y in y_edges)),
        dtype=np.float64,
    )

    rows = len(y_edges) - 1
    cols = len(x_edges) - 1

    if rows <= 0 or cols <= 0:
        raise ValueError("Invalid orthogonal grid.")

    ownership = np.full(
        (rows, cols),
        -1,
        dtype=np.int16,
    )

    # --------------------------------------------------------
    # GRID CELL INFORMATION
    # --------------------------------------------------------

    cell_centers = {}
    cell_areas = {}

    for r in range(rows):
        for c in range(cols):

            x1 = float(x_edges[c])
            x2 = float(x_edges[c + 1])

            y1 = float(y_edges[r])
            y2 = float(y_edges[r + 1])

            cell_centers[(r, c)] = (
                (x1 + x2) / 2.0,
                (y1 + y2) / 2.0,
            )

            cell_areas[(r, c)] = max(
                0.0,
                (x2 - x1) * (y2 - y1),
            )

    # --------------------------------------------------------
    # ROOM ELIGIBILITY
    # --------------------------------------------------------

    eligible = {
        idx: set()
        for idx in valid_rooms
    }

    cell_candidates = {
        (r, c): []
        for r in range(rows)
        for c in range(cols)
    }

    eps = 1e-9

    for r in range(rows):
        for c in range(cols):

            x, y = cell_centers[(r, c)]

            for idx in valid_rooms:

                box = room_boxes[idx]

                if (
                    box["x1"] - eps <= x <= box["x2"] + eps
                    and
                    box["y1"] - eps <= y <= box["y2"] + eps
                ):
                    eligible[idx].add((r, c))
                    cell_candidates[(r, c)].append(idx)

    # --------------------------------------------------------
    # DISTANCE SCORE
    # --------------------------------------------------------

    def room_score(idx, cell):

        x, y = cell_centers[cell]

        box = room_boxes[idx]

        half_w = max(
            (box["x2"] - box["x1"]) / 2.0,
            1e-8,
        )

        half_h = max(
            (box["y2"] - box["y1"]) / 2.0,
            1e-8,
        )

        return (
            abs(x - box["cx"]) / half_w
            +
            abs(y - box["cy"]) / half_h
        )

    # --------------------------------------------------------
    # FOUR-NEIGHBOUR FUNCTION
    # --------------------------------------------------------

    def neighbours(cell):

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
                yield nr, nc

    # --------------------------------------------------------
    # STEP 1 — PROTECTED SEED FOR EVERY ROOM
    # --------------------------------------------------------

    # Small rooms first because they are most vulnerable
    # to being swallowed by larger overlapping rooms.
    room_order = sorted(
        valid_rooms,
        key=lambda idx: room_boxes[idx]["area"],
    )

    protected_cells = {}

    for idx in room_order:

        candidates = []

        for cell in eligible[idx]:

            r, c = cell

            if ownership[r, c] >= 0:
                continue

            candidates.append(
                (
                    room_score(idx, cell),
                    -cell_areas[cell],
                    r,
                    c,
                )
            )

        if not candidates:
            # This should be extremely rare because every
            # rectangle contributes its own grid boundaries.
            continue

        candidates.sort()

        _, _, r, c = candidates[0]

        ownership[r, c] = idx
        protected_cells[idx] = (r, c)

    # --------------------------------------------------------
    # STEP 2 — CONNECTED CORE GROWTH
    # --------------------------------------------------------

    core_area = {
        idx: 0.0
        for idx in valid_rooms
    }

    for idx, cell in protected_cells.items():
        core_area[idx] = cell_areas[cell]

    for idx in room_order:

        if idx not in protected_cells:
            continue

        target_area = (
            room_boxes[idx]["area"]
            *
            float(target_area_ratio)
        )

        if core_area[idx] >= target_area:
            continue

        frontier = []
        queued = set()

        def add_core_candidate(cell):

            if cell in queued:
                return

            if cell not in eligible[idx]:
                return

            r, c = cell

            if ownership[r, c] >= 0:
                return

            queued.add(cell)

            heapq.heappush(
                frontier,
                (
                    room_score(idx, cell),
                    -cell_areas[cell],
                    r,
                    c,
                ),
            )

        seed = protected_cells[idx]

        for nb in neighbours(seed):
            add_core_candidate(nb)

        while (
            frontier
            and
            core_area[idx] < target_area
        ):

            _, _, r, c = heapq.heappop(frontier)

            cell = (r, c)

            if ownership[r, c] >= 0:
                continue

            if cell not in eligible[idx]:
                continue

            # Must still touch this room's existing region.
            touches_room = any(
                int(ownership[nr, nc]) == idx
                for nr, nc in neighbours(cell)
            )

            if not touches_room:
                continue

            ownership[r, c] = idx
            core_area[idx] += cell_areas[cell]

            for nb in neighbours(cell):
                add_core_candidate(nb)

    # --------------------------------------------------------
    # STEP 3 — GLOBAL CONNECTED COMPETITIVE GROWTH
    # --------------------------------------------------------

    # Important difference from V3:
    # a room can compete for a cell ONLY if that cell touches
    # its already-connected region.

    frontier = []

    def push_growth_candidate(idx, cell):

        if cell not in eligible[idx]:
            return

        r, c = cell

        if ownership[r, c] >= 0:
            return

        heapq.heappush(
            frontier,
            (
                room_score(idx, cell),
                -cell_areas[cell],
                idx,
                r,
                c,
            ),
        )

    # Start expansion from all currently owned cells.
    for r in range(rows):
        for c in range(cols):

            owner = int(ownership[r, c])

            if owner < 0:
                continue

            for nb in neighbours((r, c)):
                push_growth_candidate(owner, nb)

    while frontier:

        _, _, idx, r, c = heapq.heappop(frontier)

        cell = (r, c)

        if ownership[r, c] >= 0:
            continue

        if cell not in eligible[idx]:
            continue

        # Re-check connectivity at the moment of assignment.
        if not any(
            int(ownership[nr, nc]) == idx
            for nr, nc in neighbours(cell)
        ):
            continue

        ownership[r, c] = idx

        # Grow further only from this newly connected cell.
        for nb in neighbours(cell):
            push_growth_candidate(idx, nb)

    # --------------------------------------------------------
    # STEP 4 — DIAGNOSTIC UNASSIGNED CELLS
    # --------------------------------------------------------

    unassigned_eligible_cells = 0
    unassigned_eligible_area = 0.0

    for r in range(rows):
        for c in range(cols):

            if (
                ownership[r, c] < 0
                and
                len(cell_candidates[(r, c)]) > 0
            ):
                unassigned_eligible_cells += 1
                unassigned_eligible_area += (
                    cell_areas[(r, c)]
                )

    # --------------------------------------------------------
    # STEP 5 — BUILD ROOM CELL LIST
    # --------------------------------------------------------

    room_cells = {
        idx: []
        for idx in valid_rooms
    }

    for r in range(rows):
        for c in range(cols):

            owner = int(ownership[r, c])

            if owner < 0:
                continue

            room_cells[owner].append(
                (
                    float(x_edges[c]),
                    float(y_edges[r]),
                    float(x_edges[c + 1]),
                    float(y_edges[r + 1]),
                )
            )

    return {
        "x_edges": x_edges,
        "y_edges": y_edges,
        "ownership": ownership,
        "room_cells": room_cells,
        "room_boxes": room_boxes,
        "protected_cells": protected_cells,
        "core_area": core_area,
        "target_area_ratio": float(target_area_ratio),
        "unassigned_eligible_cells": unassigned_eligible_cells,
        "unassigned_eligible_area": unassigned_eligible_area,
    }
