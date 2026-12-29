
import numpy as np
from collections import deque


# ============================================================
# COMPONENTS
# ============================================================

def _whole_components(ownership):

    remaining = set(
        zip(*np.where(ownership >= 0))
    )

    components = []

    while remaining:

        start = remaining.pop()

        queue = deque([start])
        component = [start]

        while queue:

            r, c = queue.popleft()

            for nr, nc in (
                (r - 1, c),
                (r + 1, c),
                (r, c - 1),
                (r, c + 1),
            ):

                if (nr, nc) in remaining:

                    remaining.remove((nr, nc))
                    queue.append((nr, nc))
                    component.append((nr, nc))

        components.append(component)

    return components


# ============================================================
# CELL RECTANGLE
# ============================================================

def _cell_rect(result, cell):

    r, c = cell

    x = result["x_edges"]
    y = result["y_edges"]

    return (
        float(x[c]),
        float(y[r]),
        float(x[c + 1]),
        float(y[r + 1]),
    )


# ============================================================
# GAP
# ============================================================

def _interval_gap(
    a1, a2,
    b1, b2,
):

    return max(
        b1 - a2,
        a1 - b2,
        0.0,
    )


def _closest_pair(
    result,
    comp_a,
    comp_b,
):

    best = None

    for ca in comp_a:

        ra = _cell_rect(
            result,
            ca
        )

        for cb in comp_b:

            rb = _cell_rect(
                result,
                cb
            )

            dx = _interval_gap(
                ra[0], ra[2],
                rb[0], rb[2],
            )

            dy = _interval_gap(
                ra[1], ra[3],
                rb[1], rb[3],
            )

            distance = float(
                np.hypot(dx, dy)
            )

            candidate = (
                distance,
                dx,
                dy,
                ca,
                cb,
                ra,
                rb,
            )

            if (
                best is None
                or
                distance < best[0]
            ):
                best = candidate

    return best


# ============================================================
# MST
# ============================================================

def _build_mst(
    result,
    components,
):

    n = len(components)

    if n <= 1:
        return []

    pair_data = {}

    for i in range(n):

        for j in range(
            i + 1,
            n
        ):

            pair_data[(i, j)] = (
                _closest_pair(
                    result,
                    components[i],
                    components[j],
                )
            )

    visited = {0}
    links = []

    while len(visited) < n:

        best = None

        for i in visited:

            for j in range(n):

                if j in visited:
                    continue

                key = (
                    min(i, j),
                    max(i, j),
                )

                info = pair_data[key]

                candidate = (
                    info[0],
                    i,
                    j,
                    info,
                )

                if (
                    best is None
                    or
                    candidate[0] < best[0]
                ):
                    best = candidate

        if best is None:
            raise RuntimeError(
                "Unable to build component MST."
            )

        _, i, j, info = best

        links.append({
            "component_a": i,
            "component_b": j,
            "info": info,
        })

        visited.add(j)

    return links


# ============================================================
# AXIS CONNECTOR
# ============================================================

def _axis_connector(
    ra,
    rb,
    dx,
    dy,
    max_width=0.005,
):

    eps = 1e-9

    # --------------------------------------------------------
    # Horizontal connection
    # --------------------------------------------------------

    if dx > eps and dy <= eps:

        if ra[2] <= rb[0]:

            x1 = ra[2]
            x2 = rb[0]

        elif rb[2] <= ra[0]:

            x1 = rb[2]
            x2 = ra[0]

        else:

            return None


        overlap_lo = max(
            ra[1],
            rb[1],
        )

        overlap_hi = min(
            ra[3],
            rb[3],
        )


        if overlap_hi > overlap_lo + eps:

            y1 = overlap_lo
            y2 = overlap_hi

        else:

            if ra[3] <= rb[1]:

                y = (
                    ra[3]
                    +
                    rb[1]
                ) / 2.0

            elif rb[3] <= ra[1]:

                y = (
                    rb[3]
                    +
                    ra[1]
                ) / 2.0

            else:

                y = (
                    max(
                        ra[1],
                        rb[1],
                    )
                    +
                    min(
                        ra[3],
                        rb[3],
                    )
                ) / 2.0


            local_width = min(
                max_width,
                ra[3] - ra[1],
                rb[3] - rb[1],
            )

            local_width = max(
                local_width,
                0.0005,
            )

            half = (
                local_width
                / 2.0
            )

            y1 = y - half
            y2 = y + half


        return (
            min(x1, x2),
            y1,
            max(x1, x2),
            y2,
        )


    # --------------------------------------------------------
    # Vertical connection
    # --------------------------------------------------------

    if dy > eps and dx <= eps:

        if ra[3] <= rb[1]:

            y1 = ra[3]
            y2 = rb[1]

        elif rb[3] <= ra[1]:

            y1 = rb[3]
            y2 = ra[1]

        else:

            return None


        overlap_lo = max(
            ra[0],
            rb[0],
        )

        overlap_hi = min(
            ra[2],
            rb[2],
        )


        if overlap_hi > overlap_lo + eps:

            x1 = overlap_lo
            x2 = overlap_hi

        else:

            if ra[2] <= rb[0]:

                x = (
                    ra[2]
                    +
                    rb[0]
                ) / 2.0

            elif rb[2] <= ra[0]:

                x = (
                    rb[2]
                    +
                    ra[0]
                ) / 2.0

            else:

                x = (
                    max(
                        ra[0],
                        rb[0],
                    )
                    +
                    min(
                        ra[2],
                        rb[2],
                    )
                ) / 2.0


            local_width = min(
                max_width,
                ra[2] - ra[0],
                rb[2] - rb[0],
            )

            local_width = max(
                local_width,
                0.0005,
            )

            half = (
                local_width
                / 2.0
            )

            x1 = x - half
            x2 = x + half


        return (
            x1,
            min(y1, y2),
            x2,
            max(y1, y2),
        )

    return None


# ============================================================
# DIAGONAL CONNECTORS
# ============================================================

def _diagonal_routes(
    ra,
    rb,
    max_width=0.005,
):

    # X direction

    if ra[2] <= rb[0]:

        xa = ra[2]
        xb = rb[0]

    elif rb[2] <= ra[0]:

        xa = ra[0]
        xb = rb[2]

    else:

        return []


    # Y direction

    if ra[3] <= rb[1]:

        ya = ra[3]
        yb = rb[1]

    elif rb[3] <= ra[1]:

        ya = ra[1]
        yb = rb[3]

    else:

        return []


    width = min(
        abs(ra[2] - ra[0]),
        abs(ra[3] - ra[1]),
        abs(rb[2] - rb[0]),
        abs(rb[3] - rb[1]),
    )

    width = max(
        min(
            width,
            max_width,
        ),
        0.0005,
    )

    half = width / 2.0


    # --------------------------------------------------------
    # X first, then Y
    # --------------------------------------------------------

    x_first = [
        (
            min(xa, xb),
            ya - half,
            max(xa, xb),
            ya + half,
        ),
        (
            xb - half,
            min(ya, yb),
            xb + half,
            max(ya, yb),
        ),
    ]


    # --------------------------------------------------------
    # Y first, then X
    # --------------------------------------------------------

    y_first = [
        (
            xa - half,
            min(ya, yb),
            xa + half,
            max(ya, yb),
        ),
        (
            min(xa, xb),
            yb - half,
            max(xa, xb),
            yb + half,
        ),
    ]


    return [
        x_first,
        y_first,
    ]


# ============================================================
# INTERSECTION CHECK
# ============================================================

def _positive_intersection(
    a,
    b,
    eps=1e-10,
):

    ix = (
        min(a[2], b[2])
        -
        max(a[0], b[0])
    )

    iy = (
        min(a[3], b[3])
        -
        max(a[1], b[1])
    )

    return (
        ix > eps
        and
        iy > eps
    )


def _owned_rectangles(result):

    ownership = result[
        "ownership"
    ]

    rows, cols = (
        ownership.shape
    )

    output = []

    for r in range(rows):

        for c in range(cols):

            owner = int(
                ownership[r, c]
            )

            if owner < 0:
                continue

            output.append(
                (
                    owner,
                    (r, c),
                    _cell_rect(
                        result,
                        (r, c),
                    ),
                )
            )

    return output


def _route_obstructions(
    route,
    occupied,
    endpoint_cells,
):

    endpoint_cells = set(
        endpoint_cells
    )

    blocked = set()

    for segment in route:

        for owner, cell, rect in occupied:

            if cell in endpoint_cells:
                continue

            if _positive_intersection(
                segment,
                rect,
            ):

                blocked.add(
                    (
                        owner,
                        cell,
                    )
                )

    return blocked


# ============================================================
# ROUTE LENGTH
# ============================================================

def _route_length(route):

    total = 0.0

    for (
        x1,
        y1,
        x2,
        y2,
    ) in route:

        total += max(
            abs(x2 - x1),
            abs(y2 - y1),
        )

    return total


# ============================================================
# MAIN STRUCTURAL CLOSURE
# ============================================================

def construct_structural_closure_v1(
    orthogonal_result,
    max_gap=0.020001,
    max_width=0.005,
):

    """
    Build separate structural connector rectangles between
    disconnected V4 constructed components.

    Important:
      - room ownership is NOT modified
      - room geometry is NOT modified
      - room semantics are NOT modified
      - connectors are stored separately

    Returns:
      connectors
      mst_links
      initial_components
      required_links
      successful_links
      failed_links
      max_gap
    """

    result = orthogonal_result

    ownership = result[
        "ownership"
    ]

    components = _whole_components(
        ownership
    )

    initial_components = len(
        components
    )


    # Already connected
    if initial_components <= 1:

        return {
            "connectors": [],
            "mst_links": [],
            "initial_components":
                initial_components,
            "required_links": 0,
            "successful_links": 0,
            "failed_links": [],
            "max_gap":
                float(max_gap),
        }


    mst = _build_mst(
        result,
        components,
    )


    occupied = _owned_rectangles(
        result
    )


    connectors = []
    successful_links = 0
    failed_links = []

    eps = 1e-9


    for link_id, link in enumerate(mst):

        (
            distance,
            dx,
            dy,
            cell_a,
            cell_b,
            ra,
            rb,
        ) = link["info"]


        # --------------------------------------------
        # Gap safety
        # --------------------------------------------

        if distance > max_gap:

            failed_links.append({
                "link_id": link_id,
                "reason": "gap_exceeds_limit",
                "distance": distance,
            })

            continue


        route = None
        route_kind = None


        # --------------------------------------------
        # Axis-aligned
        # --------------------------------------------

        if (
            (dx > eps and dy <= eps)
            or
            (dy > eps and dx <= eps)
        ):

            bridge = _axis_connector(
                ra,
                rb,
                dx,
                dy,
                max_width=max_width,
            )

            if bridge is not None:

                candidate = [
                    bridge
                ]

                blocked = (
                    _route_obstructions(
                        candidate,
                        occupied,
                        [
                            cell_a,
                            cell_b,
                        ],
                    )
                )

                if not blocked:

                    route = candidate

                    if dx > eps:

                        route_kind = (
                            "horizontal"
                        )

                    else:

                        route_kind = (
                            "vertical"
                        )


        # --------------------------------------------
        # Diagonal
        # --------------------------------------------

        elif (
            dx > eps
            and
            dy > eps
        ):

            routes = _diagonal_routes(
                ra,
                rb,
                max_width=max_width,
            )


            clear_routes = []

            for route_index, candidate in enumerate(
                routes
            ):

                blocked = (
                    _route_obstructions(
                        candidate,
                        occupied,
                        [
                            cell_a,
                            cell_b,
                        ],
                    )
                )

                if not blocked:

                    clear_routes.append(
                        (
                            _route_length(
                                candidate
                            ),
                            route_index,
                            candidate,
                        )
                    )


            if clear_routes:

                clear_routes.sort(
                    key=lambda x:
                        (
                            x[0],
                            x[1],
                        )
                )

                _, chosen_index, route = (
                    clear_routes[0]
                )

                route_kind = (
                    "diagonal_x_first"
                    if chosen_index == 0
                    else
                    "diagonal_y_first"
                )


        # --------------------------------------------
        # Failure
        # --------------------------------------------

        if route is None:

            failed_links.append({
                "link_id":
                    link_id,

                "reason":
                    "no_clear_route",

                "distance":
                    distance,

                "dx":
                    dx,

                "dy":
                    dy,
            })

            continue


        # --------------------------------------------
        # Store structural connector
        # --------------------------------------------

        connectors.append({
            "link_id":
                link_id,

            "component_a":
                link["component_a"],

            "component_b":
                link["component_b"],

            "distance":
                float(distance),

            "dx":
                float(dx),

            "dy":
                float(dy),

            "kind":
                route_kind,

            "endpoint_cell_a":
                tuple(
                    int(x)
                    for x in cell_a
                ),

            "endpoint_cell_b":
                tuple(
                    int(x)
                    for x in cell_b
                ),

            "rectangles": [
                tuple(
                    float(v)
                    for v in rect
                )
                for rect in route
            ],
        })

        successful_links += 1


    return {
        "connectors":
            connectors,

        "mst_links":
            mst,

        "initial_components":
            initial_components,

        "required_links":
            len(mst),

        "successful_links":
            successful_links,

        "failed_links":
            failed_links,

        "max_gap":
            float(max_gap),
    }
