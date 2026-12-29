
# ============================================================
# ATTACHMENT OPENINGS V1
# ============================================================
#
# Purpose:
#   Create interface-opening proposals for the validated
#   Adaptive Attachment V1 connections.
#
# IMPORTANT:
#   - Does NOT modify V4 room ownership.
#   - Does NOT modify attachment rectangles.
#   - Does NOT cut walls.
#   - Does NOT create entrance geometry.
#
# Each attachment is one accessibility connection but may
# require TWO endpoint-interface openings:
#
#       room A | opening A | attachment | opening B | room B
#
# Opening width is determined by the validated minimum
# endpoint contact:
#
#       0.020
#       0.015
#       0.010
#       0.005
#
# ============================================================


STANDARD_WIDTHS = (
    0.020,
    0.015,
    0.010,
    0.005,
)


def _pair(a, b):

    return tuple(
        sorted(
            (
                int(a),
                int(b),
            )
        )
    )


def choose_attachment_opening_width_v1(
    available,
    eps=1e-12,
):

    available = float(
        available
    )

    if available <= 0.0:

        raise ValueError(
            "Attachment contact must be positive."
        )

    for width in STANDARD_WIDTHS:

        if (
            available
            +
            eps
            >=
            width
        ):

            return {
                "width":
                    float(width),

                "mode":
                    "standard",
            }

    return {
        "width":
            float(available),

        "mode":
            "exceptional",
    }



def _rect_bounds(rect):

    # --------------------------------------------------------
    # Actual project representation:
    #
    #     (x1, y1, x2, y2)
    #
    # Some downstream/debug representations may instead use
    # dictionaries, so support both.
    # --------------------------------------------------------

    if isinstance(rect, dict):

        x1 = float(rect["x1"])
        y1 = float(rect["y1"])
        x2 = float(rect["x2"])
        y2 = float(rect["y2"])

    else:

        if len(rect) != 4:

            raise ValueError(
                "Rectangle tuple/list must contain "
                "exactly four coordinates."
            )

        x1 = float(rect[0])
        y1 = float(rect[1])
        x2 = float(rect[2])
        y2 = float(rect[3])


    return (
        min(x1, x2),
        min(y1, y2),
        max(x1, x2),
        max(y1, y2),
    )


def _shared_interface(
    rect_a,
    rect_b,
    eps=1e-10,
):

    ax1, ay1, ax2, ay2 = (
        _rect_bounds(rect_a)
    )

    bx1, by1, bx2, by2 = (
        _rect_bounds(rect_b)
    )


    # --------------------------------------------------------
    # VERTICAL SHARED INTERFACE
    #
    # One rectangle ends where the other begins in X.
    # Contact length lies along Y.
    # --------------------------------------------------------

    if (
        abs(ax2 - bx1) <= eps
        or
        abs(bx2 - ax1) <= eps
    ):

        lo = max(
            ay1,
            by1,
        )

        hi = min(
            ay2,
            by2,
        )

        if hi - lo > eps:

            if abs(
                ax2 - bx1
            ) <= eps:

                coordinate = (
                    ax2 + bx1
                ) / 2.0

            else:

                coordinate = (
                    bx2 + ax1
                ) / 2.0


            return {
                "orientation":
                    "vertical",

                "coordinate":
                    float(
                        coordinate
                    ),

                "lo":
                    float(lo),

                "hi":
                    float(hi),

                "length":
                    float(
                        hi - lo
                    ),
            }


    # --------------------------------------------------------
    # HORIZONTAL SHARED INTERFACE
    #
    # One rectangle ends where the other begins in Y.
    # Contact length lies along X.
    # --------------------------------------------------------

    if (
        abs(ay2 - by1) <= eps
        or
        abs(by2 - ay1) <= eps
    ):

        lo = max(
            ax1,
            bx1,
        )

        hi = min(
            ax2,
            bx2,
        )

        if hi - lo > eps:

            if abs(
                ay2 - by1
            ) <= eps:

                coordinate = (
                    ay2 + by1
                ) / 2.0

            else:

                coordinate = (
                    by2 + ay1
                ) / 2.0


            return {
                "orientation":
                    "horizontal",

                "coordinate":
                    float(
                        coordinate
                    ),

                "lo":
                    float(lo),

                "hi":
                    float(hi),

                "length":
                    float(
                        hi - lo
                    ),
            }


    return None


def _center_interface_opening(
    interface,
    width,
):

    orientation = interface[
        "orientation"
    ]

    coordinate = float(
        interface[
            "coordinate"
        ]
    )

    lo = float(
        interface["lo"]
    )

    hi = float(
        interface["hi"]
    )

    width = float(width)

    center = (
        lo + hi
    ) / 2.0


    if orientation == "horizontal":

        return {
            "orientation":
                "horizontal",

            "x1":
                float(
                    center
                    -
                    width / 2.0
                ),

            "y1":
                coordinate,

            "x2":
                float(
                    center
                    +
                    width / 2.0
                ),

            "y2":
                coordinate,

            "center_x":
                float(center),

            "center_y":
                coordinate,
        }


    if orientation == "vertical":

        return {
            "orientation":
                "vertical",

            "x1":
                coordinate,

            "y1":
                float(
                    center
                    -
                    width / 2.0
                ),

            "x2":
                coordinate,

            "y2":
                float(
                    center
                    +
                    width / 2.0
                ),

            "center_x":
                coordinate,

            "center_y":
                float(center),
        }


    raise ValueError(
        "Unsupported interface orientation."
    )


def _attachment_rectangles(
    attachment,
):

    # --------------------------------------------------------
    # Actual Adaptive Attachment V1 representation:
    #
    # attachment["rectangles"] =
    # [
    #     (x1, y1, x2, y2),
    #     ...
    # ]
    #
    # Axis route     -> normally 1 rectangle
    # L-shaped route -> normally 2 rectangles
    # --------------------------------------------------------

    if "rectangles" not in attachment:

        raise ValueError(
            "Attachment has no 'rectangles' field."
        )


    rectangles = attachment[
        "rectangles"
    ]


    if rectangles is None:

        raise ValueError(
            "Attachment rectangles are None."
        )


    output = []


    for rect in rectangles:

        x1, y1, x2, y2 = (
            _rect_bounds(rect)
        )

        if (
            x2 <= x1
            or
            y2 <= y1
        ):

            raise ValueError(
                "Attachment rectangle has "
                "non-positive area."
            )


        output.append(
            (
                float(x1),
                float(y1),
                float(x2),
                float(y2),
            )
        )


    if not output:

        raise ValueError(
            "Attachment rectangle list is empty."
        )


    return output


def _room_rectangles(
    v4,
    owner,
):

    # --------------------------------------------------------
    # IMPORTANT:
    #
    # V4 room_cells are NOT grid indices.
    #
    # Actual representation:
    #
    # v4["room_cells"][owner] =
    # [
    #     (x1, y1, x2, y2),
    #     ...
    # ]
    #
    # Therefore DO NOT index x_edges/y_edges here.
    # --------------------------------------------------------

    owner = int(owner)

    cells = v4[
        "room_cells"
    ][owner]


    rectangles = []


    for cell in cells:

        x1, y1, x2, y2 = (
            _rect_bounds(cell)
        )


        if (
            x2 <= x1
            or
            y2 <= y1
        ):

            raise ValueError(
                "V4 room cell has "
                "non-positive area."
            )


        rectangles.append(
            (
                float(x1),
                float(y1),
                float(x2),
                float(y2),
            )
        )


    if not rectangles:

        raise ValueError(
            f"Room {owner} has no V4 cells."
        )


    return rectangles


def _find_endpoint_interface(
    room_rectangles,
    attachment_rectangles,
):

    candidates = []


    for room_index, room_rect in enumerate(
        room_rectangles
    ):

        for attachment_index, attachment_rect in enumerate(
            attachment_rectangles
        ):

            interface = _shared_interface(
                room_rect,
                attachment_rect,
            )


            if interface is None:
                continue


            candidates.append(
                (
                    -float(
                        interface[
                            "length"
                        ]
                    ),
                    room_index,
                    attachment_index,
                    interface,
                )
            )


    if not candidates:

        raise ValueError(
            "No positive-length room/attachment "
            "endpoint interface found."
        )


    candidates.sort(
        key=lambda item: (
            item[0],
            item[1],
            item[2],
            item[3]["orientation"],
            item[3]["coordinate"],
            item[3]["lo"],
            item[3]["hi"],
        )
    )


    _, room_index, attachment_index, interface = (
        candidates[0]
    )


    return {
        "interface":
            interface,

        "room_rectangle_index":
            int(
                room_index
            ),

        "attachment_rectangle_index":
            int(
                attachment_index
            ),

        "candidate_count":
            len(
                candidates
            ),
    }


def construct_attachment_openings_v1(
    v4,
    adaptive,
):

    connections = []


    for attachment_index, attachment in enumerate(
        adaptive[
            "attachments"
        ]
    ):

        owner_a = int(
            attachment[
                "owner_a"
            ]
        )

        owner_b = int(
            attachment[
                "owner_b"
            ]
        )

        pair = _pair(
            owner_a,
            owner_b,
        )


        attachment_rectangles = (
            _attachment_rectangles(
                attachment
            )
        )


        room_a_rectangles = (
            _room_rectangles(
                v4,
                owner_a,
            )
        )

        room_b_rectangles = (
            _room_rectangles(
                v4,
                owner_b,
            )
        )


        endpoint_a = (
            _find_endpoint_interface(
                room_a_rectangles,
                attachment_rectangles,
            )
        )

        endpoint_b = (
            _find_endpoint_interface(
                room_b_rectangles,
                attachment_rectangles,
            )
        )


        available_a = float(
            endpoint_a[
                "interface"
            ][
                "length"
            ]
        )

        available_b = float(
            endpoint_b[
                "interface"
            ][
                "length"
            ]
        )


        # Use the same width at both ends so one
        # accessibility connection has one consistent
        # opening width.

        available = min(
            available_a,
            available_b,
        )


        width_info = (
            choose_attachment_opening_width_v1(
                available
            )
        )

        width = float(
            width_info[
                "width"
            ]
        )


        geometry_a = (
            _center_interface_opening(
                endpoint_a[
                    "interface"
                ],
                width,
            )
        )

        geometry_b = (
            _center_interface_opening(
                endpoint_b[
                    "interface"
                ],
                width,
            )
        )


        opening_a = {
            "kind":
                "attachment_endpoint_opening",

            "endpoint":
                "a",

            "owner":
                owner_a,

            "other_owner":
                owner_b,

            "pair":
                pair,

            "orientation":
                geometry_a[
                    "orientation"
                ],

            "x1":
                geometry_a["x1"],

            "y1":
                geometry_a["y1"],

            "x2":
                geometry_a["x2"],

            "y2":
                geometry_a["y2"],

            "center_x":
                geometry_a[
                    "center_x"
                ],

            "center_y":
                geometry_a[
                    "center_y"
                ],

            "available_length":
                available_a,

            "width":
                width,

            "width_mode":
                width_info[
                    "mode"
                ],

            "interface":
                dict(
                    endpoint_a[
                        "interface"
                    ]
                ),

            "room_rectangle_index":
                endpoint_a[
                    "room_rectangle_index"
                ],

            "attachment_rectangle_index":
                endpoint_a[
                    "attachment_rectangle_index"
                ],
        }


        opening_b = {
            "kind":
                "attachment_endpoint_opening",

            "endpoint":
                "b",

            "owner":
                owner_b,

            "other_owner":
                owner_a,

            "pair":
                pair,

            "orientation":
                geometry_b[
                    "orientation"
                ],

            "x1":
                geometry_b["x1"],

            "y1":
                geometry_b["y1"],

            "x2":
                geometry_b["x2"],

            "y2":
                geometry_b["y2"],

            "center_x":
                geometry_b[
                    "center_x"
                ],

            "center_y":
                geometry_b[
                    "center_y"
                ],

            "available_length":
                available_b,

            "width":
                width,

            "width_mode":
                width_info[
                    "mode"
                ],

            "interface":
                dict(
                    endpoint_b[
                        "interface"
                    ]
                ),

            "room_rectangle_index":
                endpoint_b[
                    "room_rectangle_index"
                ],

            "attachment_rectangle_index":
                endpoint_b[
                    "attachment_rectangle_index"
                ],
        }


        connections.append({
            "kind":
                "attachment_opening_connection",

            "attachment_index":
                int(
                    attachment_index
                ),

            "owner_a":
                owner_a,

            "owner_b":
                owner_b,

            "pair":
                pair,

            "route":
                attachment.get(
                    "route",
                    attachment.get(
                        "route_type",
                        None,
                    ),
                ),

            "width":
                width,

            "width_mode":
                width_info[
                    "mode"
                ],

            "available_a":
                available_a,

            "available_b":
                available_b,

            "available_min":
                available,

            "opening_a":
                opening_a,

            "opening_b":
                opening_b,

            "attachment_rectangle_count":
                len(
                    attachment_rectangles
                ),
        })


    return {
        "connections":
            connections,

        "connection_count":
            len(
                connections
            ),

        "endpoint_opening_count":
            2 * len(
                connections
            ),
    }
