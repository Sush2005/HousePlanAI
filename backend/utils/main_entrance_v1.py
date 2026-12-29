
import math


EPS = 1e-8
ENTRANCE_WIDTH = 0.020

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

POSITION_FRACTIONS = [
    0.25,
    0.50,
    0.75,
]

POSITION_PRIORITY = {
    0.50: 0,
    0.25: 1,
    0.75: 2,
}


# ============================================================
# ROOM TYPES
# ============================================================

def _get_room_types(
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
            float(v)
            for v in values
        ]

        index = max(
            range(8),
            key=lambda i: values[i],
        )

        result[int(owner)] = (
            ROOM_TYPES_V2[index]
        )

    return result


# ============================================================
# BASIC GEOMETRY
# ============================================================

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
    room_cells,
):

    return any(
        _point_in_rect(
            x,
            y,
            rect,
        )
        for rect in room_cells
    )


def _normalize_line(
    line,
):

    x1 = float(line["x1"])
    y1 = float(line["y1"])
    x2 = float(line["x2"])
    y2 = float(line["y2"])

    orientation = line[
        "orientation"
    ]


    if orientation == "horizontal":

        return {
            "orientation":
                "horizontal",

            "coord":
                (y1 + y2) / 2.0,

            "start":
                min(x1, x2),

            "end":
                max(x1, x2),
        }


    if orientation == "vertical":

        return {
            "orientation":
                "vertical",

            "coord":
                (x1 + x2) / 2.0,

            "start":
                min(y1, y2),

            "end":
                max(y1, y2),
        }


    raise ValueError(
        f"Unsupported orientation: {orientation}"
    )


# ============================================================
# LIVINGROOM / OUTER-WALL CONTACT
# ============================================================

def _contact_intervals(
    room_cells,
    outer_line,
):

    seg = _normalize_line(
        outer_line
    )

    intervals = []


    for rect in room_cells:

        x1, y1, x2, y2 = [
            float(v)
            for v in rect
        ]


        if (
            seg["orientation"]
            ==
            "horizontal"
        ):

            if not (
                abs(
                    y1 - seg["coord"]
                ) <= EPS
                or
                abs(
                    y2 - seg["coord"]
                ) <= EPS
            ):
                continue

            start = max(
                x1,
                seg["start"]
            )

            end = min(
                x2,
                seg["end"]
            )


        else:

            if not (
                abs(
                    x1 - seg["coord"]
                ) <= EPS
                or
                abs(
                    x2 - seg["coord"]
                ) <= EPS
            ):
                continue

            start = max(
                y1,
                seg["start"]
            )

            end = min(
                y2,
                seg["end"]
            )


        if (
            end - start
            >
            EPS
        ):

            intervals.append(
                (
                    start,
                    end,
                )
            )


    if not intervals:
        return []


    intervals.sort()

    merged = [
        list(
            intervals[0]
        )
    ]


    for start, end in (
        intervals[1:]
    ):

        if (
            start
            <=
            merged[-1][1]
            +
            EPS
        ):

            merged[-1][1] = max(
                merged[-1][1],
                end,
            )

        else:

            merged.append(
                [
                    start,
                    end,
                ]
            )


    return [
        (
            float(start),
            float(end),
        )
        for start, end in merged
    ]


# ============================================================
# WHICH SIDE OF OUTER WALL IS THE ROOM?
# ============================================================

def _detect_room_side(
    orientation,
    coord,
    opening_center,
    room_cells,
):

    probe = 0.001


    if orientation == "horizontal":

        tests = [
            (
                "up",
                opening_center,
                coord - probe,
            ),
            (
                "down",
                opening_center,
                coord + probe,
            ),
        ]


    else:

        tests = [
            (
                "left",
                coord - probe,
                opening_center,
            ),
            (
                "right",
                coord + probe,
                opening_center,
            ),
        ]


    valid = []


    for side, x, y in tests:

        if _point_in_room(
            x,
            y,
            room_cells,
        ):

            valid.append(
                side
            )


    if len(valid) == 1:

        return valid[0]


    return None


# ============================================================
# TWO POSSIBLE HINGES
# ============================================================

def _make_hinge_options(
    orientation,
    coord,
    opening_start,
    opening_end,
    room_side,
):

    options = []


    if orientation == "horizontal":

        y = coord

        # Left hinge
        options.append({
            "hinge":
                "left",

            "hinge_x":
                opening_start,

            "hinge_y":
                y,

            "closed_angle":
                0.0,

            "open_angle":
                (
                    -math.pi / 2
                    if room_side == "up"
                    else
                    math.pi / 2
                ),
        })


        # Right hinge
        options.append({
            "hinge":
                "right",

            "hinge_x":
                opening_end,

            "hinge_y":
                y,

            "closed_angle":
                math.pi,

            "open_angle":
                (
                    3 * math.pi / 2
                    if room_side == "up"
                    else
                    math.pi / 2
                ),
        })


    else:

        x = coord

        # Top hinge
        options.append({
            "hinge":
                "top",

            "hinge_x":
                x,

            "hinge_y":
                opening_start,

            "closed_angle":
                math.pi / 2,

            "open_angle":
                (
                    math.pi
                    if room_side == "left"
                    else
                    0.0
                ),
        })


        # Bottom hinge
        options.append({
            "hinge":
                "bottom",

            "hinge_x":
                x,

            "hinge_y":
                opening_end,

            "closed_angle":
                -math.pi / 2,

            "open_angle":
                (
                    -math.pi
                    if room_side == "left"
                    else
                    0.0
                ),
        })


    return options


# ============================================================
# SWEEP FEASIBILITY
# ============================================================

def _sweep_inside_room(
    option,
    room_cells,
    radius=ENTRANCE_WIDTH,
    angle_steps=31,
    radial_steps=16,
):

    start = float(
        option[
            "closed_angle"
        ]
    )

    end = float(
        option[
            "open_angle"
        ]
    )


    for i in range(
        angle_steps + 1
    ):

        t = i / angle_steps

        angle = (
            start
            +
            t * (
                end - start
            )
        )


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
                    option[
                        "hinge_x"
                    ]
                )
                +
                r
                *
                math.cos(angle)
            )

            y = (
                float(
                    option[
                        "hinge_y"
                    ]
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


# ============================================================
# FINAL LEAF POSITION
# ============================================================

def _leaf_endpoint(
    hinge_x,
    hinge_y,
    radius,
    open_angle,
):

    return (
        float(hinge_x)
        +
        float(radius)
        *
        math.cos(
            float(open_angle)
        ),

        float(hinge_y)
        +
        float(radius)
        *
        math.sin(
            float(open_angle)
        ),
    )


# ============================================================
# MAIN ENTRANCE SELECTOR
# ============================================================

def construct_main_entrance_v1(
    final_layout,
    room_mask,
    v4_geometry,
    semantic_geometry,
):

    room_types = _get_room_types(
        final_layout,
        room_mask,
    )


    living_owners = [
        owner
        for owner, room_type
        in room_types.items()
        if room_type == "LivingRoom"
    ]


    candidates = []


    # --------------------------------------------------------
    # Only LivingRoom + TRUE OUTER walls
    # --------------------------------------------------------

    for owner in living_owners:

        room_cells = (
            v4_geometry[
                "room_cells"
            ][owner]
        )


        for outer_index, outer_line in enumerate(
            semantic_geometry[
                "outer_lines"
            ]
        ):

            segment = _normalize_line(
                outer_line
            )


            intervals = _contact_intervals(
                room_cells,
                outer_line,
            )


            for (
                contact_start,
                contact_end
            ) in intervals:

                available = (
                    contact_end
                    -
                    contact_start
                )


                if (
                    available
                    +
                    EPS
                    <
                    ENTRANCE_WIDTH
                ):
                    continue


                for position_fraction in (
                    POSITION_FRACTIONS
                ):

                    center = (
                        contact_start
                        +
                        position_fraction
                        *
                        available
                    )


                    opening_start = (
                        center
                        -
                        ENTRANCE_WIDTH
                        /
                        2.0
                    )

                    opening_end = (
                        center
                        +
                        ENTRANCE_WIDTH
                        /
                        2.0
                    )


                    if (
                        opening_start
                        <
                        contact_start
                        -
                        EPS
                        or
                        opening_end
                        >
                        contact_end
                        +
                        EPS
                    ):
                        continue


                    room_side = (
                        _detect_room_side(
                            segment[
                                "orientation"
                            ],
                            segment[
                                "coord"
                            ],
                            center,
                            room_cells,
                        )
                    )


                    if room_side is None:
                        continue


                    hinge_options = (
                        _make_hinge_options(
                            segment[
                                "orientation"
                            ],
                            segment[
                                "coord"
                            ],
                            opening_start,
                            opening_end,
                            room_side,
                        )
                    )


                    for hinge_index, option in enumerate(
                        hinge_options
                    ):

                        if not _sweep_inside_room(
                            option,
                            room_cells,
                        ):
                            continue


                        candidates.append({
                            "owner":
                                int(owner),

                            "room_type":
                                "LivingRoom",

                            "outer_index":
                                int(
                                    outer_index
                                ),

                            "orientation":
                                segment[
                                    "orientation"
                                ],

                            "wall_coord":
                                float(
                                    segment[
                                        "coord"
                                    ]
                                ),

                            "contact_start":
                                float(
                                    contact_start
                                ),

                            "contact_end":
                                float(
                                    contact_end
                                ),

                            "available_length":
                                float(
                                    available
                                ),

                            "position_fraction":
                                float(
                                    position_fraction
                                ),

                            "opening_start":
                                float(
                                    opening_start
                                ),

                            "opening_end":
                                float(
                                    opening_end
                                ),

                            "width":
                                float(
                                    ENTRANCE_WIDTH
                                ),

                            "room_side":
                                room_side,

                            "hinge":
                                option[
                                    "hinge"
                                ],

                            "hinge_index":
                                int(
                                    hinge_index
                                ),

                            "hinge_x":
                                float(
                                    option[
                                        "hinge_x"
                                    ]
                                ),

                            "hinge_y":
                                float(
                                    option[
                                        "hinge_y"
                                    ]
                                ),

                            "closed_angle":
                                float(
                                    option[
                                        "closed_angle"
                                    ]
                                ),

                            "open_angle":
                                float(
                                    option[
                                        "open_angle"
                                    ]),
                        })


    if not candidates:

        raise RuntimeError(
            "No feasible LivingRoom main entrance found."
        )


    # --------------------------------------------------------
    # Deterministic ranking
    #
    # 1. longest usable exterior segment
    # 2. center position
    # 3. 25% before 75%
    # 4. owner ID
    # 5. outer-line index
    # 6. first hinge option
    # --------------------------------------------------------

    candidates.sort(
        key=lambda item: (
            -item[
                "available_length"
            ],

            POSITION_PRIORITY[
                item[
                    "position_fraction"
                ]
            ],

            item[
                "owner"
            ],

            item[
                "outer_index"
            ],

            item[
                "hinge_index"
            ],
        )
    )


    chosen = dict(
        candidates[0]
    )


    # --------------------------------------------------------
    # Explicit opening coordinates
    # --------------------------------------------------------

    if (
        chosen[
            "orientation"
        ]
        ==
        "horizontal"
    ):

        chosen["x1"] = float(
            chosen[
                "opening_start"
            ]
        )

        chosen["y1"] = float(
            chosen[
                "wall_coord"
            ]
        )

        chosen["x2"] = float(
            chosen[
                "opening_end"
            ]
        )

        chosen["y2"] = float(
            chosen[
                "wall_coord"
            ]
        )


    else:

        chosen["x1"] = float(
            chosen[
                "wall_coord"
            ]
        )

        chosen["y1"] = float(
            chosen[
                "opening_start"
            ]
        )

        chosen["x2"] = float(
            chosen[
                "wall_coord"
            ]
        )

        chosen["y2"] = float(
            chosen[
                "opening_end"
            ]
        )


    leaf_x, leaf_y = (
        _leaf_endpoint(
            chosen[
                "hinge_x"
            ],
            chosen[
                "hinge_y"
            ],
            ENTRANCE_WIDTH,
            chosen[
                "open_angle"
            ],
        )
    )


    chosen[
        "leaf_x"
    ] = float(
        leaf_x
    )

    chosen[
        "leaf_y"
    ] = float(
        leaf_y
    )

    chosen[
        "radius"
    ] = float(
        ENTRANCE_WIDTH
    )

    chosen[
        "kind"
    ] = "main_entrance"


    return {
        "entrance":
            chosen,

        "candidate_count":
            len(
                candidates
            ),

        "living_owners":
            living_owners,

        "width":
            float(
                ENTRANCE_WIDTH
            ),

        "selection_policy":
            (
                "LivingRoom + OUTER only; "
                "longest available wall; "
                "center preferred; "
                "deterministic hinge tie-break"
            ),
    }
