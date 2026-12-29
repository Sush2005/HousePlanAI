
# ============================================================
# WALL THICKNESS V1
# ============================================================
#
# Converts validated zero-width wall centerlines into
# axis-aligned wall rectangles.
#
# IMPORTANT:
# - Does NOT modify V4 room ownership.
# - Does NOT modify learned geometry.
# - Does NOT remove short wall segments.
# - Does NOT place doors.
# - Does NOT place entrance.
#
# Default policy:
#
#   exterior thickness = 0.0050
#   internal thickness = 0.0025
#
# Wall rectangles are centred on the validated wall lines.
# ============================================================


def _line_to_wall_rectangle(
    line,
    thickness,
    eps=1e-12,
):

    x1 = float(line["x1"])
    y1 = float(line["y1"])
    x2 = float(line["x2"])
    y2 = float(line["y2"])

    thickness = float(thickness)

    if thickness <= 0.0:
        raise ValueError(
            "Wall thickness must be positive."
        )

    half = thickness / 2.0


    # --------------------------------------------------------
    # HORIZONTAL WALL
    # --------------------------------------------------------

    if abs(y2 - y1) <= eps:

        lo = min(x1, x2)
        hi = max(x1, x2)

        rect = {
            "kind":
                line["kind"],

            "orientation":
                "horizontal",

            "x1":
                float(lo),

            "y1":
                float(y1 - half),

            "x2":
                float(hi),

            "y2":
                float(y1 + half),

            "centerline_x1":
                float(lo),

            "centerline_y1":
                float(y1),

            "centerline_x2":
                float(hi),

            "centerline_y2":
                float(y1),

            "centerline_length":
                float(hi - lo),

            "thickness":
                float(thickness),

            "area":
                float(
                    (hi - lo)
                    *
                    thickness
                ),
        }


    # --------------------------------------------------------
    # VERTICAL WALL
    # --------------------------------------------------------

    elif abs(x2 - x1) <= eps:

        lo = min(y1, y2)
        hi = max(y1, y2)

        rect = {
            "kind":
                line["kind"],

            "orientation":
                "vertical",

            "x1":
                float(x1 - half),

            "y1":
                float(lo),

            "x2":
                float(x1 + half),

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
                float(hi - lo),

            "thickness":
                float(thickness),

            "area":
                float(
                    (hi - lo)
                    *
                    thickness
                ),
        }


    else:

        raise ValueError(
            "Wall line is not orthogonal."
        )


    # --------------------------------------------------------
    # PRESERVE INTERNAL ROOM PAIR
    # --------------------------------------------------------

    if line["kind"] == "internal":

        rect["owner_a"] = int(
            line["owner_a"]
        )

        rect["owner_b"] = int(
            line["owner_b"]
        )


    return rect


# ============================================================
# CONSTRUCT THICK WALL RECTANGLES
# ============================================================

def construct_wall_thickness_v1(
    wall_geometry,
    exterior_thickness=0.0050,
    internal_thickness=0.0025,
):

    exterior_thickness = float(
        exterior_thickness
    )

    internal_thickness = float(
        internal_thickness
    )


    if exterior_thickness <= 0:
        raise ValueError(
            "Exterior thickness must be positive."
        )

    if internal_thickness <= 0:
        raise ValueError(
            "Internal thickness must be positive."
        )


    exterior_rectangles = []

    internal_rectangles = []


    # --------------------------------------------------------
    # EXTERIOR
    # --------------------------------------------------------

    for line in wall_geometry[
        "exterior_lines"
    ]:

        rectangle = (
            _line_to_wall_rectangle(
                line,
                exterior_thickness,
            )
        )

        exterior_rectangles.append(
            rectangle
        )


    # --------------------------------------------------------
    # INTERNAL
    # --------------------------------------------------------

    for line in wall_geometry[
        "internal_lines"
    ]:

        rectangle = (
            _line_to_wall_rectangle(
                line,
                internal_thickness,
            )
        )

        internal_rectangles.append(
            rectangle
        )


    all_rectangles = (
        exterior_rectangles
        +
        internal_rectangles
    )


    # --------------------------------------------------------
    # BASIC AREA SUM
    #
    # This is the raw rectangle area sum.
    # Overlap at corners/T-junctions is intentionally NOT
    # subtracted here.
    # --------------------------------------------------------

    exterior_raw_area = sum(
        rectangle["area"]
        for rectangle
        in exterior_rectangles
    )

    internal_raw_area = sum(
        rectangle["area"]
        for rectangle
        in internal_rectangles
    )


    return {
        "exterior_thickness":
            exterior_thickness,

        "internal_thickness":
            internal_thickness,

        "exterior_rectangles":
            exterior_rectangles,

        "internal_rectangles":
            internal_rectangles,

        "all_rectangles":
            all_rectangles,

        "exterior_rectangle_count":
            len(
                exterior_rectangles
            ),

        "internal_rectangle_count":
            len(
                internal_rectangles
            ),

        "total_rectangle_count":
            len(
                all_rectangles
            ),

        "exterior_raw_area":
            float(
                exterior_raw_area
            ),

        "internal_raw_area":
            float(
                internal_raw_area
            ),

        "total_raw_area":
            float(
                exterior_raw_area
                +
                internal_raw_area
            ),
    }
