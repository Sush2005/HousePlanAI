
import numpy as np
from collections import deque


# ============================================================
# OUTSIDE FLOOD FILL
# ============================================================

def flood_outside_v1(occupied):

    occupied = np.asarray(
        occupied,
        dtype=bool
    )

    rows, cols = occupied.shape

    outside = np.zeros(
        (rows, cols),
        dtype=bool
    )

    q = deque()


    def add(r, c):

        if (
            0 <= r < rows
            and
            0 <= c < cols
            and
            not occupied[r, c]
            and
            not outside[r, c]
        ):

            outside[r, c] = True
            q.append((r, c))


    for c in range(cols):

        add(0, c)
        add(rows - 1, c)


    for r in range(rows):

        add(r, 0)
        add(r, cols - 1)


    while q:

        r, c = q.popleft()

        add(r - 1, c)
        add(r + 1, c)
        add(r, c - 1)
        add(r, c + 1)


    return outside


# ============================================================
# RAW OUTER / VOID BOUNDARIES
# ============================================================

def extract_raw_boundary_classes_v1(
    x_edges,
    y_edges,
    occupied,
):

    occupied = np.asarray(
        occupied,
        dtype=bool
    )

    outside = flood_outside_v1(
        occupied
    )

    rows, cols = occupied.shape

    outer = []
    void = []


    def classify_empty(r, c):

        if (
            r < 0
            or
            r >= rows
            or
            c < 0
            or
            c >= cols
        ):

            return "outer"


        if occupied[r, c]:

            return None


        if outside[r, c]:

            return "outer"


        return "void"


    def store(
        boundary_class,
        orientation,
        x1,
        y1,
        x2,
        y2,
    ):

        length = (
            abs(x2 - x1)
            +
            abs(y2 - y1)
        )

        item = {
            "kind":
                boundary_class,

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

            "length":
                float(length),
        }


        if boundary_class == "outer":

            outer.append(
                item
            )

        elif boundary_class == "void":

            void.append(
                item
            )


    for r in range(rows):

        for c in range(cols):

            if not occupied[r, c]:

                continue


            x1 = float(
                x_edges[c]
            )

            x2 = float(
                x_edges[c + 1]
            )

            y1 = float(
                y_edges[r]
            )

            y2 = float(
                y_edges[r + 1]
            )


            # TOP
            kind = classify_empty(
                r - 1,
                c
            )

            if kind is not None:

                store(
                    kind,
                    "horizontal",
                    x1,
                    y1,
                    x2,
                    y1,
                )


            # BOTTOM
            kind = classify_empty(
                r + 1,
                c
            )

            if kind is not None:

                store(
                    kind,
                    "horizontal",
                    x1,
                    y2,
                    x2,
                    y2,
                )


            # LEFT
            kind = classify_empty(
                r,
                c - 1
            )

            if kind is not None:

                store(
                    kind,
                    "vertical",
                    x1,
                    y1,
                    x1,
                    y2,
                )


            # RIGHT
            kind = classify_empty(
                r,
                c + 1
            )

            if kind is not None:

                store(
                    kind,
                    "vertical",
                    x2,
                    y1,
                    x2,
                    y2,
                )


    return {
        "outside":
            outside,

        "outer_raw":
            outer,

        "void_raw":
            void,
    }


# ============================================================
# MERGE SAME-CLASS COLLINEAR SEGMENTS
# ============================================================

def merge_boundary_class_v1(
    segments,
    eps=1e-9,
):

    groups = {}


    for segment in segments:

        orientation = segment[
            "orientation"
        ]

        kind = segment[
            "kind"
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
                "Non-orthogonal boundary segment."
            )


        key = (
            kind,
            orientation,
            coordinate,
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
            kind,
            orientation,
            coordinate,
        ) = key


        intervals = sorted(
            intervals
        )

        combined = []


        for lo, hi in intervals:

            if not combined:

                combined.append(
                    [lo, hi]
                )

                continue


            if (
                lo
                <=
                combined[-1][1]
                +
                eps
            ):

                combined[-1][1] = max(
                    combined[-1][1],
                    hi
                )

            else:

                combined.append(
                    [lo, hi]
                )


        for lo, hi in combined:

            if orientation == "horizontal":

                item = {
                    "kind":
                        kind,

                    "orientation":
                        orientation,

                    "x1":
                        float(lo),

                    "y1":
                        float(coordinate),

                    "x2":
                        float(hi),

                    "y2":
                        float(coordinate),

                    "length":
                        float(hi - lo),
                }


            else:

                item = {
                    "kind":
                        kind,

                    "orientation":
                        orientation,

                    "x1":
                        float(coordinate),

                    "y1":
                        float(lo),

                    "x2":
                        float(coordinate),

                    "y2":
                        float(hi),

                    "length":
                        float(hi - lo),
                }


            merged.append(
                item
            )


    merged.sort(
        key=lambda x:
            (
                x["orientation"],
                x["y1"],
                x["x1"],
                x["y2"],
                x["x2"],
            )
    )


    return merged


# ============================================================
# COMPLETE SEMANTIC BOUNDARY REPRESENTATION
# ============================================================

def construct_boundary_semantics_v1(
    wall_geometry,
):

    x_edges = wall_geometry[
        "x_edges"
    ]

    y_edges = wall_geometry[
        "y_edges"
    ]

    occupied = wall_geometry[
        "occupied"
    ]


    classified = (
        extract_raw_boundary_classes_v1(
            x_edges,
            y_edges,
            occupied,
        )
    )


    outer_raw = classified[
        "outer_raw"
    ]

    void_raw = classified[
        "void_raw"
    ]


    outer_lines = (
        merge_boundary_class_v1(
            outer_raw
        )
    )

    void_lines = (
        merge_boundary_class_v1(
            void_raw
        )
    )


    # Internal lines were already independently
    # validated in Wall Geometry V1.
    internal_lines = [
        dict(line)
        for line in wall_geometry[
            "internal_lines"
        ]
    ]


    outer_length = sum(
        line["length"]
        for line in outer_lines
    )

    void_length = sum(
        line["length"]
        for line in void_lines
    )

    internal_length = sum(
        line["length"]
        for line in internal_lines
    )


    return {
        "outer_raw":
            outer_raw,

        "void_raw":
            void_raw,

        "outer_lines":
            outer_lines,

        "void_lines":
            void_lines,

        "internal_lines":
            internal_lines,

        "all_semantic_lines":
            (
                outer_lines
                +
                void_lines
                +
                internal_lines
            ),

        "outer_raw_count":
            len(
                outer_raw
            ),

        "void_raw_count":
            len(
                void_raw
            ),

        "outer_count":
            len(
                outer_lines
            ),

        "void_count":
            len(
                void_lines
            ),

        "internal_count":
            len(
                internal_lines
            ),

        "outer_length":
            float(
                outer_length
            ),

        "void_length":
            float(
                void_length
            ),

        "internal_length":
            float(
                internal_length
            ),
    }
