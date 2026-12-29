
import math

from utils.vastu_knowledge_base_v1 import (
    get_direction_label,
)


MAPPER_VERSION = "1.0"

EPSILON = 1e-7


# ---------------------------------------------------------
# Direction matrices
#
# Rows: top to bottom
# Columns: left to right
# Front of the plot is always at the bottom.
# ---------------------------------------------------------

DIRECTION_MATRICES = {

    "south": (
        ("NW", "N", "NE"),
        ("W",  "C", "E"),
        ("SW", "S", "SE"),
    ),

    "east": (
        ("SW", "W", "NW"),
        ("S",  "C", "N"),
        ("SE", "E", "NE"),
    ),

    "north": (
        ("SE", "S", "SW"),
        ("E",  "C", "W"),
        ("NE", "N", "NW"),
    ),

    "west": (
        ("NE", "E", "SE"),
        ("N",  "C", "S"),
        ("NW", "W", "SW"),
    ),

}


OUTDOOR_ROOM_TYPES = {
    "Garden",
    "Parking",
}


# ---------------------------------------------------------
# Validate plot orientation
# ---------------------------------------------------------

def normalize_plot_facing(plot_facing):

    if not isinstance(plot_facing, str):

        raise ValueError(
            "Plot facing must be explicitly specified."
        )

    facing = plot_facing.strip().lower()

    if facing not in DIRECTION_MATRICES:

        raise ValueError(
            f"Unsupported plot facing: {plot_facing}"
        )

    return facing


# ---------------------------------------------------------
# Validate numeric values
# ---------------------------------------------------------

def validate_number(value, field_name):

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
    ):

        raise ValueError(
            f"{field_name} must be numeric."
        )

    value = float(value)

    if not math.isfinite(value):

        raise ValueError(
            f"{field_name} must be finite."
        )

    return value


# ---------------------------------------------------------
# Validate rectangular geometry
# ---------------------------------------------------------

def validate_rectangle(rectangle):

    if not isinstance(rectangle, dict):

        raise ValueError(
            "Rectangle must be a dictionary."
        )

    required_fields = [
        "x",
        "y",
        "width",
        "length",
    ]

    result = {}

    for field in required_fields:

        if field not in rectangle:

            raise ValueError(
                f"Missing geometry field: {field}"
            )

        result[field] = validate_number(
            rectangle[field],
            field,
        )

    if (
        result["width"] <= 0
        or result["length"] <= 0
    ):

        raise ValueError(
            "Rectangle dimensions must be positive."
        )

    return result


# ---------------------------------------------------------
# Retrieve direction matrix
# ---------------------------------------------------------

def get_direction_matrix(plot_facing):

    facing = normalize_plot_facing(
        plot_facing
    )

    return [
        list(row)
        for row in DIRECTION_MATRICES[facing]
    ]


# ---------------------------------------------------------
# Compass orientation
# ---------------------------------------------------------

def get_compass_orientation(plot_facing):

    matrix = get_direction_matrix(
        plot_facing
    )

    return {

        "top": matrix[0][1],

        "right": matrix[1][2],

        "bottom": matrix[2][1],

        "left": matrix[1][0],

    }


# ---------------------------------------------------------
# Calculate room centre
# ---------------------------------------------------------

def calculate_rectangle_center(rectangle):

    rect = validate_rectangle(
        rectangle
    )

    return {

        "x": (
            rect["x"]
            + rect["width"] / 2
        ),

        "y": (
            rect["y"]
            + rect["length"] / 2
        ),

    }


# ---------------------------------------------------------
# Check rectangle containment
# ---------------------------------------------------------

def rectangle_is_inside(
    rectangle,
    reference,
):

    rect = validate_rectangle(
        rectangle
    )

    ref = validate_rectangle(
        reference
    )

    return (

        rect["x"] >= ref["x"] - EPSILON

        and rect["y"] >= ref["y"] - EPSILON

        and (
            rect["x"] + rect["width"]
            <= ref["x"] + ref["width"] + EPSILON
        )

        and (
            rect["y"] + rect["length"]
            <= ref["y"] + ref["length"] + EPSILON
        )

    )


# ---------------------------------------------------------
# Normalize a point within a reference rectangle
# ---------------------------------------------------------

def normalize_point(
    x,
    y,
    reference,
):

    ref = validate_rectangle(
        reference
    )

    x = validate_number(x, "x")
    y = validate_number(y, "y")

    u = (
        x - ref["x"]
    ) / ref["width"]

    v = (
        y - ref["y"]
    ) / ref["length"]

    if (
        u < -EPSILON
        or u > 1 + EPSILON
        or v < -EPSILON
        or v > 1 + EPSILON
    ):

        raise ValueError(
            "Point lies outside the reference boundary."
        )

    return {

        "u": max(0.0, min(1.0, u)),

        "v": max(0.0, min(1.0, v)),

    }


# ---------------------------------------------------------
# Determine grid index
# ---------------------------------------------------------

def get_grid_index(value):

    value = validate_number(
        value,
        "normalized_coordinate",
    )

    if not 0 <= value <= 1:

        raise ValueError(
            "Normalized coordinate must be between 0 and 1."
        )

    return min(
        2,
        int(value * 3),
    )


# ---------------------------------------------------------
# Classify normalized point
# ---------------------------------------------------------

def classify_normalized_point(
    u,
    v,
    plot_facing,
):

    facing = normalize_plot_facing(
        plot_facing
    )

    column = get_grid_index(u)

    row = get_grid_index(v)

    direction = DIRECTION_MATRICES[
        facing
    ][row][column]

    return {

        "direction": direction,

        "direction_label": get_direction_label(
            direction
        ),

        "grid_row": row,

        "grid_column": column,

        "normalized_x": u,

        "normalized_y": v,

        "plot_facing": facing,

    }


# ---------------------------------------------------------
# Classify absolute point
# ---------------------------------------------------------

def classify_point(
    x,
    y,
    reference,
    plot_facing,
):

    normalized = normalize_point(
        x,
        y,
        reference,
    )

    return classify_normalized_point(
        normalized["u"],
        normalized["v"],
        plot_facing,
    )


# ---------------------------------------------------------
# Generate nine directional zone rectangles
# ---------------------------------------------------------

def build_direction_zones(
    reference,
    plot_facing,
):

    ref = validate_rectangle(
        reference
    )

    matrix = get_direction_matrix(
        plot_facing
    )

    zone_width = ref["width"] / 3

    zone_length = ref["length"] / 3

    zones = []

    for row in range(3):

        for column in range(3):

            direction = matrix[row][column]

            zones.append({

                "direction": direction,

                "direction_label": (
                    get_direction_label(direction)
                ),

                "grid_row": row,

                "grid_column": column,

                "x": (
                    ref["x"]
                    + column * zone_width
                ),

                "y": (
                    ref["y"]
                    + row * zone_length
                ),

                "width": zone_width,

                "length": zone_length,

            })

    return zones


# ---------------------------------------------------------
# Calculate rectangle intersection area
# ---------------------------------------------------------

def calculate_intersection_area(
    rectangle_a,
    rectangle_b,
):

    a = validate_rectangle(
        rectangle_a
    )

    b = validate_rectangle(
        rectangle_b
    )

    overlap_width = max(

        0.0,

        min(
            a["x"] + a["width"],
            b["x"] + b["width"],
        )

        - max(a["x"], b["x"]),

    )

    overlap_length = max(

        0.0,

        min(
            a["y"] + a["length"],
            b["y"] + b["length"],
        )

        - max(a["y"], b["y"]),

    )

    return (
        overlap_width * overlap_length
    )


# ---------------------------------------------------------
# Calculate room coverage across all zones
# ---------------------------------------------------------

def calculate_direction_coverage(
    rectangle,
    reference,
    plot_facing,
):

    rect = validate_rectangle(
        rectangle
    )

    ref = validate_rectangle(
        reference
    )

    if not rectangle_is_inside(
        rect,
        ref,
    ):

        raise ValueError(
            "Room extends outside its reference boundary."
        )

    room_area = (
        rect["width"]
        * rect["length"]
    )

    zones = build_direction_zones(
        ref,
        plot_facing,
    )

    coverage = {}

    for zone in zones:

        overlap = calculate_intersection_area(
            rect,
            zone,
        )

        percentage = (
            overlap / room_area
        ) * 100

        coverage[zone["direction"]] = round(
            percentage,
            6,
        )

    return coverage


# ---------------------------------------------------------
# Map an individual room
# ---------------------------------------------------------

def map_room_direction(
    room,
    reference,
    plot_facing,
    reference_type="building_footprint",
):

    if "geometry_inches" not in room:

        raise ValueError(
            "Room is missing geometry_inches."
        )

    rectangle = validate_rectangle(
        room["geometry_inches"]
    )

    reference = validate_rectangle(
        reference
    )

    if not rectangle_is_inside(
        rectangle,
        reference,
    ):

        raise ValueError(
            f"Room {room.get('room_id')} "
            "extends outside its reference boundary."
        )

    center = calculate_rectangle_center(
        rectangle
    )

    classification = classify_point(
        center["x"],
        center["y"],
        reference,
        plot_facing,
    )

    coverage = calculate_direction_coverage(
        rectangle,
        reference,
        plot_facing,
    )

    maximum_coverage = max(
        coverage.values()
    )

    dominant_directions = [

        direction

        for direction, percentage
        in coverage.items()

        if math.isclose(
            percentage,
            maximum_coverage,
            abs_tol=1e-6,
        )

    ]

    # Prefer the centre direction if there is
    # a tie between multiple dominant zones.

    center_direction = (
        classification["direction"]
    )

    dominant_direction = (

        center_direction

        if center_direction in dominant_directions

        else sorted(dominant_directions)[0]

    )

    return {

        "room_id": room.get("room_id"),

        "room_type": room.get("room_type"),

        "reference_type": reference_type,

        "center_inches": center,

        "center_direction": center_direction,

        "center_direction_label": (
            classification["direction_label"]
        ),

        "dominant_direction": dominant_direction,

        "dominant_directions": dominant_directions,

        "dominant_coverage_percentage": round(
            maximum_coverage,
            4,
        ),

        "direction_coverage": coverage,

        "grid_row": classification["grid_row"],

        "grid_column": classification["grid_column"],

        "normalized_center": {

            "x": round(
                classification["normalized_x"],
                6,
            ),

            "y": round(
                classification["normalized_y"],
                6,
            ),

        },

        "plot_facing": (
            classification["plot_facing"]
        ),

        "mapping_method": "3x3_directional_zoning",

    }


# ---------------------------------------------------------
# Map all rooms
# ---------------------------------------------------------

def map_all_room_directions(
    rooms,
    plot_reference,
    building_reference,
    plot_facing,
):

    facing = normalize_plot_facing(
        plot_facing
    )

    plot = validate_rectangle(
        plot_reference
    )

    building = validate_rectangle(
        building_reference
    )

    if not rectangle_is_inside(
        building,
        plot,
    ):

        raise ValueError(
            "Building footprint extends outside the plot."
        )

    results = []

    seen_room_ids = set()

    for room in rooms:

        room_id = room.get("room_id")

        if (
            not isinstance(room_id, str)
            or not room_id.strip()
        ):

            raise ValueError(
                "Every room must have a valid room ID."
            )

        if room_id in seen_room_ids:

            raise ValueError(
                f"Duplicate room ID: {room_id}"
            )

        seen_room_ids.add(room_id)

        is_outdoor = (

            room.get("is_outdoor_space", False)

            or room.get("room_type")
            in OUTDOOR_ROOM_TYPES

        )

        reference = (
            plot if is_outdoor else building
        )

        reference_type = (

            "plot_boundary"

            if is_outdoor

            else "building_footprint"

        )

        result = map_room_direction(
            room,
            reference,
            facing,
            reference_type,
        )

        results.append(result)

    return {

        "version": MAPPER_VERSION,

        "success": True,

        "plot_facing": facing,

        "compass": get_compass_orientation(
            facing
        ),

        "room_count": len(results),

        "rooms": results,

        "plot_zones": build_direction_zones(
            plot,
            facing,
        ),

        "building_zones": build_direction_zones(
            building,
            facing,
        ),

        "mapping_method": "3x3_directional_zoning",

        "engineering_verified": False,

    }
