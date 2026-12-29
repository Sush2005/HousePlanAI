
EPS = 1e-9


def _pair(obj):

    return tuple(
        sorted(
            (
                int(obj["owner_a"]),
                int(obj["owner_b"]),
            )
        )
    )


def _same(a, b, tol=EPS):

    return (
        abs(
            float(a) - float(b)
        )
        <= tol
    )


def _source_matches_wall(
    source,
    wall,
):

    if wall.get("kind") != "internal":
        return False

    if _pair(source) != _pair(wall):
        return False

    if (
        source["orientation"]
        !=
        wall["orientation"]
    ):
        return False

    return (
        _same(
            source["x1"],
            wall["centerline_x1"],
        )
        and
        _same(
            source["y1"],
            wall["centerline_y1"],
        )
        and
        _same(
            source["x2"],
            wall["centerline_x2"],
        )
        and
        _same(
            source["y2"],
            wall["centerline_y2"],
        )
    )


def _make_piece(
    source_wall,
    x1,
    y1,
    x2,
    y2,
):

    x1 = float(x1)
    y1 = float(y1)
    x2 = float(x2)
    y2 = float(y2)

    orientation = source_wall[
        "orientation"
    ]

    thickness = float(
        source_wall["thickness"]
    )


    if orientation == "horizontal":

        length = x2 - x1

        cy = (
            float(
                source_wall[
                    "centerline_y1"
                ]
            )
            +
            float(
                source_wall[
                    "centerline_y2"
                ]
            )
        ) / 2.0

        centerline_x1 = x1
        centerline_y1 = cy
        centerline_x2 = x2
        centerline_y2 = cy


    elif orientation == "vertical":

        length = y2 - y1

        cx = (
            float(
                source_wall[
                    "centerline_x1"
                ]
            )
            +
            float(
                source_wall[
                    "centerline_x2"
                ]
            )
        ) / 2.0

        centerline_x1 = cx
        centerline_y1 = y1
        centerline_x2 = cx
        centerline_y2 = y2


    else:

        raise ValueError(
            "Unsupported wall orientation: "
            f"{orientation}"
        )


    if length <= EPS:
        return None


    return {
        "kind":
            "internal",

        "orientation":
            orientation,

        "x1":
            x1,

        "y1":
            y1,

        "x2":
            x2,

        "y2":
            y2,

        "centerline_x1":
            centerline_x1,

        "centerline_y1":
            centerline_y1,

        "centerline_x2":
            centerline_x2,

        "centerline_y2":
            centerline_y2,

        "centerline_length":
            float(length),

        "thickness":
            thickness,

        "area":
            float(
                length * thickness
            ),

        "owner_a":
            int(
                source_wall[
                    "owner_a"
                ]
            ),

        "owner_b":
            int(
                source_wall[
                    "owner_b"
                ]
            ),
    }


def _split_wall_by_opening(
    wall,
    opening,
):

    orientation = wall[
        "orientation"
    ]


    # ========================================================
    # HORIZONTAL WALL
    # ========================================================

    if orientation == "horizontal":

        wall_start = float(
            wall[
                "centerline_x1"
            ]
        )

        wall_end = float(
            wall[
                "centerline_x2"
            ]
        )

        cut_start = min(
            float(opening["x1"]),
            float(opening["x2"]),
        )

        cut_end = max(
            float(opening["x1"]),
            float(opening["x2"]),
        )


        if (
            cut_start
            <
            wall_start - EPS
            or
            cut_end
            >
            wall_end + EPS
        ):

            raise ValueError(
                "Horizontal door opening "
                "lies outside source wall."
            )


        # Clamp tiny floating-point differences.
        cut_start = max(
            wall_start,
            cut_start,
        )

        cut_end = min(
            wall_end,
            cut_end,
        )


        pieces = []


        # LEFT PIECE
        if (
            cut_start - wall_start
            > EPS
        ):

            piece = _make_piece(
                wall,

                wall_start,
                float(wall["y1"]),

                cut_start,
                float(wall["y2"]),
            )

            if piece is not None:
                pieces.append(piece)


        # RIGHT PIECE
        if (
            wall_end - cut_end
            > EPS
        ):

            piece = _make_piece(
                wall,

                cut_end,
                float(wall["y1"]),

                wall_end,
                float(wall["y2"]),
            )

            if piece is not None:
                pieces.append(piece)


        removed_length = (
            cut_end - cut_start
        )


    # ========================================================
    # VERTICAL WALL
    # ========================================================

    elif orientation == "vertical":

        wall_start = float(
            wall[
                "centerline_y1"
            ]
        )

        wall_end = float(
            wall[
                "centerline_y2"
            ]
        )

        cut_start = min(
            float(opening["y1"]),
            float(opening["y2"]),
        )

        cut_end = max(
            float(opening["y1"]),
            float(opening["y2"]),
        )


        if (
            cut_start
            <
            wall_start - EPS
            or
            cut_end
            >
            wall_end + EPS
        ):

            raise ValueError(
                "Vertical door opening "
                "lies outside source wall."
            )


        cut_start = max(
            wall_start,
            cut_start,
        )

        cut_end = min(
            wall_end,
            cut_end,
        )


        pieces = []


        # BOTTOM PIECE
        if (
            cut_start - wall_start
            > EPS
        ):

            piece = _make_piece(
                wall,

                float(wall["x1"]),
                wall_start,

                float(wall["x2"]),
                cut_start,
            )

            if piece is not None:
                pieces.append(piece)


        # TOP PIECE
        if (
            wall_end - cut_end
            > EPS
        ):

            piece = _make_piece(
                wall,

                float(wall["x1"]),
                cut_end,

                float(wall["x2"]),
                wall_end,
            )

            if piece is not None:
                pieces.append(piece)


        removed_length = (
            cut_end - cut_start
        )


    else:

        raise ValueError(
            "Unsupported wall orientation: "
            f"{orientation}"
        )


    return {
        "pieces":
            pieces,

        "removed_length":
            float(
                removed_length
            ),

        "removed_area":
            float(
                removed_length
                *
                float(
                    wall[
                        "thickness"
                    ]
                )
            ),

        "full_segment_removed":
            len(pieces) == 0,
    }


def construct_direct_wall_cuts_v1(
    thick_geometry,
    direct_door_geometry,
):

    outer_rectangles = [
        dict(rect)
        for rect
        in thick_geometry[
            "outer_rectangles"
        ]
    ]

    void_rectangles = [
        dict(rect)
        for rect
        in thick_geometry[
            "void_rectangles"
        ]
    ]

    internal_rectangles = [
        dict(rect)
        for rect
        in thick_geometry[
            "internal_rectangles"
        ]
    ]


    openings = direct_door_geometry[
        "openings"
    ]


    # --------------------------------------------------------
    # MATCH EVERY OPENING TO EXACTLY ONE SOURCE WALL
    # --------------------------------------------------------

    wall_to_opening = {}

    opening_matches = []


    for opening_index, opening in enumerate(
        openings
    ):

        source = opening[
            "source_line"
        ]


        matches = [
            wall_index
            for wall_index, wall
            in enumerate(
                internal_rectangles
            )
            if _source_matches_wall(
                source,
                wall,
            )
        ]


        if len(matches) != 1:

            raise ValueError(
                "Expected exactly one thick "
                "internal wall for direct opening "
                f"{opening_index}; found "
                f"{len(matches)}."
            )


        wall_index = matches[0]


        if wall_index in wall_to_opening:

            raise ValueError(
                "Multiple direct openings target "
                "the same thick internal wall."
            )


        wall_to_opening[
            wall_index
        ] = opening_index


        opening_matches.append({
            "opening_index":
                int(opening_index),

            "wall_index":
                int(wall_index),

            "pair":
                _pair(opening),
        })


    # --------------------------------------------------------
    # SPLIT TARGETED INTERNAL WALLS
    # --------------------------------------------------------

    cut_internal_rectangles = []

    cut_records = []

    untouched_internal_count = 0
    removed_source_wall_count = 0
    split_source_wall_count = 0

    removed_length_total = 0.0
    removed_area_total = 0.0


    for wall_index, wall in enumerate(
        internal_rectangles
    ):

        if wall_index not in wall_to_opening:

            cut_internal_rectangles.append(
                dict(wall)
            )

            untouched_internal_count += 1

            continue


        opening_index = (
            wall_to_opening[
                wall_index
            ]
        )

        opening = openings[
            opening_index
        ]


        result = _split_wall_by_opening(
            wall,
            opening,
        )


        pieces = result[
            "pieces"
        ]


        for piece in pieces:

            cut_internal_rectangles.append(
                piece
            )


        if len(pieces) == 0:

            removed_source_wall_count += 1

        else:

            split_source_wall_count += 1


        removed_length_total += (
            result[
                "removed_length"
            ]
        )

        removed_area_total += (
            result[
                "removed_area"
            ]
        )


        cut_records.append({
            "opening_index":
                int(opening_index),

            "source_wall_index":
                int(wall_index),

            "pair":
                _pair(opening),

            "orientation":
                opening[
                    "orientation"
                ],

            "opening_width":
                float(
                    opening[
                        "width"
                    ]
                ),

            "removed_length":
                float(
                    result[
                        "removed_length"
                    ]
                ),

            "removed_area":
                float(
                    result[
                        "removed_area"
                    ]
                ),

            "piece_count":
                len(pieces),

            "full_segment_removed":
                bool(
                    result[
                        "full_segment_removed"
                    ]
                ),

            "source_wall":
                dict(wall),

            "opening":
                dict(opening),

            "pieces":
                [
                    dict(piece)
                    for piece
                    in pieces
                ],
        })


    all_rectangles = (
        outer_rectangles
        +
        void_rectangles
        +
        cut_internal_rectangles
    )


    internal_raw_area_after = sum(
        float(rect["area"])
        for rect
        in cut_internal_rectangles
    )


    outer_raw_area = sum(
        float(rect["area"])
        for rect
        in outer_rectangles
    )


    void_raw_area = sum(
        float(rect["area"])
        for rect
        in void_rectangles
    )


    total_raw_area_after = (
        outer_raw_area
        +
        void_raw_area
        +
        internal_raw_area_after
    )


    return {
        "outer_thickness":
            float(
                thick_geometry[
                    "outer_thickness"
                ]
            ),

        "void_thickness":
            float(
                thick_geometry[
                    "void_thickness"
                ]
            ),

        "internal_thickness":
            float(
                thick_geometry[
                    "internal_thickness"
                ]
            ),

        "outer_rectangles":
            outer_rectangles,

        "void_rectangles":
            void_rectangles,

        "internal_rectangles":
            cut_internal_rectangles,

        "all_rectangles":
            all_rectangles,

        "outer_count":
            len(
                outer_rectangles
            ),

        "void_count":
            len(
                void_rectangles
            ),

        "internal_count":
            len(
                cut_internal_rectangles
            ),

        "total_count":
            len(
                all_rectangles
            ),

        "outer_raw_area":
            float(
                outer_raw_area
            ),

        "void_raw_area":
            float(
                void_raw_area
            ),

        "boundary_raw_area":
            float(
                outer_raw_area
                +
                void_raw_area
            ),

        "internal_raw_area":
            float(
                internal_raw_area_after
            ),

        "total_raw_area":
            float(
                total_raw_area_after
            ),

        "cut_records":
            cut_records,

        "door_cut_count":
            len(
                cut_records
            ),

        "untouched_internal_count":
            int(
                untouched_internal_count
            ),

        "split_source_wall_count":
            int(
                split_source_wall_count
            ),

        "removed_source_wall_count":
            int(
                removed_source_wall_count
            ),

        "removed_length_total":
            float(
                removed_length_total
            ),

        "removed_area_total":
            float(
                removed_area_total
            ),

        "opening_matches":
            opening_matches,
    }
