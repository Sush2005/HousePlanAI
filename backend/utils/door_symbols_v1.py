
import math


EPS = 1e-9


ROOM_TYPES_V2 = [
    "LivingRoom",
    "MasterRoom",
    "Kitchen",
    "Bathroom",
    "CommonRoom",
    "Balcony",
    "DiningRoom",
    "Storage",
]


# Lower = preferred swing destination.
SWING_ROOM_PRIORITY = {
    "Bathroom": 0,
    "Storage": 1,
    "Balcony": 2,
    "MasterRoom": 3,
    "CommonRoom": 4,
    "Kitchen": 5,
    "DiningRoom": 6,
    "LivingRoom": 7,
}


def _room_types(
    final_layout,
    room_mask,
):

    result = {}

    for owner in range(
        len(room_mask)
    ):

        if not bool(
            float(room_mask[owner]) > 0.5
        ):
            continue

        values = final_layout[
            owner,
            6:14
        ]

        if hasattr(
            values,
            "detach"
        ):
            values = (
                values
                .detach()
                .cpu()
            )

        values = [
            float(x)
            for x in values
        ]

        index = max(
            range(8),
            key=lambda i: values[i],
        )

        result[int(owner)] = (
            ROOM_TYPES_V2[index]
        )

    return result


def _point_in_rect(
    x,
    y,
    rect,
):

    x1, y1, x2, y2 = [
        float(v)
        for v in rect
    ]

    return (
        x >= x1 - EPS
        and
        x <= x2 + EPS
        and
        y >= y1 - EPS
        and
        y <= y2 + EPS
    )


def _point_in_room(
    x,
    y,
    cells,
):

    return any(
        _point_in_rect(
            x,
            y,
            rect,
        )
        for rect in cells
    )


def _candidate_options(
    opening,
):

    orientation = opening[
        "orientation"
    ]

    radius = float(
        opening["width"]
    )

    x1 = float(opening["x1"])
    y1 = float(opening["y1"])
    x2 = float(opening["x2"])
    y2 = float(opening["y2"])

    options = []


    if orientation == "horizontal":

        left = min(x1, x2)
        right = max(x1, x2)

        y = (
            y1 + y2
        ) / 2.0

        options = [

            {
                "hinge": "left",
                "side": "up",
                "hinge_x": left,
                "hinge_y": y,
                "closed_angle": 0.0,
                "open_angle": -math.pi / 2,
            },

            {
                "hinge": "left",
                "side": "down",
                "hinge_x": left,
                "hinge_y": y,
                "closed_angle": 0.0,
                "open_angle": math.pi / 2,
            },

            {
                "hinge": "right",
                "side": "up",
                "hinge_x": right,
                "hinge_y": y,
                "closed_angle": math.pi,
                "open_angle": 3 * math.pi / 2,
            },

            {
                "hinge": "right",
                "side": "down",
                "hinge_x": right,
                "hinge_y": y,
                "closed_angle": math.pi,
                "open_angle": math.pi / 2,
            },
        ]


    elif orientation == "vertical":

        top = min(y1, y2)
        bottom = max(y1, y2)

        x = (
            x1 + x2
        ) / 2.0

        options = [

            {
                "hinge": "top",
                "side": "left",
                "hinge_x": x,
                "hinge_y": top,
                "closed_angle": math.pi / 2,
                "open_angle": math.pi,
            },

            {
                "hinge": "top",
                "side": "right",
                "hinge_x": x,
                "hinge_y": top,
                "closed_angle": math.pi / 2,
                "open_angle": 0.0,
            },

            {
                "hinge": "bottom",
                "side": "left",
                "hinge_x": x,
                "hinge_y": bottom,
                "closed_angle": -math.pi / 2,
                "open_angle": -math.pi,
            },

            {
                "hinge": "bottom",
                "side": "right",
                "hinge_x": x,
                "hinge_y": bottom,
                "closed_angle": -math.pi / 2,
                "open_angle": 0.0,
            },
        ]

    else:

        raise ValueError(
            "Unknown door orientation: "
            f"{orientation}"
        )


    for index, option in enumerate(
        options
    ):

        option[
            "candidate_index"
        ] = int(index)

        option[
            "radius"
        ] = radius


    return options


def _angle_samples(
    start,
    end,
    steps=21,
):

    return [
        start
        +
        (
            end - start
        )
        *
        i / steps

        for i in range(
            steps + 1
        )
    ]


def _sweep_inside_room(
    option,
    room_cells,
    angle_steps=21,
    radial_steps=12,
):

    radius = float(
        option["radius"]
    )

    angles = _angle_samples(
        option["closed_angle"],
        option["open_angle"],
        angle_steps,
    )


    for angle in angles:

        for j in range(
            1,
            radial_steps + 1
        ):

            r = (
                radius
                *
                j
                /
                radial_steps
            )

            x = (
                float(
                    option["hinge_x"]
                )
                +
                r
                *
                math.cos(angle)
            )

            y = (
                float(
                    option["hinge_y"]
                )
                +
                r
                *
                math.sin(angle)
            )

            if not _point_in_room(
                x,
                y,
                room_cells,
            ):

                return False


    return True


def _final_leaf_endpoint(
    option,
):

    radius = float(
        option["radius"]
    )

    angle = float(
        option["open_angle"]
    )

    return (
        float(option["hinge_x"])
        +
        radius
        *
        math.cos(angle),

        float(option["hinge_y"])
        +
        radius
        *
        math.sin(angle),
    )


def construct_door_symbols_v1(
    final_layout,
    room_mask,
    v4_geometry,
    direct_door_geometry,
):

    room_types = _room_types(
        final_layout,
        room_mask,
    )


    symbols = []

    swing_doors = []
    open_passages = []


    for opening_index, opening in enumerate(
        direct_door_geometry[
            "openings"
        ]
    ):

        owner_a = int(
            opening["owner_a"]
        )

        owner_b = int(
            opening["owner_b"]
        )


        feasible = []


        for option in _candidate_options(
            opening
        ):

            for owner in (
                owner_a,
                owner_b,
            ):

                room_cells = (
                    v4_geometry[
                        "room_cells"
                    ][owner]
                )

                if _sweep_inside_room(
                    option,
                    room_cells,
                ):

                    candidate = dict(
                        option
                    )

                    candidate[
                        "swing_owner"
                    ] = int(owner)

                    candidate[
                        "swing_room_type"
                    ] = room_types[
                        owner
                    ]

                    feasible.append(
                        candidate
                    )


        # ----------------------------------------------------
        # No valid conventional swing.
        # Keep physical wall opening as an open passage.
        # ----------------------------------------------------

        if not feasible:

            symbol = {
                "kind":
                    "open_passage",

                "opening_index":
                    int(opening_index),

                "owner_a":
                    owner_a,

                "owner_b":
                    owner_b,

                "pair":
                    tuple(
                        sorted(
                            (
                                owner_a,
                                owner_b,
                            )
                        )
                    ),

                "orientation":
                    opening[
                        "orientation"
                    ],

                "x1":
                    float(
                        opening["x1"]
                    ),

                "y1":
                    float(
                        opening["y1"]
                    ),

                "x2":
                    float(
                        opening["x2"]
                    ),

                "y2":
                    float(
                        opening["y2"]
                    ),

                "width":
                    float(
                        opening["width"]
                    ),
            }

            symbols.append(
                symbol
            )

            open_passages.append(
                symbol
            )

            continue


        # ----------------------------------------------------
        # Deterministic selection:
        #
        # 1. architectural swing-room preference
        # 2. owner ID
        # 3. candidate order
        # ----------------------------------------------------

        feasible.sort(
            key=lambda item: (
                SWING_ROOM_PRIORITY[
                    item[
                        "swing_room_type"
                    ]
                ],
                int(
                    item[
                        "swing_owner"
                    ]
                ),
                int(
                    item[
                        "candidate_index"
                    ]
                ),
            )
        )


        chosen = feasible[0]


        leaf_x, leaf_y = (
            _final_leaf_endpoint(
                chosen
            )
        )


        symbol = {
            "kind":
                "swing_door",

            "opening_index":
                int(opening_index),

            "owner_a":
                owner_a,

            "owner_b":
                owner_b,

            "pair":
                tuple(
                    sorted(
                        (
                            owner_a,
                            owner_b,
                        )
                    )
                ),

            "orientation":
                opening[
                    "orientation"
                ],

            "width":
                float(
                    opening["width"]
                ),

            "hinge":
                chosen[
                    "hinge"
                ],

            "side":
                chosen[
                    "side"
                ],

            "hinge_x":
                float(
                    chosen[
                        "hinge_x"
                    ]
                ),

            "hinge_y":
                float(
                    chosen[
                        "hinge_y"
                    ]
                ),

            "leaf_x":
                float(
                    leaf_x
                ),

            "leaf_y":
                float(
                    leaf_y
                ),

            "closed_angle":
                float(
                    chosen[
                        "closed_angle"
                    ]
                ),

            "open_angle":
                float(
                    chosen[
                        "open_angle"
                    ]
                ),

            "radius":
                float(
                    chosen[
                        "radius"
                    ]
                ),

            "swing_owner":
                int(
                    chosen[
                        "swing_owner"
                    ]
                ),

            "swing_room_type":
                chosen[
                    "swing_room_type"
                ],

            "feasible_candidate_count":
                len(
                    feasible
                ),
        }


        symbols.append(
            symbol
        )

        swing_doors.append(
            symbol
        )


    return {
        "symbols":
            symbols,

        "swing_doors":
            swing_doors,

        "open_passages":
            open_passages,

        "count":
            len(symbols),

        "swing_door_count":
            len(swing_doors),

        "open_passage_count":
            len(open_passages),

        "room_types":
            room_types,
    }
