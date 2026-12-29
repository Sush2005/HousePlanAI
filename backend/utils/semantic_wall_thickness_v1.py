
# ============================================================
# SEMANTIC WALL THICKNESS V1
# ============================================================
#
# Converts the validated semantic wall centerlines:
#
#   outer
#   void
#   internal
#
# into thick orthogonal wall rectangles.
#
# IMPORTANT:
# - Does not modify learned geometry.
# - Does not modify V4 ownership.
# - Does not modify the footprint.
# - Does not fill voids.
# - Does not place doors.
# - Does not place entrance.
#
# Default policy:
#
#   outer    = 0.0050
#   void     = 0.0050
#   internal = 0.0025
#
# ============================================================


def _semantic_line_to_rectangle(
    line,
    thickness,
    eps=1e-12,
):

    kind = str(
        line["kind"]
    )

    orientation = str(
        line["orientation"]
    )

    x1 = float(
        line["x1"]
    )

    y1 = float(
        line["y1"]
    )

    x2 = float(
        line["x2"]
    )

    y2 = float(
        line["y2"]
    )

    thickness = float(
        thickness
    )


    if thickness <= 0.0:

        raise ValueError(
            "Wall thickness must be positive."
        )


    half = (
        thickness
        /
        2.0
    )


    # --------------------------------------------------------
    # HORIZONTAL
    # --------------------------------------------------------

    if (
        orientation == "horizontal"
        and
        abs(
            y2 - y1
        )
        <= eps
    ):

        lo = min(
            x1,
            x2
        )

        hi = max(
            x1,
            x2
        )


        rectangle = {
            "kind":
                kind,

            "orientation":
                "horizontal",

            "x1":
                float(lo),

            "y1":
                float(
                    y1 - half
                ),

            "x2":
                float(hi),

            "y2":
                float(
                    y1 + half
                ),

            "centerline_x1":
                float(lo),

            "centerline_y1":
                float(y1),

            "centerline_x2":
                float(hi),

            "centerline_y2":
                float(y1),

            "centerline_length":
                float(
                    hi - lo
                ),

            "thickness":
                float(
                    thickness
                ),

            "area":
                float(
                    (hi - lo)
                    *
                    thickness
                ),
        }


    # --------------------------------------------------------
    # VERTICAL
    # --------------------------------------------------------

    elif (
        orientation == "vertical"
        and
        abs(
            x2 - x1
        )
        <= eps
    ):

        lo = min(
            y1,
            y2
        )

        hi = max(
            y1,
            y2
        )


        rectangle = {
            "kind":
                kind,

            "orientation":
                "vertical",

            "x1":
                float(
                    x1 - half
                ),

            "y1":
                float(lo),

            "x2":
                float(
                    x1 + half
                ),

            "y2":
                float(hi),

            "centerline_x1":
                float(x1),

            "centerline_y1":
                float(lo),

            "centerline_x2":
                float(x1),

            "centerline_y2":
                float(hi),

            "centerline_length":
                float(
                    hi - lo
                ),

            "thickness":
                float(
                    thickness
                ),

            "area":
                float(
                    (hi - lo)
                    *
                    thickness
                ),
        }


    else:

        raise ValueError(
            "Semantic wall line is not orthogonal."
        )


    # --------------------------------------------------------
    # INTERNAL ROOM-PAIR METADATA
    # --------------------------------------------------------

    if kind == "internal":

        rectangle["owner_a"] = int(
            line["owner_a"]
        )

        rectangle["owner_b"] = int(
            line["owner_b"]
        )


    return rectangle


# ============================================================
# COMPLETE SEMANTIC THICKNESS
# ============================================================

def construct_semantic_wall_thickness_v1(
    semantic_geometry,
    outer_thickness=0.0050,
    void_thickness=0.0050,
    internal_thickness=0.0025,
):

    outer_thickness = float(
        outer_thickness
    )

    void_thickness = float(
        void_thickness
    )

    internal_thickness = float(
        internal_thickness
    )


    for name, value in [
        (
            "outer",
            outer_thickness
        ),
        (
            "void",
            void_thickness
        ),
        (
            "internal",
            internal_thickness
        ),
    ]:

        if value <= 0.0:

            raise ValueError(
                f"{name} thickness must be positive."
            )


    outer_rectangles = []

    void_rectangles = []

    internal_rectangles = []


    # --------------------------------------------------------
    # OUTER
    # --------------------------------------------------------

    for line in semantic_geometry[
        "outer_lines"
    ]:

        outer_rectangles.append(
            _semantic_line_to_rectangle(
                line,
                outer_thickness,
            )
        )


    # --------------------------------------------------------
    # VOID
    # --------------------------------------------------------

    for line in semantic_geometry[
        "void_lines"
    ]:

        void_rectangles.append(
            _semantic_line_to_rectangle(
                line,
                void_thickness,
            )
        )


    # --------------------------------------------------------
    # INTERNAL
    # --------------------------------------------------------

    for line in semantic_geometry[
        "internal_lines"
    ]:

        internal_rectangles.append(
            _semantic_line_to_rectangle(
                line,
                internal_thickness,
            )
        )


    all_rectangles = (
        outer_rectangles
        +
        void_rectangles
        +
        internal_rectangles
    )


    # --------------------------------------------------------
    # RAW AREA
    #
    # These are rectangle-area sums before unioning
    # overlapping corners / T-junctions.
    # --------------------------------------------------------

    outer_raw_area = sum(
        rectangle["area"]
        for rectangle
        in outer_rectangles
    )

    void_raw_area = sum(
        rectangle["area"]
        for rectangle
        in void_rectangles
    )

    internal_raw_area = sum(
        rectangle["area"]
        for rectangle
        in internal_rectangles
    )


    return {
        "outer_thickness":
            outer_thickness,

        "void_thickness":
            void_thickness,

        "internal_thickness":
            internal_thickness,

        "outer_rectangles":
            outer_rectangles,

        "void_rectangles":
            void_rectangles,

        "internal_rectangles":
            internal_rectangles,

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
                internal_rectangles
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

        "internal_raw_area":
            float(
                internal_raw_area
            ),

        "boundary_raw_area":
            float(
                outer_raw_area
                +
                void_raw_area
            ),

        "total_raw_area":
            float(
                outer_raw_area
                +
                void_raw_area
                +
                internal_raw_area
            ),
    }
