
"""
Architectural Specification V2
==============================

Defines and validates structured architectural requirements
for dynamic single-storey residential floor plan generation.

Maintains compatibility with HouseTune V2.1.
"""

from copy import deepcopy
import math


# ============================================================
# 1. MODEL ROOM TYPES
# ============================================================

MODEL_ROOM_TYPES = [
    "LivingRoom",
    "MasterRoom",
    "Kitchen",
    "Bathroom",
    "CommonRoom",
    "Balcony",
    "DiningRoom",
    "Storage",
]


MODEL_ROOM_TYPE_TO_INDEX = {
    room_type: index
    for index, room_type in enumerate(MODEL_ROOM_TYPES)
}


# ============================================================
# 2. MODEL CONFIGURATION
# ============================================================

MAX_MODEL_ROOMS = 12

VECTOR_DIM = 14

TRAINING_MIN_ROOMS = 4

TRAINING_MAX_ROOMS = 8


# ============================================================
# 3. GROUND-FLOOR RESTRICTIONS
# ============================================================

RESTRICTED_GROUND_FLOOR_TYPES = {
    "Balcony",
}


SUPPORTED_LEARNED_ROOM_TYPES = [
    room_type
    for room_type in MODEL_ROOM_TYPES
    if room_type not in RESTRICTED_GROUND_FLOOR_TYPES
]


# ============================================================
# 4. ARCHITECTURAL-ONLY SPACES
# ============================================================

ARCHITECTURAL_ROOM_TYPES = [
    "PoojaRoom",
    "Parking",
    "Garden",
]


# ============================================================
# 5. ALL SUPPORTED GROUND-FLOOR SPACES
# ============================================================

SUPPORTED_ROOM_TYPES = (
    SUPPORTED_LEARNED_ROOM_TYPES
    + ARCHITECTURAL_ROOM_TYPES
)


# ============================================================
# 6. SUPPORTED ROOM SIZES AND UNITS
# ============================================================

SUPPORTED_ROOM_SIZES = {
    "small",
    "medium",
    "large",
}


SUPPORTED_UNITS = {
    "ft",
    "m",
}


# ============================================================
# 7. PLOT AND BUILDING CONSTANTS
# ============================================================

SUPPORTED_FACING_DIRECTIONS = {
    "north",
    "south",
    "east",
    "west",
}

SUPPORTED_FLOOR_LEVELS = {0}

MAX_BUILDING_FLOORS = 1

UNIT_TO_FEET = {
    "ft": 1.0,
    "m": 3.280839895,
}


# Geographic direction -> layout direction

FACING_DIRECTION_MAP = {
    "north": {
        "north": "front",
        "south": "rear",
        "east": "left",
        "west": "right",
    },

    "south": {
        "south": "front",
        "north": "rear",
        "east": "right",
        "west": "left",
    },

    "east": {
        "east": "front",
        "west": "rear",
        "north": "right",
        "south": "left",
    },

    "west": {
        "west": "front",
        "east": "rear",
        "north": "left",
        "south": "right",
    },
}


# ============================================================
# 8. UNIT CONVERSION
# ============================================================

def convert_to_feet(value, unit):

    unit = str(unit).strip().lower()

    if unit not in UNIT_TO_FEET:
        raise ValueError(
            f"Unsupported measurement unit: {unit}"
        )

    if isinstance(value, bool):
        raise ValueError("Invalid measurement value.")

    value = float(value)

    if not math.isfinite(value) or value <= 0:
        raise ValueError(
            "Measurement must be finite and positive."
        )

    return value * UNIT_TO_FEET[unit]


# ============================================================
# 9. PLOT NORMALIZATION
# ============================================================

def normalize_plot_spec(plot):

    if not isinstance(plot, dict):
        raise ValueError(
            "Plot specification must be a dictionary."
        )

    required_fields = {
        "width",
        "length",
        "unit",
    }

    missing_fields = required_fields - plot.keys()

    if missing_fields:
        raise ValueError(
            f"Missing plot fields: {sorted(missing_fields)}"
        )

    unit = str(plot["unit"]).strip().lower()

    width_ft = convert_to_feet(
        plot["width"], unit
    )

    length_ft = convert_to_feet(
        plot["length"], unit
    )

    facing = plot.get("facing")

    if facing is not None:

        facing = str(facing).strip().lower()

        if facing not in SUPPORTED_FACING_DIRECTIONS:
            raise ValueError(
                f"Unsupported facing direction: {facing}"
            )

    return {
        "width": width_ft,
        "length": length_ft,
        "unit": "ft",
        "facing": facing,
        "area_sqft": width_ft * length_ft,
        "aspect_ratio": width_ft / length_ft,

        "original_dimensions": {
            "width": float(plot["width"]),
            "length": float(plot["length"]),
            "unit": unit,
        },
    }


# ============================================================
# 10. BUILDING NORMALIZATION
# ============================================================

def normalize_building_spec(building=None):

    if building is None:
        building = {}

    if not isinstance(building, dict):
        raise ValueError(
            "Building specification must be a dictionary."
        )

    total_floors = building.get("total_floors", 1)

    floor_level = building.get("floor_level", 0)

    if type(total_floors) is not int:
        raise ValueError(
            "Total floors must be an integer."
        )

    if type(floor_level) is not int:
        raise ValueError(
            "Floor level must be an integer."
        )

    if total_floors != MAX_BUILDING_FLOORS:
        raise ValueError(
            "Currently, only single-storey houses "
            "are supported."
        )

    if floor_level not in SUPPORTED_FLOOR_LEVELS:
        raise ValueError(
            "Currently, only ground-floor generation "
            "is supported."
        )

    return {
        "total_floors": total_floors,
        "floor_level": floor_level,
    }


# ============================================================
# 11. DIRECTION CONVERSION
# ============================================================

def geographic_to_layout_direction(direction, facing):

    direction = str(direction).strip().lower()

    if direction not in SUPPORTED_FACING_DIRECTIONS:
        raise ValueError(
            f"Unsupported geographic direction: {direction}"
        )

    if facing is None:
        raise ValueError(
            "House facing is required to resolve "
            "geographic directions."
        )

    facing = str(facing).strip().lower()

    if facing not in FACING_DIRECTION_MAP:
        raise ValueError(
            f"Unsupported facing direction: {facing}"
        )

    return FACING_DIRECTION_MAP[facing][direction]


# ============================================================
# 12. ROOM PROPERTY CONSTANTS
# ============================================================

SUPPORTED_DIMENSION_MODES = {
    "exact",
    "minimum",
    "maximum",
    "preferred",
}


OUTDOOR_SPACE_TYPES = {
    "Garden",
    "Parking",
}


ATTACHABLE_ROOM_TYPES = {
    "Bathroom",
    "Garden",
}


ALLOWED_ATTACHMENT_TARGETS = {
    "Bathroom": {
        "MasterRoom",
        "CommonRoom",
    },

    "Garden": {
        "MasterRoom",
        "CommonRoom",
        "LivingRoom",
        "DiningRoom",
        "Kitchen",
    },
}


# ============================================================
# 13. ROOM DIMENSION NORMALIZATION
# ============================================================

def normalize_room_dimensions(dimensions, default_unit="ft"):

    if dimensions is None:
        return None

    if not isinstance(dimensions, dict):
        raise ValueError(
            "Room dimensions must be a dictionary."
        )

    width = dimensions.get("width")
    length = dimensions.get("length")

    if width is None and length is None:
        raise ValueError(
            "At least one room dimension is required."
        )

    unit = dimensions.get("unit", default_unit)
    unit = str(unit).strip().lower()

    if unit not in SUPPORTED_UNITS:
        raise ValueError(
            f"Unsupported dimension unit: {unit}"
        )

    mode = dimensions.get("mode", "exact")
    mode = str(mode).strip().lower()

    if mode not in SUPPORTED_DIMENSION_MODES:
        raise ValueError(
            f"Unsupported dimension mode: {mode}"
        )

    width_ft = (
        convert_to_feet(width, unit)
        if width is not None
        else None
    )

    length_ft = (
        convert_to_feet(length, unit)
        if length is not None
        else None
    )

    area = None

    if width_ft is not None and length_ft is not None:
        area = width_ft * length_ft

    constraint_priority = normalize_constraint_priority(
        dimensions,
        default_priority=DEFAULT_DIMENSION_PRIORITIES[mode],
    )

    return {
        "width": width_ft,
        "length": length_ft,
        "unit": "ft",
        "mode": mode,
        "area_sqft": area,
        **constraint_priority,
    }



# ============================================================
# 14. ROOM AREA NORMALIZATION
# ============================================================

def normalize_room_area(area):

    if area is None:
        return None

    if not isinstance(area, dict):
        raise ValueError(
            "Room area must be a dictionary."
        )

    value = area.get("value")

    unit = str(
        area.get("unit", "sqft")
    ).strip().lower()

    mode = str(
        area.get("mode", "exact")
    ).strip().lower()

    if mode not in SUPPORTED_DIMENSION_MODES:
        raise ValueError(
            f"Unsupported area mode: {mode}"
        )

    area_unit_factors = {
        "sqft": 1.0,
        "sqm": UNIT_TO_FEET["m"] ** 2,
    }

    if unit not in area_unit_factors:
        raise ValueError(
            f"Unsupported area unit: {unit}"
        )

    if value is None or isinstance(value, bool):
        raise ValueError("Invalid room area.")

    value = float(value)

    if not math.isfinite(value) or value <= 0:
        raise ValueError(
            "Room area must be finite and positive."
        )

    constraint_priority = normalize_constraint_priority(
        area,
        default_priority=DEFAULT_DIMENSION_PRIORITIES[mode],
    )

    return {
        "value": value * area_unit_factors[unit],
        "unit": "sqft",
        "mode": mode,
        **constraint_priority,
    }



# ============================================================
# 15. INDIVIDUAL ROOM NORMALIZATION
# ============================================================

def normalize_room_spec(room, default_unit="ft"):

    if not isinstance(room, dict):
        raise ValueError(
            "Room specification must be a dictionary."
        )

    room_id = room.get("id")

    if not isinstance(room_id, str) or not room_id.strip():
        raise ValueError(
            "Every room must have a valid ID."
        )

    room_id = room_id.strip()

    room_type = room.get("type")

    if room_type in RESTRICTED_GROUND_FLOOR_TYPES:
        raise ValueError(
            f"{room_type} is not supported in "
            "ground-floor generation."
        )

    if room_type not in SUPPORTED_ROOM_TYPES:
        raise ValueError(
            f"Unsupported room type: {room_type}"
        )

    size = room.get("size")

    if size is not None:

        size = str(size).strip().lower()

        if size not in SUPPORTED_ROOM_SIZES:
            raise ValueError(
                f"Unsupported room size: {size}"
            )

    dimensions = normalize_room_dimensions(
        room.get("dimensions"),
        default_unit,
    )

    area = normalize_room_area(
        room.get("area")
    )

    attached_to = room.get("attached_to")

    if attached_to is not None:

        if not isinstance(attached_to, str):
            raise ValueError(
                "Attachment target must be a room ID."
            )

        attached_to = attached_to.strip()

        if not attached_to:
            raise ValueError(
                "Attachment target cannot be empty."
            )

        if room_type not in ATTACHABLE_ROOM_TYPES:
            raise ValueError(
                f"{room_type} does not support "
                "direct attachment."
            )

        if attached_to == room_id:
            raise ValueError(
                "A room cannot be attached to itself."
            )

    return {
        "id": room_id,
        "type": room_type,
        "size": size,
        "dimensions": dimensions,
        "area": area,
        "attached_to": attached_to,
    }


# ============================================================
# 16. ROOM COLLECTION NORMALIZATION
# ============================================================

def normalize_rooms(rooms, default_unit="ft"):

    if not isinstance(rooms, list) or not rooms:
        raise ValueError(
            "Rooms must be a non-empty list."
        )

    normalized_rooms = []

    room_lookup = {}

    for room in rooms:

        normalized = normalize_room_spec(
            room,
            default_unit,
        )

        room_id = normalized["id"]

        if room_id in room_lookup:
            raise ValueError(
                f"Duplicate room ID: {room_id}"
            )

        room_lookup[room_id] = normalized

        normalized_rooms.append(normalized)

    # Validate attachment references

    for room in normalized_rooms:

        target_id = room["attached_to"]

        if target_id is None:
            continue

        if target_id not in room_lookup:
            raise ValueError(
                f"Room {room['id']} references "
                f"unknown room {target_id}."
            )

        target_room = room_lookup[target_id]

        allowed_targets = ALLOWED_ATTACHMENT_TARGETS[
            room["type"]
        ]

        if target_room["type"] not in allowed_targets:
            raise ValueError(
                f"{room['type']} cannot be attached to "
                f"{target_room['type']}."
            )

    return normalized_rooms


# ============================================================
# 17. SPATIAL RELATIONSHIP CONSTANTS
# ============================================================

DIRECTIONAL_RELATIONSHIP_TYPES = {
    "left_of",
    "right_of",
    "behind",
    "in_front_of",
}

CONNECTIVITY_RELATIONSHIP_TYPES = {
    "near",
    "adjacent_to",
    "connected",
    "access",
    "far_from",
}

LOCATION_RELATIONSHIP_TYPES = {
    "located_in",
    "central",
}

GROUP_RELATIONSHIP_TYPES = {
    "between",
    "ordered_sequence",
}

BINARY_RELATIONSHIP_TYPES = (
    DIRECTIONAL_RELATIONSHIP_TYPES
    | CONNECTIVITY_RELATIONSHIP_TYPES
)

SUPPORTED_RELATIONSHIP_TYPES = (
    BINARY_RELATIONSHIP_TYPES
    | LOCATION_RELATIONSHIP_TYPES
    | GROUP_RELATIONSHIP_TYPES
)


SUPPORTED_LAYOUT_LOCATIONS = {
    "front",
    "rear",
    "left",
    "right",
    "center",
    "front_left",
    "front_right",
    "rear_left",
    "rear_right",
}


SUPPORTED_GEOGRAPHIC_LOCATIONS = {
    "north",
    "south",
    "east",
    "west",
    "northeast",
    "northwest",
    "southeast",
    "southwest",
}


SUPPORTED_SEQUENCE_DIRECTIONS = {
    "left_to_right",
    "right_to_left",
    "front_to_rear",
    "rear_to_front",
}


# ============================================================
# 18. LOCATION NORMALIZATION
# ============================================================

GEOGRAPHIC_CORNER_COMPONENTS = {
    "northeast": ("north", "east"),
    "northwest": ("north", "west"),
    "southeast": ("south", "east"),
    "southwest": ("south", "west"),
}


def normalize_location(location, facing=None):

    if not isinstance(location, str):
        raise ValueError(
            "Location must be a string."
        )

    location = (
        location.strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
    )

    aliases = {
        "back": "rear",
        "centre": "center",
        "north_east": "northeast",
        "north_west": "northwest",
        "south_east": "southeast",
        "south_west": "southwest",
        "back_left": "rear_left",
        "back_right": "rear_right",
    }

    location = aliases.get(location, location)

    # Already a layout-relative location

    if location in SUPPORTED_LAYOUT_LOCATIONS:
        return location

    # Cardinal geographic direction

    if location in SUPPORTED_FACING_DIRECTIONS:

        return geographic_to_layout_direction(
            location,
            facing,
        )

    # Geographic corner direction

    if location in GEOGRAPHIC_CORNER_COMPONENTS:

        directions = GEOGRAPHIC_CORNER_COMPONENTS[
            location
        ]

        components = [
            geographic_to_layout_direction(
                direction,
                facing,
            )
            for direction in directions
        ]

        vertical = next(
            value for value in components
            if value in {"front", "rear"}
        )

        horizontal = next(
            value for value in components
            if value in {"left", "right"}
        )

        return f"{vertical}_{horizontal}"

    raise ValueError(
        f"Unsupported location: {location}"
    )


# ============================================================
# 19. ROOM REFERENCE VALIDATION
# ============================================================

def validate_room_reference(room_id, room_lookup):

    if not isinstance(room_id, str):
        raise ValueError(
            "Room reference must be a string."
        )

    room_id = room_id.strip()

    if room_id not in room_lookup:
        raise ValueError(
            f"Unknown room reference: {room_id}"
        )

    return room_id


# ============================================================
# 20. INDIVIDUAL RELATIONSHIP NORMALIZATION
# ============================================================

def normalize_relationship(
    relationship,
    room_lookup,
    facing=None,
    default_unit="ft",
):

    if not isinstance(relationship, dict):
        raise ValueError(
            "Relationship must be a dictionary."
        )

    relation_type = str(
        relationship.get("type", "")
    ).strip().lower()

    if relation_type not in SUPPORTED_RELATIONSHIP_TYPES:
        raise ValueError(
            f"Unsupported relationship: {relation_type}"
        )

    result = {
        "type": relation_type,
    }

    # --------------------------------------------------------
    # A. BINARY RELATIONSHIPS
    # --------------------------------------------------------

    if relation_type in BINARY_RELATIONSHIP_TYPES:

        source = validate_room_reference(
            relationship.get("source"),
            room_lookup,
        )

        target = validate_room_reference(
            relationship.get("target"),
            room_lookup,
        )

        if source == target:
            raise ValueError(
                "A room cannot have a spatial "
                "relationship with itself."
            )

        result["source"] = source
        result["target"] = target

        # Optional distance constraint

                # Optional distance constraint

        distance = relationship.get("distance")

        if distance is not None:

            if relation_type not in {"near", "far_from"}:
                raise ValueError(
                    "Distance is supported only for "
                    "near and far_from relationships."
                )

            unit = relationship.get(
                "unit",
                default_unit,
            )

            # Proximity distances may be zero, unlike
            # physical room and plot dimensions.

            if (
                isinstance(distance, (int, float))
                and not isinstance(distance, bool)
                and distance == 0
            ):

                # Validate the measurement unit.
                convert_to_feet(1.0, unit)

                result["distance_ft"] = 0.0

            else:

                result["distance_ft"] = convert_to_feet(
                    distance,
                    unit,
                )

   
    # --------------------------------------------------------
    # B. LOCATION RELATIONSHIPS
    # --------------------------------------------------------

    elif relation_type in LOCATION_RELATIONSHIP_TYPES:

        source = validate_room_reference(
            relationship.get("source"),
            room_lookup,
        )

        result["source"] = source

        if relation_type == "central":

            result["location"] = "center"

        else:

            result["location"] = normalize_location(
                relationship.get("location"),
                facing,
            )

    # --------------------------------------------------------
    # C. BETWEEN RELATIONSHIP
    # --------------------------------------------------------

    elif relation_type == "between":

        source = validate_room_reference(
            relationship.get("source"),
            room_lookup,
        )

        targets = relationship.get("targets")

        if not isinstance(targets, list) or len(targets) != 2:
            raise ValueError(
                "Between requires exactly two targets."
            )

        targets = [
            validate_room_reference(
                target,
                room_lookup,
            )
            for target in targets
        ]

        if len(set([source] + targets)) != 3:
            raise ValueError(
                "Between requires three distinct rooms."
            )

        axis = str(
            relationship.get("axis", "either")
        ).strip().lower()

        if axis not in {
            "horizontal",
            "vertical",
            "either",
        }:
            raise ValueError(
                f"Unsupported between axis: {axis}"
            )

        result["source"] = source
        result["targets"] = targets
        result["axis"] = axis

    # --------------------------------------------------------
    # D. ORDERED SEQUENCE
    # --------------------------------------------------------

    elif relation_type == "ordered_sequence":

        rooms = relationship.get("rooms")

        if not isinstance(rooms, list) or len(rooms) < 2:
            raise ValueError(
                "Ordered sequence requires "
                "at least two rooms."
            )

        rooms = [
            validate_room_reference(
                room_id,
                room_lookup,
            )
            for room_id in rooms
        ]

        if len(set(rooms)) != len(rooms):
            raise ValueError(
                "Ordered sequence contains "
                "duplicate room references."
            )

        direction = str(
            relationship.get("direction", "")
        ).strip().lower()

        if direction not in SUPPORTED_SEQUENCE_DIRECTIONS:
            raise ValueError(
                f"Unsupported sequence direction: "
                f"{direction}"
            )

        result["rooms"] = rooms
        result["direction"] = direction

        location = relationship.get("location")

        if location is not None:

            result["location"] = normalize_location(
                location,
                facing,
            )

    constraint_priority = normalize_constraint_priority(
        relationship,
        default_priority=DEFAULT_RELATIONSHIP_PRIORITIES[
            relation_type
        ],
    )

    result.update(constraint_priority)

    return result

# ============================================================
# 21. RELATIONSHIP COLLECTION NORMALIZATION
# ============================================================

def normalize_relationships(
    relationships,
    rooms,
    facing=None,
    default_unit="ft",
):

    if relationships is None:
        return []

    if not isinstance(relationships, list):
        raise ValueError(
            "Relationships must be a list."
        )

    room_lookup = {
        room["id"]: room
        for room in rooms
    }

    normalized_relationships = []

    for relationship in relationships:

        normalized = normalize_relationship(
            relationship,
            room_lookup,
            facing,
            default_unit,
        )

        if normalized not in normalized_relationships:

            normalized_relationships.append(
                normalized
            )

    return normalized_relationships


# ============================================================
# 22. CONSTRAINT PRIORITY CONSTANTS
# ============================================================

SUPPORTED_CONSTRAINT_PRIORITIES = {
    "hard",
    "soft",
}

MIN_CONSTRAINT_WEIGHT = 1

MAX_CONSTRAINT_WEIGHT = 10

DEFAULT_SOFT_CONSTRAINT_WEIGHT = 5


DEFAULT_RELATIONSHIP_PRIORITIES = {
    "left_of": "hard",
    "right_of": "hard",
    "behind": "hard",
    "in_front_of": "hard",

    "near": "soft",
    "far_from": "soft",

    "adjacent_to": "hard",
    "connected": "hard",
    "access": "hard",

    "located_in": "hard",
    "central": "soft",

    "between": "hard",
    "ordered_sequence": "hard",
}


DEFAULT_DIMENSION_PRIORITIES = {
    "exact": "hard",
    "minimum": "hard",
    "maximum": "hard",
    "preferred": "soft",
}


# ============================================================
# 23. CONSTRAINT PRIORITY NORMALIZATION
# ============================================================

def normalize_constraint_priority(
    constraint,
    default_priority="hard",
):

    priority = constraint.get(
        "priority",
        default_priority,
    )

    priority = str(priority).strip().lower()

    if priority not in SUPPORTED_CONSTRAINT_PRIORITIES:
        raise ValueError(
            f"Unsupported constraint priority: {priority}"
        )

    weight = constraint.get("weight")

    # Hard constraints do not use weights

    if priority == "hard":

        if weight is not None:
            raise ValueError(
                "Hard constraints must not have weights."
            )

        return {
            "priority": "hard",
            "weight": None,
        }

    # Soft constraints require a valid weight

    if weight is None:
        weight = DEFAULT_SOFT_CONSTRAINT_WEIGHT

    if type(weight) is not int:
        raise ValueError(
            "Constraint weight must be an integer."
        )

    if not (
        MIN_CONSTRAINT_WEIGHT
        <= weight
        <= MAX_CONSTRAINT_WEIGHT
    ):
        raise ValueError(
            "Constraint weight must be between 1 and 10."
        )

    return {
        "priority": "soft",
        "weight": weight,
    }


# ============================================================
# 24. CONSTRAINT SEPARATION
# ============================================================

def split_relationship_constraints(relationships):

    hard_constraints = []

    soft_constraints = []

    for relationship in relationships:

        priority = relationship.get("priority")

        if priority == "hard":

            hard_constraints.append(
                deepcopy(relationship)
            )

        elif priority == "soft":

            soft_constraints.append(
                deepcopy(relationship)
            )

        else:

            raise ValueError(
                "Relationship must have a valid "
                "normalized constraint priority."
            )

    return {
        "hard_constraints": hard_constraints,
        "soft_constraints": soft_constraints,
    }


# ============================================================
# 25. ROOM COUNT VALIDATION
# ============================================================

def validate_room_counts(rooms):

    warnings = []

    learned_rooms = [
        room for room in rooms
        if room["type"] in SUPPORTED_LEARNED_ROOM_TYPES
    ]

    living_rooms = [
        room for room in rooms
        if room["type"] == "LivingRoom"
    ]

    if len(living_rooms) != 1:
        raise ValueError(
            "Exactly one LivingRoom is required."
        )

    learned_count = len(learned_rooms)

    if learned_count > MAX_MODEL_ROOMS:
        raise ValueError(
            f"HouseTune supports a maximum of "
            f"{MAX_MODEL_ROOMS} learned rooms. "
            f"Requested: {learned_count}."
        )

    if not (
        TRAINING_MIN_ROOMS
        <= learned_count
        <= TRAINING_MAX_ROOMS
    ):
        warnings.append(
            f"Learned room count {learned_count} "
            f"is outside the usual training range "
            f"({TRAINING_MIN_ROOMS}-"
            f"{TRAINING_MAX_ROOMS}). "
            "Model predictions may be less reliable."
        )

    return warnings


# ============================================================
# 26. ROOM AREA BOUNDS
# ============================================================

def calculate_room_area_bounds(room, plot):

    min_width = 0.0
    min_length = 0.0

    max_width = plot["width"]
    max_length = plot["length"]

    dimensions = room.get("dimensions")

    if (
        dimensions is not None
        and dimensions["priority"] == "hard"
    ):

        mode = dimensions["mode"]

        width = dimensions["width"]
        length = dimensions["length"]

        if mode in {"exact", "minimum"}:

            if width is not None:
                min_width = width

            if length is not None:
                min_length = length

        if mode in {"exact", "maximum"}:

            if width is not None:
                max_width = min(max_width, width)

            if length is not None:
                max_length = min(max_length, length)

    if (
        min_width > max_width
        or min_length > max_length
    ):
        raise ValueError(
            f"Room {room['id']} has mandatory "
            "dimensions that cannot fit within the plot."
        )

    min_area = min_width * min_length

    max_area = max_width * max_length

    area = room.get("area")

    if (
        area is not None
        and area["priority"] == "hard"
    ):

        mode = area["mode"]
        value = area["value"]

        if mode in {"exact", "minimum"}:
            min_area = max(min_area, value)

        if mode in {"exact", "maximum"}:
            max_area = min(max_area, value)

    if min_area > max_area + 1e-6:
        raise ValueError(
            f"Room {room['id']} has conflicting "
            "dimension or area requirements."
        )

    return {
        "min_area_sqft": min_area,
        "max_area_sqft": max_area,
    }


# ============================================================
# 27. TOTAL AREA FEASIBILITY
# ============================================================

def validate_total_room_area(rooms, plot):

    total_min_area = 0.0

    room_area_bounds = {}

    for room in rooms:

        bounds = calculate_room_area_bounds(
            room,
            plot,
        )

        room_area_bounds[room["id"]] = bounds

        total_min_area += bounds["min_area_sqft"]

    plot_area = plot["area_sqft"]

    if total_min_area > plot_area + 1e-6:

        raise ValueError(
            f"Total mandatory minimum area "
            f"({total_min_area:.2f} sq.ft) exceeds "
            f"plot area ({plot_area:.2f} sq.ft)."
        )

    return {
        "total_min_area_sqft": total_min_area,
        "plot_area_sqft": plot_area,
        "remaining_area_upper_bound_sqft": max(
            0.0,
            plot_area - total_min_area,
        ),
        "room_area_bounds": room_area_bounds,
    }


# ============================================================
# 28. DIRECTIONAL GRAPH CONSTRUCTION
# ============================================================

def build_directional_graphs(rooms, relationships):

    horizontal_graph = {
        room["id"]: set()
        for room in rooms
    }

    vertical_graph = {
        room["id"]: set()
        for room in rooms
    }

    for relation in relationships:

        # Only mandatory relationships can cause
        # specification rejection.

        if relation["priority"] != "hard":
            continue

        relation_type = relation["type"]

        source = relation.get("source")
        target = relation.get("target")

        if relation_type == "left_of":
            horizontal_graph[source].add(target)

        elif relation_type == "right_of":
            horizontal_graph[target].add(source)

        elif relation_type == "behind":
            vertical_graph[source].add(target)

        elif relation_type == "in_front_of":
            vertical_graph[target].add(source)

        elif relation_type == "ordered_sequence":

            sequence = relation["rooms"]

            direction = relation["direction"]

            if direction == "left_to_right":
                graph = horizontal_graph

            elif direction == "right_to_left":
                graph = horizontal_graph
                sequence = sequence[::-1]

            elif direction == "rear_to_front":
                graph = vertical_graph

            elif direction == "front_to_rear":
                graph = vertical_graph
                sequence = sequence[::-1]

            for first, second in zip(
                sequence,
                sequence[1:],
            ):
                graph[first].add(second)

    return horizontal_graph, vertical_graph


# ============================================================
# 29. DIRECTIONAL CYCLE DETECTION
# ============================================================

def find_directional_cycle(graph):

    visited = set()

    recursion_stack = set()

    path = []

    def dfs(node):

        if node in recursion_stack:

            start = path.index(node)

            return path[start:] + [node]

        if node in visited:
            return None

        visited.add(node)

        recursion_stack.add(node)

        path.append(node)

        for neighbor in sorted(graph[node]):

            cycle = dfs(neighbor)

            if cycle is not None:
                return cycle

        path.pop()

        recursion_stack.remove(node)

        return None

    for node in graph:

        cycle = dfs(node)

        if cycle is not None:
            return cycle

    return None


def validate_directional_relationships(
    rooms,
    relationships,
):

    horizontal, vertical = build_directional_graphs(
        rooms,
        relationships,
    )

    horizontal_cycle = find_directional_cycle(
        horizontal
    )

    if horizontal_cycle is not None:

        raise ValueError(
            "Conflicting horizontal relationships: "
            + " -> ".join(horizontal_cycle)
        )

    vertical_cycle = find_directional_cycle(
        vertical
    )

    if vertical_cycle is not None:

        raise ValueError(
            "Conflicting vertical relationships: "
            + " -> ".join(vertical_cycle)
        )


# ============================================================
# 30. LOCATION COMPATIBILITY
# ============================================================

LOCATION_CELLS = {
    "front": {
        "front_left",
        "front_center",
        "front_right",
    },
    "rear": {
        "rear_left",
        "rear_center",
        "rear_right",
    },
    "left": {
        "front_left",
        "middle_left",
        "rear_left",
    },
    "right": {
        "front_right",
        "middle_right",
        "rear_right",
    },
    "center": {"center"},
    "front_left": {"front_left"},
    "front_right": {"front_right"},
    "rear_left": {"rear_left"},
    "rear_right": {"rear_right"},
}


# Normalized coordinate scale:
# 0 = beginning of plot
# 1 = first-third boundary
# 2 = second-third boundary
# 3 = end of plot

LOCATION_REGION_BOUNDS = {
    "left": (0, 1, 0, 3),
    "right": (2, 3, 0, 3),
    "rear": (0, 3, 0, 1),
    "front": (0, 3, 2, 3),

    "center": (1, 2, 1, 2),

    "rear_left": (0, 1, 0, 1),
    "rear_right": (2, 3, 0, 1),

    "front_left": (0, 1, 2, 3),
    "front_right": (2, 3, 2, 3),
}


LOCATION_CELL_BOUNDS = {
    "rear_left": (0, 1, 0, 1),
    "rear_center": (1, 2, 0, 1),
    "rear_right": (2, 3, 0, 1),

    "middle_left": (0, 1, 1, 2),
    "center": (1, 2, 1, 2),
    "middle_right": (2, 3, 1, 2),

    "front_left": (0, 1, 2, 3),
    "front_center": (1, 2, 2, 3),
    "front_right": (2, 3, 2, 3),
}


def get_location_reference_frame(room, relationship):

    relation_type = relationship["type"]

    if relation_type == "central":

        if room["type"] in OUTDOOR_SPACE_TYPES:
            return "plot"

        return "building"

    if relation_type in {
        "located_in",
        "ordered_sequence",
    }:
        return "plot"

    raise ValueError(
        f"Unsupported location relationship: "
        f"{relation_type}"
    )


def intersect_location_bounds(first, second):

    min_x = max(first[0], second[0])
    max_x = min(first[1], second[1])

    min_y = max(first[2], second[2])
    max_y = min(first[3], second[3])

    # Equality is valid because regional
    # boundaries are inclusive.

    if min_x > max_x or min_y > max_y:
        return None

    return (
        min_x,
        max_x,
        min_y,
        max_y,
    )


def get_location_cells_from_bounds(bounds):

    cells = []

    for cell_name, cell_bounds in (
        LOCATION_CELL_BOUNDS.items()
    ):

        intersection = intersect_location_bounds(
            bounds,
            cell_bounds,
        )

        if intersection is not None:

            cells.append(cell_name)

    return sorted(cells)


def validate_location_relationships(
    relationships,
    rooms,
):

    room_lookup = {
        room["id"]: room
        for room in rooms
    }

    allowed_bounds = {}

    allowed_locations = {}

    building_central_rooms = set()

    for relation in relationships:

        # Soft preferences cannot cause
        # specification rejection.

        if relation["priority"] != "hard":
            continue

        relation_type = relation["type"]

        if relation_type in {
            "located_in",
            "central",
        }:

            room_ids = [relation["source"]]

            location = relation["location"]

        elif (
            relation_type == "ordered_sequence"
            and relation.get("location") is not None
        ):

            room_ids = relation["rooms"]

            location = relation["location"]

        else:
            continue

        if location not in LOCATION_REGION_BOUNDS:

            raise ValueError(
                f"Unsupported location: {location}"
            )

        region_bounds = LOCATION_REGION_BOUNDS[
            location
        ]

        for room_id in room_ids:

            if room_id not in room_lookup:

                raise ValueError(
                    f"Unknown room reference: {room_id}"
                )

            room = room_lookup[room_id]

            reference_frame = (
                get_location_reference_frame(
                    room,
                    relation,
                )
            )

            # Indoor central placement depends on
            # the dynamic building footprint.
            #
            # It must not be intersected with
            # plot-relative requirements.

            if reference_frame == "building":

                building_central_rooms.add(room_id)

                continue

            if room_id not in allowed_bounds:

                allowed_bounds[room_id] = (
                    region_bounds
                )

                allowed_locations[room_id] = set(
                    LOCATION_CELLS[location]
                )

            else:

                intersection = (
                    intersect_location_bounds(
                        allowed_bounds[room_id],
                        region_bounds,
                    )
                )

                if intersection is None:

                    raise ValueError(
                        f"Room {room_id} has conflicting "
                        "mandatory location requirements."
                    )

                allowed_bounds[room_id] = intersection

                allowed_locations[room_id] &= (
                    LOCATION_CELLS[location]
                )

    # Preserve the existing cell-based output
    # wherever ordinary cell intersection works.
    #
    # For boundary-only intersections, recover
    # the cells touching the valid boundary.

    for room_id, bounds in allowed_bounds.items():

        if not allowed_locations[room_id]:

            allowed_locations[room_id] = set(
                get_location_cells_from_bounds(
                    bounds
                )
            )

    return {
        "allowed_locations": {
            room_id: sorted(cells)
            for room_id, cells
            in allowed_locations.items()
        },

        "allowed_plot_region_bounds": {
            room_id: {
                "min_x": bounds[0],
                "max_x": bounds[1],
                "min_y": bounds[2],
                "max_y": bounds[3],
                "coordinate_scale": 3,
                "inclusive_boundaries": True,
            }
            for room_id, bounds
            in allowed_bounds.items()
        },

        "building_central_rooms": sorted(
            building_central_rooms
        ),
    }


# ============================================================
# 31. COMPLETE ARCHITECTURAL SPECIFICATION VALIDATION
# ============================================================

def validate_architectural_spec_v2(spec):

    if not isinstance(spec, dict):
        raise ValueError(
            "Architectural specification must "
            "be a dictionary."
        )

    required_fields = {
        "plot",
        "rooms",
    }

    missing_fields = required_fields - spec.keys()

    if missing_fields:

        raise ValueError(
            f"Missing specification fields: "
            f"{sorted(missing_fields)}"
        )

    # 1. Normalize plot

    plot = normalize_plot_spec(
        spec["plot"]
    )

    # Use the user's original measurement unit
    # for room dimensions without explicit units.

    default_unit = plot[
        "original_dimensions"
    ]["unit"]

    # 2. Normalize building

    building = normalize_building_spec(
        spec.get("building")
    )

    # 3. Normalize rooms

    rooms = normalize_rooms(
        spec["rooms"],
        default_unit,
    )

    # 4. Normalize relationships

    relationships = normalize_relationships(
        spec.get("relationships"),
        rooms,
        facing=plot["facing"],
        default_unit=default_unit,
    )

    # 5. Validate room counts

    warnings = validate_room_counts(
        rooms
    )

    # 6. Preliminary physical feasibility

    area_summary = validate_total_room_area(
        rooms,
        plot,
    )

    # 7. Validate directional relationships

    validate_directional_relationships(
        rooms,
        relationships,
    )

    # 8. Validate location relationships

    # 8. Validate location relationships

    location_validation = (
        validate_location_relationships(
            relationships,
            rooms,
        )
    )

    allowed_locations = location_validation[
        "allowed_locations"
    ]

    # 9. Separate hard and soft relationships

    constraints = split_relationship_constraints(
        relationships
    )

    # 10. Preserve optional house type

    house_type = spec.get("house_type")

    return {
        "schema_version": "2.0",

        "plot": plot,

        "building": building,

        "house_type": house_type,

        "rooms": rooms,

        "relationships": relationships,

        "validation": {
            "success": True,

            "warnings": warnings,

            "area_summary": area_summary,

            "allowed_locations": allowed_locations,

            "allowed_plot_region_bounds": (
                location_validation[
                    "allowed_plot_region_bounds"
                ]
            ),

            "building_central_rooms": (
                location_validation[
                    "building_central_rooms"
                ]
            ),

            "hard_relationship_count": len(
                constraints["hard_constraints"]
            ),

            "soft_relationship_count": len(
                constraints["soft_constraints"]
            ),
        },
    }



# ============================================================
# 32. MODEL COMPATIBILITY CONSTANTS
# ============================================================

MODEL_SUPPORTED_RELATIONSHIPS = {
    "central",
    "near",
    "connected",
    "access",
}

MODEL_DEFAULT_ROOM_SIZE = "medium"

MODEL_GEOMETRY_DIM = 4

MODEL_ORIENTATION_DIM = 2

MODEL_ROOM_TYPE_DIM = len(MODEL_ROOM_TYPES)



# ============================================================
# 33. MODEL ROOM TYPE ENCODING
# ============================================================

def encode_model_room_type(room_type):

    if room_type not in MODEL_ROOM_TYPE_TO_INDEX:

        raise ValueError(
            f"{room_type} is not a trained "
            "HouseTune room type."
        )

    encoding = [0.0] * MODEL_ROOM_TYPE_DIM

    index = MODEL_ROOM_TYPE_TO_INDEX[room_type]

    encoding[index] = 1.0

    return encoding


# ============================================================
# 34. MODEL ROOM CONVERSION
# ============================================================

def convert_to_model_room(room):

    room_type = room["type"]

    if room_type not in SUPPORTED_LEARNED_ROOM_TYPES:

        raise ValueError(
            f"{room_type} is not a supported "
            "learned room for V2 generation."
        )

    model_room = {
        "id": room["id"],

        "type": room_type,

        "size": (
            room.get("size")
            or MODEL_DEFAULT_ROOM_SIZE
        ),
    }

    attached_to = room.get("attached_to")

    if attached_to is not None:

        model_room["attached_to"] = attached_to

    return model_room


# ============================================================
# 35. MODEL RELATIONSHIP CONVERSION
# ============================================================

def convert_to_model_relationship(
    relationship,
    learned_room_ids,
):

    relation_type = relationship["type"]

    if relation_type not in MODEL_SUPPORTED_RELATIONSHIPS:

        return None

    source = relationship.get("source")

    if source not in learned_room_ids:

        return None

    model_relationship = {
        "type": relation_type,
        "source": source,
    }

    if relation_type == "central":

        return model_relationship

    target = relationship.get("target")

    if target not in learned_room_ids:

        return None

    model_relationship["target"] = target

    return model_relationship


# ============================================================
# 36. MODEL AND ARCHITECTURAL SPECIFICATION SPLITTING
# ============================================================

def split_architectural_spec_v2(validated_spec):

    if not isinstance(validated_spec, dict):

        raise ValueError(
            "Specification must be a dictionary."
        )

    if (
        validated_spec.get("schema_version") != "2.0"
        or not validated_spec.get(
            "validation", {}
        ).get("success")
    ):

        raise ValueError(
            "A validated V2 specification is required."
        )

    complete_spec = deepcopy(validated_spec)

    learned_rooms = []

    architectural_spaces = []

    for room in complete_spec["rooms"]:

        if room["type"] in SUPPORTED_LEARNED_ROOM_TYPES:

            learned_rooms.append(
                deepcopy(room)
            )

        elif room["type"] in ARCHITECTURAL_ROOM_TYPES:

            architectural_spaces.append(
                deepcopy(room)
            )

        else:

            raise ValueError(
                f"Unsupported room type: {room['type']}"
            )

    learned_room_ids = {
        room["id"]
        for room in learned_rooms
    }

    model_rooms = [
        convert_to_model_room(room)
        for room in learned_rooms
    ]

    model_relationships = []

    deferred_relationships = []

    for relationship in complete_spec["relationships"]:

        converted = convert_to_model_relationship(
            relationship,
            learned_room_ids,
        )

        if converted is not None:

            if converted not in model_relationships:

                model_relationships.append(
                    converted
                )

        else:

            deferred_relationships.append(
                deepcopy(relationship)
            )

    plot = complete_spec["plot"]

    model_spec = {
        "plot": {
            "width": plot["width"],
            "length": plot["length"],
            "unit": "ft",
        },

        "house_type": complete_spec.get(
            "house_type"
        ),

        "rooms": model_rooms,

        "relationships": model_relationships,
    }

    return {
        "complete_spec": complete_spec,

        "model_spec": model_spec,

        "learned_rooms": learned_rooms,

        "architectural_spaces": architectural_spaces,

        "deferred_relationships": deferred_relationships,

        "summary": {
            "total_rooms": len(
                complete_spec["rooms"]
            ),

            "learned_room_count": len(
                learned_rooms
            ),

            "architectural_space_count": len(
                architectural_spaces
            ),

            "model_relationship_count": len(
                model_relationships
            ),

            "deferred_relationship_count": len(
                deferred_relationships
            ),
        },
    }


# ============================================================
# 37. MODEL SLOT MAPPING
# ============================================================

def build_model_slot_mapping(model_spec):

    rooms = model_spec["rooms"]

    if len(rooms) > MAX_MODEL_ROOMS:

        raise ValueError(
            "Model room capacity exceeded."
        )

    slot_to_room = {}

    room_to_slot = {}

    room_mask = [0] * MAX_MODEL_ROOMS

    for slot, room in enumerate(rooms):

        room_id = room["id"]

        if room_id in room_to_slot:

            raise ValueError(
                f"Duplicate model room ID: {room_id}"
            )

        slot_to_room[slot] = room_id

        room_to_slot[room_id] = slot

        room_mask[slot] = 1

    return {
        "slot_to_room": slot_to_room,

        "room_to_slot": room_to_slot,

        "room_mask": room_mask,

        "active_room_count": len(rooms),

        "max_rooms": MAX_MODEL_ROOMS,

        "vector_dim": VECTOR_DIM,
    }


# ============================================================
# 38. COMPLETE MODEL INPUT PREPARATION
# ============================================================

def prepare_houseplan_inputs_v2(raw_spec):

    validated_spec = (
        validate_architectural_spec_v2(raw_spec)
    )

    split_result = (
        split_architectural_spec_v2(
            validated_spec
        )
    )

    slot_mapping = build_model_slot_mapping(
        split_result["model_spec"]
    )

    split_result["slot_mapping"] = slot_mapping

    return split_result
