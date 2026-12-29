
import numpy as np


# ============================================================
# BASIC HELPERS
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


# ============================================================
# COLLECT UNIFIED FOOTPRINT RECTANGLES
# ============================================================

def collect_footprint_rectangles(
    v4,
    adaptive,
):

    rectangles = []


    # --------------------------------------------------------
    # V4 ROOM CELLS
    # --------------------------------------------------------

    ownership = v4["ownership"]

    rows, cols = ownership.shape


    for r in range(rows):

        for c in range(cols):

            owner = int(
                ownership[r, c]
            )

            if owner < 0:
                continue


            rectangles.append(
                _cell_rect(
                    v4,
                    (r, c)
                )
            )


    # --------------------------------------------------------
    # ADAPTIVE ATTACHMENTS
    # --------------------------------------------------------

    for attachment in adaptive[
        "attachments"
    ]:

        for rect in attachment[
            "rectangles"
        ]:

            rectangles.append(
                tuple(
                    float(v)
                    for v in rect
                )
            )


    return rectangles


# ============================================================
# EXACT UNION GRID
# ============================================================

def build_footprint_grid(
    rectangles,
    eps=1e-12,
):

    xs = set()
    ys = set()


    for x1, y1, x2, y2 in rectangles:

        xs.add(float(x1))
        xs.add(float(x2))

        ys.add(float(y1))
        ys.add(float(y2))


    x_edges = np.asarray(
        sorted(xs),
        dtype=float
    )

    y_edges = np.asarray(
        sorted(ys),
        dtype=float
    )


    rows = len(y_edges) - 1
    cols = len(x_edges) - 1


    occupied = np.zeros(
        (rows, cols),
        dtype=bool
    )


    # Because all rectangle boundaries are present
    # in x_edges/y_edges, center containment gives
    # an exact rectangular-union occupancy grid.

    for r in range(rows):

        cy = (
            y_edges[r]
            +
            y_edges[r + 1]
        ) / 2.0


        for c in range(cols):

            cx = (
                x_edges[c]
                +
                x_edges[c + 1]
            ) / 2.0


            for x1, y1, x2, y2 in rectangles:

                if (
                    x1 - eps <= cx <= x2 + eps
                    and
                    y1 - eps <= cy <= y2 + eps
                ):

                    occupied[r, c] = True
                    break


    return (
        x_edges,
        y_edges,
        occupied
    )


# ============================================================
# RAW EXTERIOR SEGMENTS
# ============================================================

def extract_raw_exterior_segments(
    x_edges,
    y_edges,
    occupied,
):

    rows, cols = occupied.shape

    segments = []


    for r in range(rows):

        for c in range(cols):

            if not occupied[r, c]:
                continue


            x1 = float(x_edges[c])
            x2 = float(x_edges[c + 1])

            y1 = float(y_edges[r])
            y2 = float(y_edges[r + 1])


            # TOP
            if (
                r == 0
                or
                not occupied[r - 1, c]
            ):

                segments.append(
                    (
                        x1,
                        y1,
                        x2,
                        y1,
                    )
                )


            # BOTTOM
            if (
                r == rows - 1
                or
                not occupied[r + 1, c]
            ):

                segments.append(
                    (
                        x1,
                        y2,
                        x2,
                        y2,
                    )
                )


            # LEFT
            if (
                c == 0
                or
                not occupied[r, c - 1]
            ):

                segments.append(
                    (
                        x1,
                        y1,
                        x1,
                        y2,
                    )
                )


            # RIGHT
            if (
                c == cols - 1
                or
                not occupied[r, c + 1]
            ):

                segments.append(
                    (
                        x2,
                        y1,
                        x2,
                        y2,
                    )
                )


    return segments


# ============================================================
# MERGE COLLINEAR SEGMENTS
# ============================================================

def merge_collinear_segments(
    segments,
    eps=1e-9,
):

    horizontal = {}
    vertical = {}


    # --------------------------------------------------------
    # GROUP BY CONSTANT COORDINATE
    # --------------------------------------------------------

    for segment in segments:

        x1, y1, x2, y2 = (
            float(v)
            for v in segment
        )


        # Horizontal
        if abs(y2 - y1) <= eps:

            y = (
                y1 + y2
            ) / 2.0

            key = round(
                y,
                10
            )

            lo = min(x1, x2)
            hi = max(x1, x2)

            horizontal.setdefault(
                key,
                []
            ).append(
                (lo, hi)
            )


        # Vertical
        elif abs(x2 - x1) <= eps:

            x = (
                x1 + x2
            ) / 2.0

            key = round(
                x,
                10
            )

            lo = min(y1, y2)
            hi = max(y1, y2)

            vertical.setdefault(
                key,
                []
            ).append(
                (lo, hi)
            )


        else:

            raise ValueError(
                "Non-orthogonal segment encountered: "
                f"{segment}"
            )


    merged = []


    # --------------------------------------------------------
    # INTERVAL MERGER
    # --------------------------------------------------------

    def merge_intervals(
        intervals
    ):

        intervals = sorted(
            intervals
        )

        output = []


        for lo, hi in intervals:

            if not output:

                output.append(
                    [lo, hi]
                )

                continue


            prev_lo, prev_hi = (
                output[-1]
            )


            if lo <= prev_hi + eps:

                output[-1][1] = max(
                    prev_hi,
                    hi
                )

            else:

                output.append(
                    [lo, hi]
                )


        return output


    # --------------------------------------------------------
    # HORIZONTAL
    # --------------------------------------------------------

    for y, intervals in horizontal.items():

        for lo, hi in merge_intervals(
            intervals
        ):

            merged.append({
                "orientation":
                    "horizontal",

                "x1":
                    float(lo),

                "y1":
                    float(y),

                "x2":
                    float(hi),

                "y2":
                    float(y),

                "length":
                    float(
                        hi - lo
                    ),
            })


    # --------------------------------------------------------
    # VERTICAL
    # --------------------------------------------------------

    for x, intervals in vertical.items():

        for lo, hi in merge_intervals(
            intervals
        ):

            merged.append({
                "orientation":
                    "vertical",

                "x1":
                    float(x),

                "y1":
                    float(lo),

                "x2":
                    float(x),

                "y2":
                    float(hi),

                "length":
                    float(
                        hi - lo
                    ),
            })


    # Deterministic ordering
    merged.sort(
        key=lambda s:
            (
                s["orientation"],
                s["y1"],
                s["x1"],
                s["y2"],
                s["x2"],
            )
    )


    return merged


# ============================================================
# MAIN API
# ============================================================

def construct_exterior_wall_lines_v1(
    v4,
    adaptive,
):

    rectangles = (
        collect_footprint_rectangles(
            v4,
            adaptive,
        )
    )


    x_edges, y_edges, occupied = (
        build_footprint_grid(
            rectangles
        )
    )


    raw_segments = (
        extract_raw_exterior_segments(
            x_edges,
            y_edges,
            occupied,
        )
    )


    wall_lines = (
        merge_collinear_segments(
            raw_segments
        )
    )


    raw_length = sum(
        abs(s[2] - s[0])
        +
        abs(s[3] - s[1])
        for s in raw_segments
    )


    merged_length = sum(
        s["length"]
        for s in wall_lines
    )


    return {
        "x_edges":
            x_edges,

        "y_edges":
            y_edges,

        "occupied":
            occupied,

        "raw_segments":
            raw_segments,

        "wall_lines":
            wall_lines,

        "raw_segment_count":
            len(raw_segments),

        "merged_segment_count":
            len(wall_lines),

        "raw_length":
            float(raw_length),

        "merged_length":
            float(merged_length),
    }



# ============================================================
# INTERNAL PARTITION EXTRACTION
# ============================================================

def extract_raw_internal_partitions_v1(
    v4,
):

    ownership = v4["ownership"]

    x_edges = v4["x_edges"]
    y_edges = v4["y_edges"]

    rows, cols = ownership.shape

    segments = []


    # --------------------------------------------------------
    # LEFT / RIGHT NEIGHBOURS
    #
    # Different owners sharing an edge create
    # a vertical internal partition.
    # --------------------------------------------------------

    for r in range(rows):

        for c in range(cols - 1):

            owner_a = int(
                ownership[r, c]
            )

            owner_b = int(
                ownership[r, c + 1]
            )


            if (
                owner_a < 0
                or
                owner_b < 0
                or
                owner_a == owner_b
            ):
                continue


            x = float(
                x_edges[c + 1]
            )

            y1 = float(
                y_edges[r]
            )

            y2 = float(
                y_edges[r + 1]
            )


            segments.append({
                "orientation":
                    "vertical",

                "x1":
                    x,

                "y1":
                    y1,

                "x2":
                    x,

                "y2":
                    y2,

                "owner_a":
                    owner_a,

                "owner_b":
                    owner_b,

                "length":
                    float(
                        y2 - y1
                    ),
            })


    # --------------------------------------------------------
    # TOP / BOTTOM NEIGHBOURS
    #
    # Different owners sharing an edge create
    # a horizontal internal partition.
    # --------------------------------------------------------

    for r in range(rows - 1):

        for c in range(cols):

            owner_a = int(
                ownership[r, c]
            )

            owner_b = int(
                ownership[r + 1, c]
            )


            if (
                owner_a < 0
                or
                owner_b < 0
                or
                owner_a == owner_b
            ):
                continue


            y = float(
                y_edges[r + 1]
            )

            x1 = float(
                x_edges[c]
            )

            x2 = float(
                x_edges[c + 1]
            )


            segments.append({
                "orientation":
                    "horizontal",

                "x1":
                    x1,

                "y1":
                    y,

                "x2":
                    x2,

                "y2":
                    y,

                "owner_a":
                    owner_a,

                "owner_b":
                    owner_b,

                "length":
                    float(
                        x2 - x1
                    ),
            })


    return segments


# ============================================================
# MERGE INTERNAL PARTITIONS
#
# Important:
# Only segments belonging to the SAME room pair may merge.
# ============================================================

def merge_internal_partitions_v1(
    segments,
    eps=1e-9,
):

    groups = {}


    for segment in segments:

        owner_a = int(
            segment["owner_a"]
        )

        owner_b = int(
            segment["owner_b"]
        )


        pair = tuple(
            sorted(
                (
                    owner_a,
                    owner_b,
                )
            )
        )


        orientation = segment[
            "orientation"
        ]


        if orientation == "horizontal":

            coordinate = round(
                float(
                    segment["y1"]
                ),
                10
            )

            lo = min(
                float(
                    segment["x1"]
                ),
                float(
                    segment["x2"]
                ),
            )

            hi = max(
                float(
                    segment["x1"]
                ),
                float(
                    segment["x2"]
                ),
            )


        elif orientation == "vertical":

            coordinate = round(
                float(
                    segment["x1"]
                ),
                10
            )

            lo = min(
                float(
                    segment["y1"]
                ),
                float(
                    segment["y2"]
                ),
            )

            hi = max(
                float(
                    segment["y1"]
                ),
                float(
                    segment["y2"]
                ),
            )


        else:

            raise ValueError(
                "Non-orthogonal internal partition."
            )


        key = (
            orientation,
            coordinate,
            pair,
        )


        groups.setdefault(
            key,
            []
        ).append(
            (
                lo,
                hi,
            )
        )


    merged = []


    for key, intervals in groups.items():

        (
            orientation,
            coordinate,
            pair,
        ) = key


        intervals = sorted(
            intervals
        )


        combined = []


        for lo, hi in intervals:

            if not combined:

                combined.append(
                    [
                        lo,
                        hi,
                    ]
                )

                continue


            previous_hi = (
                combined[-1][1]
            )


            if lo <= previous_hi + eps:

                combined[-1][1] = max(
                    previous_hi,
                    hi
                )

            else:

                combined.append(
                    [
                        lo,
                        hi,
                    ]
                )


        owner_a, owner_b = pair


        for lo, hi in combined:

            if orientation == "horizontal":

                wall = {
                    "kind":
                        "internal",

                    "orientation":
                        "horizontal",

                    "x1":
                        float(lo),

                    "y1":
                        float(
                            coordinate
                        ),

                    "x2":
                        float(hi),

                    "y2":
                        float(
                            coordinate
                        ),

                    "owner_a":
                        int(
                            owner_a
                        ),

                    "owner_b":
                        int(
                            owner_b
                        ),

                    "length":
                        float(
                            hi - lo
                        ),
                }


            else:

                wall = {
                    "kind":
                        "internal",

                    "orientation":
                        "vertical",

                    "x1":
                        float(
                            coordinate
                        ),

                    "y1":
                        float(lo),

                    "x2":
                        float(
                            coordinate
                        ),

                    "y2":
                        float(hi),

                    "owner_a":
                        int(
                            owner_a
                        ),

                    "owner_b":
                        int(
                            owner_b
                        ),

                    "length":
                        float(
                            hi - lo
                        ),
                }


            merged.append(
                wall
            )


    merged.sort(
        key=lambda wall:
            (
                wall["orientation"],
                wall["owner_a"],
                wall["owner_b"],
                wall["y1"],
                wall["x1"],
                wall["y2"],
                wall["x2"],
            )
    )


    return merged


# ============================================================
# COMPLETE WALL-LINE GEOMETRY
#
# Exterior:
#   unified V4 + adaptive footprint
#
# Internal:
#   genuine V4 room-to-room boundaries
#
# Adaptive attachments intentionally remain structural
# connection regions and are NOT converted into arbitrary
# internal partitions here.
# ============================================================

def construct_wall_lines_v1(
    v4,
    adaptive,
):

    # --------------------------------------------------------
    # EXTERIOR
    # --------------------------------------------------------

    exterior_result = (
        construct_exterior_wall_lines_v1(
            v4,
            adaptive,
        )
    )


    exterior_lines = []


    for line in exterior_result[
        "wall_lines"
    ]:

        item = dict(
            line
        )

        item["kind"] = (
            "exterior"
        )

        exterior_lines.append(
            item
        )


    # --------------------------------------------------------
    # INTERNAL
    # --------------------------------------------------------

    raw_internal = (
        extract_raw_internal_partitions_v1(
            v4
        )
    )


    internal_lines = (
        merge_internal_partitions_v1(
            raw_internal
        )
    )


    # --------------------------------------------------------
    # LENGTHS
    # --------------------------------------------------------

    exterior_length = sum(
        float(
            line["length"]
        )
        for line in exterior_lines
    )


    raw_internal_length = sum(
        float(
            line["length"]
        )
        for line in raw_internal
    )


    internal_length = sum(
        float(
            line["length"]
        )
        for line in internal_lines
    )


    # --------------------------------------------------------
    # RESULT
    # --------------------------------------------------------

    return {
        "x_edges":
            exterior_result[
                "x_edges"
            ],

        "y_edges":
            exterior_result[
                "y_edges"
            ],

        "occupied":
            exterior_result[
                "occupied"
            ],

        "exterior_lines":
            exterior_lines,

        "raw_internal_lines":
            raw_internal,

        "internal_lines":
            internal_lines,

        "all_lines":
            (
                exterior_lines
                +
                internal_lines
            ),

        "exterior_count":
            len(
                exterior_lines
            ),

        "raw_internal_count":
            len(
                raw_internal
            ),

        "internal_count":
            len(
                internal_lines
            ),

        "total_wall_line_count":
            (
                len(
                    exterior_lines
                )
                +
                len(
                    internal_lines
                )
            ),

        "exterior_length":
            float(
                exterior_length
            ),

        "raw_internal_length":
            float(
                raw_internal_length
            ),

        "internal_length":
            float(
                internal_length
            ),

        "total_wall_line_length":
            float(
                exterior_length
                +
                internal_length
            ),
    }
