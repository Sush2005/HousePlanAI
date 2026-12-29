
# ============================================================
# DIRECT DOOR OPENINGS V1
# ============================================================
#
# Purpose:
#   Convert SELECTED direct room-pair connections into
#   deterministic opening proposals.
#
# This module DOES NOT cut walls.
#
# For each selected direct edge:
#   1. Find all internal wall segments belonging to that pair.
#   2. Select the longest continuous segment.
#   3. Choose adaptive opening width.
#   4. Center the opening on that segment.
#
# Standard widths:
#   0.020
#   0.015
#   0.010
#   0.005
#
# If the available segment is shorter than 0.005,
# its full available length is used.
#
# ============================================================


STANDARD_WIDTHS = (
    0.020,
    0.015,
    0.010,
    0.005,
)


def choose_direct_door_width_v1(
    available_length,
    eps=1e-12,
):

    available_length = float(
        available_length
    )

    if available_length <= 0.0:
        raise ValueError(
            "Available wall length must be positive."
        )

    for width in STANDARD_WIDTHS:

        if (
            available_length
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
            float(
                available_length
            ),

        "mode":
            "exceptional",
    }


def _normalized_pair(
    a,
    b,
):

    return tuple(
        sorted(
            (
                int(a),
                int(b),
            )
        )
    )


def _line_length(
    line,
):

    if "length" in line:
        return float(
            line["length"]
        )

    x1 = float(line["x1"])
    y1 = float(line["y1"])
    x2 = float(line["x2"])
    y2 = float(line["y2"])

    return float(
        abs(x2 - x1)
        +
        abs(y2 - y1)
    )


def _select_longest_segment(
    candidate_lines,
):

    if not candidate_lines:

        raise ValueError(
            "No candidate internal wall segments."
        )

    # Deterministic:
    #
    # 1. longest first
    # 2. horizontal before vertical only as tie-break
    # 3. then coordinates

    def key(line):

        length = _line_length(
            line
        )

        orientation = str(
            line["orientation"]
        )

        orientation_rank = (
            0
            if orientation == "horizontal"
            else 1
        )

        return (
            -length,
            orientation_rank,
            float(line["x1"]),
            float(line["y1"]),
            float(line["x2"]),
            float(line["y2"]),
        )

    return sorted(
        candidate_lines,
        key=key,
    )[0]


def _center_opening_on_line(
    line,
    width,
):

    orientation = str(
        line["orientation"]
    )

    x1 = float(line["x1"])
    y1 = float(line["y1"])
    x2 = float(line["x2"])
    y2 = float(line["y2"])

    width = float(width)

    if orientation == "horizontal":

        lo = min(x1, x2)
        hi = max(x1, x2)

        center = (
            lo + hi
        ) / 2.0

        opening_x1 = (
            center
            -
            width / 2.0
        )

        opening_x2 = (
            center
            +
            width / 2.0
        )

        return {
            "orientation":
                "horizontal",

            "x1":
                float(opening_x1),

            "y1":
                float(y1),

            "x2":
                float(opening_x2),

            "y2":
                float(y1),

            "center_x":
                float(center),

            "center_y":
                float(y1),
        }


    if orientation == "vertical":

        lo = min(y1, y2)
        hi = max(y1, y2)

        center = (
            lo + hi
        ) / 2.0

        opening_y1 = (
            center
            -
            width / 2.0
        )

        opening_y2 = (
            center
            +
            width / 2.0
        )

        return {
            "orientation":
                "vertical",

            "x1":
                float(x1),

            "y1":
                float(opening_y1),

            "x2":
                float(x1),

            "y2":
                float(opening_y2),

            "center_x":
                float(x1),

            "center_y":
                float(center),
        }


    raise ValueError(
        "Internal wall segment is not orthogonal."
    )


def construct_direct_door_openings_v1(
    semantic_geometry,
    selected_direct_edges,
):

    # --------------------------------------------------------
    # GROUP INTERNAL LINES BY OWNER PAIR
    # --------------------------------------------------------

    lines_by_pair = {}

    for line in semantic_geometry[
        "internal_lines"
    ]:

        a = int(
            line["owner_a"]
        )

        b = int(
            line["owner_b"]
        )

        pair = _normalized_pair(
            a,
            b,
        )

        lines_by_pair.setdefault(
            pair,
            []
        ).append(
            line
        )


    openings = []


    # --------------------------------------------------------
    # CREATE ONE PROPOSAL PER SELECTED DIRECT EDGE
    # --------------------------------------------------------

    for raw_edge in sorted(
        selected_direct_edges
    ):

        pair = _normalized_pair(
            raw_edge[0],
            raw_edge[1],
        )


        if pair not in lines_by_pair:

            raise ValueError(
                "Selected direct edge has no "
                f"internal partition: {pair}"
            )


        candidate_lines = lines_by_pair[
            pair
        ]


        chosen_line = _select_longest_segment(
            candidate_lines
        )


        available_length = _line_length(
            chosen_line
        )


        width_info = (
            choose_direct_door_width_v1(
                available_length
            )
        )


        width = float(
            width_info["width"]
        )


        geometry = (
            _center_opening_on_line(
                chosen_line,
                width,
            )
        )


        opening = {
            "kind":
                "direct_door_opening",

            "owner_a":
                int(pair[0]),

            "owner_b":
                int(pair[1]),

            "pair":
                pair,

            "orientation":
                geometry[
                    "orientation"
                ],

            "x1":
                geometry["x1"],

            "y1":
                geometry["y1"],

            "x2":
                geometry["x2"],

            "y2":
                geometry["y2"],

            "center_x":
                geometry[
                    "center_x"
                ],

            "center_y":
                geometry[
                    "center_y"
                ],

            "width":
                width,

            "available_length":
                float(
                    available_length
                ),

            "width_mode":
                width_info[
                    "mode"
                ],

            "source_line":
                dict(
                    chosen_line
                ),

            "candidate_segment_count":
                len(
                    candidate_lines
                ),
        }


        openings.append(
            opening
        )


    return {
        "openings":
            openings,

        "count":
            len(
                openings
            ),

        "selected_direct_edges":
            [
                _normalized_pair(
                    edge[0],
                    edge[1],
                )
                for edge
                in selected_direct_edges
            ],
    }
