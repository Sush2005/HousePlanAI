
import numpy as np


WIDTH_PRIORITY = (
    0.0200,
    0.0150,
    0.0100,
    0.0075,
    0.0050,
    0.0025,
)


# ============================================================
# BASIC GEOMETRY
# ============================================================

def _cell_rect(v4, cell):

    r, c = cell

    x = v4["x_edges"]
    y = v4["y_edges"]

    return (
        float(x[c]),
        float(y[r]),
        float(x[c + 1]),
        float(y[r + 1]),
    )


def _rect_area(rect):

    return max(
        0.0,
        rect[2] - rect[0]
    ) * max(
        0.0,
        rect[3] - rect[1]
    )


def _intersection_area(a, b):

    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])

    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])

    if x2 <= x1 or y2 <= y1:
        return 0.0

    return (
        (x2 - x1)
        *
        (y2 - y1)
    )


def _boundary_contact_length(
    a,
    b,
    eps=1e-9
):

    contact = 0.0

    # Vertical shared boundary
    if (
        abs(a[2] - b[0]) <= eps
        or
        abs(b[2] - a[0]) <= eps
    ):

        overlap = (
            min(a[3], b[3])
            -
            max(a[1], b[1])
        )

        if overlap > eps:
            contact += overlap


    # Horizontal shared boundary
    if (
        abs(a[3] - b[1]) <= eps
        or
        abs(b[3] - a[1]) <= eps
    ):

        overlap = (
            min(a[2], b[2])
            -
            max(a[0], b[0])
        )

        if overlap > eps:
            contact += overlap

    return contact


# ============================================================
# COLLECT V4 OWNED CELLS
# ============================================================

def _owned_cells(v4):

    ownership = v4["ownership"]

    rows, cols = ownership.shape

    output = []

    for r in range(rows):

        for c in range(cols):

            owner = int(
                ownership[r, c]
            )

            if owner < 0:
                continue

            output.append({
                "owner": owner,
                "cell": (r, c),
                "rect": _cell_rect(
                    v4,
                    (r, c)
                ),
            })

    return output


# ============================================================
# AXIS ATTACHMENT
# ============================================================

def _axis_attachment(
    ra,
    rb,
    dx,
    dy,
    width,
):

    eps = 1e-9


    # --------------------------------------------------------
    # HORIZONTAL SEPARATION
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
            rb[1]
        )

        overlap_hi = min(
            ra[3],
            rb[3]
        )


        if overlap_hi > overlap_lo + eps:

            center = (
                overlap_lo
                +
                overlap_hi
            ) / 2.0

        elif ra[3] <= rb[1]:

            center = (
                ra[3]
                +
                rb[1]
            ) / 2.0

        elif rb[3] <= ra[1]:

            center = (
                rb[3]
                +
                ra[1]
            ) / 2.0

        else:

            return None


        half = width / 2.0

        return [
            (
                min(x1, x2),
                center - half,
                max(x1, x2),
                center + half,
            )
        ]


    # --------------------------------------------------------
    # VERTICAL SEPARATION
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
            rb[0]
        )

        overlap_hi = min(
            ra[2],
            rb[2]
        )


        if overlap_hi > overlap_lo + eps:

            center = (
                overlap_lo
                +
                overlap_hi
            ) / 2.0

        elif ra[2] <= rb[0]:

            center = (
                ra[2]
                +
                rb[0]
            ) / 2.0

        elif rb[2] <= ra[0]:

            center = (
                rb[2]
                +
                ra[0]
            ) / 2.0

        else:

            return None


        half = width / 2.0

        return [
            (
                center - half,
                min(y1, y2),
                center + half,
                max(y1, y2),
            )
        ]


    return None


# ============================================================
# DIAGONAL ATTACHMENT ROUTES
# ============================================================

def _diagonal_routes(
    ra,
    rb,
    width,
):

    if ra[2] <= rb[0]:

        xa = ra[2]
        xb = rb[0]

    elif rb[2] <= ra[0]:

        xa = ra[0]
        xb = rb[2]

    else:

        return []


    if ra[3] <= rb[1]:

        ya = ra[3]
        yb = rb[1]

    elif rb[3] <= ra[1]:

        ya = ra[1]
        yb = rb[3]

    else:

        return []


    half = width / 2.0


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
        ("x_first", x_first),
        ("y_first", y_first),
    ]


# ============================================================
# THIRD-ROOM COLLISION
# ============================================================

def _third_room_collision(
    route,
    cells,
    owner_a,
    owner_b,
):

    allowed = {
        owner_a,
        owner_b
    }

    blocked_owners = set()


    for segment in route:

        for item in cells:

            if item["owner"] in allowed:
                continue


            overlap = _intersection_area(
                segment,
                item["rect"]
            )


            if overlap > 1e-12:

                blocked_owners.add(
                    item["owner"]
                )


    return blocked_owners


# ============================================================
# ENDPOINT CONTACT
# ============================================================

def _endpoint_contact(
    route,
    cells,
    owner,
):

    total_contact = 0.0
    touched_cells = set()


    for segment in route:

        for item in cells:

            if item["owner"] != owner:
                continue


            contact = (
                _boundary_contact_length(
                    segment,
                    item["rect"]
                )
            )


            overlap = (
                _intersection_area(
                    segment,
                    item["rect"]
                )
            )


            if (
                contact > 0.0
                or
                overlap > 1e-12
            ):

                touched_cells.add(
                    item["cell"]
                )

                total_contact += contact


    return (
        total_contact,
        touched_cells
    )


# ============================================================
# ROUTE AREA
# ============================================================

def _route_area(route):

    return sum(
        _rect_area(rect)
        for rect in route
    )


# ============================================================
# MAIN API
# ============================================================

def construct_adaptive_attachments_v1(
    v4,
    closure,
    widths=WIDTH_PRIORITY,
):

    """
    Convert frozen Structural Closure links into wider
    architectural attachment rectangles.

    This function DOES NOT modify:
        - V4 ownership
        - V4 room cells
        - learned geometry
        - Structural Closure V1

    It creates a separate downstream attachment layer.
    """


    cells = _owned_cells(
        v4
    )


    attachments = []

    failures = []


    for connector_index, connector in enumerate(
        closure["connectors"]
    ):

        cell_a = tuple(
            connector[
                "endpoint_cell_a"
            ]
        )

        cell_b = tuple(
            connector[
                "endpoint_cell_b"
            ]
        )


        owner_a = int(
            v4["ownership"][
                cell_a
            ]
        )

        owner_b = int(
            v4["ownership"][
                cell_b
            ]
        )


        ra = _cell_rect(
            v4,
            cell_a
        )

        rb = _cell_rect(
            v4,
            cell_b
        )


        dx = float(
            connector["dx"]
        )

        dy = float(
            connector["dy"]
        )


        eps = 1e-9


        is_axis = (
            (
                dx > eps
                and
                dy <= eps
            )
            or
            (
                dy > eps
                and
                dx <= eps
            )
        )


        is_diagonal = (
            dx > eps
            and
            dy > eps
        )


        chosen = None


        # ====================================================
        # WIDEST SAFE WIDTH FIRST
        # ====================================================

        for width in widths:

            candidates = []


            if is_axis:

                route = _axis_attachment(
                    ra,
                    rb,
                    dx,
                    dy,
                    width
                )

                if route is not None:

                    candidates.append(
                        (
                            "axis",
                            route
                        )
                    )


            elif is_diagonal:

                candidates.extend(
                    _diagonal_routes(
                        ra,
                        rb,
                        width
                    )
                )


            valid = []


            for route_name, route in candidates:

                blocked = (
                    _third_room_collision(
                        route,
                        cells,
                        owner_a,
                        owner_b,
                    )
                )


                if blocked:
                    continue


                contact_a, touched_a = (
                    _endpoint_contact(
                        route,
                        cells,
                        owner_a,
                    )
                )


                contact_b, touched_b = (
                    _endpoint_contact(
                        route,
                        cells,
                        owner_b,
                    )
                )


                if (
                    len(touched_a) == 0
                    or
                    len(touched_b) == 0
                ):
                    continue


                valid.append({
                    "route_name":
                        route_name,

                    "rectangles":
                        route,

                    "contact_a":
                        contact_a,

                    "contact_b":
                        contact_b,

                    "touched_cells_a":
                        sorted(
                            touched_a
                        ),

                    "touched_cells_b":
                        sorted(
                            touched_b
                        ),

                    "area_upper":
                        _route_area(
                            route
                        ),
                })


            if valid:

                # Prefer strongest minimum endpoint contact.
                # Then smaller area.
                # Then deterministic route name.

                valid.sort(
                    key=lambda x:
                        (
                            -min(
                                x["contact_a"],
                                x["contact_b"],
                            ),
                            x["area_upper"],
                            x["route_name"],
                        )
                )


                chosen = valid[0]

                chosen["width"] = float(
                    width
                )

                break


        # ====================================================
        # FAILURE
        # ====================================================

        if chosen is None:

            failures.append({
                "connector_index":
                    connector_index,

                "endpoint_cell_a":
                    cell_a,

                "endpoint_cell_b":
                    cell_b,

                "owner_a":
                    owner_a,

                "owner_b":
                    owner_b,

                "distance":
                    float(
                        connector[
                            "distance"
                        ]
                    ),

                "dx":
                    dx,

                "dy":
                    dy,
            })

            continue


        # ====================================================
        # SUCCESS
        # ====================================================

        attachments.append({
            "connector_index":
                connector_index,

            "owner_a":
                owner_a,

            "owner_b":
                owner_b,

            "endpoint_cell_a":
                cell_a,

            "endpoint_cell_b":
                cell_b,

            "distance":
                float(
                    connector[
                        "distance"
                    ]
                ),

            "dx":
                dx,

            "dy":
                dy,

            "kind":
                connector["kind"],

            "width":
                chosen["width"],

            "route":
                chosen[
                    "route_name"
                ],

            "rectangles":
                chosen[
                    "rectangles"
                ],

            "contact_a":
                chosen[
                    "contact_a"
                ],

            "contact_b":
                chosen[
                    "contact_b"
                ],

            "touched_cells_a":
                chosen[
                    "touched_cells_a"
                ],

            "touched_cells_b":
                chosen[
                    "touched_cells_b"
                ],

            "area_upper":
                chosen[
                    "area_upper"
                ],
        })


    # ========================================================
    # SUMMARY
    # ========================================================

    selected_widths = {}

    for attachment in attachments:

        width = attachment[
            "width"
        ]

        selected_widths[
            width
        ] = (
            selected_widths.get(
                width,
                0
            )
            +
            1
        )


    return {
        "attachments":
            attachments,

        "failures":
            failures,

        "required_links":
            len(
                closure[
                    "connectors"
                ]
            ),

        "successful_links":
            len(
                attachments
            ),

        "failed_links":
            len(
                failures
            ),

        "selected_widths":
            selected_widths,

        "width_priority":
            tuple(
                float(w)
                for w in widths
            ),
    }
