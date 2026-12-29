
EPS = 1e-8


def _same(a, b, tol=EPS):
    return abs(float(a) - float(b)) <= tol


def _make_outer_piece(
    orientation,
    start,
    end,
    coord,
    thickness,
):
    """
    Construct one thick OUTER-wall rectangle from its
    centerline representation.
    """

    start = float(start)
    end = float(end)
    coord = float(coord)
    thickness = float(thickness)

    length = end - start

    if length <= EPS:
        return None


    if orientation == "horizontal":

        x1 = start
        x2 = end

        y1 = coord - thickness / 2.0
        y2 = coord + thickness / 2.0

        centerline_x1 = start
        centerline_y1 = coord

        centerline_x2 = end
        centerline_y2 = coord


    elif orientation == "vertical":

        x1 = coord - thickness / 2.0
        x2 = coord + thickness / 2.0

        y1 = start
        y2 = end

        centerline_x1 = coord
        centerline_y1 = start

        centerline_x2 = coord
        centerline_y2 = end


    else:

        raise ValueError(
            f"Unsupported orientation: {orientation}"
        )


    return {
        "kind":
            "outer",

        "orientation":
            orientation,

        "x1":
            float(x1),

        "y1":
            float(y1),

        "x2":
            float(x2),

        "y2":
            float(y2),

        "centerline_x1":
            float(centerline_x1),

        "centerline_y1":
            float(centerline_y1),

        "centerline_x2":
            float(centerline_x2),

        "centerline_y2":
            float(centerline_y2),

        "centerline_length":
            float(length),

        "thickness":
            float(thickness),

        "area":
            float(
                length * thickness
            ),
    }


def _match_outer_rectangle(
    outer_rectangles,
    entrance,
):
    """
    Match the selected entrance's source OUTER centerline
    to exactly one thick OUTER wall rectangle.
    """

    orientation = entrance[
        "orientation"
    ]

    outer_index = int(
        entrance[
            "outer_index"
        ]
    )


    # The semantic thick-wall list preserves the semantic
    # outer-line order in the current frozen pipeline.
    #
    # First try exact index correspondence.
    if (
        0
        <= outer_index
        <
        len(outer_rectangles)
    ):

        rect = outer_rectangles[
            outer_index
        ]

        if (
            rect[
                "orientation"
            ]
            ==
            orientation
        ):

            if orientation == "horizontal":

                coord_ok = _same(
                    rect[
                        "centerline_y1"
                    ],
                    entrance[
                        "wall_coord"
                    ],
                )

                start = min(
                    float(
                        rect[
                            "centerline_x1"
                        ]
                    ),
                    float(
                        rect[
                            "centerline_x2"
                        ]
                    ),
                )

                end = max(
                    float(
                        rect[
                            "centerline_x1"
                        ]
                    ),
                    float(
                        rect[
                            "centerline_x2"
                        ]
                    ),
                )


            else:

                coord_ok = _same(
                    rect[
                        "centerline_x1"
                    ],
                    entrance[
                        "wall_coord"
                    ],
                )

                start = min(
                    float(
                        rect[
                            "centerline_y1"
                        ]
                    ),
                    float(
                        rect[
                            "centerline_y2"
                        ]
                    ),
                )

                end = max(
                    float(
                        rect[
                            "centerline_y1"
                        ]
                    ),
                    float(
                        rect[
                            "centerline_y2"
                        ]
                    ),
                )


            if (
                coord_ok
                and
                float(
                    entrance[
                        "opening_start"
                    ]
                )
                >=
                start - EPS
                and
                float(
                    entrance[
                        "opening_end"
                    ]
                )
                <=
                end + EPS
            ):

                return (
                    outer_index,
                    rect,
                )


    # --------------------------------------------------------
    # Safe geometric fallback
    # --------------------------------------------------------

    matches = []


    for index, rect in enumerate(
        outer_rectangles
    ):

        if (
            rect[
                "orientation"
            ]
            !=
            orientation
        ):
            continue


        if orientation == "horizontal":

            coord = float(
                rect[
                    "centerline_y1"
                ]
            )

            start = min(
                float(
                    rect[
                        "centerline_x1"
                    ]
                ),
                float(
                    rect[
                        "centerline_x2"
                    ]
                ),
            )

            end = max(
                float(
                    rect[
                        "centerline_x1"
                    ]
                ),
                float(
                    rect[
                        "centerline_x2"
                    ]
                ),
            )


        else:

            coord = float(
                rect[
                    "centerline_x1"
                ]
            )

            start = min(
                float(
                    rect[
                        "centerline_y1"
                    ]
                ),
                float(
                    rect[
                        "centerline_y2"
                    ]
                ),
            )

            end = max(
                float(
                    rect[
                        "centerline_y1"
                    ]
                ),
                float(
                    rect[
                        "centerline_y2"
                    ]
                ),
            )


        if not _same(
            coord,
            entrance[
                "wall_coord"
            ],
        ):
            continue


        if (
            float(
                entrance[
                    "opening_start"
                ]
            )
            <
            start - EPS
        ):
            continue


        if (
            float(
                entrance[
                    "opening_end"
                ]
            )
            >
            end + EPS
        ):
            continue


        matches.append(
            (
                index,
                rect,
            )
        )


    if len(matches) != 1:

        raise RuntimeError(
            "Main entrance must match exactly one "
            f"thick OUTER wall; found {len(matches)}."
        )


    return matches[0]


def construct_main_entrance_wall_cut_v1(
    semantic_thick_geometry,
    main_entrance_result,
):
    """
    Physically cut the selected main entrance from the
    thick OUTER-wall layer.

    VOID and INTERNAL wall rectangles remain unchanged.
    """

    entrance = (
        main_entrance_result[
            "entrance"
        ]
    )


    outer_before = list(
        semantic_thick_geometry[
            "outer_rectangles"
        ]
    )

    void_rectangles = list(
        semantic_thick_geometry[
            "void_rectangles"
        ]
    )

    internal_rectangles = list(
        semantic_thick_geometry[
            "internal_rectangles"
        ]
    )


    matched_index, source = (
        _match_outer_rectangle(
            outer_before,
            entrance,
        )
    )


    orientation = source[
        "orientation"
    ]

    thickness = float(
        source[
            "thickness"
        ]
    )


    if orientation == "horizontal":

        source_start = min(
            float(
                source[
                    "centerline_x1"
                ]
            ),
            float(
                source[
                    "centerline_x2"
                ]
            ),
        )

        source_end = max(
            float(
                source[
                    "centerline_x1"
                ]
            ),
            float(
                source[
                    "centerline_x2"
                ]
            ),
        )

        coord = float(
            source[
                "centerline_y1"
            ]
        )


    elif orientation == "vertical":

        source_start = min(
            float(
                source[
                    "centerline_y1"
                ]
            ),
            float(
                source[
                    "centerline_y2"
                ]
            ),
        )

        source_end = max(
            float(
                source[
                    "centerline_y1"
                ]
            ),
            float(
                source[
                    "centerline_y2"
                ]
            ),
        )

        coord = float(
            source[
                "centerline_x1"
            ]
        )


    else:

        raise ValueError(
            f"Unsupported orientation: {orientation}"
        )


    cut_start = float(
        entrance[
            "opening_start"
        ]
    )

    cut_end = float(
        entrance[
            "opening_end"
        ]
    )


    if (
        cut_start
        <
        source_start - EPS
        or
        cut_end
        >
        source_end + EPS
    ):

        raise RuntimeError(
            "Entrance opening is outside "
            "the matched OUTER wall."
        )


    pieces = []


    # Wall before entrance opening
    if (
        cut_start
        -
        source_start
        >
        EPS
    ):

        piece = _make_outer_piece(
            orientation,
            source_start,
            cut_start,
            coord,
            thickness,
        )

        if piece is not None:
            pieces.append(
                piece
            )


    # Wall after entrance opening
    if (
        source_end
        -
        cut_end
        >
        EPS
    ):

        piece = _make_outer_piece(
            orientation,
            cut_end,
            source_end,
            coord,
            thickness,
        )

        if piece is not None:
            pieces.append(
                piece
            )


    outer_after = []


    for index, rect in enumerate(
        outer_before
    ):

        if index == matched_index:

            outer_after.extend(
                pieces
            )

        else:

            outer_after.append(
                rect
            )


    source_length = (
        source_end
        -
        source_start
    )

    removed_length = (
        cut_end
        -
        cut_start
    )

    removed_area = (
        removed_length
        *
        thickness
    )


    outer_before_area = sum(
        float(
            rect[
                "area"
            ]
        )
        for rect in outer_before
    )

    outer_after_area = sum(
        float(
            rect[
                "area"
            ]
        )
        for rect in outer_after
    )


    all_rectangles = (
        outer_after
        +
        void_rectangles
        +
        internal_rectangles
    )


    return {
        "outer_rectangles":
            outer_after,

        "void_rectangles":
            void_rectangles,

        "internal_rectangles":
            internal_rectangles,

        "all_rectangles":
            all_rectangles,

        "outer_count":
            len(
                outer_after
            ),

        "void_count":
            len(
                void_rectangles
            ),

        "internal_count":
            len(
                internal_rectangles
            ),

        "total_count":
            len(
                all_rectangles
            ),

        "entrance":
            entrance,

        "cut_record": {
            "matched_outer_index":
                int(
                    matched_index
                ),

            "orientation":
                orientation,

            "source_start":
                float(
                    source_start
                ),

            "source_end":
                float(
                    source_end
                ),

            "source_length":
                float(
                    source_length
                ),

            "cut_start":
                float(
                    cut_start
                ),

            "cut_end":
                float(
                    cut_end
                ),

            "removed_length":
                float(
                    removed_length
                ),

            "thickness":
                float(
                    thickness
                ),

            "removed_area":
                float(
                    removed_area
                ),

            "piece_count":
                len(
                    pieces
                ),
        },

        "outer_area_before":
            float(
                outer_before_area
            ),

        "outer_area_after":
            float(
                outer_after_area
            ),

        "removed_outer_area":
            float(
                removed_area
            ),

        "removed_outer_length":
            float(
                removed_length
            ),
    }
