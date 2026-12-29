
from copy import deepcopy
import math

from ortools.sat.python import cp_model

from utils.architectural_spec_v2 import (
    validate_architectural_spec_v2,
)
import json
from pathlib import Path

from utils.architectural_spec_v2 import (
    SUPPORTED_LEARNED_ROOM_TYPES,
    ARCHITECTURAL_ROOM_TYPES,
    SUPPORTED_ROOM_TYPES,
)

# ==========================================
# 1. Solver configuration
# ==========================================

SOLVER_VERSION = "1.0"

SOLVER_UNIT = "inch"

INCHES_PER_FOOT = 12

SQUARE_INCHES_PER_SQUARE_FOOT = 144

DEFAULT_SOLVER_TIMEOUT_SECONDS = 30.0

MIN_SHARED_BOUNDARY_FT = 3.0

MIN_SHARED_BOUNDARY_INCHES = 36


# ==========================================
# 2. Coordinate system
# ==========================================

COORDINATE_SYSTEM = {
    "origin": "top_left",
    "x_direction": "right",
    "y_direction": "down",
    "rear": "top",
    "front": "bottom",
    "left": "left",
    "right": "right",
}


# ==========================================
# 3. Supported rounding modes
# ==========================================

SUPPORTED_ROUNDING_MODES = {
    "nearest",
    "floor",
    "ceil",
}


# ==========================================
# 4. Numeric validation
# ==========================================

def validate_measurement(value):

    if isinstance(value, bool):

        raise ValueError(
            "Measurement cannot be a boolean."
        )

    if not isinstance(value, (int, float)):

        raise ValueError(
            "Measurement must be numeric."
        )

    if not math.isfinite(value):

        raise ValueError(
            "Measurement must be finite."
        )

    if value < 0:

        raise ValueError(
            "Measurement cannot be negative."
        )

    return float(value)


# ==========================================
# 5. Measurement rounding
# ==========================================

def round_solver_value(
    value,
    rounding="nearest",
):

    value = validate_measurement(value)

    if rounding not in SUPPORTED_ROUNDING_MODES:

        raise ValueError(
            f"Unsupported rounding mode: {rounding}"
        )

    # Avoid floating-point noise near integers.

    nearest_integer = round(value)

    if math.isclose(
        value,
        nearest_integer,
        rel_tol=0.0,
        abs_tol=1e-9,
    ):

        value = float(nearest_integer)

    if rounding == "floor":

        return math.floor(value)

    if rounding == "ceil":

        return math.ceil(value)

    return math.floor(value + 0.5)


# ==========================================
# 6. Feet to solver units
# ==========================================

def feet_to_solver_units(
    value,
    rounding="nearest",
):

    value = validate_measurement(value)

    return round_solver_value(
        value * INCHES_PER_FOOT,
        rounding,
    )


# ==========================================
# 7. Solver units to feet
# ==========================================

def solver_units_to_feet(value):

    value = validate_measurement(value)

    return value / INCHES_PER_FOOT


# ==========================================
# 8. Square feet to solver area
# ==========================================

def sqft_to_solver_area(
    value,
    rounding="nearest",
):

    value = validate_measurement(value)

    return round_solver_value(
        value * SQUARE_INCHES_PER_SQUARE_FOOT,
        rounding,
    )


# ==========================================
# 9. Solver area to square feet
# ==========================================

def solver_area_to_sqft(value):

    value = validate_measurement(value)

    return (
        value / SQUARE_INCHES_PER_SQUARE_FOOT
    )


# ==========================================
# 10. Convert validated plot
# ==========================================

def prepare_solver_plot(plot):

    if not isinstance(plot, dict):

        raise ValueError(
            "Plot must be a dictionary."
        )

    if plot.get("unit") != "ft":

        raise ValueError(
            "Plot must be normalized to feet."
        )

    width_ft = validate_measurement(
        plot["width"]
    )

    length_ft = validate_measurement(
        plot["length"]
    )

    if width_ft <= 0 or length_ft <= 0:

        raise ValueError(
            "Plot dimensions must be positive."
        )

    # Floor rounding prevents the solver
    # from exceeding the actual plot boundary.

    width = feet_to_solver_units(
        width_ft,
        rounding="floor",
    )

    length = feet_to_solver_units(
        length_ft,
        rounding="floor",
    )

    if width <= 0 or length <= 0:

        raise ValueError(
            "Plot is too small for solver resolution."
        )

    return {
        "width": width,
        "length": length,
        "area": width * length,
        "unit": SOLVER_UNIT,
        "width_ft": width_ft,
        "length_ft": length_ft,
        "area_sqft": width_ft * length_ft,
        "facing": plot.get("facing"),
        "coordinate_system": deepcopy(
            COORDINATE_SYSTEM
        ),
    }


# ==========================================
# 11. Room prior configuration
# ==========================================

BACKEND_DIR = Path(__file__).resolve().parents[1]

CONFIG_DIR = BACKEND_DIR / "configs"

GEOMETRY_PRIORS_PATH = (
    CONFIG_DIR / "room_geometry_priors.json"
)

PHYSICAL_PRIORS_PATH = (
    CONFIG_DIR / "room_physical_priors_v1.json"
)

SIZE_TO_PERCENTILE = {
    "small": "p25",
    "medium": "median",
    "large": "p75",
}

DEFAULT_ROOM_SIZE = "medium"

LOW_SAMPLE_THRESHOLD = 200


# ==========================================
# 12. Load JSON configuration
# ==========================================

def load_json_configuration(path):

    path = Path(path)

    if not path.is_file():

        raise FileNotFoundError(
            f"Configuration not found: {path}"
        )

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:

        data = json.load(file)

    if not isinstance(data, dict):

        raise ValueError(
            "Configuration must be a dictionary."
        )

    return data


# ==========================================
# 13. Validate dataset geometry priors
# ==========================================

def validate_room_geometry_priors(priors):

    if not isinstance(priors, dict):

        raise ValueError(
            "Geometry priors must be a dictionary."
        )

    for room_type in SUPPORTED_LEARNED_ROOM_TYPES:

        if room_type not in priors:

            raise ValueError(
                f"Missing geometry prior: {room_type}"
            )

        prior = priors[room_type]

        if not isinstance(prior, dict):

            raise ValueError(
                f"Invalid geometry prior: {room_type}"
            )

        count = prior.get("count")

        if (
            type(count) is not int
            or count <= 0
        ):

            raise ValueError(
                f"Invalid sample count: {room_type}"
            )

        for axis in ("w", "h"):

            values = []

            for percentile in (
                "p25",
                "median",
                "p75",
            ):

                key = f"{axis}_{percentile}"

                if key not in prior:

                    raise ValueError(
                        f"Missing {room_type}.{key}"
                    )

                value = validate_measurement(
                    prior[key]
                )

                if not 0 < value <= 1:

                    raise ValueError(
                        f"Invalid normalized value: "
                        f"{room_type}.{key}"
                    )

                values.append(value)

            if not (
                values[0]
                <= values[1]
                <= values[2]
            ):

                raise ValueError(
                    f"Invalid percentile ordering: "
                    f"{room_type}.{axis}"
                )

    return True


# ==========================================
# 14. Validate physical priors
# ==========================================

def validate_room_physical_priors(priors):

    if not isinstance(priors, dict):

        raise ValueError(
            "Physical priors must be a dictionary."
        )

    for room_type in SUPPORTED_ROOM_TYPES:

        if room_type not in priors:

            raise ValueError(
                f"Missing physical prior: {room_type}"
            )

        prior = priors[room_type]

        if not isinstance(prior, dict):

            raise ValueError(
                f"Invalid physical prior: {room_type}"
            )

        for dimension in ("width", "length"):

            min_key = f"min_{dimension}_ft"

            max_key = f"max_{dimension}_ft"

            if (
                min_key not in prior
                or max_key not in prior
            ):

                raise ValueError(
                    f"Missing physical dimensions: "
                    f"{room_type}.{dimension}"
                )

            minimum = validate_measurement(
                prior[min_key]
            )

            maximum = validate_measurement(
                prior[max_key]
            )

            if not 0 < minimum <= maximum:

                raise ValueError(
                    f"Invalid physical range: "
                    f"{room_type}.{dimension}"
                )

    return True


# ==========================================
# 15. Load both prior configurations
# ==========================================

def load_room_geometry_priors(
    path=GEOMETRY_PRIORS_PATH,
):

    priors = load_json_configuration(path)

    validate_room_geometry_priors(priors)

    return priors


def load_room_physical_priors(
    path=PHYSICAL_PRIORS_PATH,
):

    priors = load_json_configuration(path)

    validate_room_physical_priors(priors)

    return priors


# ==========================================
# 16. General helpers
# ==========================================

def clamp_value(value, minimum, maximum):

    if minimum > maximum:

        raise ValueError(
            "Minimum cannot exceed maximum."
        )

    return max(
        minimum,
        min(value, maximum),
    )


def normalize_prior_size(size):

    if size is None:

        return DEFAULT_ROOM_SIZE

    if not isinstance(size, str):

        raise ValueError(
            "Room size must be a string."
        )

    size = size.strip().lower()

    if size not in SIZE_TO_PERCENTILE:

        raise ValueError(
            f"Unsupported room size: {size}"
        )

    return size


# ==========================================
# 17. Physical dimension preference
# ==========================================

def get_physical_size_preference(
    physical_prior,
    size,
):

    size = normalize_prior_size(size)

    fractions = {
        "small": 0.0,
        "medium": 0.5,
        "large": 1.0,
    }

    fraction = fractions[size]

    min_width = physical_prior["min_width_ft"]

    max_width = physical_prior["max_width_ft"]

    min_length = physical_prior["min_length_ft"]

    max_length = physical_prior["max_length_ft"]

    return {
        "width_ft": (
            min_width
            + fraction * (max_width - min_width)
        ),
        "length_ft": (
            min_length
            + fraction * (max_length - min_length)
        ),
    }


# ==========================================
# 18. Learned room dimension prior
# ==========================================

def get_learned_room_prior(
    room_type,
    size,
    solver_plot,
    geometry_priors,
    physical_priors,
):

    if room_type not in SUPPORTED_LEARNED_ROOM_TYPES:

        raise ValueError(
            f"Unsupported learned room: {room_type}"
        )

    size = normalize_prior_size(size)

    percentile = SIZE_TO_PERCENTILE[size]

    geometry = geometry_priors[room_type]

    physical = physical_priors[room_type]

    # Convert normalized dataset dimensions
    # into physical feet.

    raw_width = (
        geometry[f"w_{percentile}"]
        * solver_plot["width_ft"]
    )

    raw_length = (
        geometry[f"h_{percentile}"]
        * solver_plot["length_ft"]
    )

    # Keep statistical targets within
    # configurable physical guidelines.

    preferred_width = clamp_value(
        raw_width,
        physical["min_width_ft"],
        physical["max_width_ft"],
    )

    preferred_length = clamp_value(
        raw_length,
        physical["min_length_ft"],
        physical["max_length_ft"],
    )

    sample_count = geometry["count"]

    warnings = []

    if sample_count < LOW_SAMPLE_THRESHOLD:

        warnings.append(
            f"{room_type} has only "
            f"{sample_count} dataset instances."
        )

    return {
        "room_type": room_type,
        "size": size,
        "source": "dataset_and_physical_priors",
        "percentile": percentile,
        "sample_count": sample_count,
        "raw_width_ft": raw_width,
        "raw_length_ft": raw_length,
        "preferred_width_ft": preferred_width,
        "preferred_length_ft": preferred_length,
        "physical_guidelines": deepcopy(physical),
        "warnings": warnings,
    }


# ==========================================
# 19. Architectural-only room prior
# ==========================================

def get_architectural_room_prior(
    room_type,
    size,
    physical_priors,
):

    if room_type not in ARCHITECTURAL_ROOM_TYPES:

        raise ValueError(
            f"Unsupported architectural room: "
            f"{room_type}"
        )

    size = normalize_prior_size(size)

    physical = physical_priors[room_type]

    preference = get_physical_size_preference(
        physical,
        size,
    )

    return {
        "room_type": room_type,
        "size": size,
        "source": "physical_priors",
        "percentile": None,
        "sample_count": None,
        "raw_width_ft": None,
        "raw_length_ft": None,
        "preferred_width_ft": preference["width_ft"],
        "preferred_length_ft": preference["length_ft"],
        "physical_guidelines": deepcopy(physical),
        "warnings": [],
    }


# ==========================================
# 20. Unified room dimension prior
# ==========================================

def get_room_dimension_prior(
    room,
    solver_plot,
    geometry_priors,
    physical_priors,
):

    room_type = room["type"]

    size = normalize_prior_size(
        room.get("size")
    )

    if room_type in SUPPORTED_LEARNED_ROOM_TYPES:

        prior = get_learned_room_prior(
            room_type,
            size,
            solver_plot,
            geometry_priors,
            physical_priors,
        )

    elif room_type in ARCHITECTURAL_ROOM_TYPES:

        prior = get_architectural_room_prior(
            room_type,
            size,
            physical_priors,
        )

    else:

        raise ValueError(
            f"Unsupported room type: {room_type}"
        )

    # Ensure preferred dimensions fit the
    # representable plot dimensions.

    width = min(
        feet_to_solver_units(
            prior["preferred_width_ft"]
        ),
        solver_plot["width"],
    )

    length = min(
        feet_to_solver_units(
            prior["preferred_length_ft"]
        ),
        solver_plot["length"],
    )

    prior["room_id"] = room["id"]

    prior["preferred_width"] = width

    prior["preferred_length"] = length

    prior["preferred_area"] = width * length

    prior["preferred_area_sqft"] = (
        solver_area_to_sqft(width * length)
    )

    prior["unit"] = SOLVER_UNIT

    return prior


# ==========================================
# 21. Dimension constraint configuration
# ==========================================

SUPPORTED_DIMENSION_MODES = {
    "exact",
    "minimum",
    "maximum",
    "preferred",
}

SUPPORTED_PRIORITIES = {
    "hard",
    "soft",
}

# Mathematical minimum, not an architectural
# recommendation.

MIN_SOLVER_ROOM_DIMENSION = 1


# ==========================================
# 22. Exact measurement conversion
# ==========================================

def exact_feet_to_solver_units(value):

    raw_value = (
        validate_measurement(value)
        * INCHES_PER_FOOT
    )

    rounded_value = round(raw_value)

    if not math.isclose(
        raw_value,
        rounded_value,
        rel_tol=0.0,
        abs_tol=1e-6,
    ):

        raise ValueError(
            f"Exact dimension {value} ft cannot "
            f"be represented using whole inches."
        )

    return int(rounded_value)


def exact_sqft_to_solver_area(value):

    raw_value = (
        validate_measurement(value)
        * SQUARE_INCHES_PER_SQUARE_FOOT
    )

    rounded_value = round(raw_value)

    if not math.isclose(
        raw_value,
        rounded_value,
        rel_tol=0.0,
        abs_tol=1e-6,
    ):

        raise ValueError(
            f"Exact area {value} sqft cannot "
            f"be represented using square inches."
        )

    return int(rounded_value)


# ==========================================
# 23. Create initial room bounds
# ==========================================

def create_initial_room_bounds(
    room,
    solver_plot,
    prior,
):

    return {
        "room_id": room["id"],
        "room_type": room["type"],

        "min_width": MIN_SOLVER_ROOM_DIMENSION,
        "max_width": solver_plot["width"],

        "min_length": MIN_SOLVER_ROOM_DIMENSION,
        "max_length": solver_plot["length"],

        "min_area": 1,
        "max_area": solver_plot["area"],

        "preferred_width": prior["preferred_width"],
        "preferred_length": prior["preferred_length"],
        "preferred_area": prior["preferred_area"],

        "physical_guidelines": deepcopy(
            prior["physical_guidelines"]
        ),

        "soft_constraints": [],

        "warnings": deepcopy(
            prior["warnings"]
        ),
    }


# ==========================================
# 24. Apply hard dimension constraints
# ==========================================

def apply_hard_dimension_constraint(
    bounds,
    dimension,
    value,
    mode,
):

    if dimension not in ("width", "length"):

        raise ValueError(
            f"Unsupported dimension: {dimension}"
        )

    min_key = f"min_{dimension}"

    max_key = f"max_{dimension}"

    if mode == "exact":

        converted = exact_feet_to_solver_units(
            value
        )

        bounds[min_key] = max(
            bounds[min_key],
            converted,
        )

        bounds[max_key] = min(
            bounds[max_key],
            converted,
        )

    elif mode == "minimum":

        converted = feet_to_solver_units(
            value,
            rounding="ceil",
        )

        bounds[min_key] = max(
            bounds[min_key],
            converted,
        )

    elif mode == "maximum":

        converted = feet_to_solver_units(
            value,
            rounding="floor",
        )

        bounds[max_key] = min(
            bounds[max_key],
            converted,
        )

    else:

        raise ValueError(
            f"Invalid hard dimension mode: {mode}"
        )


# ==========================================
# 25. Apply room dimension requirements
# ==========================================

def apply_room_dimension_requirements(
    bounds,
    room,
):

    dimensions = room.get("dimensions")

    if dimensions is None:

        return bounds

    if dimensions.get("unit") != "ft":

        raise ValueError(
            "Room dimensions must be normalized "
            "to feet."
        )

    mode = dimensions["mode"]

    priority = dimensions["priority"]

    if mode not in SUPPORTED_DIMENSION_MODES:

        raise ValueError(
            f"Unsupported dimension mode: {mode}"
        )

    if priority not in SUPPORTED_PRIORITIES:

        raise ValueError(
            f"Unsupported priority: {priority}"
        )

    for dimension in ("width", "length"):

        value = dimensions.get(dimension)

        if value is None:

            continue

        if priority == "hard":

            apply_hard_dimension_constraint(
                bounds,
                dimension,
                value,
                mode,
            )

        else:

            rounding = {
                "exact": "nearest",
                "preferred": "nearest",
                "minimum": "ceil",
                "maximum": "floor",
            }[mode]

            target = feet_to_solver_units(
                value,
                rounding,
            )

            bounds["soft_constraints"].append({
                "quantity": dimension,
                "mode": mode,
                "target": target,
                "weight": dimensions.get(
                    "weight", 5
                ),
            })

            if mode in ("exact", "preferred"):

                bounds[
                    f"preferred_{dimension}"
                ] = target

    return bounds


# ==========================================
# 26. Apply room area requirements
# ==========================================

def apply_room_area_requirements(
    bounds,
    room,
):

    area = room.get("area")

    if area is None:

        return bounds

    if area.get("unit") != "sqft":

        raise ValueError(
            "Room area must be normalized "
            "to square feet."
        )

    value = area["value"]

    mode = area["mode"]

    priority = area["priority"]

    if mode not in SUPPORTED_DIMENSION_MODES:

        raise ValueError(
            f"Unsupported area mode: {mode}"
        )

    if priority not in SUPPORTED_PRIORITIES:

        raise ValueError(
            f"Unsupported priority: {priority}"
        )

    if priority == "hard":

        if mode == "exact":

            converted = exact_sqft_to_solver_area(
                value
            )

            bounds["min_area"] = max(
                bounds["min_area"],
                converted,
            )

            bounds["max_area"] = min(
                bounds["max_area"],
                converted,
            )

        elif mode == "minimum":

            converted = sqft_to_solver_area(
                value,
                rounding="ceil",
            )

            bounds["min_area"] = max(
                bounds["min_area"],
                converted,
            )

        elif mode == "maximum":

            converted = sqft_to_solver_area(
                value,
                rounding="floor",
            )

            bounds["max_area"] = min(
                bounds["max_area"],
                converted,
            )

        else:

            raise ValueError(
                "Preferred area cannot be "
                "a hard constraint."
            )

    else:

        rounding = {
            "exact": "nearest",
            "preferred": "nearest",
            "minimum": "ceil",
            "maximum": "floor",
        }[mode]

        target = sqft_to_solver_area(
            value,
            rounding,
        )

        bounds["soft_constraints"].append({
            "quantity": "area",
            "mode": mode,
            "target": target,
            "weight": area.get("weight", 5),
        })

    return bounds


# ==========================================
# 27. Validate and tighten room bounds
# ==========================================

def validate_and_tighten_room_bounds(bounds):

    room_id = bounds["room_id"]

    for dimension in ("width", "length"):

        minimum = bounds[f"min_{dimension}"]

        maximum = bounds[f"max_{dimension}"]

        if minimum > maximum:

            raise ValueError(
                f"{room_id}: conflicting "
                f"{dimension} constraints."
            )

    # Minimum and maximum geometrically
    # possible rectangular room areas.

    geometric_min_area = (
        bounds["min_width"]
        * bounds["min_length"]
    )

    geometric_max_area = (
        bounds["max_width"]
        * bounds["max_length"]
    )

    bounds["min_area"] = max(
        bounds["min_area"],
        geometric_min_area,
    )

    bounds["max_area"] = min(
        bounds["max_area"],
        geometric_max_area,
    )

    if bounds["min_area"] > bounds["max_area"]:

        raise ValueError(
            f"{room_id}: conflicting area "
            f"and dimension constraints."
        )

    # Tighten dimension ranges using
    # the mandatory area requirements.

    bounds["min_width"] = max(
        bounds["min_width"],
        (
            bounds["min_area"]
            + bounds["max_length"] - 1
        ) // bounds["max_length"],
    )

    bounds["min_length"] = max(
        bounds["min_length"],
        (
            bounds["min_area"]
            + bounds["max_width"] - 1
        ) // bounds["max_width"],
    )

    bounds["max_width"] = min(
        bounds["max_width"],
        bounds["max_area"]
        // bounds["min_length"],
    )

    bounds["max_length"] = min(
        bounds["max_length"],
        bounds["max_area"]
        // bounds["min_width"],
    )

    for dimension in ("width", "length"):

        if (
            bounds[f"min_{dimension}"]
            > bounds[f"max_{dimension}"]
        ):

            raise ValueError(
                f"{room_id}: infeasible "
                f"{dimension} bounds."
            )

    bounds["min_area"] = max(
        bounds["min_area"],
        bounds["min_width"]
        * bounds["min_length"],
    )

    bounds["max_area"] = min(
        bounds["max_area"],
        bounds["max_width"]
        * bounds["max_length"],
    )

    if bounds["min_area"] > bounds["max_area"]:

        raise ValueError(
            f"{room_id}: infeasible area bounds."
        )

    return bounds


# ==========================================
# 28. Adjust optimization targets
# ==========================================

def adjust_room_preferred_dimensions(bounds):

    for dimension in ("width", "length"):

        preferred_key = f"preferred_{dimension}"

        bounds[preferred_key] = clamp_value(
            bounds[preferred_key],
            bounds[f"min_{dimension}"],
            bounds[f"max_{dimension}"],
        )

    preferred_area = (
        bounds["preferred_width"]
        * bounds["preferred_length"]
    )

    bounds["preferred_area"] = clamp_value(
        preferred_area,
        bounds["min_area"],
        bounds["max_area"],
    )

    return bounds


# ==========================================
# 29. Unified room bound preparation
# ==========================================

def prepare_room_dimension_bounds(
    room,
    solver_plot,
    geometry_priors,
    physical_priors,
):

    prior = get_room_dimension_prior(
        room,
        solver_plot,
        geometry_priors,
        physical_priors,
    )

    bounds = create_initial_room_bounds(
        room,
        solver_plot,
        prior,
    )

    bounds = apply_room_dimension_requirements(
        bounds,
        room,
    )

    bounds = apply_room_area_requirements(
        bounds,
        room,
    )

    bounds = validate_and_tighten_room_bounds(
        bounds
    )

    bounds = adjust_room_preferred_dimensions(
        bounds
    )

    bounds["unit"] = SOLVER_UNIT

    return bounds


# ==========================================
# 30. Prepare individual solver rooms
# ==========================================

def prepare_solver_room(
    room,
    solver_plot,
    geometry_priors,
    physical_priors,
):

    bounds = prepare_room_dimension_bounds(
        room,
        solver_plot,
        geometry_priors,
        physical_priors,
    )

    room_type = room["type"]

    return {
        "id": room["id"],
        "type": room_type,

        "size": normalize_prior_size(
            room.get("size")
        ),

        "is_learned_room": (
            room_type in SUPPORTED_LEARNED_ROOM_TYPES
        ),

        "is_architectural_space": (
            room_type in ARCHITECTURAL_ROOM_TYPES
        ),

        "is_outdoor_space": (
            room_type in {"Garden", "Parking"}
        ),

        "attached_to": room.get("attached_to"),

        "bounds": bounds,

        "original_requirements": deepcopy(room),
    }


# ==========================================
# 31. Prepare solver relationships
# ==========================================

def prepare_solver_relationship(relationship):

    prepared = deepcopy(relationship)

    relationship_type = prepared["type"]

    if prepared.get("distance_ft") is not None:

        distance_ft = prepared["distance_ft"]

        if relationship_type == "near":

            # Maximum permitted distance.
            rounding = "floor"

        elif relationship_type == "far_from":

            # Minimum required distance.
            rounding = "ceil"

        else:

            raise ValueError(
                f"Unsupported distance relationship: "
                f"{relationship_type}"
            )

        prepared["distance"] = feet_to_solver_units(
            distance_ft,
            rounding=rounding,
        )

        prepared["distance_unit"] = SOLVER_UNIT

    return prepared


def prepare_solver_relationships(relationships):

    hard_relationships = []

    soft_relationships = []

    for relationship in relationships:

        prepared = prepare_solver_relationship(
            relationship
        )

        priority = prepared["priority"]

        if priority == "hard":

            hard_relationships.append(prepared)

        elif priority == "soft":

            soft_relationships.append(prepared)

        else:

            raise ValueError(
                f"Unsupported relationship priority: "
                f"{priority}"
            )

    return {
        "hard": hard_relationships,
        "soft": soft_relationships,
    }


# ==========================================
# 32. Prepare room attachments
# ==========================================

def prepare_solver_attachments(rooms):

    room_lookup = {
        room["id"]: room
        for room in rooms
    }

    attachments = []

    for room in rooms:

        target_id = room.get("attached_to")

        if target_id is None:

            continue

        if target_id not in room_lookup:

            raise ValueError(
                f"Unknown attachment target: {target_id}"
            )

        if target_id == room["id"]:

            raise ValueError(
                "Room cannot attach to itself."
            )

        attachments.append({
            "source": room["id"],
            "source_type": room["type"],

            "target": target_id,
            "target_type": room_lookup[target_id]["type"],

            "priority": "hard",

            "requires_shared_boundary": True,

            "requires_direct_access": True,

            "min_shared_boundary": (
                MIN_SHARED_BOUNDARY_INCHES
            ),

            "unit": SOLVER_UNIT,

            "allowed_sides": [
                "left",
                "right",
                "front",
                "rear",
            ],
        })

    return attachments


# ==========================================
# 33. Preliminary area feasibility
# ==========================================

def prepare_solver_area_summary(
    rooms,
    solver_plot,
):

    plot_area = solver_plot["area"]

    total_min_area = sum(
        room["bounds"]["min_area"]
        for room in rooms
    )

    total_preferred_area = sum(
        room["bounds"]["preferred_area"]
        for room in rooms
    )

    indoor_preferred_area = sum(
        room["bounds"]["preferred_area"]
        for room in rooms
        if not room["is_outdoor_space"]
    )

    outdoor_preferred_area = sum(
        room["bounds"]["preferred_area"]
        for room in rooms
        if room["is_outdoor_space"]
    )

    if total_min_area > plot_area:

        raise ValueError(
            "Total mandatory minimum room area "
            "exceeds the available solver plot area."
        )

    warnings = []

    if total_preferred_area > plot_area:

        warnings.append(
            "Combined preferred room areas exceed "
            "the plot area. Optimization must reduce "
            "some flexible room dimensions."
        )

    return {
        "plot_area": plot_area,

        "total_min_area": total_min_area,

        "total_preferred_area": total_preferred_area,

        "indoor_preferred_area": indoor_preferred_area,

        "outdoor_preferred_area": outdoor_preferred_area,

        "plot_area_sqft": solver_area_to_sqft(
            plot_area
        ),

        "total_min_area_sqft": solver_area_to_sqft(
            total_min_area
        ),

        "total_preferred_area_sqft": solver_area_to_sqft(
            total_preferred_area
        ),

        "minimum_utilization_percent": (
            total_min_area / plot_area * 100
        ),

        "preferred_utilization_percent": (
            total_preferred_area / plot_area * 100
        ),

        "warnings": warnings,
    }


# ==========================================
# 34. Prepare validated solver inputs
# ==========================================

def prepare_solver_inputs(
    validated_spec,
    geometry_priors=None,
    physical_priors=None,
):

    if not isinstance(validated_spec, dict):

        raise ValueError(
            "Specification must be a dictionary."
        )

    if validated_spec.get("schema_version") != "2.0":

        raise ValueError(
            "Architectural Specification V2 is required."
        )

    if not validated_spec.get(
        "validation", {}
    ).get("success"):

        raise ValueError(
            "Specification must be validated "
            "before solver preparation."
        )

    if geometry_priors is None:

        geometry_priors = load_room_geometry_priors()

    else:

        validate_room_geometry_priors(
            geometry_priors
        )

    if physical_priors is None:

        physical_priors = load_room_physical_priors()

    else:

        validate_room_physical_priors(
            physical_priors
        )

    # Prepare plot.

    solver_plot = prepare_solver_plot(
        validated_spec["plot"]
    )

    # Prepare all rooms.

    solver_rooms = []

    for room in validated_spec["rooms"]:

        prepared_room = prepare_solver_room(
            room,
            solver_plot,
            geometry_priors,
            physical_priors,
        )

        solver_rooms.append(prepared_room)

    # Prepare spatial relationships.

    relationships = prepare_solver_relationships(
        validated_spec.get("relationships", [])
    )

    # Prepare attachments.

    attachments = prepare_solver_attachments(
        solver_rooms
    )

    # Check preliminary area feasibility.

    area_summary = prepare_solver_area_summary(
        solver_rooms,
        solver_plot,
    )

    # Separate room categories.

    learned_room_ids = [
        room["id"]
        for room in solver_rooms
        if room["is_learned_room"]
    ]

    architectural_room_ids = [
        room["id"]
        for room in solver_rooms
        if room["is_architectural_space"]
    ]

    outdoor_room_ids = [
        room["id"]
        for room in solver_rooms
        if room["is_outdoor_space"]
    ]

    # Collect warnings.

    warnings = list(
        validated_spec["validation"].get(
            "warnings", []
        )
    )

    for room in solver_rooms:

        for warning in room["bounds"]["warnings"]:

            warnings.append(
                f"{room['id']}: {warning}"
            )

    warnings.extend(
        area_summary["warnings"]
    )

    warnings = list(dict.fromkeys(warnings))

    # Return complete solver-ready input.

    return {
        "solver_version": SOLVER_VERSION,

        "schema_version": "2.0",

        "unit": SOLVER_UNIT,

        "area_unit": "square_inch",

        "plot": solver_plot,

        "building": deepcopy(
            validated_spec["building"]
        ),

        "house_type": validated_spec.get(
            "house_type"
        ),

        "rooms": solver_rooms,

        "relationships": relationships,

        "attachments": attachments,

        "learned_room_ids": learned_room_ids,

        "architectural_room_ids": (
            architectural_room_ids
        ),

        "outdoor_room_ids": outdoor_room_ids,

        "area_summary": area_summary,

        "summary": {
            "total_rooms": len(solver_rooms),

            "learned_rooms": len(learned_room_ids),

            "architectural_spaces": len(
                architectural_room_ids
            ),

            "outdoor_spaces": len(outdoor_room_ids),

            "hard_relationships": len(
                relationships["hard"]
            ),

            "soft_relationships": len(
                relationships["soft"]
            ),

            "attachments": len(attachments),
        },

        "warnings": warnings,

        "complete_spec": deepcopy(
            validated_spec
        ),
    }


# ==========================================
# 35. Prepare solver inputs from raw spec
# ==========================================

def prepare_solver_inputs_from_raw_spec(
    raw_spec,
    geometry_priors=None,
    physical_priors=None,
):

    validated_spec = validate_architectural_spec_v2(
        raw_spec
    )

    return prepare_solver_inputs(
        validated_spec,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )


# ==========================================
# 36. Solver execution configuration
# ==========================================

DEFAULT_NUM_SEARCH_WORKERS = 8

DEFAULT_RANDOM_SEED = 42

DEFAULT_LOG_SEARCH_PROGRESS = False

SUPPORTED_SOLVER_STATUSES = {
    "OPTIMAL",
    "FEASIBLE",
    "INFEASIBLE",
    "MODEL_INVALID",
    "UNKNOWN",
}


# ==========================================
# 37. Normalize solver configuration
# ==========================================

def normalize_solver_config(config=None):

    if config is None:
        config = {}

    if not isinstance(config, dict):

        raise ValueError(
            "Solver configuration must be a dictionary."
        )

    timeout = validate_measurement(
        config.get(
            "timeout_seconds",
            DEFAULT_SOLVER_TIMEOUT_SECONDS,
        )
    )

    if timeout <= 0:

        raise ValueError(
            "Solver timeout must be positive."
        )

    workers = config.get(
        "num_search_workers",
        DEFAULT_NUM_SEARCH_WORKERS,
    )

    if type(workers) is not int or workers <= 0:

        raise ValueError(
            "Search workers must be a positive integer."
        )

    seed = config.get(
        "random_seed",
        DEFAULT_RANDOM_SEED,
    )

    if (
        type(seed) is not int
        or not 0 <= seed <= 2147483647
    ):

        raise ValueError(
            "Random seed must be a non-negative "
            "32-bit integer."
        )

    log_progress = config.get(
        "log_search_progress",
        DEFAULT_LOG_SEARCH_PROGRESS,
    )

    if type(log_progress) is not bool:

        raise ValueError(
            "Log search progress must be a boolean."
        )

    return {
        "timeout_seconds": timeout,
        "num_search_workers": workers,
        "random_seed": seed,
        "log_search_progress": log_progress,
    }


# ==========================================
# 38. Create configured CP-SAT solver
# ==========================================

def create_cp_sat_solver(config=None):

    config = normalize_solver_config(config)

    solver = cp_model.CpSolver()

    solver.parameters.max_time_in_seconds = (
        config["timeout_seconds"]
    )

    solver.parameters.num_search_workers = (
        config["num_search_workers"]
    )

    solver.parameters.random_seed = (
        config["random_seed"]
    )

    solver.parameters.log_search_progress = (
        config["log_search_progress"]
    )

    return solver


# ==========================================
# 39. Validate solver input structure
# ==========================================

def validate_prepared_solver_inputs(prepared):

    if not isinstance(prepared, dict):

        raise ValueError(
            "Prepared solver inputs must be a dictionary."
        )

    required_fields = {
        "solver_version",
        "schema_version",
        "unit",
        "plot",
        "rooms",
        "relationships",
        "attachments",
        "complete_spec",
    }

    missing = required_fields - set(prepared)

    if missing:

        raise ValueError(
            f"Missing solver input fields: "
            f"{sorted(missing)}"
        )

    if prepared["solver_version"] != SOLVER_VERSION:

        raise ValueError(
            "Unsupported solver version."
        )

    if prepared["schema_version"] != "2.0":

        raise ValueError(
            "Architectural Specification V2 is required."
        )

    if prepared["unit"] != SOLVER_UNIT:

        raise ValueError(
            "Invalid solver measurement unit."
        )

    plot = prepared["plot"]

    if not isinstance(plot, dict):

        raise ValueError(
            "Invalid solver plot."
        )

    for dimension in ("width", "length"):

        value = plot.get(dimension)

        if type(value) is not int or value <= 0:

            raise ValueError(
                f"Invalid plot {dimension}."
            )

    rooms = prepared["rooms"]

    if not isinstance(rooms, list) or not rooms:

        raise ValueError(
            "At least one prepared room is required."
        )

    room_ids = set()

    for room in rooms:

        if not isinstance(room, dict):

            raise ValueError(
                "Invalid prepared room."
            )

        room_id = room.get("id")

        if not isinstance(room_id, str) or not room_id:

            raise ValueError(
                "Invalid room ID."
            )

        if room_id in room_ids:

            raise ValueError(
                f"Duplicate room ID: {room_id}"
            )

        room_ids.add(room_id)

        if "bounds" not in room:

            raise ValueError(
                f"Missing dimension bounds: {room_id}"
            )

    return True


# ==========================================
# 40. Create CP-SAT model context
# ==========================================

def create_solver_context(
    prepared_inputs,
    config=None,
):

    validate_prepared_solver_inputs(
        prepared_inputs
    )

    normalized_config = normalize_solver_config(
        config
    )

    prepared = deepcopy(prepared_inputs)

    model = cp_model.CpModel()

    room_lookup = {
        room["id"]: room
        for room in prepared["rooms"]
    }

    return {
        "model": model,

        "config": normalized_config,

        "prepared_inputs": prepared,

        "plot": prepared["plot"],

        "room_lookup": room_lookup,

        "room_ids": list(room_lookup),

        # Populated in upcoming steps.

        "room_variables": {},

        "x_intervals": [],

        "y_intervals": [],

        "constraint_registry": [],

        "objective_terms": [],

        "warnings": list(
            prepared.get("warnings", [])
        ),
    }


# ==========================================
# 41. Initialize solver from raw specification
# ==========================================

def initialize_spatial_solver(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):

    prepared_inputs = prepare_solver_inputs_from_raw_spec(
        raw_spec,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    context = create_solver_context(
        prepared_inputs,
        config=config,
    )

    return context


# ==========================================
# 42. Validate geometry variable bounds
# ==========================================

def validate_geometry_variable_bounds(
    room,
    plot,
):

    room_id = room["id"]

    bounds = room["bounds"]

    required_fields = (
        "min_width",
        "max_width",
        "min_length",
        "max_length",
    )

    for field in required_fields:

        if field not in bounds:

            raise ValueError(
                f"{room_id}: Missing bound {field}."
            )

        value = bounds[field]

        if type(value) is not int or value <= 0:

            raise ValueError(
                f"{room_id}: Invalid bound {field}."
            )

    if not (
        bounds["min_width"]
        <= bounds["max_width"]
        <= plot["width"]
    ):

        raise ValueError(
            f"{room_id}: Invalid width domain."
        )

    if not (
        bounds["min_length"]
        <= bounds["max_length"]
        <= plot["length"]
    ):

        raise ValueError(
            f"{room_id}: Invalid length domain."
        )

    return True


# ==========================================
# 43. Calculate room position domains
# ==========================================

def calculate_room_position_domains(
    room,
    plot,
):

    validate_geometry_variable_bounds(
        room,
        plot,
    )

    bounds = room["bounds"]

    return {
        "min_x": 0,

        "max_x": (
            plot["width"]
            - bounds["min_width"]
        ),

        "min_y": 0,

        "max_y": (
            plot["length"]
            - bounds["min_length"]
        ),
    }


# ==========================================
# 44. Create individual room variables
# ==========================================

def create_room_geometry_variables(
    context,
    room_id,
):

    if room_id not in context["room_lookup"]:

        raise ValueError(
            f"Unknown room ID: {room_id}"
        )

    if room_id in context["room_variables"]:

        raise ValueError(
            f"Geometry variables already exist "
            f"for room: {room_id}"
        )

    model = context["model"]

    plot = context["plot"]

    room = context["room_lookup"][room_id]

    bounds = room["bounds"]

    position_domains = (
        calculate_room_position_domains(
            room,
            plot,
        )
    )

    # Horizontal starting position.

    x = model.new_int_var(
        position_domains["min_x"],
        position_domains["max_x"],
        f"{room_id}_x",
    )

    # Vertical starting position.

    y = model.new_int_var(
        position_domains["min_y"],
        position_domains["max_y"],
        f"{room_id}_y",
    )

    # Dynamic room width.

    width = model.new_int_var(
        bounds["min_width"],
        bounds["max_width"],
        f"{room_id}_width",
    )

    # Dynamic room length.

    length = model.new_int_var(
        bounds["min_length"],
        bounds["max_length"],
        f"{room_id}_length",
    )

    variables = {
        "room_id": room_id,

        "room_type": room["type"],

        "x": x,

        "y": y,

        "width": width,

        "length": length,

        "domains": {
            "x": [
                position_domains["min_x"],
                position_domains["max_x"],
            ],

            "y": [
                position_domains["min_y"],
                position_domains["max_y"],
            ],

            "width": [
                bounds["min_width"],
                bounds["max_width"],
            ],

            "length": [
                bounds["min_length"],
                bounds["max_length"],
            ],
        },
    }

    context["room_variables"][room_id] = (
        variables
    )

    return variables


# ==========================================
# 45. Create all room geometry variables
# ==========================================

def create_all_room_geometry_variables(
    context,
):

    if context["room_variables"]:

        raise ValueError(
            "Room geometry variables have "
            "already been initialized."
        )

    # Validate every room before modifying
    # the mathematical model.

    for room_id in context["room_ids"]:

        room = context["room_lookup"][room_id]

        validate_geometry_variable_bounds(
            room,
            context["plot"],
        )

    # Dynamically create variables.

    for room_id in context["room_ids"]:

        create_room_geometry_variables(
            context,
            room_id,
        )

    return context


# ==========================================
# 46. Geometry variable summary
# ==========================================

def get_geometry_variable_summary(context):

    room_summaries = []

    for room_id in context["room_ids"]:

        if room_id not in context["room_variables"]:

            continue

        variables = context[
            "room_variables"
        ][room_id]

        room_summaries.append({
            "room_id": room_id,

            "room_type": variables["room_type"],

            "domains": deepcopy(
                variables["domains"]
            ),
        })

    return {
        "total_rooms": len(
            context["room_ids"]
        ),

        "initialized_rooms": len(
            room_summaries
        ),

        "basic_geometry_variables": (
            len(room_summaries) * 4
        ),

        "unit": SOLVER_UNIT,

        "rooms": room_summaries,
    }


# ==========================================
# 47. Calculate derived geometry domains
# ==========================================

def calculate_derived_geometry_domains(
    variables,
):

    domains = variables["domains"]

    min_x, max_x = domains["x"]

    min_y, max_y = domains["y"]

    min_width, max_width = domains["width"]

    min_length, max_length = domains["length"]

    return {
        "x_end": [
            min_x + min_width,
            max_x + max_width,
        ],

        "y_end": [
            min_y + min_length,
            max_y + max_length,
        ],

        "center_x2": [
            2 * min_x + min_width,
            2 * max_x + max_width,
        ],

        "center_y2": [
            2 * min_y + min_length,
            2 * max_y + max_length,
        ],

        "area": [
            min_width * min_length,
            max_width * max_length,
        ],
    }


# ==========================================
# 48. Create derived geometry variables
# ==========================================

def create_room_derived_geometry_variables(
    context,
    room_id,
):

    if room_id not in context["room_variables"]:

        raise ValueError(
            f"Basic geometry variables do not exist "
            f"for room: {room_id}"
        )

    variables = context["room_variables"][room_id]

    if "derived_domains" in variables:

        raise ValueError(
            f"Derived geometry variables already "
            f"exist for room: {room_id}"
        )

    
    model = context["model"]

    domains = calculate_derived_geometry_domains(
        variables
    )

    # Retrieve prepared mandatory area bounds.

    bounds = context["room_lookup"][room_id]["bounds"]

    # Intersect dimension-derived area bounds
    # with prepared mandatory area bounds.

    minimum_area = max(
        domains["area"][0],
        bounds["min_area"],
    )

    maximum_area = min(
        domains["area"][1],
        bounds["max_area"],
    )

    # Reject incompatible area domains.

    if minimum_area > maximum_area:

        raise ValueError(
            f"{room_id}: Incompatible mandatory "
            f"area bounds."
        )

    # Use the corrected area domain.

    domains["area"] = [
        minimum_area,
        maximum_area,
    ]

    derived_variables = {}


    for name, domain in domains.items():

        derived_variables[name] = model.new_int_var(
            domain[0],
            domain[1],
            f"{room_id}_{name}",
        )

    # Retrieve basic geometry variables.

    x = variables["x"]

    y = variables["y"]

    width = variables["width"]

    length = variables["length"]

    # Retrieve derived variables.

    x_end = derived_variables["x_end"]

    y_end = derived_variables["y_end"]

    center_x2 = derived_variables["center_x2"]

    center_y2 = derived_variables["center_y2"]

    area = derived_variables["area"]

    # Mathematical geometry definitions.

    model.add(
        x_end == x + width
    )

    model.add(
        y_end == y + length
    )

    model.add(
        center_x2 == 2 * x + width
    )

    model.add(
        center_y2 == 2 * y + length
    )

    model.add_multiplication_equality(
        area,
        [width, length],
    )

    # Extend the existing variable registry.

    variables.update(
        derived_variables
    )

    variables["derived_domains"] = domains

    # Register mathematical constraints.

    for constraint_type in (
        "x_endpoint_definition",
        "y_endpoint_definition",
        "horizontal_center_definition",
        "vertical_center_definition",
        "area_definition",
    ):

        context["constraint_registry"].append({
            "type": constraint_type,
            "room_id": room_id,
            "category": "geometry_definition",
        })

    return variables


# ==========================================
# 49. Create all derived geometry variables
# ==========================================

def create_all_room_derived_geometry_variables(
    context,
):

    expected_ids = set(
        context["room_ids"]
    )

    initialized_ids = set(
        context["room_variables"]
    )

    if expected_ids != initialized_ids:

        raise ValueError(
            "Basic geometry variables must be "
            "initialized for every room first."
        )

    # Check for repeated initialization
    # before modifying the model.

    for room_id in context["room_ids"]:

        variables = context[
            "room_variables"
        ][room_id]

        if "derived_domains" in variables:

            raise ValueError(
                f"Derived variables already exist "
                f"for room: {room_id}"
            )

    # Create derived variables dynamically.

    for room_id in context["room_ids"]:

        create_room_derived_geometry_variables(
            context,
            room_id,
        )

    return context


# ==========================================
# 50. Complete geometry variable summary
# ==========================================

def get_complete_geometry_variable_summary(
    context,
):

    room_summaries = []

    basic_count = 0

    derived_count = 0

    for room_id in context["room_ids"]:

        variables = context[
            "room_variables"
        ].get(room_id)

        if variables is None:

            continue

        basic_domains = deepcopy(
            variables["domains"]
        )

        derived_domains = deepcopy(
            variables.get(
                "derived_domains",
                {},
            )
        )

        basic_count += len(
            basic_domains
        )

        derived_count += len(
            derived_domains
        )

        room_summaries.append({
            "room_id": room_id,

            "room_type": variables["room_type"],

            "basic_domains": basic_domains,

            "derived_domains": derived_domains,
        })

    geometry_constraints = sum(
        1
        for constraint in context[
            "constraint_registry"
        ]
        if isinstance(constraint, dict)
        and constraint.get("category")
        == "geometry_definition"
    )

    return {
        "total_rooms": len(
            context["room_ids"]
        ),

        "initialized_rooms": len(
            room_summaries
        ),

        "basic_variables": basic_count,

        "derived_variables": derived_count,

        "total_geometry_variables": (
            basic_count + derived_count
        ),

        "geometry_definition_constraints": (
            geometry_constraints
        ),

        "unit": SOLVER_UNIT,

        "area_unit": "square_inch",

        "rooms": room_summaries,
    }


# ==========================================
# 51. Validate interval prerequisites
# ==========================================

def validate_room_interval_prerequisites(
    context,
    room_id,
):

    if room_id not in context["room_variables"]:
        raise ValueError(
            f"Geometry variables do not exist "
            f"for room: {room_id}"
        )

    variables = context["room_variables"][room_id]

    required_variables = (
        "x",
        "y",
        "width",
        "length",
        "x_end",
        "y_end",
    )

    for name in required_variables:

        if name not in variables:

            raise ValueError(
                f"{room_id}: Missing geometry "
                f"variable {name}."
            )

    if "derived_domains" not in variables:

        raise ValueError(
            f"{room_id}: Derived geometry "
            f"variables are required."
        )

    if (
        "x_interval" in variables
        or "y_interval" in variables
    ):

        raise ValueError(
            f"{room_id}: Interval variables "
            f"already exist."
        )

    return True


# ==========================================
# 52. Create individual room intervals
# ==========================================

def create_room_interval_variables(
    context,
    room_id,
):

    validate_room_interval_prerequisites(
        context,
        room_id,
    )

    model = context["model"]

    variables = context["room_variables"][room_id]

    # Horizontal occupancy.

    x_interval = model.new_interval_var(
        variables["x"],
        variables["width"],
        variables["x_end"],
        f"{room_id}_x_interval",
    )

    # Vertical occupancy.

    y_interval = model.new_interval_var(
        variables["y"],
        variables["length"],
        variables["y_end"],
        f"{room_id}_y_interval",
    )

    # Store intervals in the room registry.

    variables["x_interval"] = x_interval

    variables["y_interval"] = y_interval

    # Store intervals for global constraints.

    context["x_intervals"].append(
        x_interval
    )

    context["y_intervals"].append(
        y_interval
    )

    # Register interval definitions.

    for axis in ("x", "y"):

        context["constraint_registry"].append({
            "type": f"{axis}_interval_definition",
            "room_id": room_id,
            "category": "interval_definition",
        })

    return variables


# ==========================================
# 53. Create all room interval variables
# ==========================================

def create_all_room_interval_variables(
    context,
):

    expected_ids = set(
        context["room_ids"]
    )

    initialized_ids = set(
        context["room_variables"]
    )

    if expected_ids != initialized_ids:

        raise ValueError(
            "Geometry variables must be "
            "initialized for every room."
        )

    if (
        context["x_intervals"]
        or context["y_intervals"]
    ):

        raise ValueError(
            "Room intervals have already "
            "been initialized."
        )

    # Validate all rooms before modifying
    # the mathematical model.

    for room_id in context["room_ids"]:

        validate_room_interval_prerequisites(
            context,
            room_id,
        )

    # Create intervals in matching room order.

    for room_id in context["room_ids"]:

        create_room_interval_variables(
            context,
            room_id,
        )

    return context


# ==========================================
# 54. Room interval summary
# ==========================================

def get_room_interval_summary(context):

    room_summaries = []

    for room_id in context["room_ids"]:

        variables = context[
            "room_variables"
        ].get(room_id)

        if variables is None:
            continue

        if (
            "x_interval" not in variables
            or "y_interval" not in variables
        ):
            continue

        room_summaries.append({
            "room_id": room_id,

            "room_type": variables["room_type"],

            "x_interval": {
                "name": variables["x_interval"].name,
                "start": deepcopy(
                    variables["domains"]["x"]
                ),
                "size": deepcopy(
                    variables["domains"]["width"]
                ),
                "end": deepcopy(
                    variables["derived_domains"]["x_end"]
                ),
            },

            "y_interval": {
                "name": variables["y_interval"].name,
                "start": deepcopy(
                    variables["domains"]["y"]
                ),
                "size": deepcopy(
                    variables["domains"]["length"]
                ),
                "end": deepcopy(
                    variables["derived_domains"]["y_end"]
                ),
            },
        })

    return {
        "total_rooms": len(
            context["room_ids"]
        ),

        "initialized_rooms": len(
            room_summaries
        ),

        "x_interval_count": len(
            context["x_intervals"]
        ),

        "y_interval_count": len(
            context["y_intervals"]
        ),

        "total_intervals": (
            len(context["x_intervals"])
            + len(context["y_intervals"])
        ),

        "unit": SOLVER_UNIT,

        "rooms": room_summaries,
    }


# ==========================================
# 55. Validate complete geometry model
# ==========================================

def validate_complete_geometry_model(context):

    room_ids = context["room_ids"]

    variables = context["room_variables"]

    room_count = len(room_ids)

    if set(room_ids) != set(variables):

        raise ValueError(
            "Geometry room registry is incomplete."
        )

    required_variables = (
        "x",
        "y",
        "width",
        "length",
        "x_end",
        "y_end",
        "center_x2",
        "center_y2",
        "area",
    )

    if len(context["x_intervals"]) != room_count:

        raise ValueError(
            "Incorrect number of X intervals."
        )

    if len(context["y_intervals"]) != room_count:

        raise ValueError(
            "Incorrect number of Y intervals."
        )

    for index, room_id in enumerate(room_ids):

        room = variables[room_id]

        for name in required_variables:

            if name not in room:

                raise ValueError(
                    f"{room_id}: Missing variable {name}."
                )

            if not isinstance(
                room[name],
                cp_model.IntVar,
            ):

                raise ValueError(
                    f"{room_id}: Invalid variable {name}."
                )

        for axis in ("x", "y"):

            key = f"{axis}_interval"

            if key not in room:

                raise ValueError(
                    f"{room_id}: Missing {key}."
                )

            interval = room[key]

            if not isinstance(
                interval,
                cp_model.IntervalVar,
            ):

                raise ValueError(
                    f"{room_id}: Invalid {key}."
                )

            registered_interval = context[
                f"{axis}_intervals"
            ][index]

            if (
                registered_interval.index
                != interval.index
            ):

                raise ValueError(
                    f"{room_id}: Incorrect interval pairing."
                )

    # OR-Tools mathematical model validation.

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            f"Invalid CP-SAT model: {validation_error}"
        )

    return True


# ==========================================
# 56. Build complete geometry model
# ==========================================

def build_geometry_model(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):

    # Step 1: Prepare solver inputs and context.

    context = initialize_spatial_solver(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    # Step 2: Basic geometry variables.

    create_all_room_geometry_variables(
        context
    )

    # Step 3: Derived geometry variables.

    create_all_room_derived_geometry_variables(
        context
    )

    # Step 4: Room interval variables.

    create_all_room_interval_variables(
        context
    )

    # Step 5: Validate complete model.

    validate_complete_geometry_model(
        context
    )

    return context


# ==========================================
# 57. Complete geometry model statistics
# ==========================================

def get_geometry_model_statistics(context):

    geometry_summary = (
        get_complete_geometry_variable_summary(
            context
        )
    )

    interval_summary = get_room_interval_summary(
        context
    )

    model = context["model"]

    interval_definition_count = sum(
        1
        for constraint in context[
            "constraint_registry"
        ]
        if isinstance(constraint, dict)
        and constraint.get("category")
        == "interval_definition"
    )

    return {
        "total_rooms": len(
            context["room_ids"]
        ),

        "basic_variables": geometry_summary[
            "basic_variables"
        ],

        "derived_variables": geometry_summary[
            "derived_variables"
        ],

        "total_geometry_variables": geometry_summary[
            "total_geometry_variables"
        ],

        "total_intervals": interval_summary[
            "total_intervals"
        ],

        "geometry_definition_constraints": (
            geometry_summary[
                "geometry_definition_constraints"
            ]
        ),

        "interval_definition_constraints": (
            interval_definition_count
        ),

        "total_registered_constraints": len(
            context["constraint_registry"]
        ),

        "model_variable_count": len(
            model.proto.variables
        ),

        "model_constraint_count": len(
            model.proto.constraints
        ),

        "model_valid": not bool(
            model.validate()
        ),

        "unit": SOLVER_UNIT,
    }


# ==========================================
# 58. Validate boundary prerequisites
# ==========================================

def validate_boundary_constraint_prerequisites(
    context,
):

    validate_complete_geometry_model(
        context
    )

    existing_constraints = [
        constraint
        for constraint in context[
            "constraint_registry"
        ]
        if isinstance(constraint, dict)
        and constraint.get("category")
        == "plot_boundary"
    ]

    if existing_constraints:

        raise ValueError(
            "Plot boundary constraints "
            "have already been added."
        )

    return True


# ==========================================
# 59. Add individual room boundary constraints
# ==========================================

def add_room_boundary_constraints(
    context,
    room_id,
):

    if room_id not in context["room_variables"]:

        raise ValueError(
            f"Unknown room ID: {room_id}"
        )

    variables = context[
        "room_variables"
    ][room_id]

    if (
        "x_end" not in variables
        or "y_end" not in variables
    ):

        raise ValueError(
            f"{room_id}: Derived geometry "
            f"variables are required."
        )

    for constraint in context[
        "constraint_registry"
    ]:

        if (
            isinstance(constraint, dict)
            and constraint.get("category")
            == "plot_boundary"
            and constraint.get("room_id")
            == room_id
        ):

            raise ValueError(
                f"{room_id}: Boundary constraints "
                f"already exist."
            )

    model = context["model"]

    plot = context["plot"]

    # Right boundary containment.

    model.add(
        variables["x_end"] <= plot["width"]
    )

    # Bottom boundary containment.

    model.add(
        variables["y_end"] <= plot["length"]
    )

    # Register the constraints.

    context["constraint_registry"].extend([
        {
            "type": "horizontal_containment",
            "category": "plot_boundary",
            "room_id": room_id,
            "maximum": plot["width"],
            "unit": SOLVER_UNIT,
        },
        {
            "type": "vertical_containment",
            "category": "plot_boundary",
            "room_id": room_id,
            "maximum": plot["length"],
            "unit": SOLVER_UNIT,
        },
    ])

    return variables


# ==========================================
# 60. Add all room boundary constraints
# ==========================================

def add_all_plot_boundary_constraints(
    context,
):

    validate_boundary_constraint_prerequisites(
        context
    )

    for room_id in context["room_ids"]:

        add_room_boundary_constraints(
            context,
            room_id,
        )

    return context


# ==========================================
# 61. Boundary constraint summary
# ==========================================

def get_boundary_constraint_summary(context):

    boundary_constraints = [
        constraint
        for constraint in context[
            "constraint_registry"
        ]
        if isinstance(constraint, dict)
        and constraint.get("category")
        == "plot_boundary"
    ]

    horizontal_count = sum(
        1
        for constraint in boundary_constraints
        if constraint["type"]
        == "horizontal_containment"
    )

    vertical_count = sum(
        1
        for constraint in boundary_constraints
        if constraint["type"]
        == "vertical_containment"
    )

    covered_rooms = {
        constraint["room_id"]
        for constraint in boundary_constraints
    }

    return {
        "total_rooms": len(
            context["room_ids"]
        ),

        "covered_rooms": len(
            covered_rooms
        ),

        "horizontal_constraints": (
            horizontal_count
        ),

        "vertical_constraints": (
            vertical_count
        ),

        "total_boundary_constraints": len(
            boundary_constraints
        ),

        "all_rooms_covered": (
            covered_rooms
            == set(context["room_ids"])
        ),

        "plot_width": context["plot"]["width"],

        "plot_length": context["plot"]["length"],

        "unit": SOLVER_UNIT,
    }


# ==========================================
# 62. Verify solved plot containment
# ==========================================

def verify_solved_plot_containment(
    context,
    solver,
):

    plot = context["plot"]

    violations = []

    for room_id in context["room_ids"]:

        variables = context[
            "room_variables"
        ][room_id]

        x = solver.value(
            variables["x"]
        )

        y = solver.value(
            variables["y"]
        )

        width = solver.value(
            variables["width"]
        )

        length = solver.value(
            variables["length"]
        )

        # Independently calculate endpoints.

        x_end = x + width

        y_end = y + length

        if x < 0:

            violations.append({
                "room_id": room_id,
                "boundary": "left",
                "overflow": -x,
            })

        if y < 0:

            violations.append({
                "room_id": room_id,
                "boundary": "rear",
                "overflow": -y,
            })

        if x_end > plot["width"]:

            violations.append({
                "room_id": room_id,
                "boundary": "right",
                "overflow": (
                    x_end - plot["width"]
                ),
            })

        if y_end > plot["length"]:

            violations.append({
                "room_id": room_id,
                "boundary": "front",
                "overflow": (
                    y_end - plot["length"]
                ),
            })

    return {
        "success": len(violations) == 0,

        "checked_rooms": len(
            context["room_ids"]
        ),

        "violation_count": len(
            violations
        ),

        "violations": violations,

        "unit": SOLVER_UNIT,
    }


# ==========================================
# 63. Validate mandatory area domains
# ==========================================

def validate_mandatory_area_domains(context):

    validate_complete_geometry_model(context)

    prepared_rooms = {
        room["id"]: room
        for room in context["prepared_inputs"]["rooms"]
    }

    for room_id in context["room_ids"]:

        bounds = prepared_rooms[room_id]["bounds"]

        variables = context["room_variables"][room_id]

        dimension_domains = (
            calculate_derived_geometry_domains(
                variables
            )
        )

        minimum = max(
            bounds["min_area"],
            dimension_domains["area"][0],
        )

        maximum = min(
            bounds["max_area"],
            dimension_domains["area"][1],
        )

        if minimum <= 0 or minimum > maximum:

            raise ValueError(
                f"{room_id}: Invalid mandatory area bounds."
            )

        area_domain = list(
            variables["area"].proto.domain
        )

        if area_domain != [minimum, maximum]:

            raise ValueError(
                f"{room_id}: Area variable domain "
                f"does not match prepared area bounds. "
                f"Expected: {[minimum, maximum]}, "
                f"Actual: {area_domain}"
            )
        # print("\n===== AREA DOMAIN DEBUG =====")

        # print("Room ID:", room_id)

        # print("Prepared minimum area:", bounds["min_area"])

        # print("Prepared maximum area:", bounds["max_area"])

        # print("Dimension-derived area:", dimension_domains["area"])

        # print("Expected minimum:", minimum)

        # print("Expected maximum:", maximum)

        # print("Stored derived domain:",
        #     variables["derived_domains"]["area"])

        # print("Actual CP-SAT domain:", list(area_domain))

        # print("Domain length:", len(area_domain))

        # print("Domain type:", type(area_domain))

        # print("=============================")


        if (
            len(area_domain) != 2
            or area_domain[0] != minimum
            or area_domain[-1] != maximum
        ):

            raise ValueError(
                f"{room_id}: Area variable domain "
                "does not match prepared area bounds."
            )

    return True


# ==========================================
# 64. Mandatory area summary
# ==========================================

def get_mandatory_area_summary(context):

    validate_mandatory_area_domains(context)

    room_summaries = []

    explicit_count = 0

    for room in context["prepared_inputs"]["rooms"]:

        bounds = room["bounds"]

        requirements = room["original_requirements"]

        area_requirement = requirements.get("area")

        hard_area = (
            area_requirement is not None
            and area_requirement["priority"] == "hard"
        )

        if hard_area:

            explicit_count += 1

        room_summaries.append({
            "room_id": room["id"],

            "room_type": room["type"],

            "min_area": bounds["min_area"],

            "max_area": bounds["max_area"],

            "min_area_sqft": solver_area_to_sqft(
                bounds["min_area"]
            ),

            "max_area_sqft": solver_area_to_sqft(
                bounds["max_area"]
            ),

            "preferred_area_sqft": solver_area_to_sqft(
                bounds["preferred_area"]
            ),

            "explicit_hard_area": hard_area,

            "area_requirement": deepcopy(
                area_requirement
            ),
        })

    return {
        "total_rooms": len(room_summaries),

        "explicit_hard_area_requirements": explicit_count,

        "area_domains_valid": True,

        "unit": "square_inch",

        "rooms": room_summaries,
    }


# ==========================================
# 65. Verify solved mandatory room areas
# ==========================================

def verify_solved_mandatory_areas(
    context,
    solver,
):

    violations = []

    room_results = []

    prepared_rooms = {
        room["id"]: room
        for room in context["prepared_inputs"]["rooms"]
    }

    for room_id in context["room_ids"]:

        variables = context["room_variables"][room_id]

        prepared_room = prepared_rooms[room_id]

        bounds = prepared_room["bounds"]

        width = solver.value(variables["width"])

        length = solver.value(variables["length"])

        # Independently calculate the actual area.

        calculated_area = width * length

        solver_area = solver.value(
            variables["area"]
        )

        if calculated_area != solver_area:

            violations.append({
                "room_id": room_id,
                "type": "area_definition_mismatch",
                "expected": calculated_area,
                "actual": solver_area,
            })

        if calculated_area < bounds["min_area"]:

            violations.append({
                "room_id": room_id,
                "type": "minimum_area_violation",
                "required": bounds["min_area"],
                "actual": calculated_area,
            })

        if calculated_area > bounds["max_area"]:

            violations.append({
                "room_id": room_id,
                "type": "maximum_area_violation",
                "required": bounds["max_area"],
                "actual": calculated_area,
            })

        # Verify the original explicit requirement.

        requirement = prepared_room[
            "original_requirements"
        ].get("area")

        if (
            requirement is not None
            and requirement["priority"] == "hard"
        ):

            mode = requirement["mode"]

            target = requirement["value"]

            if mode == "exact":

                target_units = exact_sqft_to_solver_area(
                    target
                )

                satisfied = calculated_area == target_units

            elif mode == "minimum":

                target_units = sqft_to_solver_area(
                    target,
                    rounding="ceil",
                )

                satisfied = calculated_area >= target_units

            elif mode == "maximum":

                target_units = sqft_to_solver_area(
                    target,
                    rounding="floor",
                )

                satisfied = calculated_area <= target_units

            else:

                raise ValueError(
                    f"Unsupported hard area mode: {mode}"
                )

            if not satisfied:

                violations.append({
                    "room_id": room_id,
                    "type": "explicit_area_violation",
                    "mode": mode,
                    "required": target_units,
                    "actual": calculated_area,
                })

        room_results.append({
            "room_id": room_id,

            "width_ft": solver_units_to_feet(width),

            "length_ft": solver_units_to_feet(length),

            "area_sqft": solver_area_to_sqft(
                calculated_area
            ),
        })

    return {
        "success": len(violations) == 0,

        "checked_rooms": len(room_results),

        "violation_count": len(violations),

        "violations": violations,

        "rooms": room_results,
    }


# ==========================================
# 63. Validate mandatory area domains
# ==========================================

def validate_mandatory_area_domains(context):

    validate_complete_geometry_model(context)

    prepared_rooms = {
        room["id"]: room
        for room in context["prepared_inputs"]["rooms"]
    }

    for room_id in context["room_ids"]:

        bounds = prepared_rooms[room_id]["bounds"]

        variables = context["room_variables"][room_id]

        dimension_domains = (
            calculate_derived_geometry_domains(
                variables
            )
        )

        minimum = max(
            bounds["min_area"],
            dimension_domains["area"][0],
        )

        maximum = min(
            bounds["max_area"],
            dimension_domains["area"][1],
        )

        if minimum <= 0 or minimum > maximum:

            raise ValueError(
                f"{room_id}: Invalid mandatory area bounds."
            )

        # Convert OR-Tools container to Python list.

        area_domain = list(
            variables["area"].proto.domain
        )

        expected_domain = [
            minimum,
            maximum,
        ]

        if area_domain != expected_domain:

            raise ValueError(
                f"{room_id}: Area variable domain "
                f"does not match prepared area bounds. "
                f"Expected: {expected_domain}, "
                f"Actual: {area_domain}"
            )

    return True


# ==========================================
# 66. Practical dimension configuration
# ==========================================

PRACTICAL_DIMENSION_AXES = (
    "width",
    "length",
)

PRACTICAL_DIMENSION_CATEGORY = (
    "practical_dimension"
)

REQUIRED_PHYSICAL_GUIDELINE_KEYS = (
    "min_width_ft",
    "max_width_ft",
    "min_length_ft",
    "max_length_ft",
)


# ==========================================
# 67. Prepare physical dimension limits
# ==========================================

def prepare_physical_dimension_limits(room):

    bounds = room["bounds"]

    guidelines = bounds.get(
        "physical_guidelines"
    )

    if not isinstance(guidelines, dict):

        raise ValueError(
            f"{room['id']}: Missing physical guidelines."
        )

    for key in REQUIRED_PHYSICAL_GUIDELINE_KEYS:

        if key not in guidelines:

            raise ValueError(
                f"{room['id']}: Missing guideline {key}."
            )

    limits = {}

    for axis in PRACTICAL_DIMENSION_AXES:

        minimum = feet_to_solver_units(
            guidelines[f"min_{axis}_ft"],
            "ceil",
        )

        maximum = feet_to_solver_units(
            guidelines[f"max_{axis}_ft"],
            "floor",
        )

        if minimum <= 0 or minimum > maximum:

            raise ValueError(
                f"{room['id']}: Invalid physical "
                f"{axis} guidelines."
            )

        limits[f"min_{axis}"] = minimum

        limits[f"max_{axis}"] = maximum

    return limits


# ==========================================
# 68. Detect explicit hard dimensions
# ==========================================

def has_explicit_hard_dimension(room, axis):

    if axis not in PRACTICAL_DIMENSION_AXES:

        raise ValueError(
            f"Unsupported dimension axis: {axis}"
        )

    requirements = room.get(
        "original_requirements",
        {},
    )

    dimensions = requirements.get(
        "dimensions"
    )

    if not dimensions:

        return False

    if dimensions.get("priority") != "hard":

        return False

    return dimensions.get(axis) is not None


# ==========================================
# 69. Calculate effective practical bounds
# ==========================================

def calculate_effective_practical_bounds(room):

    room_id = room["id"]

    bounds = room["bounds"]

    physical_limits = (
        prepare_physical_dimension_limits(room)
    )

    effective = {}

    overrides = []

    warnings = []

    for axis in PRACTICAL_DIMENSION_AXES:

        min_key = f"min_{axis}"

        max_key = f"max_{axis}"

        mandatory_min = bounds[min_key]

        mandatory_max = bounds[max_key]

        physical_min = physical_limits[min_key]

        physical_max = physical_limits[max_key]

        effective_min = max(
            mandatory_min,
            physical_min,
        )

        effective_max = min(
            mandatory_max,
            physical_max,
        )

        # Handle conflicting physical guidelines.

        if effective_min > effective_max:

            if not has_explicit_hard_dimension(
                room,
                axis,
            ):

                raise ValueError(
                    f"{room_id}: Practical {axis} "
                    f"guidelines conflict with "
                    f"mandatory bounds."
                )

            # Preserve mandatory user requirements.

            effective_min = mandatory_min

            effective_max = mandatory_max

            overrides.append(axis)

            warnings.append(
                f"{room_id}: Explicit user {axis} "
                f"requirement overrides default "
                f"physical guidelines."
            )

        effective[min_key] = effective_min

        effective[max_key] = effective_max

    # Check compatibility with mandatory areas.

    minimum_possible_area = (
        effective["min_width"]
        * effective["min_length"]
    )

    maximum_possible_area = (
        effective["max_width"]
        * effective["max_length"]
    )

    effective_min_area = max(
        bounds["min_area"],
        minimum_possible_area,
    )

    effective_max_area = min(
        bounds["max_area"],
        maximum_possible_area,
    )

    if effective_min_area > effective_max_area:

        raise ValueError(
            f"{room_id}: Practical dimensions "
            f"conflict with mandatory area requirements."
        )

    return {
        "room_id": room_id,
        "room_type": room["type"],
        "min_width": effective["min_width"],
        "max_width": effective["max_width"],
        "min_length": effective["min_length"],
        "max_length": effective["max_length"],
        "min_area": effective_min_area,
        "max_area": effective_max_area,
        "physical_limits": physical_limits,
        "overridden_axes": overrides,
        "warnings": warnings,
        "unit": SOLVER_UNIT,
    }


# ==========================================
# 70. Practical dimension prerequisites
# ==========================================

def validate_practical_dimension_prerequisites(
    context,
):

    validate_complete_geometry_model(context)

    validate_mandatory_area_domains(context)

    for entry in context["constraint_registry"]:

        if entry.get("category") == (
            PRACTICAL_DIMENSION_CATEGORY
        ):

            raise ValueError(
                "Practical dimension constraints "
                "have already been added."
            )

    effective_bounds = {}

    for room_id in context["room_ids"]:

        room = context["room_lookup"][room_id]

        effective_bounds[room_id] = (
            calculate_effective_practical_bounds(
                room
            )
        )

    return effective_bounds


# ==========================================
# 71. Individual practical constraints
# ==========================================

def add_room_practical_dimension_constraints(
    context,
    room_id,
):

    if room_id not in context["room_variables"]:

        raise ValueError(
            f"Unknown room: {room_id}"
        )

    for entry in context["constraint_registry"]:

        if (
            entry.get("category")
            == PRACTICAL_DIMENSION_CATEGORY
            and entry.get("room_id") == room_id
        ):

            raise ValueError(
                f"{room_id}: Practical dimension "
                f"constraints already exist."
            )

    room = context["room_lookup"][room_id]

    effective = (
        calculate_effective_practical_bounds(
            room
        )
    )

    model = context["model"]

    variables = context["room_variables"][room_id]

    # Minimum width

    model.add(
        variables["width"]
        >= effective["min_width"]
    )

    # Maximum width

    model.add(
        variables["width"]
        <= effective["max_width"]
    )

    # Minimum length

    model.add(
        variables["length"]
        >= effective["min_length"]
    )

    # Maximum length

    model.add(
        variables["length"]
        <= effective["max_length"]
    )

    # Register the constraints.

    for axis in PRACTICAL_DIMENSION_AXES:

        for limit in ("min", "max"):

            context["constraint_registry"].append({
                "type": f"{limit}_{axis}",
                "category": (
                    PRACTICAL_DIMENSION_CATEGORY
                ),
                "room_id": room_id,
                "value": effective[
                    f"{limit}_{axis}"
                ],
                "unit": SOLVER_UNIT,
            })

    # Preserve effective bounds for verification.

    context.setdefault(
        "practical_dimension_bounds",
        {},
    )[room_id] = effective

    # Record explicit user override warnings.

    context["warnings"].extend(
        effective["warnings"]
    )

    return effective


# ==========================================
# 72. Apply all practical constraints
# ==========================================

def add_all_practical_dimension_constraints(
    context,
):

    # Validate all rooms before changing the model.

    validate_practical_dimension_prerequisites(
        context
    )

    for room_id in context["room_ids"]:

        add_room_practical_dimension_constraints(
            context,
            room_id,
        )

    return context


# ==========================================
# 73. Practical dimension summary
# ==========================================

def get_practical_dimension_summary(context):

    effective_bounds = context.get(
        "practical_dimension_bounds",
        {},
    )

    constraints = [
        entry
        for entry in context["constraint_registry"]
        if entry.get("category")
        == PRACTICAL_DIMENSION_CATEGORY
    ]

    overridden_rooms = [
        room_id
        for room_id, bounds
        in effective_bounds.items()
        if bounds["overridden_axes"]
    ]

    return {
        "total_rooms": len(
            context["room_ids"]
        ),
        "covered_rooms": len(
            effective_bounds
        ),
        "total_practical_constraints": len(
            constraints
        ),
        "all_rooms_covered": (
            set(effective_bounds)
            == set(context["room_ids"])
        ),
        "overridden_rooms": overridden_rooms,
        "total_overridden_rooms": len(
            overridden_rooms
        ),
        "unit": SOLVER_UNIT,
        "room_bounds": deepcopy(
            effective_bounds
        ),
    }


# ==========================================
# Independent practical dimension verification
# ==========================================

def verify_solved_practical_dimensions(
    context,
    solver,
):

    violations = []

    room_results = []

    applied_bounds = context.get(
        "practical_dimension_bounds",
        {},
    )

    for room_id in context["room_ids"]:

        room = context["room_lookup"][room_id]

        variables = context["room_variables"][room_id]

        # Recalculate expected bounds independently.

        expected = (
            calculate_effective_practical_bounds(
                room
            )
        )

        # Check whether constraints were applied.

        if room_id not in applied_bounds:

            violations.append({
                "room_id": room_id,
                "type": "missing_practical_constraints",
            })

        # Retrieve actual solved dimensions.

        width = solver.value(
            variables["width"]
        )

        length = solver.value(
            variables["length"]
        )

        actual_dimensions = {
            "width": width,
            "length": length,
        }

        room_violations = []

        # Independently verify each dimension.

        for axis in PRACTICAL_DIMENSION_AXES:

            actual = actual_dimensions[axis]

            minimum = expected[f"min_{axis}"]

            maximum = expected[f"max_{axis}"]

            if actual < minimum:

                room_violations.append({
                    "room_id": room_id,
                    "type": f"minimum_{axis}_violation",
                    "actual": actual,
                    "required": minimum,
                    "difference": minimum - actual,
                    "unit": SOLVER_UNIT,
                })

            if actual > maximum:

                room_violations.append({
                    "room_id": room_id,
                    "type": f"maximum_{axis}_violation",
                    "actual": actual,
                    "required": maximum,
                    "difference": actual - maximum,
                    "unit": SOLVER_UNIT,
                })

        violations.extend(room_violations)

        room_results.append({
            "room_id": room_id,
            "room_type": room["type"],
            "width_ft": width / 12,
            "length_ft": length / 12,
            "area_sqft": width * length / 144,
            "min_width_ft": expected["min_width"] / 12,
            "max_width_ft": expected["max_width"] / 12,
            "min_length_ft": expected["min_length"] / 12,
            "max_length_ft": expected["max_length"] / 12,
            "overridden_axes": expected["overridden_axes"],
            "constraints_applied": room_id in applied_bounds,
            "success": (
                not room_violations
                and room_id in applied_bounds
            ),
        })

    return {
        "success": len(violations) == 0,
        "checked_rooms": len(room_results),
        "violation_count": len(violations),
        "violations": violations,
        "rooms": room_results,
        "unit": SOLVER_UNIT,
    }


# ==========================================
# Global non-overlap prerequisites
# ==========================================

GLOBAL_NON_OVERLAP_CATEGORY = "global_non_overlap"


def validate_global_non_overlap_prerequisites(
    context,
):

    validate_complete_geometry_model(context)

    total_rooms = len(context["room_ids"])

    if len(context["x_intervals"]) != total_rooms:

        raise ValueError(
            "Incomplete horizontal room intervals."
        )

    if len(context["y_intervals"]) != total_rooms:

        raise ValueError(
            "Incomplete vertical room intervals."
        )

    for entry in context["constraint_registry"]:

        if entry.get("category") == (
            GLOBAL_NON_OVERLAP_CATEGORY
        ):

            raise ValueError(
                "Global non-overlap constraint "
                "has already been added."
            )

    return True


# ==========================================
# Apply global non-overlap constraint
# ==========================================

def add_global_non_overlap_constraint(context):

    validate_global_non_overlap_prerequisites(
        context
    )

    model = context["model"]

    model.add_no_overlap_2d(
        context["x_intervals"],
        context["y_intervals"],
    )

    total_rooms = len(context["room_ids"])

    context["constraint_registry"].append({
        "type": "no_overlap_2d",
        "category": GLOBAL_NON_OVERLAP_CATEGORY,
        "room_ids": list(context["room_ids"]),
        "total_rooms": total_rooms,
        "covered_pairs": (
            total_rooms * (total_rooms - 1) // 2
        ),
    })

    return context


# ==========================================
# Global non-overlap summary
# ==========================================

def get_global_non_overlap_summary(context):

    constraints = [
        entry
        for entry in context["constraint_registry"]
        if entry.get("category")
        == GLOBAL_NON_OVERLAP_CATEGORY
    ]

    covered_rooms = set()

    for entry in constraints:

        covered_rooms.update(
            entry["room_ids"]
        )

    total_rooms = len(context["room_ids"])

    return {
        "total_rooms": total_rooms,
        "covered_rooms": len(covered_rooms),
        "global_constraints": len(constraints),
        "covered_pairs": (
            len(covered_rooms)
            * (len(covered_rooms) - 1)
            // 2
        ),
        "all_rooms_covered": (
            covered_rooms
            == set(context["room_ids"])
        ),
        "non_overlap_applied": (
            len(constraints) == 1
        ),
    }


# ==========================================
# Calculate rectangle intersection
# ==========================================

def calculate_rectangle_intersection(
    rectangle_a,
    rectangle_b,
):

    a_x_end = (
        rectangle_a["x"]
        + rectangle_a["width"]
    )

    a_y_end = (
        rectangle_a["y"]
        + rectangle_a["length"]
    )

    b_x_end = (
        rectangle_b["x"]
        + rectangle_b["width"]
    )

    b_y_end = (
        rectangle_b["y"]
        + rectangle_b["length"]
    )

    overlap_width = max(
        0,
        min(a_x_end, b_x_end)
        - max(
            rectangle_a["x"],
            rectangle_b["x"],
        ),
    )

    overlap_length = max(
        0,
        min(a_y_end, b_y_end)
        - max(
            rectangle_a["y"],
            rectangle_b["y"],
        ),
    )

    overlap_area = (
        overlap_width * overlap_length
    )

    return {
        "overlap_width": overlap_width,
        "overlap_length": overlap_length,
        "overlap_area": overlap_area,
        "has_overlap": overlap_area > 0,
        "unit": SOLVER_UNIT,
        "area_unit": "square_inch",
    }


# ==========================================
# Extract solved room rectangles
# ==========================================

def extract_solved_room_rectangles(
    context,
    solver,
):

    rectangles = []

    for room_id in context["room_ids"]:

        variables = context["room_variables"][room_id]

        room = context["room_lookup"][room_id]

        x = solver.value(variables["x"])

        y = solver.value(variables["y"])

        width = solver.value(
            variables["width"]
        )

        length = solver.value(
            variables["length"]
        )

        rectangles.append({
            "room_id": room_id,
            "room_type": room["type"],
            "is_outdoor_space": room[
                "is_outdoor_space"
            ],
            "x": x,
            "y": y,
            "width": width,
            "length": length,
            "x_end": x + width,
            "y_end": y + length,
            "area": width * length,
            "unit": SOLVER_UNIT,
        })

    return rectangles


# ==========================================
# Independent non-overlap verification
# ==========================================

def verify_solved_non_overlap(
    context,
    solver,
):

    rectangles = extract_solved_room_rectangles(
        context,
        solver,
    )

    violations = []

    checked_pairs = 0

    total_pairwise_overlap_area = 0

    total_rooms = len(rectangles)

    for i in range(total_rooms):

        for j in range(i + 1, total_rooms):

            room_a = rectangles[i]

            room_b = rectangles[j]

            checked_pairs += 1

            intersection = (
                calculate_rectangle_intersection(
                    room_a,
                    room_b,
                )
            )

            if intersection["has_overlap"]:

                overlap_area = intersection[
                    "overlap_area"
                ]

                total_pairwise_overlap_area += (
                    overlap_area
                )

                violations.append({
                    "type": "room_overlap",
                    "room_a": room_a["room_id"],
                    "room_b": room_b["room_id"],
                    "room_a_type": room_a["room_type"],
                    "room_b_type": room_b["room_type"],
                    "overlap_width": intersection[
                        "overlap_width"
                    ],
                    "overlap_length": intersection[
                        "overlap_length"
                    ],
                    "overlap_area": overlap_area,
                    "overlap_area_sqft": (
                        overlap_area / 144
                    ),
                    "unit": SOLVER_UNIT,
                })

    summary = get_global_non_overlap_summary(
        context
    )

    constraint_applied = (
        summary["non_overlap_applied"]
        and summary["all_rooms_covered"]
    )

    return {
        "success": (
            not violations
            and constraint_applied
        ),
        "geometry_non_overlapping": (
            not violations
        ),
        "constraint_applied": constraint_applied,
        "checked_rooms": total_rooms,
        "checked_pairs": checked_pairs,
        "violation_count": len(violations),
        "violations": violations,
        "total_pairwise_overlap_area": (
            total_pairwise_overlap_area
        ),
        "total_pairwise_overlap_area_sqft": (
            total_pairwise_overlap_area / 144
        ),
        "rectangles": rectangles,
        "unit": SOLVER_UNIT,
    }


# ==========================================
# Collect spatial feasibility bounds
# ==========================================

def collect_spatial_feasibility_bounds(context):

    effective_bounds = {}

    violations = []

    for room_id in context["room_ids"]:

        room = context["room_lookup"][room_id]

        try:

            effective = (
                calculate_effective_practical_bounds(
                    room
                )
            )

            effective_bounds[room_id] = effective

        except ValueError as error:

            violations.append({
                "type": "room_dimension_conflict",
                "room_id": room_id,
                "message": str(error),
            })

    return {
        "effective_bounds": effective_bounds,
        "violations": violations,
    }


# ==========================================
# Check combined minimum area feasibility
# ==========================================

def check_minimum_spatial_area(
    context,
    effective_bounds,
):

    plot_area = (
        context["plot"]["width"]
        * context["plot"]["length"]
    )

    required_area = sum(
        bounds["min_area"]
        for bounds in effective_bounds.values()
    )

    remaining_area = (
        plot_area - required_area
    )

    sufficient_area = (
        required_area <= plot_area
    )

    return {
        "success": sufficient_area,
        "plot_area": plot_area,
        "required_minimum_area": required_area,
        "remaining_area": remaining_area,
        "deficit_area": max(
            0,
            required_area - plot_area,
        ),
        "plot_area_sqft": plot_area / 144,
        "required_minimum_area_sqft": (
            required_area / 144
        ),
        "remaining_area_sqft": (
            remaining_area / 144
        ),
        "minimum_utilization_percent": (
            required_area / plot_area * 100
        ),
        "unit": "square_inch",
    }


# ==========================================
# Check individual room-pair feasibility
# ==========================================

def check_room_pair_feasibility(
    room_a,
    room_b,
    plot,
):

    combined_width = (
        room_a["min_width"]
        + room_b["min_width"]
    )

    combined_length = (
        room_a["min_length"]
        + room_b["min_length"]
    )

    horizontal_possible = (
        combined_width <= plot["width"]
    )

    vertical_possible = (
        combined_length <= plot["length"]
    )

    return {
        "room_a": room_a["room_id"],
        "room_b": room_b["room_id"],
        "success": (
            horizontal_possible
            or vertical_possible
        ),
        "horizontal_possible": horizontal_possible,
        "vertical_possible": vertical_possible,
        "combined_minimum_width": combined_width,
        "combined_minimum_length": combined_length,
        "plot_width": plot["width"],
        "plot_length": plot["length"],
        "unit": SOLVER_UNIT,
    }


# ==========================================
# Check all room-pair feasibility
# ==========================================

def check_all_room_pair_feasibility(
    context,
    effective_bounds,
):

    rooms = list(
        effective_bounds.values()
    )

    violations = []

    checked_pairs = 0

    for i in range(len(rooms)):

        for j in range(i + 1, len(rooms)):

            checked_pairs += 1

            result = check_room_pair_feasibility(
                rooms[i],
                rooms[j],
                context["plot"],
            )

            if not result["success"]:

                violations.append({
                    "type": "impossible_room_pair",
                    **result,
                })

    return {
        "success": not violations,
        "checked_pairs": checked_pairs,
        "violation_count": len(violations),
        "violations": violations,
    }


# ==========================================
# Preliminary spatial feasibility report
# ==========================================

def check_preliminary_spatial_feasibility(
    context,
):

    validate_complete_geometry_model(context)

    collected = (
        collect_spatial_feasibility_bounds(
            context
        )
    )

    effective_bounds = collected[
        "effective_bounds"
    ]

    violations = list(
        collected["violations"]
    )

    # Do not calculate incomplete area or pair
    # summaries when room bounds are invalid.

    if violations:

        return {
            "success": False,
            "status": "INFEASIBLE",
            "phase": "preliminary",
            "total_rooms": len(
                context["room_ids"]
            ),
            "valid_room_bounds": len(
                effective_bounds
            ),
            "violation_count": len(violations),
            "violations": violations,
            "area_summary": None,
            "pair_summary": None,
            "requires_solver_confirmation": False,
        }

    area_summary = check_minimum_spatial_area(
        context,
        effective_bounds,
    )

    if not area_summary["success"]:

        violations.append({
            "type": "insufficient_plot_area",
            "required_area_sqft": area_summary[
                "required_minimum_area_sqft"
            ],
            "available_area_sqft": area_summary[
                "plot_area_sqft"
            ],
            "deficit_area_sqft": (
                area_summary["deficit_area"] / 144
            ),
        })

    pair_summary = (
        check_all_room_pair_feasibility(
            context,
            effective_bounds,
        )
    )

    violations.extend(
        pair_summary["violations"]
    )

    success = not violations

    return {
        "success": success,
        "status": (
            "PRELIMINARY_PASS"
            if success
            else "INFEASIBLE"
        ),
        "phase": "preliminary",
        "total_rooms": len(
            context["room_ids"]
        ),
        "valid_room_bounds": len(
            effective_bounds
        ),
        "violation_count": len(violations),
        "violations": violations,
        "area_summary": area_summary,
        "pair_summary": pair_summary,
        "requires_solver_confirmation": success,
    }


# ==========================================
# Indoor and outdoor space classification
# ==========================================

INDOOR_SPACE_TYPES = {
    "LivingRoom",
    "MasterRoom",
    "CommonRoom",
    "Kitchen",
    "Bathroom",
    "DiningRoom",
    "Storage",
    "PoojaRoom",
}

OUTDOOR_SPACE_TYPES = {
    "Garden",
    "Parking",
}

SUPPORTED_SPATIAL_ZONES = {
    "indoor",
    "outdoor",
}


# ==========================================
# Classify individual room spatial zone
# ==========================================

def classify_room_spatial_zone(room):

    room_id = room["id"]

    room_type = room["type"]

    if room_type in INDOOR_SPACE_TYPES:

        zone = "indoor"

    elif room_type in OUTDOOR_SPACE_TYPES:

        zone = "outdoor"

    else:

        raise ValueError(
            f"{room_id}: Unsupported spatial "
            f"room type: {room_type}"
        )

    expected_outdoor = (
        zone == "outdoor"
    )

    actual_outdoor = room.get(
        "is_outdoor_space"
    )

    if not isinstance(actual_outdoor, bool):

        raise ValueError(
            f"{room_id}: Missing or invalid "
            f"outdoor classification."
        )

    if actual_outdoor != expected_outdoor:

        raise ValueError(
            f"{room_id}: Outdoor classification "
            f"does not match room type."
        )

    return {
        "room_id": room_id,
        "room_type": room_type,
        "zone": zone,
        "is_indoor": zone == "indoor",
        "is_outdoor": zone == "outdoor",
        "is_learned_room": room[
            "is_learned_room"
        ],
        "is_architectural_space": room[
            "is_architectural_space"
        ],
    }

# ==========================================
# Prepare indoor and outdoor space groups
# ==========================================

def prepare_spatial_zone_groups(context):

    indoor_room_ids = []

    outdoor_room_ids = []

    classifications = {}

    for room_id in context["room_ids"]:

        room = context["room_lookup"][room_id]

        classification = (
            classify_room_spatial_zone(room)
        )

        classifications[room_id] = (
            classification
        )

        if classification["is_indoor"]:

            indoor_room_ids.append(room_id)

        else:

            outdoor_room_ids.append(room_id)

    if not indoor_room_ids:

        raise ValueError(
            "At least one indoor room is required."
        )

    expected_ids = set(context["room_ids"])

    indoor_ids = set(indoor_room_ids)

    outdoor_ids = set(outdoor_room_ids)

    if indoor_ids & outdoor_ids:

        raise ValueError(
            "A room cannot belong to both zones."
        )

    if indoor_ids | outdoor_ids != expected_ids:

        raise ValueError(
            "Incomplete spatial zone classification."
        )

    return {
        "indoor_room_ids": indoor_room_ids,
        "outdoor_room_ids": outdoor_room_ids,
        "classifications": classifications,
        "total_rooms": len(expected_ids),
        "total_indoor_rooms": len(indoor_room_ids),
        "total_outdoor_rooms": len(outdoor_room_ids),
        "has_outdoor_spaces": bool(outdoor_room_ids),
    }



# ==========================================
# Calculate minimum spatial zone areas
# ==========================================

def calculate_spatial_zone_area_summary(
    context,
    zone_groups,
):

    indoor_minimum_area = 0

    outdoor_minimum_area = 0

    for room_id in zone_groups["indoor_room_ids"]:

        room = context["room_lookup"][room_id]

        bounds = (
            calculate_effective_practical_bounds(
                room
            )
        )

        indoor_minimum_area += bounds["min_area"]

    for room_id in zone_groups["outdoor_room_ids"]:

        room = context["room_lookup"][room_id]

        bounds = (
            calculate_effective_practical_bounds(
                room
            )
        )

        outdoor_minimum_area += bounds["min_area"]

    plot_area = (
        context["plot"]["width"]
        * context["plot"]["length"]
    )

    total_minimum_area = (
        indoor_minimum_area
        + outdoor_minimum_area
    )

    maximum_building_footprint_area = (
        plot_area - outdoor_minimum_area
    )

    return {
        "success": total_minimum_area <= plot_area,

        "plot_area": plot_area,

        "minimum_indoor_area": indoor_minimum_area,

        "minimum_outdoor_area": outdoor_minimum_area,

        "total_minimum_area": total_minimum_area,

        "maximum_building_footprint_area": (
            maximum_building_footprint_area
        ),

        "minimum_indoor_area_sqft": (
            indoor_minimum_area / 144
        ),

        "minimum_outdoor_area_sqft": (
            outdoor_minimum_area / 144
        ),

        "total_minimum_area_sqft": (
            total_minimum_area / 144
        ),

        "maximum_building_footprint_area_sqft": (
            maximum_building_footprint_area / 144
        ),

        "unit": "square_inch",
    }

# ==========================================
# Initialize spatial zone information
# ==========================================

def initialize_spatial_zone_information(context):

    if "spatial_zones" in context:

        raise ValueError(
            "Spatial zones have already "
            "been initialized."
        )

    zone_groups = prepare_spatial_zone_groups(
        context
    )

    area_summary = (
        calculate_spatial_zone_area_summary(
            context,
            zone_groups,
        )
    )

    if not area_summary["success"]:

        raise ValueError(
            "Insufficient plot area for minimum "
            "indoor and outdoor space requirements."
        )

    context["spatial_zones"] = {
        **zone_groups,
        "area_summary": area_summary,
    }

    return context

# ==========================================
# Building footprint constants
# ==========================================

BUILDING_FOOTPRINT_CATEGORY = "building_footprint"

BUILDING_GEOMETRY_KEYS = (
    "x",
    "y",
    "width",
    "length",
    "x_end",
    "y_end",
    "center_x2",
    "center_y2",
    "area",
)

# ==========================================
# Calculate building footprint bounds
# ==========================================

def calculate_building_footprint_bounds(context):

    if "spatial_zones" not in context:

        raise ValueError(
            "Spatial zones must be initialized first."
        )

    zones = context["spatial_zones"]

    plot_width = context["plot"]["width"]

    plot_length = context["plot"]["length"]

    indoor_bounds = []

    for room_id in zones["indoor_room_ids"]:

        room = context["room_lookup"][room_id]

        bounds = calculate_effective_practical_bounds(
            room
        )

        indoor_bounds.append(bounds)

    min_width = max(
        bounds["min_width"]
        for bounds in indoor_bounds
    )

    min_length = max(
        bounds["min_length"]
        for bounds in indoor_bounds
    )

    max_width = plot_width

    max_length = plot_length

    area_summary = zones["area_summary"]

    min_area = max(
        area_summary["minimum_indoor_area"],
        min_width * min_length,
    )

    max_area = min(
        area_summary[
            "maximum_building_footprint_area"
        ],
        plot_width * plot_length,
    )

    if min_width > max_width:

        raise ValueError(
            "Minimum building width exceeds plot width."
        )

    if min_length > max_length:

        raise ValueError(
            "Minimum building length exceeds plot length."
        )

    if min_area > max_area:

        raise ValueError(
            "Incompatible building footprint area bounds."
        )

    return {
        "min_width": min_width,
        "max_width": max_width,
        "min_length": min_length,
        "max_length": max_length,
        "min_area": min_area,
        "max_area": max_area,
        "unit": SOLVER_UNIT,
        "area_unit": "square_inch",
    }


# ==========================================
# Calculate building geometry domains
# ==========================================

def calculate_building_geometry_domains(
    context,
    bounds,
):

    plot_width = context["plot"]["width"]

    plot_length = context["plot"]["length"]

    min_width = bounds["min_width"]

    max_width = bounds["max_width"]

    min_length = bounds["min_length"]

    max_length = bounds["max_length"]

    return {
        "x": [
            0,
            plot_width - min_width,
        ],

        "y": [
            0,
            plot_length - min_length,
        ],

        "width": [
            min_width,
            max_width,
        ],

        "length": [
            min_length,
            max_length,
        ],

        "x_end": [
            min_width,
            plot_width,
        ],

        "y_end": [
            min_length,
            plot_length,
        ],

        "center_x2": [
            min_width,
            2 * plot_width - min_width,
        ],

        "center_y2": [
            min_length,
            2 * plot_length - min_length,
        ],

        "area": [
            bounds["min_area"],
            bounds["max_area"],
        ],
    }


# ==========================================
# Create building footprint variables
# ==========================================

def create_building_footprint_variables(context):

    validate_complete_geometry_model(context)

    if "spatial_zones" not in context:

        raise ValueError(
            "Spatial zones must be initialized first."
        )

    if "building_variables" in context:

        raise ValueError(
            "Building footprint variables already exist."
        )

    bounds = calculate_building_footprint_bounds(
        context
    )

    domains = calculate_building_geometry_domains(
        context,
        bounds,
    )

    model = context["model"]

    variables = {}

    # Create all nine integer variables.

    for key in BUILDING_GEOMETRY_KEYS:

        minimum, maximum = domains[key]

        variables[key] = model.new_int_var(
            minimum,
            maximum,
            f"building_{key}",
        )

    # Define building endpoints.

    model.add(
        variables["x_end"]
        == variables["x"] + variables["width"]
    )

    model.add(
        variables["y_end"]
        == variables["y"] + variables["length"]
    )

    # Define doubled center coordinates.

    model.add(
        variables["center_x2"]
        == 2 * variables["x"] + variables["width"]
    )

    model.add(
        variables["center_y2"]
        == 2 * variables["y"] + variables["length"]
    )

    # Define building area.

    model.add_multiplication_equality(
        variables["area"],
        [
            variables["width"],
            variables["length"],
        ],
    )

    # Create separate building intervals.

    variables["x_interval"] = (
        model.new_interval_var(
            variables["x"],
            variables["width"],
            variables["x_end"],
            "building_x_interval",
        )
    )

    variables["y_interval"] = (
        model.new_interval_var(
            variables["y"],
            variables["length"],
            variables["y_end"],
            "building_y_interval",
        )
    )

    # Store footprint information separately
    # from individual room geometry.

    context["building_variables"] = variables

    context["building_bounds"] = bounds

    context["building_domains"] = domains

    # Register geometry definitions.

    constraint_types = (
        "horizontal_endpoint",
        "vertical_endpoint",
        "horizontal_center",
        "vertical_center",
        "area_definition",
        "horizontal_interval",
        "vertical_interval",
    )

    for constraint_type in constraint_types:

        context["constraint_registry"].append({
            "type": constraint_type,
            "category": BUILDING_FOOTPRINT_CATEGORY,
            "space_id": "building_footprint",
        })

    validation_error = model.validate()

    if validation_error:

        raise ValueError(validation_error)

    return context


# ==========================================
# Building footprint variable summary
# ==========================================

def get_building_footprint_summary(context):

    if "building_variables" not in context:

        raise ValueError(
            "Building footprint variables do not exist."
        )

    bounds = context["building_bounds"]

    variables = context["building_variables"]

    constraints = [
        entry
        for entry in context["constraint_registry"]
        if entry.get("category")
        == BUILDING_FOOTPRINT_CATEGORY
    ]

    return {
        "geometry_variables": sum(
            key in variables
            for key in BUILDING_GEOMETRY_KEYS
        ),

        "interval_variables": sum(
            key in variables
            for key in (
                "x_interval",
                "y_interval",
            )
        ),

        "registered_constraints": len(
            constraints
        ),

        "minimum_width_ft": (
            bounds["min_width"] / 12
        ),

        "maximum_width_ft": (
            bounds["max_width"] / 12
        ),

        "minimum_length_ft": (
            bounds["min_length"] / 12
        ),

        "maximum_length_ft": (
            bounds["max_length"] / 12
        ),

        "minimum_area_sqft": (
            bounds["min_area"] / 144
        ),

        "maximum_area_sqft": (
            bounds["max_area"] / 144
        ),

        "total_indoor_rooms": (
            context["spatial_zones"][
                "total_indoor_rooms"
            ]
        ),

        "total_outdoor_rooms": (
            context["spatial_zones"][
                "total_outdoor_rooms"
            ]
        ),

        "domains": deepcopy(
            context["building_domains"]
        ),

        "unit": SOLVER_UNIT,
    }


# ==========================================
# Extract solved building footprint
# ==========================================

def extract_solved_building_footprint(
    context,
    solver,
):

    if "building_variables" not in context:

        raise ValueError(
            "Building footprint variables do not exist."
        )

    variables = context["building_variables"]

    result = {
        key: solver.value(variables[key])
        for key in BUILDING_GEOMETRY_KEYS
    }

    result.update({
        "x_ft": result["x"] / 12,

        "y_ft": result["y"] / 12,

        "width_ft": result["width"] / 12,

        "length_ft": result["length"] / 12,

        "area_sqft": result["area"] / 144,

        "center_x_ft": (
            result["center_x2"] / 24
        ),

        "center_y_ft": (
            result["center_y2"] / 24
        ),

        "unit": SOLVER_UNIT,

        "area_unit": "square_inch",
    })

    return result

# ==========================================
# Indoor containment constants
# ==========================================

INDOOR_CONTAINMENT_CATEGORY = "indoor_containment"

INDOOR_AREA_CATEGORY = "indoor_area_capacity"


# ==========================================
# Validate indoor containment prerequisites
# ==========================================

def validate_indoor_containment_prerequisites(context):

    validate_complete_geometry_model(context)

    if "spatial_zones" not in context:

        raise ValueError(
            "Spatial zones must be initialized first."
        )

    if "building_variables" not in context:

        raise ValueError(
            "Building footprint variables are required."
        )

    building = context["building_variables"]

    for key in BUILDING_GEOMETRY_KEYS:

        if key not in building:

            raise ValueError(
                f"Missing building variable: {key}"
            )

    zones = context["spatial_zones"]

    indoor_ids = zones["indoor_room_ids"]

    if not indoor_ids:

        raise ValueError(
            "At least one indoor room is required."
        )

    # Confirm classification consistency.

    current_groups = prepare_spatial_zone_groups(
        context
    )

    if set(indoor_ids) != set(
        current_groups["indoor_room_ids"]
    ):

        raise ValueError(
            "Indoor room classification mismatch."
        )

    for room_id in indoor_ids:

        if room_id not in context["room_variables"]:

            raise ValueError(
                f"{room_id}: Missing room geometry."
            )

        variables = context["room_variables"][room_id]

        for key in ("x", "y", "x_end", "y_end", "area"):

            if key not in variables:

                raise ValueError(
                    f"{room_id}: Missing variable {key}."
                )

    # Aggregate area capacity assumes
    # global room non-overlap.

    overlap_summary = get_global_non_overlap_summary(
        context
    )

    if not overlap_summary["non_overlap_applied"]:

        raise ValueError(
            "Global non-overlap must be applied first."
        )

    if not overlap_summary["all_rooms_covered"]:

        raise ValueError(
            "Global non-overlap coverage is incomplete."
        )

    return True



# ==========================================
# Add individual indoor containment
# ==========================================

def add_room_indoor_containment_constraints(
    context,
    room_id,
):

    validate_indoor_containment_prerequisites(
        context
    )

    if room_id not in context["room_variables"]:

        raise ValueError(
            f"Unknown room: {room_id}"
        )

    indoor_ids = context["spatial_zones"][
        "indoor_room_ids"
    ]

    if room_id not in indoor_ids:

        raise ValueError(
            f"{room_id}: Not an indoor room."
        )

    for entry in context["constraint_registry"]:

        if (
            entry.get("category")
            == INDOOR_CONTAINMENT_CATEGORY
            and entry.get("room_id") == room_id
        ):

            raise ValueError(
                f"{room_id}: Indoor containment "
                "constraints already exist."
            )

    model = context["model"]

    room = context["room_variables"][room_id]

    building = context["building_variables"]

    # Left boundary.

    model.add(
        room["x"] >= building["x"]
    )

    # Rear boundary.

    model.add(
        room["y"] >= building["y"]
    )

    # Right boundary.

    model.add(
        room["x_end"] <= building["x_end"]
    )

    # Front boundary.

    model.add(
        room["y_end"] <= building["y_end"]
    )

    boundaries = (
        "left",
        "rear",
        "right",
        "front",
    )

    for boundary in boundaries:

        context["constraint_registry"].append({
            "type": f"{boundary}_containment",
            "category": INDOOR_CONTAINMENT_CATEGORY,
            "room_id": room_id,
            "building_id": "building_footprint",
            "boundary": boundary,
        })

    return context


# ==========================================
# Add aggregate indoor area capacity
# ==========================================

def add_indoor_area_capacity_constraint(context):

    validate_indoor_containment_prerequisites(
        context
    )

    for entry in context["constraint_registry"]:

        if entry.get("category") == INDOOR_AREA_CATEGORY:

            raise ValueError(
                "Indoor area capacity already exists."
            )

    indoor_ids = context["spatial_zones"][
        "indoor_room_ids"
    ]

    covered_ids = {
        entry["room_id"]
        for entry in context["constraint_registry"]
        if entry.get("category")
        == INDOOR_CONTAINMENT_CATEGORY
    }

    if covered_ids != set(indoor_ids):

        raise ValueError(
            "All indoor containment constraints "
            "must be applied first."
        )

    model = context["model"]

    building = context["building_variables"]

    indoor_areas = [
        context["room_variables"][room_id]["area"]
        for room_id in indoor_ids
    ]

    model.add(
        sum(indoor_areas) <= building["area"]
    )

    context["constraint_registry"].append({
        "type": "total_indoor_area_capacity",
        "category": INDOOR_AREA_CATEGORY,
        "room_ids": list(indoor_ids),
        "building_id": "building_footprint",
        "unit": "square_inch",
    })

    return context


# ==========================================
# Apply all indoor containment constraints
# ==========================================

def add_all_indoor_containment_constraints(context):

    validate_indoor_containment_prerequisites(
        context
    )

    for entry in context["constraint_registry"]:

        if entry.get("category") in (
            INDOOR_CONTAINMENT_CATEGORY,
            INDOOR_AREA_CATEGORY,
        ):

            raise ValueError(
                "Indoor containment constraints "
                "have already been partially "
                "or completely applied."
            )

    indoor_ids = context["spatial_zones"][
        "indoor_room_ids"
    ]

    for room_id in indoor_ids:

        add_room_indoor_containment_constraints(
            context,
            room_id,
        )

    add_indoor_area_capacity_constraint(
        context
    )

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(validation_error)

    return context


# ==========================================
# Indoor containment summary
# ==========================================

def get_indoor_containment_summary(context):

    if "spatial_zones" not in context:

        raise ValueError(
            "Spatial zones have not been initialized."
        )

    zones = context["spatial_zones"]

    indoor_ids = zones["indoor_room_ids"]

    outdoor_ids = zones["outdoor_room_ids"]

    constraints = [
        entry
        for entry in context["constraint_registry"]
        if entry.get("category")
        == INDOOR_CONTAINMENT_CATEGORY
    ]

    capacity_constraints = [
        entry
        for entry in context["constraint_registry"]
        if entry.get("category")
        == INDOOR_AREA_CATEGORY
    ]

    room_coverage = {
        room_id: []
        for room_id in indoor_ids
    }

    for entry in constraints:

        room_id = entry["room_id"]

        if room_id in room_coverage:

            room_coverage[room_id].append(
                entry["boundary"]
            )

    required_boundaries = {
        "left",
        "rear",
        "right",
        "front",
    }

    covered_rooms = [
        room_id
        for room_id, boundaries
        in room_coverage.items()
        if (
            len(boundaries) == 4
            and set(boundaries) == required_boundaries
        )
    ]

    constrained_ids = {
        entry["room_id"]
        for entry in constraints
    }

    outdoor_rooms_constrained = sorted(
        constrained_ids & set(outdoor_ids)
    )

    return {
        "total_indoor_rooms": len(indoor_ids),

        "total_outdoor_rooms": len(outdoor_ids),

        "covered_indoor_rooms": len(covered_rooms),

        "containment_constraints": len(constraints),

        "area_capacity_constraints": len(
            capacity_constraints
        ),

        "total_constraints": (
            len(constraints)
            + len(capacity_constraints)
        ),

        "all_indoor_rooms_covered": (
            set(covered_rooms) == set(indoor_ids)
            and constrained_ids == set(indoor_ids)
            and len(constraints) == 4 * len(indoor_ids)
        ),

        "outdoor_rooms_constrained": (
            outdoor_rooms_constrained
        ),

        "room_coverage": room_coverage,

        "area_capacity_applied": (
            len(capacity_constraints) == 1
        ),
    }

# ==========================================
# Outdoor exclusion constants
# ==========================================

OUTDOOR_EXCLUSION_CATEGORY = "outdoor_exclusion"

OUTDOOR_AREA_CATEGORY = "outdoor_area_capacity"


# ==========================================
# Validate outdoor exclusion prerequisites
# ==========================================

def validate_outdoor_exclusion_prerequisites(context):

    validate_indoor_containment_prerequisites(
        context
    )

    indoor_summary = get_indoor_containment_summary(
        context
    )

    if not indoor_summary["all_indoor_rooms_covered"]:

        raise ValueError(
            "Indoor containment must be completed first."
        )

    if not indoor_summary["area_capacity_applied"]:

        raise ValueError(
            "Indoor area capacity constraint is missing."
        )

    if context.get("outdoor_exclusion_initialized"):

        raise ValueError(
            "Outdoor exclusion has already been initialized."
        )

    building = context["building_variables"]

    for key in ("x_interval", "y_interval"):

        if key not in building:

            raise ValueError(
                f"Missing building interval: {key}"
            )

    zones = context["spatial_zones"]

    current_groups = prepare_spatial_zone_groups(
        context
    )

    outdoor_ids = zones["outdoor_room_ids"]

    if set(outdoor_ids) != set(
        current_groups["outdoor_room_ids"]
    ):

        raise ValueError(
            "Outdoor room classification mismatch."
        )

    for room_id in outdoor_ids:

        if room_id not in context["room_variables"]:

            raise ValueError(
                f"{room_id}: Missing outdoor geometry."
            )

        variables = context["room_variables"][room_id]

        for key in (
            "x_interval",
            "y_interval",
            "area",
        ):

            if key not in variables:

                raise ValueError(
                    f"{room_id}: Missing variable {key}."
                )

    for entry in context["constraint_registry"]:

        if entry.get("category") in (
            OUTDOOR_EXCLUSION_CATEGORY,
            OUTDOOR_AREA_CATEGORY,
        ):

            raise ValueError(
                "Outdoor exclusion constraints already exist."
            )

    return True


# ==========================================
# Prepare outdoor exclusion intervals
# ==========================================

def prepare_outdoor_exclusion_intervals(context):

    building = context["building_variables"]

    outdoor_ids = context["spatial_zones"][
        "outdoor_room_ids"
    ]

    # Start with the building footprint.

    x_intervals = [
        building["x_interval"]
    ]

    y_intervals = [
        building["y_interval"]
    ]

    # Add only outdoor room intervals.

    for room_id in outdoor_ids:

        variables = context["room_variables"][room_id]

        x_intervals.append(
            variables["x_interval"]
        )

        y_intervals.append(
            variables["y_interval"]
        )

    return {
        "x_intervals": x_intervals,

        "y_intervals": y_intervals,

        "outdoor_room_ids": list(outdoor_ids),

        "total_spaces": len(outdoor_ids) + 1,
    }


# ==========================================
# Apply outdoor exclusion constraints
# ==========================================

def add_outdoor_exclusion_constraints(context):

    validate_outdoor_exclusion_prerequisites(
        context
    )

    outdoor_ids = context["spatial_zones"][
        "outdoor_room_ids"
    ]

    # Indoor-only houses do not need
    # outdoor exclusion constraints.

    if not outdoor_ids:

        context["outdoor_exclusion_initialized"] = True

        return context

    interval_groups = (
        prepare_outdoor_exclusion_intervals(
            context
        )
    )

    model = context["model"]

    # Prevent outdoor spaces from intersecting
    # the building footprint.

    model.add_no_overlap_2d(
        interval_groups["x_intervals"],
        interval_groups["y_intervals"],
    )

    context["constraint_registry"].append({
        "type": "building_outdoor_no_overlap_2d",

        "category": OUTDOOR_EXCLUSION_CATEGORY,

        "building_id": "building_footprint",

        "room_ids": list(outdoor_ids),

        "total_outdoor_rooms": len(outdoor_ids),

        "total_spaces": (
            interval_groups["total_spaces"]
        ),
    })

    # Strengthen the model with an explicit
    # total area capacity constraint.

    building = context["building_variables"]

    outdoor_areas = [
        context["room_variables"][room_id]["area"]
        for room_id in outdoor_ids
    ]

    plot_area = (
        context["plot"]["width"]
        * context["plot"]["length"]
    )

    model.add(
        building["area"]
        + sum(outdoor_areas)
        <= plot_area
    )

    context["constraint_registry"].append({
        "type": "building_outdoor_area_capacity",

        "category": OUTDOOR_AREA_CATEGORY,

        "building_id": "building_footprint",

        "room_ids": list(outdoor_ids),

        "maximum_area": plot_area,

        "unit": "square_inch",
    })

    validation_error = model.validate()

    if validation_error:

        raise ValueError(validation_error)

    context["outdoor_exclusion_initialized"] = True

    return context


# ==========================================
# Outdoor exclusion summary
# ==========================================

def get_outdoor_exclusion_summary(context):

    zones = context["spatial_zones"]

    outdoor_ids = set(
        zones["outdoor_room_ids"]
    )

    exclusion_constraints = [
        entry
        for entry in context["constraint_registry"]
        if entry.get("category")
        == OUTDOOR_EXCLUSION_CATEGORY
    ]

    capacity_constraints = [
        entry
        for entry in context["constraint_registry"]
        if entry.get("category")
        == OUTDOOR_AREA_CATEGORY
    ]

    covered_rooms = set()

    for entry in exclusion_constraints:

        covered_rooms.update(
            entry["room_ids"]
        )

    initialized = context.get(
        "outdoor_exclusion_initialized",
        False,
    )

    expected_constraints = (
        1 if outdoor_ids else 0
    )

    return {
        "initialized": initialized,

        "total_outdoor_rooms": len(outdoor_ids),

        "covered_outdoor_rooms": len(
            covered_rooms
        ),

        "covered_room_ids": sorted(
            covered_rooms
        ),

        "global_exclusion_constraints": len(
            exclusion_constraints
        ),

        "area_capacity_constraints": len(
            capacity_constraints
        ),

        "total_constraints": (
            len(exclusion_constraints)
            + len(capacity_constraints)
        ),

        "building_outdoor_pairs": len(
            covered_rooms
        ),

        "all_outdoor_rooms_covered": (
            initialized
            and covered_rooms == outdoor_ids
            and len(exclusion_constraints)
            == expected_constraints
            and len(capacity_constraints)
            == expected_constraints
        ),

        "exclusion_required": bool(outdoor_ids),

        "exclusion_applied": (
            len(exclusion_constraints) == 1
        ),
    }


# ==========================================
# Calculate rectangle containment violations
# ==========================================

def calculate_rectangle_containment_violations(
    inner,
    outer,
):

    violations = []

    boundaries = [
        (
            "left",
            outer["x"] - inner["x"],
        ),
        (
            "rear",
            outer["y"] - inner["y"],
        ),
        (
            "right",
            (
                inner["x"] + inner["width"]
                - outer["x"] - outer["width"]
            ),
        ),
        (
            "front",
            (
                inner["y"] + inner["length"]
                - outer["y"] - outer["length"]
            ),
        ),
    ]

    for boundary, overflow in boundaries:

        if overflow > 0:

            violations.append({
                "boundary": boundary,
                "overflow": overflow,
                "overflow_ft": overflow / 12,
                "unit": SOLVER_UNIT,
            })

    return violations


# ==========================================
# Calculate rectangle intersection
# ==========================================

def calculate_building_rectangle_intersection(
    rectangle,
    building,
):

    overlap_width = max(
        0,
        min(
            rectangle["x"] + rectangle["width"],
            building["x"] + building["width"],
        )
        - max(
            rectangle["x"],
            building["x"],
        ),
    )

    overlap_length = max(
        0,
        min(
            rectangle["y"] + rectangle["length"],
            building["y"] + building["length"],
        )
        - max(
            rectangle["y"],
            building["y"],
        ),
    )

    overlap_area = (
        overlap_width * overlap_length
    )

    return {
        "has_overlap": overlap_area > 0,

        "overlap_width": overlap_width,

        "overlap_length": overlap_length,

        "overlap_area": overlap_area,

        "overlap_area_sqft": overlap_area / 144,

        "area_unit": "square_inch",
    }


# ==========================================
# Verify building footprint geometry
# ==========================================

def verify_building_footprint_geometry(
    context,
    building,
):

    violations = []

    plot = {
        "x": 0,
        "y": 0,
        "width": context["plot"]["width"],
        "length": context["plot"]["length"],
    }

    bounds = calculate_building_footprint_bounds(
        context
    )

    # Check positive dimensions.

    for axis in ("width", "length"):

        if building[axis] <= 0:

            violations.append({
                "type": "invalid_building_dimension",
                "axis": axis,
                "actual": building[axis],
            })

        if not (
            bounds[f"min_{axis}"]
            <= building[axis]
            <= bounds[f"max_{axis}"]
        ):

            violations.append({
                "type": "building_dimension_violation",
                "axis": axis,
                "actual": building[axis],
                "minimum": bounds[f"min_{axis}"],
                "maximum": bounds[f"max_{axis}"],
            })

    # Recalculate geometry independently.

    expected_values = {
        "x_end": (
            building["x"] + building["width"]
        ),
        "y_end": (
            building["y"] + building["length"]
        ),
        "center_x2": (
            2 * building["x"] + building["width"]
        ),
        "center_y2": (
            2 * building["y"] + building["length"]
        ),
        "area": (
            building["width"] * building["length"]
        ),
    }

    for key, expected in expected_values.items():

        if building[key] != expected:

            violations.append({
                "type": "building_geometry_mismatch",
                "variable": key,
                "actual": building[key],
                "expected": expected,
            })

    # Verify plot containment.

    boundary_violations = (
        calculate_rectangle_containment_violations(
            building,
            plot,
        )
    )

    for violation in boundary_violations:

        violations.append({
            "type": "building_plot_overflow",
            **violation,
        })

    # Verify mandatory footprint area bounds.

    actual_area = expected_values["area"]

    if not (
        bounds["min_area"]
        <= actual_area
        <= bounds["max_area"]
    ):

        violations.append({
            "type": "building_area_violation",
            "actual": actual_area,
            "minimum": bounds["min_area"],
            "maximum": bounds["max_area"],
        })

    return {
        "success": not violations,

        "violation_count": len(violations),

        "violations": violations,

        "actual_area": actual_area,

        "actual_area_sqft": actual_area / 144,
    }


# ==========================================
# Extract spatial verification rectangles
# ==========================================

def extract_spatial_verification_rectangles(
    context,
    solver,
):

    rectangles = {}

    for room_id in context["room_ids"]:

        variables = context["room_variables"][room_id]

        rectangle = {
            key: solver.value(variables[key])
            for key in (
                "x",
                "y",
                "width",
                "length",
            )
        }

        rectangle["room_id"] = room_id

        rectangle["room_type"] = (
            context["room_lookup"][room_id]["type"]
        )

        rectangle["area"] = (
            rectangle["width"]
            * rectangle["length"]
        )

        rectangles[room_id] = rectangle

    return rectangles


# ==========================================
# Independently verify spatial separation
# ==========================================

def verify_spatial_separation_geometry(
    context,
    building,
    rectangles,
    require_constraint_coverage=True,
):

    violations = []

    indoor_results = []

    outdoor_results = []

    indoor_area = 0

    outdoor_area = 0

    total_outdoor_overlap_area = 0

    # Reclassify rooms independently.

    zones = prepare_spatial_zone_groups(context)

    expected_ids = set(context["room_ids"])

    if set(rectangles) != expected_ids:

        raise ValueError(
            "Incomplete or unexpected room geometry."
        )

    # Verify the building itself.

    building_report = (
        verify_building_footprint_geometry(
            context,
            building,
        )
    )

    violations.extend(
        building_report["violations"]
    )

    building_area = (
        building["width"] * building["length"]
    )

    plot_area = (
        context["plot"]["width"]
        * context["plot"]["length"]
    )

    # Verify each room's basic geometry.

    plot_rectangle = {
        "x": 0,
        "y": 0,
        "width": context["plot"]["width"],
        "length": context["plot"]["length"],
    }

    for room_id, rectangle in rectangles.items():

        if (
            rectangle["width"] <= 0
            or rectangle["length"] <= 0
        ):

            violations.append({
                "type": "invalid_room_dimensions",
                "room_id": room_id,
            })

        actual_area = (
            rectangle["width"]
            * rectangle["length"]
        )

        if rectangle.get("area") != actual_area:

            violations.append({
                "type": "room_area_mismatch",
                "room_id": room_id,
                "actual": rectangle.get("area"),
                "expected": actual_area,
            })

        plot_violations = (
            calculate_rectangle_containment_violations(
                rectangle,
                plot_rectangle,
            )
        )

        for violation in plot_violations:

            violations.append({
                "type": "room_plot_overflow",
                "room_id": room_id,
                **violation,
            })

    # Verify indoor containment.

    for room_id in zones["indoor_room_ids"]:

        rectangle = rectangles[room_id]

        room_violations = (
            calculate_rectangle_containment_violations(
                rectangle,
                building,
            )
        )

        for violation in room_violations:

            violations.append({
                "type": "indoor_containment_violation",
                "room_id": room_id,
                **violation,
            })

        actual_area = (
            rectangle["width"]
            * rectangle["length"]
        )

        indoor_area += actual_area

        indoor_results.append({
            "room_id": room_id,

            "contained": not room_violations,

            "area_sqft": actual_area / 144,

            "violations": room_violations,
        })

    # Verify outdoor exclusion.

    for room_id in zones["outdoor_room_ids"]:

        rectangle = rectangles[room_id]

        intersection = (
            calculate_building_rectangle_intersection(
                rectangle,
                building,
            )
        )

        if intersection["has_overlap"]:

            violations.append({
                "type": "outdoor_building_overlap",
                "room_id": room_id,
                **intersection,
            })

        total_outdoor_overlap_area += (
            intersection["overlap_area"]
        )

        actual_area = (
            rectangle["width"]
            * rectangle["length"]
        )

        outdoor_area += actual_area

        outdoor_results.append({
            "room_id": room_id,

            "outside_building": (
                not intersection["has_overlap"]
            ),

            "area_sqft": actual_area / 144,

            "intersection": intersection,
        })

    # Verify indoor area capacity.

    if indoor_area > building_area:

        violations.append({
            "type": "indoor_area_capacity_violation",
            "actual": indoor_area,
            "maximum": building_area,
        })

    # Verify outdoor area capacity.

    if building_area + outdoor_area > plot_area:

        violations.append({
            "type": "outdoor_area_capacity_violation",
            "actual": building_area + outdoor_area,
            "maximum": plot_area,
        })

    # Verify constraint coverage separately.

    indoor_summary = (
        get_indoor_containment_summary(context)
    )

    outdoor_summary = (
        get_outdoor_exclusion_summary(context)
    )

    indoor_coverage = (
        indoor_summary["all_indoor_rooms_covered"]
        and indoor_summary["area_capacity_applied"]
    )

    outdoor_coverage = (
        outdoor_summary["all_outdoor_rooms_covered"]
    )

    geometry_valid = not violations

    if require_constraint_coverage:

        if not indoor_coverage:

            violations.append({
                "type": "missing_indoor_constraint_coverage",
            })

        if not outdoor_coverage:

            violations.append({
                "type": "missing_outdoor_constraint_coverage",
            })

    return {
        "success": not violations,

        "geometry_valid": geometry_valid,

        "building_valid": building_report["success"],

        "checked_indoor_rooms": len(indoor_results),

        "checked_outdoor_rooms": len(outdoor_results),

        "checked_rooms": (
            len(indoor_results)
            + len(outdoor_results)
        ),

        "indoor_constraint_coverage": indoor_coverage,

        "outdoor_constraint_coverage": outdoor_coverage,

        "violation_count": len(violations),

        "violations": violations,

        "indoor_results": indoor_results,

        "outdoor_results": outdoor_results,

        "building_area_sqft": building_area / 144,

        "indoor_area_sqft": indoor_area / 144,

        "outdoor_area_sqft": outdoor_area / 144,

        "unallocated_building_area_sqft": (
            building_area - indoor_area
        ) / 144,

        "total_outdoor_overlap_area_sqft": (
            total_outdoor_overlap_area / 144
        ),

        "plot_area_sqft": plot_area / 144,

        "unallocated_plot_area_sqft": (
            plot_area - building_area - outdoor_area
        ) / 144,
    }


# ==========================================
# Verify solved spatial separation
# ==========================================

def verify_solved_spatial_separation(
    context,
    solver,
    require_constraint_coverage=True,
):

    building = extract_solved_building_footprint(
        context,
        solver,
    )

    rectangles = (
        extract_spatial_verification_rectangles(
            context,
            solver,
        )
    )

    return verify_spatial_separation_geometry(
        context,
        building,
        rectangles,
        require_constraint_coverage=(
            require_constraint_coverage
        ),
    )

# ==========================================
# Fundamental model constants
# ==========================================

FUNDAMENTAL_MODEL_VERSION = "1.0"

FUNDAMENTAL_MODEL_STAGE = "fundamental_geometry"


# ==========================================
# Validate fundamental constraint coverage
# ==========================================

def validate_fundamental_constraint_coverage(context):

    validate_complete_geometry_model(context)

    validate_mandatory_area_domains(context)

    boundary_summary = (
        get_boundary_constraint_summary(context)
    )

    practical_summary = (
        get_practical_dimension_summary(context)
    )

    overlap_summary = (
        get_global_non_overlap_summary(context)
    )

    indoor_summary = (
        get_indoor_containment_summary(context)
    )

    outdoor_summary = (
        get_outdoor_exclusion_summary(context)
    )

    total_rooms = len(context["room_ids"])

    indoor_count = len(
        context["spatial_zones"]["indoor_room_ids"]
    )

    outdoor_count = len(
        context["spatial_zones"]["outdoor_room_ids"]
    )

    checks = {
        "plot_boundaries": (
            boundary_summary["all_rooms_covered"]
            and boundary_summary[
                "total_boundary_constraints"
            ] == 2 * total_rooms
        ),

        "mandatory_areas": True,

        "practical_dimensions": (
            practical_summary["all_rooms_covered"]
            and practical_summary[
                "total_practical_constraints"
            ] == 4 * total_rooms
        ),

        "global_non_overlap": (
            overlap_summary["all_rooms_covered"]
            and overlap_summary["non_overlap_applied"]
        ),

        "spatial_zones": (
            indoor_count + outdoor_count
            == total_rooms
        ),

        "building_footprint": (
            bool(context.get("building_variables"))
        ),

        "indoor_containment": (
            indoor_summary["all_indoor_rooms_covered"]
            and indoor_summary["area_capacity_applied"]
            and indoor_summary["total_constraints"]
            == 4 * indoor_count + 1
        ),

        "outdoor_exclusion": (
            outdoor_summary["all_outdoor_rooms_covered"]
            and outdoor_summary["total_constraints"]
            == (2 if outdoor_count else 0)
        ),
    }

    failed_checks = [
        name
        for name, passed in checks.items()
        if not passed
    ]

    return {
        "success": not failed_checks,

        "total_checks": len(checks),

        "passed_checks": sum(checks.values()),

        "failed_checks": failed_checks,

        "checks": checks,
    }


# ==========================================
# Build complete fundamental geometry model
# ==========================================

def build_fundamental_geometry_model(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):

    # Step 1: Initialize geometry.

    context = build_geometry_model(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    # Step 2: Preliminary feasibility.

    preliminary = (
        check_preliminary_spatial_feasibility(
            context
        )
    )

    if not preliminary["success"]:

        raise ValueError(
            "Preliminary spatial feasibility failed: "
            f"{preliminary['violations']}"
        )

    context["preliminary_feasibility"] = (
        preliminary
    )

    # Step 3: Fundamental room constraints.

    add_all_plot_boundary_constraints(context)

    validate_mandatory_area_domains(context)

    add_all_practical_dimension_constraints(
        context
    )

    add_global_non_overlap_constraint(context)

    # Step 4: Spatial zones and footprint.

    initialize_spatial_zone_information(context)

    create_building_footprint_variables(context)

    # Step 5: Indoor and outdoor separation.

    add_all_indoor_containment_constraints(
        context
    )

    add_outdoor_exclusion_constraints(context)

    # Step 6: Validate constraint coverage.

    coverage = (
        validate_fundamental_constraint_coverage(
            context
        )
    )

    if not coverage["success"]:

        raise ValueError(
            "Incomplete fundamental constraints: "
            f"{coverage['failed_checks']}"
        )

    # Step 7: Validate CP-SAT model.

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            f"Invalid fundamental model: "
            f"{validation_error}"
        )

    # Step 8: Store model metadata.

    context["fundamental_model"] = {
        "version": FUNDAMENTAL_MODEL_VERSION,

        "stage": FUNDAMENTAL_MODEL_STAGE,

        "initialized": True,

        "coverage": coverage,
    }

    return context


# ==========================================
# Fundamental model statistics
# ==========================================

def get_fundamental_model_statistics(context):

    metadata = context.get("fundamental_model")

    if not metadata or not metadata["initialized"]:

        raise ValueError(
            "Fundamental model is not initialized."
        )

    coverage = (
        validate_fundamental_constraint_coverage(
            context
        )
    )

    zones = context["spatial_zones"]

    indoor_count = len(zones["indoor_room_ids"])

    outdoor_count = len(zones["outdoor_room_ids"])

    category_counts = {}

    for entry in context["constraint_registry"]:

        category = entry["category"]

        category_counts[category] = (
            category_counts.get(category, 0) + 1
        )

    return {
        "version": metadata["version"],

        "stage": metadata["stage"],

        "total_rooms": len(context["room_ids"]),

        "indoor_rooms": indoor_count,

        "outdoor_rooms": outdoor_count,

        "room_geometry_variables": (
            9 * len(context["room_ids"])
        ),

        "building_geometry_variables": 9,

        "room_intervals": (
            2 * len(context["room_ids"])
        ),

        "building_intervals": 2,

        "model_variable_count": len(
            context["model"].proto.variables
        ),

        "model_constraint_count": len(
            context["model"].proto.constraints
        ),

        "registered_constraint_count": len(
            context["constraint_registry"]
        ),

        "constraint_categories": category_counts,

        "preliminary_status": context[
            "preliminary_feasibility"
        ]["status"],

        "coverage": coverage,

        "model_valid": (
            not context["model"].validate()
        ),

        "warnings": list(context["warnings"]),
    }

# ==========================================
# Fundamental verification constants
# ==========================================

FUNDAMENTAL_VERIFICATION_VERSION = "1.0"

FUNDAMENTAL_VERIFICATION_CHECKS = (
    "plot_containment",
    "mandatory_areas",
    "practical_dimensions",
    "global_non_overlap",
    "spatial_separation",
)

# ==========================================
# Combine fundamental verification reports
# ==========================================

def combine_fundamental_verification_reports(
    reports,
    coverage,
):

    expected_checks = set(
        FUNDAMENTAL_VERIFICATION_CHECKS
    )

    if set(reports) != expected_checks:

        raise ValueError(
            "Incomplete or unexpected "
            "fundamental verification reports."
        )

    failed_checks = []

    combined_violations = []

    check_results = {}

    # Process each geometric verification report.

    for check_name in FUNDAMENTAL_VERIFICATION_CHECKS:

        report = reports[check_name]

        passed = report["success"]

        violations = report["violations"]

        if not isinstance(passed, bool):

            raise ValueError(
                f"Invalid verification status: "
                f"{check_name}"
            )

        if report["violation_count"] != len(violations):

            raise ValueError(
                f"Inconsistent violation count: "
                f"{check_name}"
            )

        if passed and violations:

            raise ValueError(
                f"Successful check contains violations: "
                f"{check_name}"
            )

        check_results[check_name] = passed

        if not passed:

            failed_checks.append(check_name)

        for violation in violations:

            combined_violations.append({
                **deepcopy(violation),

                "verification_check": check_name,
            })

    # Keep model coverage separate from geometry.

    coverage_valid = coverage["success"]

    if not coverage_valid:

        failed_checks.append(
            "constraint_coverage"
        )

        for failed_constraint in coverage[
            "failed_checks"
        ]:

            combined_violations.append({
                "type": "missing_constraint_coverage",

                "constraint": failed_constraint,

                "verification_check":
                    "constraint_coverage",
            })

    geometry_valid = all(
        check_results.values()
    )

    return {
        "version":
            FUNDAMENTAL_VERIFICATION_VERSION,

        "success": (
            geometry_valid and coverage_valid
        ),

        "geometry_valid": geometry_valid,

        "constraint_coverage_valid":
            coverage_valid,

        "total_geometry_checks":
            len(check_results),

        "passed_geometry_checks":
            sum(check_results.values()),

        "failed_geometry_checks": [
            name
            for name, passed in check_results.items()
            if not passed
        ],

        "total_coverage_checks":
            coverage["total_checks"],

        "passed_coverage_checks":
            coverage["passed_checks"],

        "failed_checks": failed_checks,

        "check_results": check_results,

        "violation_count":
            len(combined_violations),

        "violations": combined_violations,

        "coverage": deepcopy(coverage),

        "reports": deepcopy(reports),
    }


# ==========================================
# Generate fundamental area statistics
# ==========================================

def get_fundamental_verification_area_summary(
    separation_report,
):

    plot_area = separation_report[
        "plot_area_sqft"
    ]

    building_area = separation_report[
        "building_area_sqft"
    ]

    indoor_area = separation_report[
        "indoor_area_sqft"
    ]

    outdoor_area = separation_report[
        "outdoor_area_sqft"
    ]

    return {
        "plot_area_sqft": plot_area,

        "building_area_sqft": building_area,

        "indoor_area_sqft": indoor_area,

        "outdoor_area_sqft": outdoor_area,

        "allocated_plot_area_sqft": (
            building_area + outdoor_area
        ),

        "unallocated_building_area_sqft":
            separation_report[
                "unallocated_building_area_sqft"
            ],

        "unallocated_plot_area_sqft":
            separation_report[
                "unallocated_plot_area_sqft"
            ],

        "building_utilization_percent": (
            indoor_area / building_area * 100
            if building_area > 0
            else None
        ),

        "plot_utilization_percent": (
            (building_area + outdoor_area)
            / plot_area * 100
            if plot_area > 0
            else None
        ),

        "outdoor_overlap_area_sqft":
            separation_report[
                "total_outdoor_overlap_area_sqft"
            ],

        "unit": "sqft",
    }


# ==========================================
# Verify complete fundamental geometry
# ==========================================

def verify_fundamental_geometry(
    context,
    solver,
):

    metadata = context.get(
        "fundamental_model"
    )

    if not metadata or not metadata.get(
        "initialized"
    ):

        raise ValueError(
            "Fundamental model is not initialized."
        )

    # Reject verification when no solution exists.

    status_name = solver.status_name(
        solver.response_proto.status
    )

    if status_name not in (
        "OPTIMAL",
        "FEASIBLE",
    ):

        raise ValueError(
            "Cannot verify geometry without "
            f"a valid solution: {status_name}"
        )

    # Recheck fundamental constraint coverage.

    coverage = (
        validate_fundamental_constraint_coverage(
            context
        )
    )

    # Run all independent geometry verifiers.

    reports = {
        "plot_containment":
            verify_solved_plot_containment(
                context,
                solver,
            ),

        "mandatory_areas":
            verify_solved_mandatory_areas(
                context,
                solver,
            ),

        "practical_dimensions":
            verify_solved_practical_dimensions(
                context,
                solver,
            ),

        "global_non_overlap":
            verify_solved_non_overlap(
                context,
                solver,
            ),

        "spatial_separation":
            verify_solved_spatial_separation(
                context,
                solver,
                require_constraint_coverage=False,
            ),
    }

    # Combine all verification reports.

    result = (
        combine_fundamental_verification_reports(
            reports,
            coverage,
        )
    )

    separation = reports[
        "spatial_separation"
    ]

    result["solver_status"] = status_name

    result["model_stage"] = (
        FUNDAMENTAL_MODEL_STAGE
    )

    result["total_rooms"] = len(
        context["room_ids"]
    )

    result["indoor_rooms"] = separation[
        "checked_indoor_rooms"
    ]

    result["outdoor_rooms"] = separation[
        "checked_outdoor_rooms"
    ]

    result["area_summary"] = (
        get_fundamental_verification_area_summary(
            separation
        )
    )

    result["area_summary_verified"] = (
        result["geometry_valid"]
    )

    result["warnings"] = list(
        context["warnings"]
    )

    return result

# ==========================================
# Fundamental solver execution constants
# ==========================================

FUNDAMENTAL_EXECUTION_VERSION = "1.0"

SOLUTION_AVAILABLE_STATUSES = {
    "OPTIMAL",
    "FEASIBLE",
}

# ==========================================
# Interpret CP-SAT solver status
# ==========================================

def interpret_solver_status(status_name):

    status_information = {
        "OPTIMAL": {
            "solution_available": True,
            "optimality_proven": True,
            "infeasibility_proven": False,
            "message": (
                "A solution satisfying the current "
                "solver model was found."
            ),
        },

        "FEASIBLE": {
            "solution_available": True,
            "optimality_proven": False,
            "infeasibility_proven": False,
            "message": (
                "A feasible solution was found, "
                "but optimality was not established."
            ),
        },

        "INFEASIBLE": {
            "solution_available": False,
            "optimality_proven": False,
            "infeasibility_proven": True,
            "message": (
                "No solution satisfies all "
                "constraints in the current model."
            ),
        },

        "UNKNOWN": {
            "solution_available": False,
            "optimality_proven": False,
            "infeasibility_proven": False,
            "message": (
                "The solver could not establish "
                "a conclusive result."
            ),
        },

        "MODEL_INVALID": {
            "solution_available": False,
            "optimality_proven": False,
            "infeasibility_proven": False,
            "message": (
                "The mathematical solver model "
                "is invalid."
            ),
        },
    }

    if status_name not in status_information:

        raise ValueError(
            f"Unsupported solver status: {status_name}"
        )

    return {
        "status": status_name,
        **deepcopy(status_information[status_name]),
    }


# ==========================================
# Extract solver execution statistics
# ==========================================

def get_solver_execution_statistics(solver):

    response = solver.response_proto

    return {
        "wall_time_seconds": float(
            response.wall_time
        ),

        "user_time_seconds": float(
            response.user_time
        ),

        "deterministic_time": float(
            response.deterministic_time
        ),

        "num_conflicts": int(
            response.num_conflicts
        ),

        "num_branches": int(
            response.num_branches
        ),

        "num_booleans": int(
            response.num_booleans
        ),
    }


# ==========================================
# Create fundamental execution result
# ==========================================

def create_fundamental_execution_result(
    context,
    status_name,
    verification=None,
    statistics=None,
    diagnostics=None,
):

    status_info = interpret_solver_status(
        status_name
    )

    solution_available = status_info[
        "solution_available"
    ]

    if (
        verification is not None
        and not solution_available
    ):

        raise ValueError(
            "Verification cannot be attached "
            "when no solution is available."
        )

    verification_performed = (
        verification is not None
    )

    geometry_verified = (
        verification_performed
        and verification["geometry_valid"]
    )

    success = (
        solution_available
        and verification_performed
        and verification["success"]
    )

    return {
        "version": FUNDAMENTAL_EXECUTION_VERSION,

        "stage": FUNDAMENTAL_MODEL_STAGE,

        "success": success,

        "solver_status": status_name,

        "solution_available":
            solution_available,

        "optimality_proven":
            status_info["optimality_proven"],

        "infeasibility_proven":
            status_info["infeasibility_proven"],

        "verification_performed":
            verification_performed,

        "geometry_verified":
            geometry_verified,

        "message": status_info["message"],

        "total_rooms": len(
            context["room_ids"]
        ),

        "verification": deepcopy(
            verification
        ),

        "statistics": deepcopy(
            statistics
        ),

        "diagnostics": list(
            diagnostics or []
        ),

        "warnings": list(
            context["warnings"]
        ),
    }


# ==========================================
# Execute fundamental geometry solver
# ==========================================

def execute_fundamental_solver(context):

    metadata = context.get(
        "fundamental_model"
    )

    if not metadata or not metadata.get(
        "initialized"
    ):

        raise ValueError(
            "Fundamental model is not initialized."
        )

    # Step 1: Validate mathematical model.

    validation_error = context["model"].validate()

    if validation_error:

        return {
            "solver": None,

            "result": (
                create_fundamental_execution_result(
                    context,
                    "MODEL_INVALID",
                    diagnostics=[
                        validation_error
                    ],
                )
            ),
        }

    # Step 2: Validate constraint coverage.

    coverage = (
        validate_fundamental_constraint_coverage(
            context
        )
    )

    if not coverage["success"]:

        raise ValueError(
            "Incomplete fundamental constraints: "
            f"{coverage['failed_checks']}"
        )

    # Step 3: Initialize solver.

    solver = create_cp_sat_solver(
        context["config"]
    )

    # Step 4: Execute solver.

    status = solver.solve(
        context["model"]
    )

    # Pass status explicitly to avoid the
    # OR-Tools compatibility issue.

    status_name = solver.status_name(
        status
    )

    statistics = (
        get_solver_execution_statistics(
            solver
        )
    )

    verification = None

    diagnostics = []

    # Step 5: Verify only available solutions.

    if status_name in SOLUTION_AVAILABLE_STATUSES:

        verification = (
            verify_fundamental_geometry(
                context,
                solver,
            )
        )

        if not verification["success"]:

            diagnostics.append(
                "Independent fundamental geometry "
                "verification failed."
            )

    elif status_name == "INFEASIBLE":

        diagnostics.append(
            "Review plot dimensions, mandatory "
            "room sizes and geometric constraints."
        )

    elif status_name == "UNKNOWN":

        diagnostics.append(
            "No conclusive solution was established. "
            "Review the solver time limit and "
            "model complexity."
        )

    elif status_name == "MODEL_INVALID":

        diagnostics.append(
            "Review mathematical model construction."
        )

    # Step 6: Generate structured result.

    result = create_fundamental_execution_result(
        context,
        status_name,
        verification=verification,
        statistics=statistics,
        diagnostics=diagnostics,
    )

    return {
        "solver": solver,
        "result": result,
    }


# ==========================================
# Build and solve fundamental geometry
# ==========================================

def solve_fundamental_geometry(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):

    context = build_fundamental_geometry_model(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    execution = execute_fundamental_solver(
        context
    )

    return {
        "context": context,

        "solver": execution["solver"],

        "result": execution["result"],
    }

# ==========================================
# Safe solver application statuses
# ==========================================

SAFE_SOLVER_VERSION = "1.0"

SAFE_SOLVER_STATUSES = {
    "SUCCESS",
    "MODEL_BUILD_REJECTED",
    "INFEASIBLE",
    "UNKNOWN",
    "MODEL_INVALID",
    "VERIFICATION_FAILED",
    "EXECUTION_ERROR",
    "INTERNAL_ERROR",
}

# ==========================================
# Classify solver execution outcome
# ==========================================

def classify_fundamental_execution(result):

    solver_status = result["solver_status"]

    if result["success"]:

        return "SUCCESS"

    if solver_status == "INFEASIBLE":

        return "INFEASIBLE"

    if solver_status == "UNKNOWN":

        return "UNKNOWN"

    if solver_status == "MODEL_INVALID":

        return "MODEL_INVALID"

    if (
        result["solution_available"]
        and result["verification_performed"]
    ):

        return "VERIFICATION_FAILED"

    return "EXECUTION_ERROR"


# ==========================================
# Create safe solver response
# ==========================================

def create_safe_solver_response(
    application_status,
    phase,
    message,
    execution_result=None,
    error_type=None,
    error_detail=None,
):

    if application_status not in SAFE_SOLVER_STATUSES:

        raise ValueError(
            f"Unsupported application status: "
            f"{application_status}"
        )

    success = application_status == "SUCCESS"

    if success and (
        execution_result is None
        or not execution_result["success"]
    ):

        raise ValueError(
            "A successful response requires "
            "a verified execution result."
        )

    solver_status = (
        execution_result["solver_status"]
        if execution_result is not None
        else None
    )

    return {
        "version": SAFE_SOLVER_VERSION,

        "success": success,

        "application_status": application_status,

        "phase": phase,

        "solver_status": solver_status,

        "message": message,

        "execution_result": deepcopy(
            execution_result
        ),

        "error": (
            {
                "type": error_type,
                "detail": error_detail,
            }
            if error_type is not None
            else None
        ),
    }


# ==========================================
# Safe fundamental geometry solver
# ==========================================

def safely_solve_fundamental_geometry(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):

    context = None

    # Phase 1: Model construction.

    try:

        context = build_fundamental_geometry_model(
            raw_spec,
            config=config,
            geometry_priors=geometry_priors,
            physical_priors=physical_priors,
        )

    except ValueError as error:

        return {
            "context": None,

            "solver": None,

            "result": create_safe_solver_response(
                application_status=(
                    "MODEL_BUILD_REJECTED"
                ),

                phase="model_construction",

                message=(
                    "The fundamental geometry "
                    "model could not be constructed."
                ),

                error_type=type(error).__name__,

                error_detail=str(error),
            ),
        }

    except Exception as error:

        return {
            "context": None,

            "solver": None,

            "result": create_safe_solver_response(
                application_status="INTERNAL_ERROR",

                phase="model_construction",

                message=(
                    "An unexpected model "
                    "construction error occurred."
                ),

                error_type=type(error).__name__,

                error_detail=str(error),
            ),
        }

    # Phase 2: Solver execution.

    try:

        execution = execute_fundamental_solver(
            context
        )

        execution_result = execution["result"]

        application_status = (
            classify_fundamental_execution(
                execution_result
            )
        )

        phase = (
            "completed"
            if application_status == "SUCCESS"
            else "verification"
            if application_status == "VERIFICATION_FAILED"
            else "solver_execution"
        )

        message = execution_result["message"]

        if application_status == "VERIFICATION_FAILED":

            message = (
                "A solver solution was found, "
                "but independent verification failed."
            )

        return {
            "context": context,

            "solver": execution["solver"],

            "result": create_safe_solver_response(
                application_status=application_status,

                phase=phase,

                message=message,

                execution_result=execution_result,
            ),
        }

    except Exception as error:

        return {
            "context": context,

            "solver": None,

            "result": create_safe_solver_response(
                application_status="EXECUTION_ERROR",

                phase="solver_execution",

                message=(
                    "An unexpected solver "
                    "execution error occurred."
                ),

                error_type=type(error).__name__,

                error_detail=str(error),
            ),
        }

# ==========================================
# Directional relationship foundations
# ==========================================

HORIZONTAL_RELATIONSHIP_TYPES = {
    "left_of",
    "right_of",
}

VERTICAL_RELATIONSHIP_TYPES = {
    "behind",
    "in_front_of",
}

REGIONAL_RELATIONSHIP_TYPES = {
    "located_in",
}

CENTRAL_RELATIONSHIP_TYPES = {
    "central",
}

DIRECTIONAL_RELATIONSHIP_TYPES = (
    HORIZONTAL_RELATIONSHIP_TYPES
    | VERTICAL_RELATIONSHIP_TYPES
    | REGIONAL_RELATIONSHIP_TYPES
    | CENTRAL_RELATIONSHIP_TYPES
)

SUPPORTED_DIRECTIONAL_LOCATIONS = {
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

DIRECTIONAL_GEOMETRY_KEYS = (
    "x",
    "y",
    "width",
    "length",
    "x_end",
    "y_end",
    "center_x2",
    "center_y2",
)

DIRECTIONAL_RELATIONSHIP_VERSION = "1.0"

def classify_directional_relationship(
    relationship_type,
):

    if relationship_type in (
        HORIZONTAL_RELATIONSHIP_TYPES
    ):
        return "horizontal"

    if relationship_type in (
        VERTICAL_RELATIONSHIP_TYPES
    ):
        return "vertical"

    if relationship_type in (
        REGIONAL_RELATIONSHIP_TYPES
    ):
        return "regional"

    if relationship_type in (
        CENTRAL_RELATIONSHIP_TYPES
    ):
        return "central"

    return None
def validate_directional_prerequisites(context):

    validate_complete_geometry_model(context)

    metadata = context.get(
        "fundamental_model",
        {},
    )

    if not metadata.get("initialized"):

        raise ValueError(
            "Fundamental geometry model "
            "must be initialized first."
        )

    coverage = (
        validate_fundamental_constraint_coverage(
            context
        )
    )

    if not coverage["success"]:

        raise ValueError(
            "Fundamental constraint coverage "
            "is incomplete."
        )

    for room_id in context["room_ids"]:

        variables = context[
            "room_variables"
        ][room_id]

        for key in DIRECTIONAL_GEOMETRY_KEYS:

            if key not in variables:

                raise ValueError(
                    f"Missing directional geometry "
                    f"variable '{key}' for {room_id}."
                )

    relationships = context[
        "prepared_inputs"
    ]["relationships"]

    for priority in ("hard", "soft"):

        if not isinstance(
            relationships.get(priority),
            list,
        ):

            raise ValueError(
                f"Invalid {priority} "
                "relationship collection."
            )

    return True
def validate_directional_relationship(
    context,
    relationship,
    expected_priority,
):

    if not isinstance(relationship, dict):

        raise ValueError(
            "Relationship must be a dictionary."
        )

    relationship_type = relationship.get("type")

    category = classify_directional_relationship(
        relationship_type
    )

    if category is None:

        raise ValueError(
            f"Unsupported directional relationship: "
            f"{relationship_type}"
        )

    if expected_priority not in ("hard", "soft"):

        raise ValueError(
            "Invalid expected relationship priority."
        )

    priority = relationship.get("priority")

    if priority != expected_priority:

        raise ValueError(
            "Relationship priority does not "
            "match its prepared collection."
        )

    source = relationship.get("source")

    if source not in context["room_lookup"]:

        raise ValueError(
            f"Unknown directional source: {source}"
        )

    # Binary directional relationships

    if category in ("horizontal", "vertical"):

        target = relationship.get("target")

        if target not in context["room_lookup"]:

            raise ValueError(
                f"Unknown directional target: "
                f"{target}"
            )

        if source == target:

            raise ValueError(
                "A room cannot have a directional "
                "relationship with itself."
            )

    # Regional relationships

    elif category == "regional":

        location = relationship.get("location")

        if location not in (
            SUPPORTED_DIRECTIONAL_LOCATIONS
        ):

            raise ValueError(
                f"Unsupported normalized location: "
                f"{location}"
            )

    # Soft relationship weights

    if priority == "soft":

        weight = relationship.get("weight")

        if (
            isinstance(weight, bool)
            or not isinstance(weight, int)
            or not 1 <= weight <= 10
        ):

            raise ValueError(
                "Soft directional weight "
                "must be an integer from 1 to 10."
            )

    return category
def prepare_directional_relationships(context):

    validate_directional_prerequisites(context)

    prepared_relationships = context[
        "prepared_inputs"
    ]["relationships"]

    categories = (
        "horizontal",
        "vertical",
        "regional",
        "central",
    )

    result = {

        "version": DIRECTIONAL_RELATIONSHIP_VERSION,

        "hard": {
            category: []
            for category in categories
        },

        "soft": {
            category: []
            for category in categories
        },

        "deferred": {
            "hard": [],
            "soft": [],
        },
    }

    for priority in ("hard", "soft"):

        for relationship in (
            prepared_relationships[priority]
        ):

            if not isinstance(relationship, dict):

                raise ValueError(
                    "Relationship must be a dictionary."
                )

            relationship_type = relationship.get(
                "type"
            )

            category = (
                classify_directional_relationship(
                    relationship_type
                )
            )

            # Preserve unrelated relationships.

            if category is None:

                result["deferred"][priority].append(
                    deepcopy(relationship)
                )

                continue

            # Validate directional relationships.

            validate_directional_relationship(
                context,
                relationship,
                priority,
            )

            result[priority][category].append(
                deepcopy(relationship)
            )

    return result
def initialize_directional_information(context):

    if "directional_information" in context:

        raise ValueError(
            "Directional information "
            "is already initialized."
        )

    information = (
        prepare_directional_relationships(context)
    )

    context["directional_information"] = information

    return information
def get_directional_relationship_summary(context):

    if "directional_information" not in context:

        raise ValueError(
            "Directional information "
            "has not been initialized."
        )

    information = context[
        "directional_information"
    ]

    hard_counts = {

        category: len(relationships)

        for category, relationships in (
            information["hard"].items()
        )
    }

    soft_counts = {

        category: len(relationships)

        for category, relationships in (
            information["soft"].items()
        )
    }

    total_hard = sum(hard_counts.values())

    total_soft = sum(soft_counts.values())

    deferred_hard = len(
        information["deferred"]["hard"]
    )

    deferred_soft = len(
        information["deferred"]["soft"]
    )

    return {

        "version": information["version"],

        "initialized": True,

        "hard_counts": hard_counts,

        "soft_counts": soft_counts,

        "total_hard_directional": total_hard,

        "total_soft_directional": total_soft,

        "total_directional": (
            total_hard + total_soft
        ),

        "deferred_hard": deferred_hard,

        "deferred_soft": deferred_soft,

        "total_deferred": (
            deferred_hard + deferred_soft
        ),

        "total_relationships": (
            total_hard
            + total_soft
            + deferred_hard
            + deferred_soft
        ),

        "has_hard_directional": total_hard > 0,

        "has_soft_directional": total_soft > 0,
    }
# ==========================================
# Horizontal relationship constraints
# ==========================================

HORIZONTAL_CONSTRAINT_CATEGORY = (
    "horizontal_relationship"
)

HORIZONTAL_CONSTRAINT_VERSION = "1.0"

HORIZONTAL_REQUIRED_GEOMETRY_KEYS = (
    "x",
    "x_end",
)
def validate_horizontal_constraint_prerequisites(
    context,
):

    validate_directional_prerequisites(context)

    if "directional_information" not in context:

        raise ValueError(
            "Directional information must "
            "be initialized first."
        )

    information = context[
        "directional_information"
    ]

    relationships = information[
        "hard"
    ]["horizontal"]

    # Ensure the prepared information is current.

    expected = prepare_directional_relationships(
        context
    )

    if relationships != expected["hard"]["horizontal"]:

        raise ValueError(
            "Horizontal relationship information "
            "does not match prepared inputs."
        )

    for relationship in relationships:

        category = validate_directional_relationship(
            context,
            relationship,
            "hard",
        )

        if category != "horizontal":

            raise ValueError(
                "Non-horizontal relationship found."
            )

        for room_id in (
            relationship["source"],
            relationship["target"],
        ):

            variables = context[
                "room_variables"
            ][room_id]

            for key in (
                HORIZONTAL_REQUIRED_GEOMETRY_KEYS
            ):

                if key not in variables:

                    raise ValueError(
                        f"Missing geometry variable "
                        f"{key} for {room_id}."
                    )

    return True
def get_horizontal_relationship_key(
    relationship,
):

    return (
        relationship["type"],
        relationship["source"],
        relationship["target"],
    )
def add_horizontal_relationship_constraint(
    context,
    relationship,
):

    validate_horizontal_constraint_prerequisites(
        context
    )

    category = validate_directional_relationship(
        context,
        relationship,
        "hard",
    )

    if category != "horizontal":

        raise ValueError(
            "Expected a horizontal relationship."
        )

    relationship_key = (
        get_horizontal_relationship_key(
            relationship
        )
    )

    expected_relationships = context[
        "directional_information"
    ]["hard"]["horizontal"]

    if relationship not in expected_relationships:

        raise ValueError(
            "Relationship is not registered "
            "in prepared hard horizontal inputs."
        )

    # Prevent duplicate constraint creation.

    for entry in context["constraint_registry"]:

        if entry["category"] != (
            HORIZONTAL_CONSTRAINT_CATEGORY
        ):

            continue

        existing_key = (
            entry["type"],
            entry["source"],
            entry["target"],
        )

        if existing_key == relationship_key:

            raise ValueError(
                "Horizontal relationship constraint "
                "has already been added."
            )

    model = context["model"]

    source_id = relationship["source"]

    target_id = relationship["target"]

    source = context[
        "room_variables"
    ][source_id]

    target = context[
        "room_variables"
    ][target_id]

    relationship_type = relationship["type"]

    # Kitchen left of living room

    if relationship_type == "left_of":

        model.add(
            source["x_end"] <= target["x"]
        )

        expression = (
            "source.x_end <= target.x"
        )

    # Master bedroom right of living room

    elif relationship_type == "right_of":

        model.add(
            source["x"] >= target["x_end"]
        )

        expression = (
            "source.x >= target.x_end"
        )

    else:

        raise ValueError(
            f"Unsupported horizontal relationship: "
            f"{relationship_type}"
        )

    # Register the mathematical constraint.

    context["constraint_registry"].append({

        "category": HORIZONTAL_CONSTRAINT_CATEGORY,

        "type": relationship_type,

        "source": source_id,

        "target": target_id,

        "priority": "hard",

        "expression": expression,

        "unit": SOLVER_UNIT,
    })

    return context
def add_all_horizontal_relationship_constraints(
    context,
):

    validate_horizontal_constraint_prerequisites(
        context
    )

    if context.get(
        "horizontal_constraints_initialized",
        False,
    ):

        raise ValueError(
            "Horizontal constraints are "
            "already initialized."
        )

    relationships = context[
        "directional_information"
    ]["hard"]["horizontal"]

    existing = [

        entry

        for entry in context["constraint_registry"]

        if entry["category"] == (
            HORIZONTAL_CONSTRAINT_CATEGORY
        )
    ]

    if existing:

        raise ValueError(
            "Horizontal constraints have "
            "already been partially added."
        )

    # Validate duplicate relationship identifiers
    # before modifying the mathematical model.

    keys = [

        get_horizontal_relationship_key(
            relationship
        )

        for relationship in relationships
    ]

    if len(keys) != len(set(keys)):

        raise ValueError(
            "Duplicate horizontal relationships "
            "detected."
        )

    for relationship in relationships:

        add_horizontal_relationship_constraint(
            context,
            relationship,
        )

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            f"Invalid horizontal constraint model: "
            f"{validation_error}"
        )

    context[
        "horizontal_constraints_initialized"
    ] = True

    return context
def get_horizontal_constraint_summary(context):

    if "directional_information" not in context:

        raise ValueError(
            "Directional information "
            "has not been initialized."
        )

    information = context[
        "directional_information"
    ]

    expected = information[
        "hard"
    ]["horizontal"]

    soft = information[
        "soft"
    ]["horizontal"]

    registered = [

        entry

        for entry in context["constraint_registry"]

        if entry["category"] == (
            HORIZONTAL_CONSTRAINT_CATEGORY
        )
    ]

    expected_keys = [

        get_horizontal_relationship_key(
            relationship
        )

        for relationship in expected
    ]

    registered_keys = [

        (
            entry["type"],
            entry["source"],
            entry["target"],
        )

        for entry in registered
    ]

    all_covered = (

        set(expected_keys) == set(registered_keys)

        and len(expected_keys)
        == len(registered_keys)
    )

    return {

        "version": HORIZONTAL_CONSTRAINT_VERSION,

        "initialized": context.get(
            "horizontal_constraints_initialized",
            False,
        ),

        "total_hard_horizontal": len(expected),

        "total_soft_horizontal": len(soft),

        "total_constraints": len(registered),

        "left_of_constraints": sum(
            entry["type"] == "left_of"
            for entry in registered
        ),

        "right_of_constraints": sum(
            entry["type"] == "right_of"
            for entry in registered
        ),

        "all_hard_relationships_covered": (
            all_covered
        ),

        "soft_relationships_deferred": len(soft),

        "relationships": deepcopy(registered),
    }
# ==========================================
# Vertical relationship constraints
# ==========================================

VERTICAL_CONSTRAINT_CATEGORY = (
    "vertical_relationship"
)

VERTICAL_CONSTRAINT_VERSION = "1.0"

VERTICAL_REQUIRED_GEOMETRY_KEYS = (
    "y",
    "y_end",
)
def validate_vertical_constraint_prerequisites(
    context,
):

    validate_directional_prerequisites(context)

    if "directional_information" not in context:

        raise ValueError(
            "Directional information must "
            "be initialized first."
        )

    relationships = context[
        "directional_information"
    ]["hard"]["vertical"]

    expected = prepare_directional_relationships(
        context
    )

    if relationships != expected["hard"]["vertical"]:

        raise ValueError(
            "Vertical relationship information "
            "does not match prepared inputs."
        )

    for relationship in relationships:

        category = validate_directional_relationship(
            context,
            relationship,
            "hard",
        )

        if category != "vertical":

            raise ValueError(
                "Non-vertical relationship found."
            )

        for room_id in (
            relationship["source"],
            relationship["target"],
        ):

            variables = context[
                "room_variables"
            ][room_id]

            for key in VERTICAL_REQUIRED_GEOMETRY_KEYS:

                if key not in variables:

                    raise ValueError(
                        f"Missing geometry variable "
                        f"{key} for {room_id}."
                    )

    return True
def get_vertical_relationship_key(
    relationship,
):

    return (
        relationship["type"],
        relationship["source"],
        relationship["target"],
    )
def add_vertical_relationship_constraint(
    context,
    relationship,
):

    validate_vertical_constraint_prerequisites(
        context
    )

    category = validate_directional_relationship(
        context,
        relationship,
        "hard",
    )

    if category != "vertical":

        raise ValueError(
            "Expected a vertical relationship."
        )

    relationship_key = (
        get_vertical_relationship_key(
            relationship
        )
    )

    expected_relationships = context[
        "directional_information"
    ]["hard"]["vertical"]

    if relationship not in expected_relationships:

        raise ValueError(
            "Relationship is not registered "
            "in prepared hard vertical inputs."
        )

    # Prevent duplicate constraint creation.

    for entry in context["constraint_registry"]:

        if entry["category"] != (
            VERTICAL_CONSTRAINT_CATEGORY
        ):

            continue

        existing_key = (
            entry["type"],
            entry["source"],
            entry["target"],
        )

        if existing_key == relationship_key:

            raise ValueError(
                "Vertical relationship constraint "
                "has already been added."
            )

    model = context["model"]

    source_id = relationship["source"]

    target_id = relationship["target"]

    source = context[
        "room_variables"
    ][source_id]

    target = context[
        "room_variables"
    ][target_id]

    relationship_type = relationship["type"]

    # Source must be behind target.

    if relationship_type == "behind":

        model.add(
            source["y_end"] <= target["y"]
        )

        expression = (
            "source.y_end <= target.y"
        )

    # Source must be in front of target.

    elif relationship_type == "in_front_of":

        model.add(
            source["y"] >= target["y_end"]
        )

        expression = (
            "source.y >= target.y_end"
        )

    else:

        raise ValueError(
            f"Unsupported vertical relationship: "
            f"{relationship_type}"
        )

    context["constraint_registry"].append({

        "category": VERTICAL_CONSTRAINT_CATEGORY,

        "type": relationship_type,

        "source": source_id,

        "target": target_id,

        "priority": "hard",

        "expression": expression,

        "unit": SOLVER_UNIT,
    })

    return context

def add_all_vertical_relationship_constraints(
    context,
):

    validate_vertical_constraint_prerequisites(
        context
    )

    if context.get(
        "vertical_constraints_initialized",
        False,
    ):

        raise ValueError(
            "Vertical constraints are "
            "already initialized."
        )

    relationships = context[
        "directional_information"
    ]["hard"]["vertical"]

    existing = [

        entry

        for entry in context["constraint_registry"]

        if entry["category"] == (
            VERTICAL_CONSTRAINT_CATEGORY
        )
    ]

    if existing:

        raise ValueError(
            "Vertical constraints have "
            "already been partially added."
        )

    keys = [

        get_vertical_relationship_key(
            relationship
        )

        for relationship in relationships
    ]

    if len(keys) != len(set(keys)):

        raise ValueError(
            "Duplicate vertical relationships "
            "detected."
        )

    for relationship in relationships:

        add_vertical_relationship_constraint(
            context,
            relationship,
        )

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            f"Invalid vertical constraint model: "
            f"{validation_error}"
        )

    context[
        "vertical_constraints_initialized"
    ] = True

    return context
def get_vertical_constraint_summary(context):

    if "directional_information" not in context:

        raise ValueError(
            "Directional information "
            "has not been initialized."
        )

    information = context[
        "directional_information"
    ]

    expected = information[
        "hard"
    ]["vertical"]

    soft = information[
        "soft"
    ]["vertical"]

    registered = [

        entry

        for entry in context["constraint_registry"]

        if entry["category"] == (
            VERTICAL_CONSTRAINT_CATEGORY
        )
    ]

    expected_keys = [

        get_vertical_relationship_key(
            relationship
        )

        for relationship in expected
    ]

    registered_keys = [

        (
            entry["type"],
            entry["source"],
            entry["target"],
        )

        for entry in registered
    ]

    all_covered = (

        set(expected_keys) == set(registered_keys)

        and len(expected_keys)
        == len(registered_keys)
    )

    return {

        "version": VERTICAL_CONSTRAINT_VERSION,

        "initialized": context.get(
            "vertical_constraints_initialized",
            False,
        ),

        "total_hard_vertical": len(expected),

        "total_soft_vertical": len(soft),

        "total_constraints": len(registered),

        "behind_constraints": sum(
            entry["type"] == "behind"
            for entry in registered
        ),

        "in_front_of_constraints": sum(
            entry["type"] == "in_front_of"
            for entry in registered
        ),

        "all_hard_relationships_covered": (
            all_covered
        ),

        "soft_relationships_deferred": len(soft),

        "relationships": deepcopy(registered),
    }
# ==========================================
# Regional placement constraints
# ==========================================

REGIONAL_CONSTRAINT_VERSION = "1.0"

REGIONAL_CONSTRAINT_CATEGORY = (
    "regional_relationship"
)

REGIONAL_LOCATION_AXES = {
    "left": ("left", None),
    "right": ("right", None),
    "rear": (None, "rear"),
    "front": (None, "front"),

    "rear_left": ("left", "rear"),
    "rear_right": ("right", "rear"),

    "front_left": ("left", "front"),
    "front_right": ("right", "front"),

    "center": ("middle", "middle"),
}
def validate_regional_constraint_prerequisites(
    context,
):

    validate_directional_prerequisites(context)

    if "directional_information" not in context:

        raise ValueError(
            "Directional information must "
            "be initialized first."
        )

    relationships = context[
        "directional_information"
    ]["hard"]["regional"]

    expected = prepare_directional_relationships(
        context
    )

    if relationships != expected["hard"]["regional"]:

        raise ValueError(
            "Regional relationship information "
            "does not match prepared inputs."
        )

    for relationship in relationships:

        category = validate_directional_relationship(
            context,
            relationship,
            "hard",
        )

        if category != "regional":

            raise ValueError(
                "Expected a regional relationship."
            )

        location = relationship["location"]

        if location not in REGIONAL_LOCATION_AXES:

            raise ValueError(
                f"Unsupported location: {location}"
            )

        variables = context[
            "room_variables"
        ][relationship["source"]]

        for key in ("center_x2", "center_y2"):

            if key not in variables:

                raise ValueError(
                    f"Missing geometry variable: {key}"
                )

    return True
def get_regional_relationship_key(
    relationship,
):

    return (
        relationship["type"],
        relationship["source"],
        relationship["location"],
    )
def add_regional_axis_constraints(
    model,
    center2,
    plot_dimension,
    region,
):

    if region is None:

        return 0

    # First third of the axis.

    if region in ("left", "rear"):

        model.add(
            3 * center2 <= 2 * plot_dimension
        )

        return 1

    # Final third of the axis.

    elif region in ("right", "front"):

        model.add(
            3 * center2 >= 4 * plot_dimension
        )

        return 1

    # Middle third of the axis.

    elif region == "middle":

        model.add(
            3 * center2 >= 2 * plot_dimension
        )

        model.add(
            3 * center2 <= 4 * plot_dimension
        )

        return 2

    raise ValueError(
        f"Unsupported axis region: {region}"
    )
def add_regional_relationship_constraint(
    context,
    relationship,
):

    validate_regional_constraint_prerequisites(
        context
    )

    category = validate_directional_relationship(
        context,
        relationship,
        "hard",
    )

    if category != "regional":

        raise ValueError(
            "Expected a regional relationship."
        )

    expected = context[
        "directional_information"
    ]["hard"]["regional"]

    if relationship not in expected:

        raise ValueError(
            "Relationship is not registered "
            "in prepared hard regional inputs."
        )

    relationship_key = (
        get_regional_relationship_key(
            relationship
        )
    )

    for entry in context["constraint_registry"]:

        if entry["category"] != (
            REGIONAL_CONSTRAINT_CATEGORY
        ):

            continue

        existing_key = (
            entry["type"],
            entry["source"],
            entry["location"],
        )

        if existing_key == relationship_key:

            raise ValueError(
                "Regional relationship constraint "
                "has already been added."
            )

    room_id = relationship["source"]

    location = relationship["location"]

    horizontal_region, vertical_region = (
        REGIONAL_LOCATION_AXES[location]
    )

    variables = context[
        "room_variables"
    ][room_id]

    model = context["model"]

    plot = context["plot"]

    horizontal_count = (
        add_regional_axis_constraints(
            model,
            variables["center_x2"],
            plot["width"],
            horizontal_region,
        )
    )

    vertical_count = (
        add_regional_axis_constraints(
            model,
            variables["center_y2"],
            plot["length"],
            vertical_region,
        )
    )

    context["constraint_registry"].append({

        "category": REGIONAL_CONSTRAINT_CATEGORY,

        "type": "located_in",

        "source": room_id,

        "location": location,

        "priority": "hard",

        "horizontal_region": horizontal_region,

        "vertical_region": vertical_region,

        "horizontal_constraints": horizontal_count,

        "vertical_constraints": vertical_count,

        "mathematical_constraints": (
            horizontal_count + vertical_count
        ),

        "placement_mode": "room_center",

        "reference_frame": "plot",

        "unit": SOLVER_UNIT,
    })

    return context
def add_all_regional_relationship_constraints(
    context,
):

    validate_regional_constraint_prerequisites(
        context
    )

    if context.get(
        "regional_constraints_initialized",
        False,
    ):

        raise ValueError(
            "Regional constraints are "
            "already initialized."
        )

    relationships = context[
        "directional_information"
    ]["hard"]["regional"]

    existing = [

        entry

        for entry in context["constraint_registry"]

        if entry["category"] == (
            REGIONAL_CONSTRAINT_CATEGORY
        )
    ]

    if existing:

        raise ValueError(
            "Regional constraints have "
            "already been partially added."
        )

    keys = [

        get_regional_relationship_key(
            relationship
        )

        for relationship in relationships
    ]

    if len(keys) != len(set(keys)):

        raise ValueError(
            "Duplicate regional relationships "
            "detected."
        )

    for relationship in relationships:

        add_regional_relationship_constraint(
            context,
            relationship,
        )

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            f"Invalid regional constraint model: "
            f"{validation_error}"
        )

    context[
        "regional_constraints_initialized"
    ] = True

    return context
def get_regional_constraint_summary(context):

    if "directional_information" not in context:

        raise ValueError(
            "Directional information "
            "has not been initialized."
        )

    information = context[
        "directional_information"
    ]

    expected = information["hard"]["regional"]

    soft = information["soft"]["regional"]

    registered = [

        entry

        for entry in context["constraint_registry"]

        if entry["category"] == (
            REGIONAL_CONSTRAINT_CATEGORY
        )
    ]

    expected_keys = [

        get_regional_relationship_key(r)

        for r in expected
    ]

    registered_keys = [

        get_regional_relationship_key(r)

        for r in registered
    ]

    location_counts = {

        location: sum(
            entry["location"] == location
            for entry in registered
        )

        for location in REGIONAL_LOCATION_AXES
    }

    return {

        "version": REGIONAL_CONSTRAINT_VERSION,

        "initialized": context.get(
            "regional_constraints_initialized",
            False,
        ),

        "total_hard_regional": len(expected),

        "total_soft_regional": len(soft),

        "total_relationships_registered": (
            len(registered)
        ),

        "total_mathematical_constraints": sum(
            entry["mathematical_constraints"]
            for entry in registered
        ),

        "all_hard_relationships_covered": (

            set(expected_keys)
            == set(registered_keys)

            and len(expected_keys)
            == len(registered_keys)
        ),

        "soft_relationships_deferred": len(soft),

        "location_counts": location_counts,

        "placement_mode": "room_center",

        "reference_frame": "plot",

        "relationships": deepcopy(registered),
    }
# ==========================================
# Central placement constraints
# ==========================================

CENTRAL_CONSTRAINT_VERSION = "1.0"

CENTRAL_CONSTRAINT_CATEGORY = (
    "central_relationship"
)


def validate_central_constraint_prerequisites(
    context,
):

    validate_directional_prerequisites(context)

    if "directional_information" not in context:

        raise ValueError(
            "Directional information must "
            "be initialized first."
        )

    information = context[
        "directional_information"
    ]

    expected = prepare_directional_relationships(
        context
    )

    for priority in ("hard", "soft"):

        if information[priority]["central"] != (
            expected[priority]["central"]
        ):

            raise ValueError(
                "Central relationship information "
                "does not match prepared inputs."
            )

        for relationship in information[
            priority
        ]["central"]:

            category = (
                validate_directional_relationship(
                    context,
                    relationship,
                    priority,
                )
            )

            if category != "central":

                raise ValueError(
                    "Expected a central relationship."
                )

    if "building_variables" not in context:

        raise ValueError(
            "Building footprint is missing."
        )

    if "spatial_zones" not in context:

        raise ValueError(
            "Spatial zone information is missing."
        )

    return True
def get_central_reference_frame(
    context,
    room_id,
):

    if room_id not in context["room_variables"]:

        raise ValueError(
            f"Unknown room: {room_id}"
        )

    zones = context["spatial_zones"]

    if room_id in zones["indoor_room_ids"]:

        building = context["building_variables"]

        return {

            "reference_frame": "building",

            "x": building["x"],

            "y": building["y"],

            "width": building["width"],

            "length": building["length"],
        }

    if room_id in zones["outdoor_room_ids"]:

        plot = context["plot"]

        return {

            "reference_frame": "plot",

            "x": 0,

            "y": 0,

            "width": plot["width"],

            "length": plot["length"],
        }

    raise ValueError(
        f"Room has no spatial classification: "
        f"{room_id}"
    )
def add_central_axis_constraints(
    model,
    center2,
    reference_origin,
    reference_dimension,
):

    model.add(

        3 * center2 >= (

            6 * reference_origin

            + 2 * reference_dimension
        )
    )

    model.add(

        3 * center2 <= (

            6 * reference_origin

            + 4 * reference_dimension
        )
    )

    return 2
def add_central_relationship_constraint(
    context,
    relationship,
):

    validate_central_constraint_prerequisites(
        context
    )

    category = validate_directional_relationship(
        context,
        relationship,
        "hard",
    )

    if category != "central":

        raise ValueError(
            "Expected a central relationship."
        )

    expected = context[
        "directional_information"
    ]["hard"]["central"]

    if relationship not in expected:

        raise ValueError(
            "Relationship is not registered "
            "in prepared hard central inputs."
        )

    room_id = relationship["source"]

    for entry in context["constraint_registry"]:

        if (

            entry["category"]
            == CENTRAL_CONSTRAINT_CATEGORY

            and entry["source"] == room_id
        ):

            raise ValueError(
                "Central relationship constraint "
                "has already been added."
            )

    reference = get_central_reference_frame(
        context,
        room_id,
    )

    variables = context[
        "room_variables"
    ][room_id]

    model = context["model"]

    horizontal_count = (
        add_central_axis_constraints(
            model,
            variables["center_x2"],
            reference["x"],
            reference["width"],
        )
    )

    vertical_count = (
        add_central_axis_constraints(
            model,
            variables["center_y2"],
            reference["y"],
            reference["length"],
        )
    )

    context["constraint_registry"].append({

        "category": CENTRAL_CONSTRAINT_CATEGORY,

        "type": "central",

        "source": room_id,

        "priority": "hard",

        "reference_frame": (
            reference["reference_frame"]
        ),

        "placement_mode": "room_center",

        "horizontal_constraints": horizontal_count,

        "vertical_constraints": vertical_count,

        "mathematical_constraints": (
            horizontal_count + vertical_count
        ),

        "unit": SOLVER_UNIT,
    })

    return context
def add_all_central_relationship_constraints(
    context,
):

    validate_central_constraint_prerequisites(
        context
    )

    if context.get(
        "central_constraints_initialized",
        False,
    ):

        raise ValueError(
            "Central constraints are "
            "already initialized."
        )

    relationships = context[
        "directional_information"
    ]["hard"]["central"]

    existing = [

        entry

        for entry in context["constraint_registry"]

        if entry["category"] == (
            CENTRAL_CONSTRAINT_CATEGORY
        )
    ]

    if existing:

        raise ValueError(
            "Central constraints have "
            "already been partially added."
        )

    sources = [

        relationship["source"]

        for relationship in relationships
    ]

    if len(sources) != len(set(sources)):

        raise ValueError(
            "Duplicate central relationships."
        )

    for relationship in relationships:

        add_central_relationship_constraint(
            context,
            relationship,
        )

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            f"Invalid central constraint model: "
            f"{validation_error}"
        )

    context[
        "central_constraints_initialized"
    ] = True

    return context
def get_central_constraint_summary(context):

    if "directional_information" not in context:

        raise ValueError(
            "Directional information "
            "has not been initialized."
        )

    information = context[
        "directional_information"
    ]

    hard = information["hard"]["central"]

    soft = information["soft"]["central"]

    registered = [

        entry

        for entry in context["constraint_registry"]

        if entry["category"] == (
            CENTRAL_CONSTRAINT_CATEGORY
        )
    ]

    expected_sources = [

        relationship["source"]

        for relationship in hard
    ]

    registered_sources = [

        entry["source"]

        for entry in registered
    ]

    return {

        "version": CENTRAL_CONSTRAINT_VERSION,

        "initialized": context.get(
            "central_constraints_initialized",
            False,
        ),

        "total_hard_central": len(hard),

        "total_soft_central": len(soft),

        "total_relationships_registered": (
            len(registered)
        ),

        "total_mathematical_constraints": sum(

            entry["mathematical_constraints"]

            for entry in registered
        ),

        "all_hard_relationships_covered": (

            set(expected_sources)
            == set(registered_sources)

            and len(expected_sources)
            == len(registered_sources)
        ),

        "building_center_relationships": sum(

            entry["reference_frame"] == "building"

            for entry in registered
        ),

        "plot_center_relationships": sum(

            entry["reference_frame"] == "plot"

            for entry in registered
        ),

        "soft_relationships_deferred": len(soft),

        "placement_mode": "room_center",

        "relationships": deepcopy(registered),
    }
# ==========================================
# Independent directional geometry evaluation
# ==========================================

DIRECTIONAL_VERIFICATION_VERSION = "1.0"

VERIFIABLE_BINARY_DIRECTIONS = {
    "left_of",
    "right_of",
    "behind",
    "in_front_of",
}

DIRECTIONAL_GEOMETRY_KEYS = (
    "x",
    "y",
    "width",
    "length",
)
def calculate_directional_rectangle_geometry(
    rectangle,
):

    if not isinstance(rectangle, dict):

        raise ValueError(
            "Rectangle must be a dictionary."
        )

    for key in DIRECTIONAL_GEOMETRY_KEYS:

        if key not in rectangle:

            raise ValueError(
                f"Missing rectangle value: {key}"
            )

        value = rectangle[key]

        if type(value) is not int:

            raise ValueError(
                f"{key} must be an integer."
            )

    x = rectangle["x"]

    y = rectangle["y"]

    width = rectangle["width"]

    length = rectangle["length"]

    if x < 0 or y < 0:

        raise ValueError(
            "Rectangle coordinates cannot "
            "be negative."
        )

    if width <= 0 or length <= 0:

        raise ValueError(
            "Rectangle dimensions must "
            "be positive."
        )

    return {

        "x": x,

        "y": y,

        "width": width,

        "length": length,

        "x_end": x + width,

        "y_end": y + length,

        "center_x2": 2 * x + width,

        "center_y2": 2 * y + length,

        "unit": SOLVER_UNIT,
    }
def evaluate_binary_directional_geometry(
    relationship_type,
    source_rectangle,
    target_rectangle,
):

    if relationship_type not in (
        VERIFIABLE_BINARY_DIRECTIONS
    ):

        raise ValueError(
            f"Unsupported binary direction: "
            f"{relationship_type}"
        )

    source = (
        calculate_directional_rectangle_geometry(
            source_rectangle
        )
    )

    target = (
        calculate_directional_rectangle_geometry(
            target_rectangle
        )
    )

    if relationship_type == "left_of":

        signed_gap = (
            target["x"] - source["x_end"]
        )

        axis = "horizontal"

    elif relationship_type == "right_of":

        signed_gap = (
            source["x"] - target["x_end"]
        )

        axis = "horizontal"

    elif relationship_type == "behind":

        signed_gap = (
            target["y"] - source["y_end"]
        )

        axis = "vertical"

    else:

        signed_gap = (
            source["y"] - target["y_end"]
        )

        axis = "vertical"

    violation = max(0, -signed_gap)

    return {

        "type": relationship_type,

        "satisfied": violation == 0,

        "axis": axis,

        "signed_gap": signed_gap,

        "violation_distance": violation,

        "violation_distance_ft": (
            violation / INCHES_PER_FOOT
        ),

        "source_geometry": source,

        "target_geometry": target,

        "unit": SOLVER_UNIT,
    }
def evaluate_directional_axis_region(
    center2,
    reference_origin,
    reference_dimension,
    region,
):

    if type(center2) is not int:

        raise ValueError(
            "Doubled center must be an integer."
        )

    if type(reference_origin) is not int:

        raise ValueError(
            "Reference origin must be an integer."
        )

    if type(reference_dimension) is not int:

        raise ValueError(
            "Reference dimension must be an integer."
        )

    if reference_origin < 0:

        raise ValueError(
            "Reference origin cannot be negative."
        )

    if reference_dimension <= 0:

        raise ValueError(
            "Reference dimension must be positive."
        )

    if region is None:

        return {

            "region": None,

            "satisfied": True,

            "violation_scaled6": 0,

            "violation_distance": 0.0,

            "unit": SOLVER_UNIT,
        }

    center6 = 3 * center2

    origin6 = 6 * reference_origin

    if region in ("left", "rear"):

        lower = origin6

        upper = (
            origin6 + 2 * reference_dimension
        )

    elif region in ("right", "front"):

        lower = (
            origin6 + 4 * reference_dimension
        )

        upper = (
            origin6 + 6 * reference_dimension
        )

    elif region == "middle":

        lower = (
            origin6 + 2 * reference_dimension
        )

        upper = (
            origin6 + 4 * reference_dimension
        )

    else:

        raise ValueError(
            f"Unsupported axis region: {region}"
        )

    violation6 = max(

        0,

        lower - center6,

        center6 - upper,
    )

    return {

        "region": region,

        "satisfied": violation6 == 0,

        "center": center6 / 6,

        "allowed_minimum": lower / 6,

        "allowed_maximum": upper / 6,

        "violation_scaled6": violation6,

        "violation_distance": violation6 / 6,

        "unit": SOLVER_UNIT,
    }
def evaluate_regional_directional_geometry(
    room_rectangle,
    plot,
    location,
):

    # Independent verification mapping.

    verification_regions = {

        "left": ("left", None),

        "right": ("right", None),

        "rear": (None, "rear"),

        "front": (None, "front"),

        "rear_left": ("left", "rear"),

        "rear_right": ("right", "rear"),

        "front_left": ("left", "front"),

        "front_right": ("right", "front"),

        "center": ("middle", "middle"),
    }

    if location not in verification_regions:

        raise ValueError(
            f"Unsupported location: {location}"
        )

    room = (
        calculate_directional_rectangle_geometry(
            room_rectangle
        )
    )

    horizontal_region, vertical_region = (
        verification_regions[location]
    )

    horizontal = evaluate_directional_axis_region(

        room["center_x2"],

        0,

        plot["width"],

        horizontal_region,
    )

    vertical = evaluate_directional_axis_region(

        room["center_y2"],

        0,

        plot["length"],

        vertical_region,
    )

    violation6 = (

        horizontal["violation_scaled6"]

        + vertical["violation_scaled6"]
    )

    violation = violation6 / 6

    return {

        "type": "located_in",

        "location": location,

        "satisfied": violation6 == 0,

        "reference_frame": "plot",

        "placement_mode": "room_center",

        "horizontal": horizontal,

        "vertical": vertical,

        "violation_distance": violation,

        "violation_distance_ft": (
            violation / INCHES_PER_FOOT
        ),

        "room_geometry": room,

        "unit": SOLVER_UNIT,
    }

def evaluate_central_directional_geometry(
    room_rectangle,
    reference_rectangle,
    reference_frame,
):

    if reference_frame not in (
        "building",
        "plot",
    ):

        raise ValueError(
            f"Invalid reference frame: "
            f"{reference_frame}"
        )

    room = (
        calculate_directional_rectangle_geometry(
            room_rectangle
        )
    )

    reference = (
        calculate_directional_rectangle_geometry(
            reference_rectangle
        )
    )

    horizontal = evaluate_directional_axis_region(

        room["center_x2"],

        reference["x"],

        reference["width"],

        "middle",
    )

    vertical = evaluate_directional_axis_region(

        room["center_y2"],

        reference["y"],

        reference["length"],

        "middle",
    )

    violation6 = (

        horizontal["violation_scaled6"]

        + vertical["violation_scaled6"]
    )

    violation = violation6 / 6

    return {

        "type": "central",

        "satisfied": violation6 == 0,

        "reference_frame": reference_frame,

        "placement_mode": "room_center",

        "horizontal": horizontal,

        "vertical": vertical,

        "violation_distance": violation,

        "violation_distance_ft": (
            violation / INCHES_PER_FOOT
        ),

        "room_geometry": room,

        "reference_geometry": reference,

        "unit": SOLVER_UNIT,
    }
# ==========================================
# Unified directional verification
# ==========================================

DIRECTIONAL_VERIFICATION_CATEGORIES = (
    "horizontal",
    "vertical",
    "regional",
    "central",
)

DIRECTIONAL_VERIFICATION_PRIORITIES = (
    "hard",
    "soft",
)
def validate_directional_verification_inputs(
    context,
    rectangles,
    building,
):

    validate_directional_prerequisites(context)

    if not isinstance(rectangles, dict):

        raise ValueError(
            "Room rectangles must be a dictionary."
        )

    expected_ids = set(context["room_ids"])

    actual_ids = set(rectangles)

    if expected_ids != actual_ids:

        raise ValueError(
            "Room geometry IDs do not match. "
            f"Missing: {sorted(expected_ids - actual_ids)}. "
            f"Unexpected: {sorted(actual_ids - expected_ids)}."
        )

    for room_id in context["room_ids"]:

        calculate_directional_rectangle_geometry(
            rectangles[room_id]
        )

    calculate_directional_rectangle_geometry(
        building
    )

    if "spatial_zones" not in context:

        raise ValueError(
            "Spatial zone information is missing."
        )

    zones = context["spatial_zones"]

    indoor = set(zones["indoor_room_ids"])

    outdoor = set(zones["outdoor_room_ids"])

    if indoor & outdoor:

        raise ValueError(
            "Indoor and outdoor classifications overlap."
        )

    if indoor | outdoor != expected_ids:

        raise ValueError(
            "Incomplete spatial zone classification."
        )

    return True
def get_directional_verification_reference(
    context,
    room_id,
    building,
):

    zones = context["spatial_zones"]

    if room_id in zones["indoor_room_ids"]:

        return {

            "reference_frame": "building",

            "rectangle": deepcopy(building),
        }

    if room_id in zones["outdoor_room_ids"]:

        return {

            "reference_frame": "plot",

            "rectangle": {

                "x": 0,

                "y": 0,

                "width": context["plot"]["width"],

                "length": context["plot"]["length"],
            },
        }

    raise ValueError(
        f"Unknown spatial classification: {room_id}"
    )
def evaluate_directional_relationship(
    context,
    relationship,
    rectangles,
    building,
):

    priority = relationship["priority"]

    category = validate_directional_relationship(
        context,
        relationship,
        priority,
    )

    relationship_type = relationship["type"]

    source_id = relationship["source"]

    source = rectangles[source_id]

    if category in ("horizontal", "vertical"):

        target_id = relationship["target"]

        target = rectangles[target_id]

        evaluation = (
            evaluate_binary_directional_geometry(
                relationship_type,
                source,
                target,
            )
        )

    elif category == "regional":

        evaluation = (
            evaluate_regional_directional_geometry(
                source,
                context["plot"],
                relationship["location"],
            )
        )

    elif category == "central":

        reference = (
            get_directional_verification_reference(
                context,
                source_id,
                building,
            )
        )

        evaluation = (
            evaluate_central_directional_geometry(
                source,
                reference["rectangle"],
                reference["reference_frame"],
            )
        )

    else:

        raise ValueError(
            f"Unsupported directional category: {category}"
        )

    return {

        "category": category,

        "type": relationship_type,

        "source": source_id,

        "target": relationship.get("target"),

        "location": relationship.get("location"),

        "priority": priority,

        "weight": relationship.get("weight"),

        "satisfied": evaluation["satisfied"],

        "violation_distance": (
            evaluation["violation_distance"]
        ),

        "violation_distance_ft": (
            evaluation["violation_distance_ft"]
        ),

        "relationship": deepcopy(relationship),

        "evaluation": evaluation,

        "unit": SOLVER_UNIT,
    }
def summarize_directional_evaluations(
    evaluations,
):

    total = len(evaluations)

    satisfied = [

        item

        for item in evaluations

        if item["satisfied"]
    ]

    violated = [

        item

        for item in evaluations

        if not item["satisfied"]
    ]

    total_violation = sum(

        item["violation_distance"]

        for item in violated
    )

    return {

        "total": total,

        "satisfied": len(satisfied),

        "violated": len(violated),

        "all_satisfied": len(violated) == 0,

        "satisfaction_percentage": (

            len(satisfied) / total * 100

            if total else 100.0
        ),

        "total_violation_distance": (
            total_violation
        ),

        "total_violation_distance_ft": (
            total_violation / INCHES_PER_FOOT
        ),

        "maximum_violation_distance": max(

            (
                item["violation_distance"]

                for item in violated
            ),

            default=0,
        ),

        "unit": SOLVER_UNIT,
    }
def summarize_weighted_soft_directional_evaluations(
    evaluations,
):

    total_weight = 0

    satisfied_weight = 0

    violated_weight = 0

    weighted_violation_distance = 0.0

    for item in evaluations:

        if item["priority"] != "soft":

            raise ValueError(
                "Expected only soft relationships."
            )

        weight = item["weight"]

        if type(weight) is not int:

            raise ValueError(
                "Soft relationship weight must be integer."
            )

        if not 1 <= weight <= 10:

            raise ValueError(
                "Soft relationship weight must be "
                "between 1 and 10."
            )

        total_weight += weight

        if item["satisfied"]:

            satisfied_weight += weight

        else:

            violated_weight += weight

            weighted_violation_distance += (

                weight * item["violation_distance"]
            )

    return {

        "total_weight": total_weight,

        "satisfied_weight": satisfied_weight,

        "violated_weight": violated_weight,

        "weighted_satisfaction_percentage": (

            satisfied_weight / total_weight * 100

            if total_weight else 100.0
        ),

        "weighted_violation_distance": (
            weighted_violation_distance
        ),

        "weighted_violation_distance_ft": (

            weighted_violation_distance
            / INCHES_PER_FOOT
        ),

        "unit": SOLVER_UNIT,
    }
def verify_directional_geometry(
    context,
    rectangles,
    building,
):

    validate_directional_verification_inputs(
        context,
        rectangles,
        building,
    )

    information = prepare_directional_relationships(
        context
    )

    evaluations = {

        "hard": [],

        "soft": [],
    }

    category_reports = {}

    for category in (
        DIRECTIONAL_VERIFICATION_CATEGORIES
    ):

        category_reports[category] = {}

        for priority in (
            DIRECTIONAL_VERIFICATION_PRIORITIES
        ):

            category_evaluations = []

            relationships = information[
                priority
            ][category]

            for relationship in relationships:

                result = (
                    evaluate_directional_relationship(
                        context,
                        relationship,
                        rectangles,
                        building,
                    )
                )

                category_evaluations.append(result)

                evaluations[priority].append(result)

            category_reports[category][priority] = (
                summarize_directional_evaluations(
                    category_evaluations
                )
            )

    hard_summary = (
        summarize_directional_evaluations(
            evaluations["hard"]
        )
    )

    soft_summary = (
        summarize_directional_evaluations(
            evaluations["soft"]
        )
    )

    weighted_soft_summary = (
        summarize_weighted_soft_directional_evaluations(
            evaluations["soft"]
        )
    )

    hard_violations = [

        item

        for item in evaluations["hard"]

        if not item["satisfied"]
    ]

    soft_violations = [

        item

        for item in evaluations["soft"]

        if not item["satisfied"]
    ]

    # Preserve relationships belonging to later
    # milestones without claiming they are verified.

    deferred = {

        priority: [

            deepcopy(relationship)

            for relationship in context[
                "prepared_inputs"
            ]["relationships"][priority]

            if relationship["type"] not in {

                "left_of",

                "right_of",

                "behind",

                "in_front_of",

                "located_in",

                "central",
            }
        ]

        for priority in (
            DIRECTIONAL_VERIFICATION_PRIORITIES
        )
    }

    total_evaluated = (

        hard_summary["total"]

        + soft_summary["total"]
    )

    total_deferred = (

        len(deferred["hard"])

        + len(deferred["soft"])
    )

    return {

        "version": DIRECTIONAL_VERIFICATION_VERSION,

        "success": hard_summary["all_satisfied"],

        "scope": "directional_relationships",

        "total_rooms": len(context["room_ids"]),

        "total_evaluated_relationships": (
            total_evaluated
        ),

        "total_deferred_relationships": (
            total_deferred
        ),

        "total_input_relationships": (

            total_evaluated + total_deferred
        ),

        "all_hard_directional_satisfied": (
            hard_summary["all_satisfied"]
        ),

        "all_soft_directional_satisfied": (
            soft_summary["all_satisfied"]
        ),

        "all_relationships_evaluated": (
            total_deferred == 0
        ),

        "hard_violation_count": (
            len(hard_violations)
        ),

        "soft_violation_count": (
            len(soft_violations)
        ),

        "hard_summary": hard_summary,

        "soft_summary": soft_summary,

        "weighted_soft_summary": (
            weighted_soft_summary
        ),

        "category_reports": category_reports,

        "hard_violations": hard_violations,

        "soft_violations": soft_violations,

        "evaluations": evaluations,

        "deferred_relationships": deferred,

        "unit": SOLVER_UNIT,
    }
# ==========================================
# Solved directional geometry verification
# ==========================================

SOLVED_DIRECTIONAL_VERIFICATION_VERSION = "1.0"


def validate_directional_solution_availability(
    context,
    solver,
):

    validate_directional_prerequisites(context)

    if solver is None:

        raise ValueError(
            "CP-SAT solver is missing."
        )

    try:

        response = solver.response_proto

        status_name = solver.status_name(
            response.status
        )

    except (RuntimeError, AttributeError, ValueError) as error:

        raise ValueError(
            "Solver has not produced a valid response."
        ) from error

    if status_name not in (
        "OPTIMAL",
        "FEASIBLE",
    ):

        raise ValueError(
            f"Geometry extraction is unavailable "
            f"for solver status: {status_name}"
        )

    return status_name
def extract_directional_room_rectangles(
    context,
    solver,
):

    validate_directional_solution_availability(
        context,
        solver,
    )

    rectangles = {}

    for room_id in context["room_ids"]:

        variables = context[
            "room_variables"
        ][room_id]

        rectangle = {

            "x": solver.value(
                variables["x"]
            ),

            "y": solver.value(
                variables["y"]
            ),

            "width": solver.value(
                variables["width"]
            ),

            "length": solver.value(
                variables["length"]
            ),
        }

        calculate_directional_rectangle_geometry(
            rectangle
        )

        rectangles[room_id] = rectangle

    return rectangles
def extract_directional_building_rectangle(
    context,
    solver,
):

    validate_directional_solution_availability(
        context,
        solver,
    )

    if "building_variables" not in context:

        raise ValueError(
            "Building geometry variables are missing."
        )

    variables = context["building_variables"]

    rectangle = {

        "x": solver.value(
            variables["x"]
        ),

        "y": solver.value(
            variables["y"]
        ),

        "width": solver.value(
            variables["width"]
        ),

        "length": solver.value(
            variables["length"]
        ),
    }

    calculate_directional_rectangle_geometry(
        rectangle
    )

    return rectangle
def extract_solved_directional_geometry(
    context,
    solver,
):

    status_name = (
        validate_directional_solution_availability(
            context,
            solver,
        )
    )

    rectangles = (
        extract_directional_room_rectangles(
            context,
            solver,
        )
    )

    building = (
        extract_directional_building_rectangle(
            context,
            solver,
        )
    )

    validate_directional_verification_inputs(
        context,
        rectangles,
        building,
    )

    return {

        "version": (
            SOLVED_DIRECTIONAL_VERIFICATION_VERSION
        ),

        "solver_status": status_name,

        "total_rooms": len(rectangles),

        "plot": {

            "width": context["plot"]["width"],

            "length": context["plot"]["length"],
        },

        "rectangles": rectangles,

        "building": building,

        "unit": SOLVER_UNIT,
    }
def verify_solved_directional_geometry(
    context,
    solver,
):

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    report = verify_directional_geometry(

        context,

        geometry["rectangles"],

        geometry["building"],
    )

    report["solver_status"] = geometry[
        "solver_status"
    ]

    report["geometry_source"] = (
        "cp_sat_solution"
    )

    report["solution_available"] = True

    report["solved_geometry"] = geometry

    return report
def combine_fundamental_directional_reports(
    fundamental_report,
    directional_report,
):

    for name, report in (

        ("fundamental", fundamental_report),

        ("directional", directional_report),
    ):

        if not isinstance(report, dict):

            raise ValueError(
                f"Invalid {name} report."
            )

        if type(report.get("success")) is not bool:

            raise ValueError(
                f"Missing or invalid {name} "
                "verification status."
            )

    if directional_report.get("scope") != (
        "directional_relationships"
    ):

        raise ValueError(
            "Invalid directional verification scope."
        )

    fundamental_success = fundamental_report[
        "success"
    ]

    directional_success = directional_report[
        "success"
    ]

    success = (

        fundamental_success

        and directional_success
    )

    failed_layers = []

    if not fundamental_success:

        failed_layers.append("fundamental")

    if not directional_success:

        failed_layers.append("directional")

    violations = []

    for violation in fundamental_report[
        "violations"
    ]:

        violations.append({

            "verification_layer": "fundamental",

            "details": deepcopy(violation),
        })

    for violation in directional_report[
        "hard_violations"
    ]:

        violations.append({

            "verification_layer": "directional",

            "details": deepcopy(violation),
        })

    return {

        "version": (
            SOLVED_DIRECTIONAL_VERIFICATION_VERSION
        ),

        "scope": (
            "fundamental_and_directional"
        ),

        "success": success,

        "fundamental_verified": (
            fundamental_success
        ),

        "directional_verified": (
            directional_success
        ),

        "total_verification_layers": 2,

        "passed_verification_layers": (

            int(fundamental_success)

            + int(directional_success)
        ),

        "failed_verification_layers": (
            failed_layers
        ),

        "hard_violation_count": len(violations),

        "hard_violations": violations,

        "soft_directional_violation_count": (
            directional_report[
                "soft_violation_count"
            ]
        ),

        "deferred_relationship_count": (
            directional_report[
                "total_deferred_relationships"
            ]
        ),

        "all_input_relationships_evaluated": (
            directional_report[
                "all_relationships_evaluated"
            ]
        ),

        "hard_directional_satisfaction": (
            directional_report["hard_summary"][
                "satisfaction_percentage"
            ]
        ),

        "soft_directional_satisfaction": (
            directional_report["soft_summary"][
                "satisfaction_percentage"
            ]
        ),

        "weighted_soft_directional_satisfaction": (
            directional_report[
                "weighted_soft_summary"
            ]["weighted_satisfaction_percentage"]
        ),

        "fundamental_report": deepcopy(
            fundamental_report
        ),

        "directional_report": deepcopy(
            directional_report
        ),
    }
def verify_fundamental_and_directional_geometry(
    context,
    solver,
):

    status_name = (
        validate_directional_solution_availability(
            context,
            solver,
        )
    )

    fundamental_report = (
        verify_fundamental_geometry(
            context,
            solver,
        )
    )

    directional_report = (
        verify_solved_directional_geometry(
            context,
            solver,
        )
    )

    combined_report = (
        combine_fundamental_directional_reports(

            fundamental_report,

            directional_report,
        )
    )

    combined_report["solver_status"] = (
        status_name
    )

    combined_report["solution_available"] = True

    combined_report["total_rooms"] = len(
        context["room_ids"]
    )

    return combined_report
# ============================================================
# DIRECTIONAL CONSTRAINT COVERAGE VALIDATION
# ============================================================

from collections import Counter


DIRECTIONAL_COVERAGE_VERSION = "1.0"


DIRECTIONAL_COVERAGE_CONFIG = {
    "horizontal": {
        "registry_category": "horizontal_relationship",
        "initialized_key": "horizontal_constraints_initialized",
    },

    "vertical": {
        "registry_category": "vertical_relationship",
        "initialized_key": "vertical_constraints_initialized",
    },

    "regional": {
        "registry_category": "regional_relationship",
        "initialized_key": "regional_constraints_initialized",
    },

    "central": {
        "registry_category": "central_relationship",
        "initialized_key": "central_constraints_initialized",
    },
}
def get_directional_coverage_key(
    category,
    relationship,
):

    if category in {"horizontal", "vertical"}:

        return (
            relationship["type"],
            relationship["source"],
            relationship["target"],
        )

    if category == "regional":

        return (
            relationship["type"],
            relationship["source"],
            relationship["location"],
        )

    if category == "central":

        return (
            relationship["type"],
            relationship["source"],
        )

    raise ValueError(
        f"Unsupported directional category: {category}"
    )
def validate_directional_category_coverage(
    context,
    category,
):

    if category not in DIRECTIONAL_COVERAGE_CONFIG:

        raise ValueError(
            f"Unsupported directional category: {category}"
        )

    configuration = DIRECTIONAL_COVERAGE_CONFIG[
        category
    ]

    # Rebuild expected relationships from
    # the prepared specification.

    directional_information = (
        prepare_directional_relationships(context)
    )

    expected_relationships = (
        directional_information["hard"][category]
    )

    soft_relationships = (
        directional_information["soft"][category]
    )

    registered_relationships = [
        entry
        for entry in context["constraint_registry"]
        if entry.get("category")
        == configuration["registry_category"]
    ]

    expected_keys = Counter(
        get_directional_coverage_key(
            category,
            relationship,
        )
        for relationship in expected_relationships
    )

    registered_keys = Counter()

    invalid_registrations = []

    for relationship in registered_relationships:

        try:

            key = get_directional_coverage_key(
                category,
                relationship,
            )

            if relationship.get("priority") != "hard":

                raise ValueError(
                    "Directional registration must be hard."
                )

            registered_keys[key] += 1

        except (KeyError, TypeError, ValueError) as error:

            invalid_registrations.append({
                "relationship": deepcopy(relationship),
                "reason": str(error),
            })

    missing_keys = (
        expected_keys - registered_keys
    )

    unexpected_keys = (
        registered_keys - expected_keys
    )

    duplicate_keys = {
        key: count
        for key, count in registered_keys.items()
        if count > 1
    }

    initialized = (
        context.get(
            configuration["initialized_key"]
        ) is True
    )

    covered_relationships = sum(
        min(count, registered_keys[key])
        for key, count in expected_keys.items()
    )

    total_expected = len(
        expected_relationships
    )

    coverage_percentage = (
        covered_relationships
        / total_expected
        * 100
        if total_expected > 0
        else 100.0
    )

    success = (
        initialized
        and not missing_keys
        and not unexpected_keys
        and not duplicate_keys
        and not invalid_registrations
    )

    return {
        "category": category,

        "success": success,

        "initialized": initialized,

        "total_expected": total_expected,

        "total_registered": len(
            registered_relationships
        ),

        "covered_relationships": (
            covered_relationships
        ),

        "coverage_percentage": (
            coverage_percentage
        ),

        "missing_count": sum(
            missing_keys.values()
        ),

        "unexpected_count": sum(
            unexpected_keys.values()
        ),

        "duplicate_count": sum(
            count - 1
            for count in duplicate_keys.values()
        ),

        "invalid_count": len(
            invalid_registrations
        ),

        "missing_relationships": [
            {
                "key": list(key),
                "count": count,
            }
            for key, count in missing_keys.items()
        ],

        "unexpected_relationships": [
            {
                "key": list(key),
                "count": count,
            }
            for key, count in unexpected_keys.items()
        ],

        "duplicate_relationships": [
            {
                "key": list(key),
                "count": count,
            }
            for key, count in duplicate_keys.items()
        ],

        "invalid_registrations": (
            invalid_registrations
        ),

        "soft_relationships_deferred": len(
            soft_relationships
        ),
    }
def validate_directional_constraint_coverage(
    context,
):

    validate_directional_prerequisites(context)

    directional_information = (
        prepare_directional_relationships(context)
    )

    cached_information = context.get(
        "directional_information"
    )

    information_consistent = (
        cached_information
        == directional_information
    )

    category_reports = {}

    for category in DIRECTIONAL_COVERAGE_CONFIG:

        category_reports[category] = (
            validate_directional_category_coverage(
                context,
                category,
            )
        )

    reports = list(
        category_reports.values()
    )

    total_expected = sum(
        report["total_expected"]
        for report in reports
    )

    total_registered = sum(
        report["total_registered"]
        for report in reports
    )

    total_covered = sum(
        report["covered_relationships"]
        for report in reports
    )

    passed_categories = [
        category
        for category, report
        in category_reports.items()
        if report["success"]
    ]

    failed_categories = [
        category
        for category, report
        in category_reports.items()
        if not report["success"]
    ]

    deferred_hard = len(
        directional_information["deferred"]["hard"]
    )

    deferred_soft = len(
        directional_information["deferred"]["soft"]
    )

    soft_directional = sum(
        report["soft_relationships_deferred"]
        for report in reports
    )

    success = (
        information_consistent
        and not failed_categories
    )

    return {
        "version": DIRECTIONAL_COVERAGE_VERSION,

        "success": success,

        "scope": "directional_relationships",

        "directional_information_consistent": (
            information_consistent
        ),

        "total_categories": len(reports),

        "passed_categories": len(
            passed_categories
        ),

        "failed_categories": len(
            failed_categories
        ),

        "passed_category_names": (
            passed_categories
        ),

        "failed_category_names": (
            failed_categories
        ),

        "total_hard_directional": total_expected,

        "total_registered": total_registered,

        "total_covered": total_covered,

        "coverage_percentage": (
            total_covered / total_expected * 100
            if total_expected > 0
            else 100.0
        ),

        "missing_count": sum(
            report["missing_count"]
            for report in reports
        ),

        "unexpected_count": sum(
            report["unexpected_count"]
            for report in reports
        ),

        "duplicate_count": sum(
            report["duplicate_count"]
            for report in reports
        ),

        "invalid_count": sum(
            report["invalid_count"]
            for report in reports
        ),

        "soft_directional_deferred": (
            soft_directional
        ),

        "non_directional_hard_deferred": (
            deferred_hard
        ),

        "non_directional_soft_deferred": (
            deferred_soft
        ),

        "all_hard_relationships_covered": (
            success and deferred_hard == 0
        ),

        "category_reports": category_reports,
    }
# ============================================================
# UNIFIED DIRECTIONAL MODEL BUILDER
# ============================================================

DIRECTIONAL_MODEL_VERSION = "1.0"

DIRECTIONAL_MODEL_STAGE = "directional_geometry"
def validate_directional_model(context):

    validate_directional_prerequisites(context)

    fundamental_coverage = (
        validate_fundamental_constraint_coverage(
            context
        )
    )

    directional_coverage = (
        validate_directional_constraint_coverage(
            context
        )
    )

    model_validation_error = (
        context["model"].validate()
    )

    checks = {
        "fundamental_coverage": (
            fundamental_coverage["success"]
        ),

        "directional_coverage": (
            directional_coverage["success"]
        ),

        "mathematical_model_valid": (
            model_validation_error == ""
        ),
    }

    failed_checks = [
        name
        for name, success in checks.items()
        if not success
    ]

    return {
        "version": DIRECTIONAL_MODEL_VERSION,

        "success": not failed_checks,

        "total_checks": len(checks),

        "passed_checks": sum(
            checks.values()
        ),

        "failed_checks": failed_checks,

        "checks": checks,

        "fundamental_coverage": (
            fundamental_coverage
        ),

        "directional_coverage": (
            directional_coverage
        ),

        "model_validation_error": (
            model_validation_error
        ),
    }
def build_directional_geometry_model(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):

    # 1. Build the fundamental geometry model.

    context = build_fundamental_geometry_model(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    # 2. Prepare directional relationships.

    initialize_directional_information(
        context
    )

    # 3. Apply horizontal constraints.

    add_all_horizontal_relationship_constraints(
        context
    )

    # 4. Apply vertical constraints.

    add_all_vertical_relationship_constraints(
        context
    )

    # 5. Apply regional constraints.

    add_all_regional_relationship_constraints(
        context
    )

    # 6. Apply central constraints.

    add_all_central_relationship_constraints(
        context
    )

    # 7. Validate the complete model.

    validation = validate_directional_model(
        context
    )

    if not validation["success"]:

        raise ValueError(
            "Directional model validation failed: "
            f"{validation['failed_checks']}"
        )

    coverage = validation[
        "directional_coverage"
    ]

    # 8. Store directional model metadata.

    context["directional_model"] = {
        "version": DIRECTIONAL_MODEL_VERSION,

        "stage": DIRECTIONAL_MODEL_STAGE,

        "initialized": True,

        "validation": validation,

        "coverage": coverage,

        "all_hard_directional_covered": (
            coverage["success"]
        ),

        "all_hard_relationships_covered": (
            coverage[
                "all_hard_relationships_covered"
            ]
        ),

        "soft_optimization_pending": (
            coverage[
                "soft_directional_deferred"
            ] > 0
            or coverage[
                "non_directional_soft_deferred"
            ] > 0
        ),
    }

    return context
def get_directional_model_statistics(context):

    metadata = context.get(
        "directional_model"
    )

    if not metadata or not metadata.get(
        "initialized"
    ):

        raise ValueError(
            "Directional model is not initialized."
        )

    # Revalidate instead of relying exclusively
    # on the cached validation report.

    validation = validate_directional_model(
        context
    )

    coverage = validation[
        "directional_coverage"
    ]

    horizontal = (
        get_horizontal_constraint_summary(
            context
        )
    )

    vertical = (
        get_vertical_constraint_summary(
            context
        )
    )

    regional = (
        get_regional_constraint_summary(
            context
        )
    )

    central = (
        get_central_constraint_summary(
            context
        )
    )

    mathematical_constraints = (
        horizontal["total_constraints"]
        + vertical["total_constraints"]
        + regional[
            "total_mathematical_constraints"
        ]
        + central[
            "total_mathematical_constraints"
        ]
    )

    fundamental_statistics = (
        get_fundamental_model_statistics(
            context
        )
    )

    return {
        "version": DIRECTIONAL_MODEL_VERSION,

        "stage": DIRECTIONAL_MODEL_STAGE,

        "initialized": True,

        "model_valid": (
            validation["success"]
        ),

        "total_rooms": len(
            context["room_ids"]
        ),

        "total_hard_directional": (
            coverage["total_hard_directional"]
        ),

        "registered_directional_relationships": (
            coverage["total_registered"]
        ),

        "directional_mathematical_constraints": (
            mathematical_constraints
        ),

        "horizontal_constraints": (
            horizontal["total_constraints"]
        ),

        "vertical_constraints": (
            vertical["total_constraints"]
        ),

        "regional_constraints": (
            regional[
                "total_mathematical_constraints"
            ]
        ),

        "central_constraints": (
            central[
                "total_mathematical_constraints"
            ]
        ),

        "coverage_percentage": (
            coverage["coverage_percentage"]
        ),

        "soft_directional_deferred": (
            coverage["soft_directional_deferred"]
        ),

        "non_directional_hard_deferred": (
            coverage[
                "non_directional_hard_deferred"
            ]
        ),

        "non_directional_soft_deferred": (
            coverage[
                "non_directional_soft_deferred"
            ]
        ),

        "all_hard_relationships_covered": (
            coverage[
                "all_hard_relationships_covered"
            ]
        ),

        "model_variable_count": len(
            context["model"].proto.variables
        ),

        "model_constraint_count": len(
            context["model"].proto.constraints
        ),

        "fundamental_statistics": (
            fundamental_statistics
        ),

        "warnings": list(
            context["warnings"]
        ),
    }
# ============================================================
# DIRECTIONAL SOLVER EXECUTION
# ============================================================

DIRECTIONAL_EXECUTION_VERSION = "1.0"
def create_directional_execution_result(
    context,
    status_name,
    verification=None,
    statistics=None,
    diagnostics=None,
):

    status_information = interpret_solver_status(
        status_name
    )

    solution_available = status_information[
        "solution_available"
    ]

    verification_performed = (
        verification is not None
    )

    fundamental_verified = (
        verification_performed
        and verification["fundamental_verified"]
    )

    directional_verified = (
        verification_performed
        and verification["directional_verified"]
    )

    geometry_verified = (
        verification_performed
        and verification["success"]
    )

    coverage = context[
        "directional_model"
    ]["coverage"]

    success = (
        solution_available
        and geometry_verified
    )

    # Directional-stage success must not be
    # confused with complete prompt satisfaction.

    all_hard_relationships_verified = (
        success
        and coverage[
            "non_directional_hard_deferred"
        ] == 0
    )

    total_attachments = len(
        context["prepared_inputs"]["attachments"]
    )

    all_mandatory_requirements_verified = (
        all_hard_relationships_verified
        and total_attachments == 0
    )

    if success:

        message = (
            "Directional geometry generated "
            "and independently verified."
        )

        if not all_mandatory_requirements_verified:

            message += (
                " Additional mandatory requirements "
                "remain deferred."
            )

    elif solution_available:

        message = (
            "A solution was returned, but "
            "independent verification failed."
        )

    else:

        message = status_information[
            "message"
        ]

    return {
        "version": DIRECTIONAL_EXECUTION_VERSION,

        "stage": DIRECTIONAL_MODEL_STAGE,

        "success": success,

        "solver_status": status_name,

        "solution_available": solution_available,

        "optimality_proven": (
            status_information["optimality_proven"]
        ),

        "infeasibility_proven": (
            status_information["infeasibility_proven"]
        ),

        "verification_performed": (
            verification_performed
        ),

        "geometry_verified": geometry_verified,

        "fundamental_verified": fundamental_verified,

        "directional_verified": directional_verified,

        "all_hard_relationships_verified": (
            all_hard_relationships_verified
        ),

        "all_mandatory_requirements_verified": (
            all_mandatory_requirements_verified
        ),

        "total_rooms": len(
            context["room_ids"]
        ),

        "total_hard_directional": (
            coverage["total_hard_directional"]
        ),

        "soft_directional_deferred": (
            coverage["soft_directional_deferred"]
        ),

        "non_directional_hard_deferred": (
            coverage[
                "non_directional_hard_deferred"
            ]
        ),

        "non_directional_soft_deferred": (
            coverage[
                "non_directional_soft_deferred"
            ]
        ),

        "attachments_deferred": total_attachments,

        "soft_optimization_pending": (
            context["directional_model"][
                "soft_optimization_pending"
            ]
        ),

        "message": message,

        "verification": verification,

        "statistics": statistics,

        "diagnostics": diagnostics or {},

        "warnings": list(
            context["warnings"]
        ),
    }
def execute_directional_solver(context):

    metadata = context.get(
        "directional_model"
    )

    if not metadata or not metadata.get(
        "initialized"
    ):

        raise ValueError(
            "Directional model is not initialized."
        )

    # Validate the model again before solving.

    validation = validate_directional_model(
        context
    )

    if not validation["success"]:

        result = create_directional_execution_result(
            context,

            status_name="MODEL_INVALID",

            diagnostics={
                "phase": "pre_execution_validation",

                "failed_checks": (
                    validation["failed_checks"]
                ),

                "validation": validation,
            },
        )

        return {
            "solver": None,
            "result": result,
        }

    # Create CP-SAT solver using existing configuration.

    solver = create_cp_sat_solver(
        context["config"]
    )

    # Execute the mathematical model.

    status = solver.solve(
        context["model"]
    )

    status_name = solver.status_name(
        status
    )

    statistics = get_solver_execution_statistics(
        solver
    )

    verification = None

    # Geometry can only be extracted when
    # CP-SAT has returned an actual solution.

    if status_name in SOLUTION_AVAILABLE_STATUSES:

        verification = (
            verify_fundamental_and_directional_geometry(
                context,
                solver,
            )
        )

    result = create_directional_execution_result(
        context,

        status_name=status_name,

        verification=verification,

        statistics=statistics,

        diagnostics={
            "phase": "solver_execution",

            "model_validation": validation,
        },
    )

    return {
        "solver": solver,
        "result": result,
    }
def solve_directional_geometry(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):

    # Build the complete directional model.

    context = build_directional_geometry_model(
        raw_spec,

        config=config,

        geometry_priors=geometry_priors,

        physical_priors=physical_priors,
    )

    # Execute and verify.

    execution = execute_directional_solver(
        context
    )

    return {
        "context": context,

        "solver": execution["solver"],

        "result": execution["result"],
    }

# ============================================================
# SAFE DIRECTIONAL SOLVER EXECUTION
# ============================================================

SAFE_DIRECTIONAL_SOLVER_VERSION = "1.0"

SAFE_DIRECTIONAL_SOLVER_STATUSES = {
    "SUCCESS",
    "MODEL_BUILD_REJECTED",
    "INFEASIBLE",
    "UNKNOWN",
    "MODEL_INVALID",
    "VERIFICATION_FAILED",
    "EXECUTION_ERROR",
    "INTERNAL_ERROR",
}
def classify_directional_execution(execution_result):

    if not isinstance(execution_result, dict):

        raise ValueError(
            "Execution result must be a dictionary."
        )

    status = execution_result.get(
        "solver_status"
    )

    if status in SOLUTION_AVAILABLE_STATUSES:

        if (
            execution_result.get("success") is True
            and execution_result.get(
                "geometry_verified"
            ) is True
        ):

            return "SUCCESS"

        return "VERIFICATION_FAILED"

    if status == "INFEASIBLE":

        return "INFEASIBLE"

    if status == "UNKNOWN":

        return "UNKNOWN"

    if status == "MODEL_INVALID":

        return "MODEL_INVALID"

    return "INTERNAL_ERROR"
def create_safe_directional_response(
    application_status,
    phase,
    message,
    execution_result=None,
    error_type=None,
    error_detail=None,
):

    if application_status not in (
        SAFE_DIRECTIONAL_SOLVER_STATUSES
    ):

        raise ValueError(
            f"Unsupported application status: "
            f"{application_status}"
        )

    execution = execution_result or {}

    success = (
        application_status == "SUCCESS"
        and execution.get("success") is True
        and execution.get("geometry_verified") is True
    )

    error = None

    if error_type is not None:

        error = {
            "type": error_type,
            "detail": error_detail,
        }

    return {
        "version": SAFE_DIRECTIONAL_SOLVER_VERSION,

        "stage": DIRECTIONAL_MODEL_STAGE,

        "success": success,

        "application_status": application_status,

        "phase": phase,

        "solver_status": execution.get(
            "solver_status"
        ),

        "solution_available": execution.get(
            "solution_available",
            False,
        ),

        "geometry_verified": (
            success
            and execution.get(
                "geometry_verified",
                False,
            )
        ),

        "all_hard_relationships_verified": (
            success
            and execution.get(
                "all_hard_relationships_verified",
                False,
            )
        ),

        "all_mandatory_requirements_verified": (
            success
            and execution.get(
                "all_mandatory_requirements_verified",
                False,
            )
        ),

        "soft_optimization_pending": execution.get(
            "soft_optimization_pending",
            False,
        ),

        "deferred_requirements": {
            "hard_relationships": execution.get(
                "non_directional_hard_deferred"
            ),

            "soft_directional": execution.get(
                "soft_directional_deferred"
            ),

            "soft_non_directional": execution.get(
                "non_directional_soft_deferred"
            ),

            "attachments": execution.get(
                "attachments_deferred"
            ),
        },

        "message": message,

        "execution_result": execution_result,

        "error": error,
    }
def safely_solve_directional_geometry(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):

    context = None

    solver = None

    # ========================================================
    # PHASE 1: MODEL CONSTRUCTION
    # ========================================================

    try:

        context = build_directional_geometry_model(
            raw_spec,

            config=config,

            geometry_priors=geometry_priors,

            physical_priors=physical_priors,
        )

    except ValueError as error:

        result = create_safe_directional_response(
            application_status="MODEL_BUILD_REJECTED",

            phase="model_construction",

            message=(
                "The directional model could not "
                "be constructed."
            ),

            error_type=type(error).__name__,

            error_detail=str(error),
        )

        return {
            "context": None,
            "solver": None,
            "result": result,
        }

    except Exception as error:

        result = create_safe_directional_response(
            application_status="INTERNAL_ERROR",

            phase="model_construction",

            message=(
                "An unexpected error occurred "
                "during model construction."
            ),

            error_type=type(error).__name__,

            error_detail=str(error),
        )

        return {
            "context": None,
            "solver": None,
            "result": result,
        }

    # ========================================================
    # PHASE 2: SOLVER EXECUTION
    # ========================================================

    try:

        execution = execute_directional_solver(
            context
        )

        solver = execution["solver"]

        execution_result = execution["result"]

        application_status = (
            classify_directional_execution(
                execution_result
            )
        )

        result = create_safe_directional_response(
            application_status=application_status,

            phase="solver_execution",

            message=execution_result["message"],

            execution_result=execution_result,
        )

        return {
            "context": context,

            "solver": solver,

            "result": result,
        }

    except Exception as error:

        result = create_safe_directional_response(
            application_status="EXECUTION_ERROR",

            phase="solver_execution",

            message=(
                "An unexpected error occurred "
                "during directional solver execution."
            ),

            error_type=type(error).__name__,

            error_detail=str(error),
        )

        return {
            "context": context,

            "solver": solver,

            "result": result,
        }

# ============================================================
# CONNECTIVITY RELATIONSHIP FOUNDATIONS
# Stage 4 - Milestone 6 - Step 6.1
# ============================================================

CONNECTIVITY_VERSION = "1.0"

CONNECTIVITY_RELATIONSHIP_TYPES = {
    "adjacent_to",
    "connected",
    "access",
}

CONNECTIVITY_CATEGORIES = (
    "adjacency",
    "connection",
    "access",
)

CONNECTIVITY_TYPE_MAPPING = {
    "adjacent_to": "adjacency",
    "connected": "connection",
    "access": "access",
}

CONNECTIVITY_CONTACT_SIDES = (
    "left",
    "right",
    "rear",
    "front",
)

DIRECT_ACCESS_RELATIONSHIP_TYPES = {
    "connected",
    "access",
}

DEFERRED_ADVANCED_RELATIONSHIP_TYPES = {
    "near",
    "far_from",
    "between",
    "ordered_sequence",
}
def classify_connectivity_relationship(
    relationship_type,
):
    """
    Return the connectivity category of a
    relationship, or None for unrelated types.
    """

    if not isinstance(relationship_type, str):

        raise ValueError(
            "Relationship type must be a string."
        )

    return CONNECTIVITY_TYPE_MAPPING.get(
        relationship_type
    )
def validate_connectivity_prerequisites(context):
    """
    Ensure that the directional geometry model
    is available before preparing connectivity.
    """

    if not isinstance(context, dict):

        raise ValueError(
            "Solver context must be a dictionary."
        )

    required_keys = (
        "model",
        "plot",
        "room_ids",
        "room_lookup",
        "room_variables",
        "prepared_inputs",
        "directional_model",
    )

    for key in required_keys:

        if key not in context:

            raise ValueError(
                f"Missing connectivity prerequisite: {key}"
            )

    if not context["directional_model"].get(
        "initialized",
        False,
    ):

        raise ValueError(
            "Directional model must be initialized "
            "before connectivity preparation."
        )

    validate_complete_geometry_model(context)

    prepared = context["prepared_inputs"]

    if "relationships" not in prepared:

        raise ValueError(
            "Prepared relationships are missing."
        )

    if "attachments" not in prepared:

        raise ValueError(
            "Prepared attachments are missing."
        )

    for priority in ("hard", "soft"):

        if not isinstance(
            prepared["relationships"].get(priority),
            list,
        ):

            raise ValueError(
                f"Invalid {priority} relationship list."
            )

    if not isinstance(
        prepared["attachments"],
        list,
    ):

        raise ValueError(
            "Prepared attachments must be a list."
        )

    return True
def validate_connectivity_relationship(
    relationship,
    room_ids,
):
    """
    Validate a binary connectivity relationship.
    """

    if not isinstance(relationship, dict):

        raise ValueError(
            "Connectivity relationship must "
            "be a dictionary."
        )

    relationship_type = relationship.get("type")

    if relationship_type not in (
        CONNECTIVITY_RELATIONSHIP_TYPES
    ):

        raise ValueError(
            "Unsupported connectivity relationship: "
            f"{relationship_type}"
        )

    source = relationship.get("source")

    target = relationship.get("target")

    if source not in room_ids:

        raise ValueError(
            f"Unknown connectivity source: {source}"
        )

    if target not in room_ids:

        raise ValueError(
            f"Unknown connectivity target: {target}"
        )

    if source == target:

        raise ValueError(
            "A room cannot connect to itself."
        )

    priority = relationship.get("priority")

    if priority not in {"hard", "soft"}:

        raise ValueError(
            f"Invalid connectivity priority: {priority}"
        )

    return True
def prepare_connectivity_relationship(
    relationship,
    room_ids,
):
    """
    Convert a normalized relationship into a
    connectivity-specific requirement record.
    """

    validate_connectivity_relationship(
        relationship,
        room_ids,
    )

    prepared = deepcopy(relationship)

    relationship_type = prepared["type"]

    prepared["category"] = (
        classify_connectivity_relationship(
            relationship_type
        )
    )

    prepared["requires_shared_boundary"] = True

    prepared["requires_direct_access"] = (
        relationship_type
        in DIRECT_ACCESS_RELATIONSHIP_TYPES
    )

    prepared["min_shared_boundary"] = (
        MIN_SHARED_BOUNDARY_INCHES
    )

    prepared["unit"] = SOLVER_UNIT

    prepared["allowed_sides"] = list(
        CONNECTIVITY_CONTACT_SIDES
    )

    return prepared
def prepare_connectivity_attachment(
    attachment,
    room_ids,
):
    """
    Prepare an existing solver attachment
    for connectivity constraint implementation.
    """

    if not isinstance(attachment, dict):

        raise ValueError(
            "Attachment must be a dictionary."
        )

    source = attachment.get("source")

    target = attachment.get("target")

    if source not in room_ids:

        raise ValueError(
            f"Unknown attachment source: {source}"
        )

    if target not in room_ids:

        raise ValueError(
            f"Unknown attachment target: {target}"
        )

    if source == target:

        raise ValueError(
            "A room cannot be attached to itself."
        )

    if attachment.get("priority") != "hard":

        raise ValueError(
            "Room attachments must be mandatory."
        )

    minimum = attachment.get(
        "min_shared_boundary",
        MIN_SHARED_BOUNDARY_INCHES,
    )

    if (
        isinstance(minimum, bool)
        or not isinstance(minimum, int)
        or minimum <= 0
    ):

        raise ValueError(
            "Attachment minimum shared boundary "
            "must be a positive integer."
        )

    allowed_sides = attachment.get(
        "allowed_sides",
        list(CONNECTIVITY_CONTACT_SIDES),
    )

    if (
        not isinstance(allowed_sides, (list, tuple))
        or not allowed_sides
        or any(
            side not in CONNECTIVITY_CONTACT_SIDES
            for side in allowed_sides
        )
    ):

        raise ValueError(
            "Invalid attachment contact sides."
        )

    prepared = deepcopy(attachment)

    prepared["type"] = "attached_to"

    prepared["category"] = "attachment"

    prepared["requires_shared_boundary"] = True

    prepared["requires_direct_access"] = True

    prepared["min_shared_boundary"] = minimum

    prepared["allowed_sides"] = list(
        dict.fromkeys(allowed_sides)
    )

    prepared["unit"] = SOLVER_UNIT

    return prepared
def prepare_connectivity_relationships(context):
    """
    Separate hard connectivity, soft connectivity,
    attachments and deferred advanced relationships.
    """

    validate_connectivity_prerequisites(context)

    room_ids = set(context["room_ids"])

    prepared_inputs = context["prepared_inputs"]

    information = {

        "version": CONNECTIVITY_VERSION,

        "hard": {
            category: []
            for category in CONNECTIVITY_CATEGORIES
        },

        "soft": {
            category: []
            for category in CONNECTIVITY_CATEGORIES
        },

        "attachments": [],

        "deferred": {
            "hard": [],
            "soft": [],
        },

        "non_connectivity": {
            "hard": [],
            "soft": [],
        },
    }

    for priority in ("hard", "soft"):

        relationships = prepared_inputs[
            "relationships"
        ][priority]

        for relationship in relationships:

            relationship_type = relationship["type"]

            category = (
                classify_connectivity_relationship(
                    relationship_type
                )
            )

            if category is not None:

                prepared = (
                    prepare_connectivity_relationship(
                        relationship,
                        room_ids,
                    )
                )

                if prepared["priority"] != priority:

                    raise ValueError(
                        "Connectivity priority does not "
                        "match its relationship group."
                    )

                information[priority][category].append(
                    prepared
                )

            elif relationship_type in (
                DEFERRED_ADVANCED_RELATIONSHIP_TYPES
            ):

                information["deferred"][
                    priority
                ].append(
                    deepcopy(relationship)
                )

            else:

                information["non_connectivity"][
                    priority
                ].append(
                    deepcopy(relationship)
                )

    for attachment in prepared_inputs["attachments"]:

        prepared = prepare_connectivity_attachment(
            attachment,
            room_ids,
        )

        information["attachments"].append(
            prepared
        )

    return information
def initialize_connectivity_information(context):
    """
    Initialize connectivity information without
    adding mathematical constraints.
    """

    if "connectivity_information" in context:

        raise ValueError(
            "Connectivity information is "
            "already initialized."
        )

    information = (
        prepare_connectivity_relationships(context)
    )

    context["connectivity_information"] = (
        information
    )

    return information
def get_connectivity_relationship_summary(context):
    """
    Return a serializable summary of prepared
    connectivity requirements.
    """

    if "connectivity_information" not in context:

        raise ValueError(
            "Connectivity information has "
            "not been initialized."
        )

    information = context[
        "connectivity_information"
    ]

    hard_counts = {

        category: len(
            information["hard"][category]
        )

        for category in CONNECTIVITY_CATEGORIES
    }

    soft_counts = {

        category: len(
            information["soft"][category]
        )

        for category in CONNECTIVITY_CATEGORIES
    }

    total_hard = sum(hard_counts.values())

    total_soft = sum(soft_counts.values())

    total_attachments = len(
        information["attachments"]
    )

    return {

        "version": CONNECTIVITY_VERSION,

        "initialized": True,

        "hard_counts": hard_counts,

        "soft_counts": soft_counts,

        "total_hard_connectivity": total_hard,

        "total_soft_connectivity": total_soft,

        "total_attachments": total_attachments,

        "total_mandatory_connectivity": (
            total_hard + total_attachments
        ),

        "total_connectivity_requirements": (
            total_hard
            + total_soft
            + total_attachments
        ),

        "deferred_hard_relationships": len(
            information["deferred"]["hard"]
        ),

        "deferred_soft_relationships": len(
            information["deferred"]["soft"]
        ),

        "non_connectivity_hard_relationships": len(
            information["non_connectivity"]["hard"]
        ),

        "non_connectivity_soft_relationships": len(
            information["non_connectivity"]["soft"]
        ),

        "minimum_shared_boundary_inches": (
            MIN_SHARED_BOUNDARY_INCHES
        ),

        "minimum_shared_boundary_ft": (
            MIN_SHARED_BOUNDARY_FT
        ),

        "unit": SOLVER_UNIT,

        "constraints_implemented": False,
    }
# ============================================================
# SHARED BOUNDARY GEOMETRY
# Stage 4 - Milestone 6 - Step 6.2
# ============================================================

SHARED_BOUNDARY_GEOMETRY_VERSION = "1.0"

OPPOSITE_CONTACT_SIDES = {
    "left": "right",
    "right": "left",
    "rear": "front",
    "front": "rear",
}


def normalize_contact_rectangle(rectangle):
    """
    Validate and independently calculate
    rectangular geometry in solver inches.
    """

    if not isinstance(rectangle, dict):
        raise ValueError(
            "Rectangle must be a dictionary."
        )

    required_keys = (
        "x",
        "y",
        "width",
        "length",
    )

    for key in required_keys:

        if key not in rectangle:
            raise ValueError(
                f"Missing rectangle field: {key}"
            )

        value = rectangle[key]

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
        ):
            raise ValueError(
                f"Rectangle {key} must be an integer."
            )

    x = rectangle["x"]
    y = rectangle["y"]

    width = rectangle["width"]
    length = rectangle["length"]

    if x < 0 or y < 0:
        raise ValueError(
            "Rectangle coordinates cannot be negative."
        )

    if width <= 0 or length <= 0:
        raise ValueError(
            "Rectangle dimensions must be positive."
        )

    return {
        "room_id": rectangle.get("room_id"),
        "x": x,
        "y": y,
        "width": width,
        "length": length,
        "x_end": x + width,
        "y_end": y + length,
        "unit": SOLVER_UNIT,
    }
def calculate_interval_overlap(
    start_a,
    end_a,
    start_b,
    end_b,
):
    """
    Calculate the overlap between two
    one-dimensional intervals.
    """

    for value in (
        start_a,
        end_a,
        start_b,
        end_b,
    ):

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
        ):
            raise ValueError(
                "Interval coordinates must be integers."
            )

    if start_a > end_a or start_b > end_b:
        raise ValueError(
            "Invalid interval endpoints."
        )

    start = max(start_a, start_b)

    end = min(end_a, end_b)

    overlap_length = max(
        0,
        end - start,
    )

    return {
        "start": start if end >= start else None,
        "end": end if end >= start else None,
        "length": overlap_length,
        "has_overlap": overlap_length > 0,
        "touches_at_point": end == start,
        "unit": SOLVER_UNIT,
    }
def validate_minimum_shared_boundary(
    minimum,
):
    """
    Validate a shared boundary threshold.
    """

    if (
        isinstance(minimum, bool)
        or not isinstance(minimum, int)
        or minimum <= 0
    ):
        raise ValueError(
            "Minimum shared boundary must "
            "be a positive integer."
        )

    return minimum
def create_shared_boundary_record(
    side,
    coordinate,
    overlap,
    minimum,
):
    """
    Describe a shared boundary relative
    to the source rectangle.
    """

    if side not in CONNECTIVITY_CONTACT_SIDES:
        raise ValueError(
            f"Unsupported contact side: {side}"
        )

    validate_minimum_shared_boundary(
        minimum
    )

    if not overlap["has_overlap"]:
        return None

    orientation = (
        "vertical"
        if side in {"left", "right"}
        else "horizontal"
    )

    start = overlap["start"]
    end = overlap["end"]

    if orientation == "vertical":

        start_point = {
            "x": coordinate,
            "y": start,
        }

        end_point = {
            "x": coordinate,
            "y": end,
        }

    else:

        start_point = {
            "x": start,
            "y": coordinate,
        }

        end_point = {
            "x": end,
            "y": coordinate,
        }

    shared_length = overlap["length"]

    return {
        "source_side": side,

        "target_side":
            OPPOSITE_CONTACT_SIDES[side],

        "orientation": orientation,

        "coordinate": coordinate,

        "start_point": start_point,

        "end_point": end_point,

        "shared_length": shared_length,

        "shared_length_ft":
            solver_units_to_feet(
                shared_length
            ),

        "minimum_required": minimum,

        "meets_minimum":
            shared_length >= minimum,

        "unit": SOLVER_UNIT,
    }
def calculate_shared_boundaries(
    rectangle_a,
    rectangle_b,
    minimum=MIN_SHARED_BOUNDARY_INCHES,
):
    """
    Independently detect all positive-length
    shared boundaries between two rectangles.
    """

    validate_minimum_shared_boundary(
        minimum
    )

    a = normalize_contact_rectangle(
        rectangle_a
    )

    b = normalize_contact_rectangle(
        rectangle_b
    )

    if (
        a["room_id"] is not None
        and a["room_id"] == b["room_id"]
    ):
        raise ValueError(
            "Cannot evaluate contact of a room "
            "with itself."
        )

    x_overlap = calculate_interval_overlap(
        a["x"],
        a["x_end"],
        b["x"],
        b["x_end"],
    )

    y_overlap = calculate_interval_overlap(
        a["y"],
        a["y_end"],
        b["y"],
        b["y_end"],
    )

    interior_overlap = (
        x_overlap["has_overlap"]
        and y_overlap["has_overlap"]
    )

    boundaries = []

    # Left contact

    if b["x_end"] == a["x"]:

        boundary = create_shared_boundary_record(
            "left",
            a["x"],
            y_overlap,
            minimum,
        )

        if boundary is not None:
            boundaries.append(boundary)

    # Right contact

    if a["x_end"] == b["x"]:

        boundary = create_shared_boundary_record(
            "right",
            a["x_end"],
            y_overlap,
            minimum,
        )

        if boundary is not None:
            boundaries.append(boundary)

    # Rear contact

    if b["y_end"] == a["y"]:

        boundary = create_shared_boundary_record(
            "rear",
            a["y"],
            x_overlap,
            minimum,
        )

        if boundary is not None:
            boundaries.append(boundary)

    # Front contact

    if a["y_end"] == b["y"]:

        boundary = create_shared_boundary_record(
            "front",
            a["y_end"],
            x_overlap,
            minimum,
        )

        if boundary is not None:
            boundaries.append(boundary)

    corner_contact = (
        x_overlap["touches_at_point"]
        and y_overlap["touches_at_point"]
    )

    valid_boundaries = [

        boundary

        for boundary in boundaries

        if boundary["meets_minimum"]
    ]

    maximum_shared_length = max(
        (
            boundary["shared_length"]

            for boundary in boundaries
        ),
        default=0,
    )

    if interior_overlap:

        contact_type = "overlapping"

    elif valid_boundaries:

        contact_type = "usable_boundary"

    elif boundaries:

        contact_type = "insufficient_boundary"

    elif corner_contact:

        contact_type = "corner_contact"

    else:

        contact_type = "disconnected"

    return {
        "version":
            SHARED_BOUNDARY_GEOMETRY_VERSION,

        "source_room_id": a["room_id"],

        "target_room_id": b["room_id"],

        "contact_type": contact_type,

        "has_interior_overlap": interior_overlap,

        "has_corner_contact": corner_contact,

        "has_shared_boundary": bool(boundaries),

        "has_usable_boundary": (
            bool(valid_boundaries)
            and not interior_overlap
        ),

        "boundary_count": len(boundaries),

        "valid_boundary_count":
            len(valid_boundaries),

        "maximum_shared_length":
            maximum_shared_length,

        "maximum_shared_length_ft":
            solver_units_to_feet(
                maximum_shared_length
            ),

        "minimum_required": minimum,

        "boundaries": boundaries,

        "valid_boundaries": valid_boundaries,

        "unit": SOLVER_UNIT,
    }
def evaluate_shared_boundary_requirement(
    rectangle_a,
    rectangle_b,
    minimum=MIN_SHARED_BOUNDARY_INCHES,
    allowed_sides=None,
):
    """
    Evaluate shared boundary geometry against
    a minimum length and permitted contact sides.
    """

    if allowed_sides is None:

        allowed_sides = list(
            CONNECTIVITY_CONTACT_SIDES
        )

    if (
        not isinstance(
            allowed_sides,
            (list, tuple),
        )
        or not allowed_sides
        or any(
            side not in CONNECTIVITY_CONTACT_SIDES

            for side in allowed_sides
        )
    ):
        raise ValueError(
            "Invalid allowed contact sides."
        )

    allowed_sides = list(
        dict.fromkeys(allowed_sides)
    )

    geometry = calculate_shared_boundaries(
        rectangle_a,
        rectangle_b,
        minimum=minimum,
    )

    matching_boundaries = [

        boundary

        for boundary in geometry["boundaries"]

        if (
            boundary["source_side"]
            in allowed_sides

            and boundary["meets_minimum"]
        )
    ]

    satisfied = (
        bool(matching_boundaries)
        and not geometry["has_interior_overlap"]
    )

    return {
        "success": satisfied,

        "satisfied": satisfied,

        "source_room_id":
            geometry["source_room_id"],

        "target_room_id":
            geometry["target_room_id"],

        "minimum_required": minimum,

        "allowed_sides": allowed_sides,

        "matching_boundary_count":
            len(matching_boundaries),

        "matching_boundaries":
            matching_boundaries,

        "geometry": geometry,

        "unit": SOLVER_UNIT,
    }
# ============================================================
# REIFIED CP-SAT CONTACT CONSTRAINTS
# Stage 4 - Milestone 6 - Step 6.3
# ============================================================

REIFIED_CONTACT_VERSION = "1.0"

REIFIED_CONTACT_CATEGORY = "reified_contact"

CONTACT_GEOMETRY_VARIABLE_KEYS = (
    "x",
    "y",
    "width",
    "length",
    "x_end",
    "y_end",
)
def normalize_contact_sides(allowed_sides=None):
    """
    Validate and normalize permitted contact sides.
    """

    if allowed_sides is None:
        allowed_sides = CONNECTIVITY_CONTACT_SIDES

    if (
        not isinstance(allowed_sides, (list, tuple))
        or not allowed_sides
        or any(
            side not in CONNECTIVITY_CONTACT_SIDES
            for side in allowed_sides
        )
    ):
        raise ValueError(
            "Invalid allowed contact sides."
        )

    return list(dict.fromkeys(allowed_sides))
def validate_reified_contact_prerequisites(
    context,
    source,
    target,
):
    """
    Validate room geometry before creating
    conditional contact constraints.
    """

    validate_connectivity_prerequisites(context)

    if "connectivity_information" not in context:
        raise ValueError(
            "Connectivity information must be initialized."
        )

    room_variables = context["room_variables"]

    if source not in room_variables:
        raise ValueError(
            f"Unknown contact source: {source}"
        )

    if target not in room_variables:
        raise ValueError(
            f"Unknown contact target: {target}"
        )

    if source == target:
        raise ValueError(
            "A room cannot contact itself."
        )

    for room_id in (source, target):

        variables = room_variables[room_id]

        for key in CONTACT_GEOMETRY_VARIABLE_KEYS:

            if key not in variables:
                raise ValueError(
                    f"Missing geometry variable "
                    f"{key} for {room_id}."
                )

    return True
def add_reified_contact_side(
    model,
    source_variables,
    target_variables,
    side,
    indicator,
    minimum=MIN_SHARED_BOUNDARY_INCHES,
):
    """
    Enforce shared boundary geometry when
    the supplied Boolean indicator is true.
    """

    validate_minimum_shared_boundary(minimum)

    if side not in CONNECTIVITY_CONTACT_SIDES:
        raise ValueError(
            f"Unsupported contact side: {side}"
        )

    a = source_variables
    b = target_variables

    # --------------------------------------------------------
    # Vertical shared boundary
    # --------------------------------------------------------

    if side in {"left", "right"}:

        if side == "left":

            alignment = (
                b["x_end"] == a["x"]
            )

        else:

            alignment = (
                a["x_end"] == b["x"]
            )

        conditions = [

            alignment,

            a["length"] >= minimum,

            b["length"] >= minimum,

            a["y_end"] - b["y"] >= minimum,

            b["y_end"] - a["y"] >= minimum,
        ]

    # --------------------------------------------------------
    # Horizontal shared boundary
    # --------------------------------------------------------

    else:

        if side == "rear":

            alignment = (
                b["y_end"] == a["y"]
            )

        else:

            alignment = (
                a["y_end"] == b["y"]
            )

        conditions = [

            alignment,

            a["width"] >= minimum,

            b["width"] >= minimum,

            a["x_end"] - b["x"] >= minimum,

            b["x_end"] - a["x"] >= minimum,
        ]

    for condition in conditions:

        model.add(
            condition
        ).only_enforce_if(
            indicator
        )

    return len(conditions)
def create_reified_contact_variables(
    context,
    source,
    target,
    minimum=MIN_SHARED_BOUNDARY_INCHES,
    allowed_sides=None,
):
    """
    Create conditional contact variables for
    a room pair.

    Contact remains optional until explicitly
    required by a subsequent constraint.
    """

    validate_reified_contact_prerequisites(
        context,
        source,
        target,
    )

    validate_minimum_shared_boundary(minimum)

    allowed_sides = normalize_contact_sides(
        allowed_sides
    )

    # Canonicalize side order for consistent reuse.

    allowed_sides = [
        side
        for side in CONNECTIVITY_CONTACT_SIDES
        if side in allowed_sides
    ]

    contact_key = (
        source,
        target,
        minimum,
        tuple(allowed_sides),
    )

    registry = context.setdefault(
        "reified_contact_variables",
        {},
    )

    # Reuse an identical contact definition.

    if contact_key in registry:
        return registry[contact_key]

    model = context["model"]

    a = context["room_variables"][source]

    b = context["room_variables"][target]

    contact_id = len(registry) + 1

    prefix = f"contact_{contact_id}"

    indicators = {}

    conditional_constraints = 0

    for side in allowed_sides:

        indicator = model.new_bool_var(
            f"{prefix}_{side}"
        )

        indicators[side] = indicator

        conditional_constraints += (
            add_reified_contact_side(
                model,
                a,
                b,
                side,
                indicator,
                minimum,
            )
        )

    contact_active = model.new_bool_var(
        f"{prefix}_active"
    )

    # Exactly one selected side when active.
    # No selected side when inactive.

    model.add(
        sum(indicators.values())
        == contact_active
    )

    record = {

        "contact_id": contact_id,

        "source": source,

        "target": target,

        "minimum_required": minimum,

        "allowed_sides": allowed_sides,

        "side_indicators": indicators,

        "contact_active": contact_active,

        "conditional_constraints":
            conditional_constraints,

        "selection_constraints": 1,

        "mandatory": False,

        "unit": SOLVER_UNIT,
    }

    registry[contact_key] = record

    context["constraint_registry"].append({

        "category": REIFIED_CONTACT_CATEGORY,

        "type": "conditional_contact_definition",

        "contact_id": contact_id,

        "source": source,

        "target": target,

        "minimum_required": minimum,

        "allowed_sides": list(allowed_sides),

        "conditional_constraints":
            conditional_constraints,

        "selection_constraints": 1,
    })

    return record
def require_reified_contact(
    context,
    contact_record,
):
    """
    Convert an optional contact definition
    into a mandatory geometric requirement.
    """

    registry = context.get(
        "reified_contact_variables",
        {},
    )

    if not any(
        record is contact_record
        for record in registry.values()
    ):
        raise ValueError(
            "Contact record does not belong "
            "to this solver context."
        )

    if contact_record["mandatory"]:
        return contact_record

    context["model"].add(
        contact_record["contact_active"] == 1
    )

    contact_record["mandatory"] = True

    context["constraint_registry"].append({

        "category": REIFIED_CONTACT_CATEGORY,

        "type": "mandatory_contact_activation",

        "contact_id":
            contact_record["contact_id"],

        "source": contact_record["source"],

        "target": contact_record["target"],
    })

    return contact_record
def get_reified_contact_summary(context):
    """
    Return serializable statistics about
    constructed contact definitions.
    """

    records = list(
        context.get(
            "reified_contact_variables",
            {},
        ).values()
    )

    mandatory_count = sum(
        record["mandatory"]
        for record in records
    )

    side_variables = sum(
        len(record["side_indicators"])
        for record in records
    )

    conditional_constraints = sum(
        record["conditional_constraints"]
        for record in records
    )

    selection_constraints = sum(
        record["selection_constraints"]
        for record in records
    )

    return {

        "version": REIFIED_CONTACT_VERSION,

        "total_contact_definitions":
            len(records),

        "mandatory_contacts":
            mandatory_count,

        "optional_contacts":
            len(records) - mandatory_count,

        "side_boolean_variables":
            side_variables,

        "activation_boolean_variables":
            len(records),

        "total_boolean_variables":
            side_variables + len(records),

        "conditional_constraints":
            conditional_constraints,

        "selection_constraints":
            selection_constraints,

        "activation_constraints":
            mandatory_count,

        "total_contact_constraints": (
            conditional_constraints
            + selection_constraints
            + mandatory_count
        ),

        "unit": SOLVER_UNIT,
    }
def extract_solved_reified_contacts(
    context,
    solver,
):
    """
    Extract selected contact indicators
    from a feasible CP-SAT solution.
    """

    status = solver.status_name(
        solver.response_proto.status
    )

    if status not in {"OPTIMAL", "FEASIBLE"}:
        raise ValueError(
            "A feasible solution is required "
            "to extract contact information."
        )

    results = []

    registry = context.get(
        "reified_contact_variables",
        {},
    )

    for record in registry.values():

        active = bool(
            solver.value(
                record["contact_active"]
            )
        )

        selected_sides = [

            side

            for side, indicator
            in record["side_indicators"].items()

            if solver.value(indicator) == 1
        ]

        results.append({

            "contact_id":
                record["contact_id"],

            "source":
                record["source"],

            "target":
                record["target"],

            "mandatory":
                record["mandatory"],

            "active":
                active,

            "selected_sides":
                selected_sides,

            "minimum_required":
                record["minimum_required"],

            "allowed_sides":
                list(record["allowed_sides"]),

            "unit":
                SOLVER_UNIT,
        })

    return results
# ============================================================
# ADJACENCY RELATIONSHIP CONSTRAINTS
# Stage 4 - Milestone 6 - Step 6.4
# ============================================================

ADJACENCY_CONSTRAINT_VERSION = "1.0"

ADJACENCY_CONSTRAINT_CATEGORY = (
    "adjacency_relationship"
)
def canonicalize_contact_pair(
    source,
    target,
    allowed_sides=None,
):
    """
    Normalize room-pair ordering while preserving
    the meaning of source-relative contact sides.
    """

    if (
        not isinstance(source, str)
        or not isinstance(target, str)
        or not source
        or not target
    ):
        raise ValueError(
            "Contact room IDs must be nonempty strings."
        )

    if source == target:
        raise ValueError(
            "A room cannot contact itself."
        )

    sides = normalize_contact_sides(
        allowed_sides
    )

    reversed_pair = source > target

    if reversed_pair:

        source, target = target, source

        sides = [
            OPPOSITE_CONTACT_SIDES[side]
            for side in sides
        ]

    sides = [
        side
        for side in CONNECTIVITY_CONTACT_SIDES
        if side in sides
    ]

    return {
        "source": source,
        "target": target,
        "allowed_sides": sides,
        "reversed": reversed_pair,
    }
def validate_adjacency_prerequisites(context):
    """
    Validate the solver context and prepared
    adjacency requirements before modifying
    the mathematical model.
    """

    validate_connectivity_prerequisites(context)

    if "connectivity_information" not in context:
        raise ValueError(
            "Connectivity information must be initialized."
        )

    if context.get(
        "adjacency_constraints_initialized",
        False,
    ):
        raise ValueError(
            "Adjacency constraints already initialized."
        )

    information = context[
        "connectivity_information"
    ]

    room_ids = set(context["room_ids"])

    for priority in ("hard", "soft"):

        for relationship in information[
            priority
        ]["adjacency"]:

            validate_connectivity_relationship(
                relationship,
                room_ids,
            )

            if relationship["type"] != "adjacent_to":
                raise ValueError(
                    "Invalid adjacency relationship type."
                )

            if relationship["priority"] != priority:
                raise ValueError(
                    "Adjacency priority mismatch."
                )

            validate_minimum_shared_boundary(
                relationship["min_shared_boundary"]
            )

            normalize_contact_sides(
                relationship["allowed_sides"]
            )

    return True
def get_or_create_canonical_contact(
    context,
    source,
    target,
    minimum=MIN_SHARED_BOUNDARY_INCHES,
    allowed_sides=None,
):
    """
    Reuse contact definitions across equivalent
    source-target orderings.
    """

    canonical = canonicalize_contact_pair(
        source,
        target,
        allowed_sides,
    )

    record = create_reified_contact_variables(
        context,

        canonical["source"],

        canonical["target"],

        minimum=minimum,

        allowed_sides=canonical[
            "allowed_sides"
        ],
    )

    return record
def add_hard_adjacency_constraint(
    context,
    relationship,
):
    """
    Convert a prepared hard adjacency
    relationship into mandatory contact.
    """

    validate_connectivity_relationship(
        relationship,
        set(context["room_ids"]),
    )

    if relationship["type"] != "adjacent_to":
        raise ValueError(
            "Expected an adjacent_to relationship."
        )

    if relationship["priority"] != "hard":
        raise ValueError(
            "Only hard adjacency can be mandatory."
        )

    source = relationship["source"]

    target = relationship["target"]

    minimum = relationship[
        "min_shared_boundary"
    ]

    allowed_sides = relationship[
        "allowed_sides"
    ]

    contact = get_or_create_canonical_contact(
        context,
        source,
        target,
        minimum=minimum,
        allowed_sides=allowed_sides,
    )

    require_reified_contact(
        context,
        contact,
    )

    registry_record = {
        "category":
            ADJACENCY_CONSTRAINT_CATEGORY,

        "type": "adjacent_to",

        "source": source,

        "target": target,

        "priority": "hard",

        "contact_id":
            contact["contact_id"],

        "minimum_required": minimum,

        "allowed_sides":
            list(allowed_sides),

        "requires_shared_boundary": True,

        "requires_direct_access": False,

        "unit": SOLVER_UNIT,
    }

    context["constraint_registry"].append(
        registry_record
    )

    return registry_record
def add_all_adjacency_constraints(context):
    """
    Automatically enforce every hard adjacency
    relationship from the prepared specification.

    Soft adjacency remains deferred.
    """

    validate_adjacency_prerequisites(context)

    information = context[
        "connectivity_information"
    ]

    applied = []

    for relationship in information[
        "hard"
    ]["adjacency"]:

        record = add_hard_adjacency_constraint(
            context,
            relationship,
        )

        applied.append(record)

    context["adjacency_constraints_initialized"] = True

    context["applied_adjacency_constraints"] = (
        applied
    )

    return get_adjacency_constraint_summary(
        context
    )
def get_adjacency_constraint_summary(context):
    """
    Return serializable adjacency coverage
    and contact reuse statistics.
    """

    information = context.get(
        "connectivity_information"
    )

    if information is None:
        raise ValueError(
            "Connectivity information is missing."
        )

    hard = information["hard"]["adjacency"]

    soft = information["soft"]["adjacency"]

    applied = context.get(
        "applied_adjacency_constraints",
        [],
    )

    contact_ids = {
        record["contact_id"]
        for record in applied
    }

    initialized = context.get(
        "adjacency_constraints_initialized",
        False,
    )

    return {
        "version":
            ADJACENCY_CONSTRAINT_VERSION,

        "initialized": initialized,

        "total_hard_adjacency":
            len(hard),

        "total_soft_adjacency":
            len(soft),

        "applied_hard_adjacency":
            len(applied),

        "unique_contact_definitions":
            len(contact_ids),

        "reused_contact_requirements":
            len(applied) - len(contact_ids),

        "soft_adjacency_deferred":
            len(soft),

        "all_hard_adjacency_covered": (
            initialized
            and len(applied) == len(hard)
        ),

        "requires_direct_access": False,

        "unit": SOLVER_UNIT,

        "applied_relationships":
            deepcopy(applied),
    }
# ============================================================
# CONNECTION AND ACCESS CONSTRAINTS
# Stage 4 - Milestone 6 - Step 6.5
# ============================================================

DIRECT_ACCESS_CONSTRAINT_VERSION = "1.0"

DIRECT_ACCESS_RELATIONSHIP_TYPES = {
    "connected": "connection",
    "access": "access",
}

DIRECT_ACCESS_CONSTRAINT_CATEGORIES = {
    "connected": "connection_relationship",
    "access": "access_relationship",
}
def validate_direct_access_prerequisites(context):
    """
    Validate prepared connection and access
    requirements before modifying the model.
    """

    validate_connectivity_prerequisites(context)

    if "connectivity_information" not in context:
        raise ValueError(
            "Connectivity information must be initialized."
        )

    if context.get(
        "direct_access_constraints_initialized",
        False,
    ):
        raise ValueError(
            "Direct access constraints already initialized."
        )

    information = context["connectivity_information"]

    room_ids = set(context["room_ids"])

    for priority in ("hard", "soft"):

        for relationship_type, group in (
            DIRECT_ACCESS_RELATIONSHIP_TYPES.items()
        ):

            for relationship in information[priority][group]:

                validate_connectivity_relationship(
                    relationship,
                    room_ids,
                )

                if relationship["type"] != relationship_type:
                    raise ValueError(
                        "Direct access relationship type mismatch."
                    )

                if relationship["priority"] != priority:
                    raise ValueError(
                        "Direct access priority mismatch."
                    )

                validate_minimum_shared_boundary(
                    relationship["min_shared_boundary"]
                )

                normalize_contact_sides(
                    relationship["allowed_sides"]
                )

    return True
def add_hard_direct_access_constraint(
    context,
    relationship,
):
    """
    Enforce geometric contact and preserve
    direct access semantics for future door planning.
    """

    validate_connectivity_relationship(
        relationship,
        set(context["room_ids"]),
    )

    relationship_type = relationship["type"]

    if relationship_type not in DIRECT_ACCESS_RELATIONSHIP_TYPES:
        raise ValueError(
            "Expected a connected or access relationship."
        )

    if relationship["priority"] != "hard":
        raise ValueError(
            "Only hard direct access can be mandatory."
        )

    source = relationship["source"]
    target = relationship["target"]

    minimum = relationship["min_shared_boundary"]

    allowed_sides = relationship["allowed_sides"]

    contact = get_or_create_canonical_contact(
        context,
        source,
        target,
        minimum=minimum,
        allowed_sides=allowed_sides,
    )

    require_reified_contact(
        context,
        contact,
    )

    registry_record = {
        "category":
            DIRECT_ACCESS_CONSTRAINT_CATEGORIES[
                relationship_type
            ],

        "type": relationship_type,

        "source": source,

        "target": target,

        "priority": "hard",

        "contact_id": contact["contact_id"],

        "minimum_required": minimum,

        "allowed_sides": list(allowed_sides),

        "requires_shared_boundary": True,

        "requires_direct_access": True,

        "door_planning_pending": True,

        "unit": SOLVER_UNIT,
    }

    context["constraint_registry"].append(
        registry_record
    )

    return registry_record
def add_all_direct_access_constraints(context):
    """
    Apply all hard connected and access relationships.

    Soft requirements remain deferred.
    """

    validate_direct_access_prerequisites(context)

    information = context["connectivity_information"]

    applied = []

    for group in ("connection", "access"):

        for relationship in information["hard"][group]:

            record = add_hard_direct_access_constraint(
                context,
                relationship,
            )

            applied.append(record)

    context["applied_direct_access_constraints"] = applied

    context["direct_access_constraints_initialized"] = True

    return get_direct_access_constraint_summary(
        context
    )
def get_direct_access_constraint_summary(context):
    """
    Return connection and access coverage statistics.
    """

    information = context.get(
        "connectivity_information"
    )

    if information is None:
        raise ValueError(
            "Connectivity information is missing."
        )

    hard_connection = len(
        information["hard"]["connection"]
    )

    hard_access = len(
        information["hard"]["access"]
    )

    soft_connection = len(
        information["soft"]["connection"]
    )

    soft_access = len(
        information["soft"]["access"]
    )

    applied = context.get(
        "applied_direct_access_constraints",
        [],
    )

    applied_connection = sum(
        record["type"] == "connected"
        for record in applied
    )

    applied_access = sum(
        record["type"] == "access"
        for record in applied
    )

    contact_ids = {
        record["contact_id"]
        for record in applied
    }

    adjacency_contact_ids = {
        record["contact_id"]
        for record in context.get(
            "applied_adjacency_constraints",
            [],
        )
    }

    initialized = context.get(
        "direct_access_constraints_initialized",
        False,
    )

    return {
        "version": DIRECT_ACCESS_CONSTRAINT_VERSION,

        "initialized": initialized,

        "total_hard_connection": hard_connection,

        "total_hard_access": hard_access,

        "total_soft_connection": soft_connection,

        "total_soft_access": soft_access,

        "total_hard_direct_access":
            hard_connection + hard_access,

        "applied_hard_connection": applied_connection,

        "applied_hard_access": applied_access,

        "applied_hard_direct_access": len(applied),

        "unique_contact_definitions": len(contact_ids),

        "reused_contact_requirements":
            len(applied) - len(contact_ids),

        "contacts_shared_with_adjacency":
            len(contact_ids & adjacency_contact_ids),

        "soft_direct_access_deferred":
            soft_connection + soft_access,

        "all_hard_direct_access_covered": (
            initialized
            and applied_connection == hard_connection
            and applied_access == hard_access
        ),

        "door_requirements_pending": len(applied),

        "doors_implemented": False,

        "unit": SOLVER_UNIT,

        "applied_relationships": deepcopy(applied),
    }
# ============================================================
# ATTACHMENT CONSTRAINTS
# Stage 4 - Milestone 6 - Step 6.6
# ============================================================

ATTACHMENT_CONSTRAINT_VERSION = "1.0"

ATTACHMENT_CONSTRAINT_CATEGORY = "attachment_relationship"
def validate_attachment_constraint_prerequisites(context):
    """
    Validate prepared attachments before constructing
    mandatory contact constraints.
    """

    validate_connectivity_prerequisites(context)

    if "connectivity_information" not in context:
        raise ValueError(
            "Connectivity information must be initialized."
        )

    if context.get(
        "attachment_constraints_initialized",
        False,
    ):
        raise ValueError(
            "Attachment constraints already initialized."
        )

    attachments = context["prepared_inputs"]["attachments"]

    room_ids = set(context["room_ids"])

    for attachment in attachments:

        validate_attachment_constraint_record(
            context,
            attachment,
        )

    return True
def validate_attachment_constraint_record(
    context,
    attachment,
):
    """
    Validate attachment semantics and parent identity.
    """

    source = attachment.get("source")
    target = attachment.get("target")

    room_lookup = context["room_lookup"]

    if source not in room_lookup:
        raise ValueError(
            f"Unknown attachment source: {source}"
        )

    if target not in room_lookup:
        raise ValueError(
            f"Unknown attachment target: {target}"
        )

    if source == target:
        raise ValueError(
            "A room cannot be attached to itself."
        )

    if attachment.get("priority") != "hard":
        raise ValueError(
            "Attachments must be mandatory."
        )

    if attachment.get("requires_shared_boundary") is not True:
        raise ValueError(
            "Attachments require a shared boundary."
        )

    if attachment.get("requires_direct_access") is not True:
        raise ValueError(
            "Attachments require direct access."
        )

    source_room = room_lookup[source]

    if source_room.get("attached_to") != target:
        raise ValueError(
            "Attachment target does not match "
            "the original room requirement."
        )

    validate_minimum_shared_boundary(
        attachment["min_shared_boundary"]
    )

    normalize_contact_sides(
        attachment["allowed_sides"]
    )

    return True
def add_hard_attachment_constraint(
    context,
    attachment,
):
    """
    Convert a room attachment into mandatory
    geometric contact.
    """

    validate_attachment_constraint_record(
        context,
        attachment,
    )

    source = attachment["source"]
    target = attachment["target"]

    minimum = attachment["min_shared_boundary"]

    allowed_sides = attachment["allowed_sides"]

    contact = get_or_create_canonical_contact(
        context,
        source,
        target,
        minimum=minimum,
        allowed_sides=allowed_sides,
    )

    require_reified_contact(
        context,
        contact,
    )

    source_room = context["room_lookup"][source]
    target_room = context["room_lookup"][target]

    source_outdoor = source_room["is_outdoor_space"]
    target_outdoor = target_room["is_outdoor_space"]

    registry_record = {
        "category": ATTACHMENT_CONSTRAINT_CATEGORY,

        "type": "attachment",

        "source": source,

        "target": target,

        "attached_room": source,

        "parent_room": target,

        "source_room_type": source_room["type"],

        "target_room_type": target_room["type"],

        "priority": "hard",

        "contact_id": contact["contact_id"],

        "minimum_required": minimum,

        "allowed_sides": list(allowed_sides),

        "requires_shared_boundary": True,

        "requires_direct_access": True,

        "door_planning_pending": True,

        "source_is_outdoor": source_outdoor,

        "target_is_outdoor": target_outdoor,

        "crosses_building_boundary": (
            source_outdoor != target_outdoor
        ),

        "unit": SOLVER_UNIT,
    }

    context["constraint_registry"].append(
        registry_record
    )

    return registry_record
def add_all_attachment_constraints(context):
    """
    Automatically enforce all prepared room attachments.
    """

    validate_attachment_constraint_prerequisites(
        context
    )

    attachments = context["prepared_inputs"]["attachments"]

    applied = []

    for attachment in attachments:

        record = add_hard_attachment_constraint(
            context,
            attachment,
        )

        applied.append(record)

    context["applied_attachment_constraints"] = applied

    context["attachment_constraints_initialized"] = True

    return get_attachment_constraint_summary(
        context
    )
def get_attachment_constraint_summary(context):
    """
    Return serializable attachment coverage statistics.
    """

    if "connectivity_information" not in context:
        raise ValueError(
            "Connectivity information is missing."
        )

    attachments = context["prepared_inputs"]["attachments"]

    applied = context.get(
        "applied_attachment_constraints",
        [],
    )

    initialized = context.get(
        "attachment_constraints_initialized",
        False,
    )

    contact_ids = {
        record["contact_id"]
        for record in applied
    }

    previous_contact_ids = {
        record["contact_id"]
        for key in (
            "applied_adjacency_constraints",
            "applied_direct_access_constraints",
        )
        for record in context.get(key, [])
    }

    cross_boundary_count = sum(
        record["crosses_building_boundary"]
        for record in applied
    )

    return {
        "version": ATTACHMENT_CONSTRAINT_VERSION,

        "initialized": initialized,

        "total_attachments": len(attachments),

        "applied_attachments": len(applied),

        "indoor_attachments": sum(
            not record["source_is_outdoor"]
            and not record["target_is_outdoor"]
            for record in applied
        ),

        "indoor_outdoor_attachments": cross_boundary_count,

        "unique_contact_definitions": len(contact_ids),

        "reused_contact_requirements": (
            len(applied) - len(contact_ids)
        ),

        "contacts_shared_with_relationships": len(
            contact_ids & previous_contact_ids
        ),

        "all_attachments_covered": (
            initialized
            and len(applied) == len(attachments)
        ),

        "door_requirements_pending": len(applied),

        "doors_implemented": False,

        "unit": SOLVER_UNIT,

        "applied_attachments_details": deepcopy(applied),
    }
# ============================================================
# SPATIAL CONNECTIVITY CLASSIFICATION
# Stage 4 - Milestone 6 - Step 6.7.1
# ============================================================

SPATIAL_CONNECTIVITY_VERSION = "1.0"

SPATIAL_CONNECTIVITY_TYPES = (
    "indoor_indoor",
    "indoor_outdoor",
    "outdoor_outdoor",
)
def classify_spatial_connectivity(
    context,
    source,
    target,
):
    """
    Classify connectivity using the spatial
    zones of the source and target rooms.
    """

    room_lookup = context["room_lookup"]

    if source not in room_lookup:
        raise ValueError(
            f"Unknown connectivity source: {source}"
        )

    if target not in room_lookup:
        raise ValueError(
            f"Unknown connectivity target: {target}"
        )

    if source == target:
        raise ValueError(
            "A room cannot connect to itself."
        )

    source_outdoor = room_lookup[source][
        "is_outdoor_space"
    ]

    target_outdoor = room_lookup[target][
        "is_outdoor_space"
    ]

    if source_outdoor and target_outdoor:

        connectivity_type = "outdoor_outdoor"

    elif source_outdoor or target_outdoor:

        connectivity_type = "indoor_outdoor"

    else:

        connectivity_type = "indoor_indoor"

    indoor_room = None
    outdoor_room = None

    if connectivity_type == "indoor_outdoor":

        indoor_room = (
            target if source_outdoor else source
        )

        outdoor_room = (
            source if source_outdoor else target
        )

    return {
        "source": source,
        "target": target,

        "source_zone": (
            "outdoor" if source_outdoor else "indoor"
        ),

        "target_zone": (
            "outdoor" if target_outdoor else "indoor"
        ),

        "connectivity_type": connectivity_type,

        "crosses_building_boundary": (
            connectivity_type == "indoor_outdoor"
        ),

        "requires_perimeter_contact": (
            connectivity_type == "indoor_outdoor"
        ),

        "indoor_room": indoor_room,

        "outdoor_room": outdoor_room,
    }
def collect_applied_connectivity_requirements(
    context,
):
    """
    Collect applied mandatory connectivity
    requirements without modifying their records.
    """

    required_flags = (
        "adjacency_constraints_initialized",
        "direct_access_constraints_initialized",
        "attachment_constraints_initialized",
    )

    for flag in required_flags:

        if not context.get(flag, False):

            raise ValueError(
                f"Connectivity layer not initialized: {flag}"
            )

    requirements = []

    for key in (
        "applied_adjacency_constraints",
        "applied_direct_access_constraints",
        "applied_attachment_constraints",
    ):

        requirements.extend(
            deepcopy(context[key])
        )

    return requirements
def prepare_spatial_connectivity_information(
    context,
):
    """
    Classify all applied mandatory connectivity
    requirements according to spatial zones.
    """

    validate_connectivity_prerequisites(context)

    requirements = (
        collect_applied_connectivity_requirements(
            context
        )
    )

    groups = {
        category: []
        for category in SPATIAL_CONNECTIVITY_TYPES
    }

    for requirement in requirements:

        classification = (
            classify_spatial_connectivity(
                context,
                requirement["source"],
                requirement["target"],
            )
        )

        record = {
            **requirement,
            **classification,
        }

        category = classification[
            "connectivity_type"
        ]

        groups[category].append(record)

    return {
        "version": SPATIAL_CONNECTIVITY_VERSION,

        "groups": groups,

        "total_requirements": len(requirements),

        "unit": SOLVER_UNIT,
    }
def initialize_spatial_connectivity_information(
    context,
):
    """
    Initialize spatial connectivity metadata.

    No mathematical constraints are added.
    """

    if "spatial_connectivity_information" in context:

        raise ValueError(
            "Spatial connectivity already initialized."
        )

    information = (
        prepare_spatial_connectivity_information(
            context
        )
    )

    context[
        "spatial_connectivity_information"
    ] = information

    return information
def get_spatial_connectivity_summary(context):
    """
    Return serializable spatial connectivity
    statistics.
    """

    information = context.get(
        "spatial_connectivity_information"
    )

    if information is None:

        raise ValueError(
            "Spatial connectivity is not initialized."
        )

    groups = information["groups"]

    all_records = [
        record
        for records in groups.values()
        for record in records
    ]

    perimeter_records = groups["indoor_outdoor"]

    contact_ids = {
        record["contact_id"]
        for record in all_records
    }

    perimeter_contact_ids = {
        record["contact_id"]
        for record in perimeter_records
    }

    return {
        "version": SPATIAL_CONNECTIVITY_VERSION,

        "initialized": True,

        "total_requirements": len(all_records),

        "indoor_indoor_requirements": len(
            groups["indoor_indoor"]
        ),

        "indoor_outdoor_requirements": len(
            perimeter_records
        ),

        "outdoor_outdoor_requirements": len(
            groups["outdoor_outdoor"]
        ),

        "unique_contact_definitions": len(
            contact_ids
        ),

        "perimeter_contact_requirements": len(
            perimeter_records
        ),

        "unique_perimeter_contacts": len(
            perimeter_contact_ids
        ),

        "direct_access_requirements": sum(
            record["requires_direct_access"]
            for record in all_records
        ),

        "perimeter_direct_access_requirements": sum(
            record["requires_direct_access"]
            for record in perimeter_records
        ),

        "perimeter_verification_implemented": True,

        "doors_implemented": False,

        "unit": SOLVER_UNIT,

        "groups": deepcopy(groups),
    }
# ============================================================
# BUILDING PERIMETER CONTACT VERIFICATION
# Stage 4 - Milestone 6 - Step 6.7.2
# ============================================================

PERIMETER_VERIFICATION_VERSION = "1.0"
def get_building_perimeter_segments(building):
    """
    Return the four exterior perimeter segments
    of a rectangular building footprint.
    """

    geometry = calculate_directional_rectangle_geometry(
        building
    )

    x = geometry["x"]
    y = geometry["y"]

    x_end = geometry["x_end"]
    y_end = geometry["y_end"]

    return {
        "left": {
            "orientation": "vertical",
            "coordinate": x,
            "start": y,
            "end": y_end,
        },

        "right": {
            "orientation": "vertical",
            "coordinate": x_end,
            "start": y,
            "end": y_end,
        },

        "rear": {
            "orientation": "horizontal",
            "coordinate": y,
            "start": x,
            "end": x_end,
        },

        "front": {
            "orientation": "horizontal",
            "coordinate": y_end,
            "start": x,
            "end": x_end,
        },
    }
def identify_building_perimeter_side(
    boundary,
    building,
):
    """
    Identify the building side containing the
    complete shared boundary segment.

    Return None if no perimeter side matches.
    """

    perimeter = get_building_perimeter_segments(
        building
    )

    orientation = boundary["orientation"]

    if orientation not in (
        "vertical",
        "horizontal",
    ):
        raise ValueError(
            "Invalid boundary orientation."
        )

    start_point = boundary["start_point"]
    end_point = boundary["end_point"]

    if orientation == "vertical":

        if (
            start_point["x"]
            != end_point["x"]
        ):
            raise ValueError(
                "Invalid vertical boundary."
            )

        coordinate = start_point["x"]
        start = start_point["y"]
        end = end_point["y"]

    else:

        if (
            start_point["y"]
            != end_point["y"]
        ):
            raise ValueError(
                "Invalid horizontal boundary."
            )

        coordinate = start_point["y"]
        start = start_point["x"]
        end = end_point["x"]

    if end <= start:
        raise ValueError(
            "Boundary must have positive length."
        )

    if coordinate != boundary["coordinate"]:
        raise ValueError(
            "Boundary coordinate mismatch."
        )

    for side, segment in perimeter.items():

        if orientation != segment["orientation"]:
            continue

        if coordinate != segment["coordinate"]:
            continue

        if (
            start >= segment["start"]
            and end <= segment["end"]
        ):
            return side

    return None
def verify_perimeter_indoor_containment(
    indoor_rectangle,
    building,
):
    """
    Independently check whether an indoor
    rectangle is contained in the building.
    """

    room = calculate_directional_rectangle_geometry(
        indoor_rectangle
    )

    footprint = calculate_directional_rectangle_geometry(
        building
    )

    violations = []

    if room["x"] < footprint["x"]:
        violations.append("left")

    if room["y"] < footprint["y"]:
        violations.append("rear")

    if room["x_end"] > footprint["x_end"]:
        violations.append("right")

    if room["y_end"] > footprint["y_end"]:
        violations.append("front")

    return {
        "success": not violations,
        "violation_count": len(violations),
        "violated_sides": violations,
    }
def verify_perimeter_outdoor_exclusion(
    outdoor_rectangle,
    building,
):
    """
    Ensure the outdoor space does not occupy
    any positive area inside the building.
    """

    outdoor = calculate_directional_rectangle_geometry(
        outdoor_rectangle
    )

    footprint = calculate_directional_rectangle_geometry(
        building
    )

    intersection = calculate_rectangle_intersection(
        outdoor,
        footprint,
    )

    return {
        "success": not intersection["has_overlap"],

        "overlap_area": intersection["overlap_area"],

        "overlap_area_sqft": (
            solver_area_to_sqft(
                intersection["overlap_area"]
            )
        ),

        "area_unit": "square_inch",
    }
def verify_indoor_outdoor_perimeter_contact(
    indoor_rectangle,
    outdoor_rectangle,
    building,
    minimum=MIN_SHARED_BOUNDARY_INCHES,
    allowed_sides=None,
):
    """
    Verify indoor-outdoor connectivity using
    independently calculated rectangle geometry.

    Allowed sides are relative to the indoor room.
    """

    validate_minimum_shared_boundary(minimum)

    sides = normalize_contact_sides(
        allowed_sides
    )

    indoor_report = (
        verify_perimeter_indoor_containment(
            indoor_rectangle,
            building,
        )
    )

    outdoor_report = (
        verify_perimeter_outdoor_exclusion(
            outdoor_rectangle,
            building,
        )
    )

    contact_report = (
        evaluate_shared_boundary_requirement(
            indoor_rectangle,
            outdoor_rectangle,
            minimum=minimum,
            allowed_sides=sides,
        )
    )

    # Recalculate contact segments independently
    # of the mathematical solver.

    indoor = calculate_directional_rectangle_geometry(
        indoor_rectangle
    )

    outdoor = calculate_directional_rectangle_geometry(
        outdoor_rectangle
    )

    candidates = []

    def add_candidate(
        side,
        orientation,
        coordinate,
        start,
        end,
    ):

        if end <= start:
            return

        if orientation == "vertical":

            start_point = {
                "x": coordinate,
                "y": start,
            }

            end_point = {
                "x": coordinate,
                "y": end,
            }

        else:

            start_point = {
                "x": start,
                "y": coordinate,
            }

            end_point = {
                "x": end,
                "y": coordinate,
            }

        candidates.append({
            "source_side": side,

            "orientation": orientation,

            "coordinate": coordinate,

            "start_point": start_point,

            "end_point": end_point,

            "shared_length": end - start,

            "unit": SOLVER_UNIT,
        })

    vertical_start = max(
        indoor["y"],
        outdoor["y"],
    )

    vertical_end = min(
        indoor["y_end"],
        outdoor["y_end"],
    )

    horizontal_start = max(
        indoor["x"],
        outdoor["x"],
    )

    horizontal_end = min(
        indoor["x_end"],
        outdoor["x_end"],
    )

    if indoor["x"] == outdoor["x_end"]:

        add_candidate(
            "left",
            "vertical",
            indoor["x"],
            vertical_start,
            vertical_end,
        )

    if indoor["x_end"] == outdoor["x"]:

        add_candidate(
            "right",
            "vertical",
            indoor["x_end"],
            vertical_start,
            vertical_end,
        )

    if indoor["y"] == outdoor["y_end"]:

        add_candidate(
            "rear",
            "horizontal",
            indoor["y"],
            horizontal_start,
            horizontal_end,
        )

    if indoor["y_end"] == outdoor["y"]:

        add_candidate(
            "front",
            "horizontal",
            indoor["y_end"],
            horizontal_start,
            horizontal_end,
        )

    perimeter_boundaries = []

    for boundary in candidates:

        perimeter_side = (
            identify_building_perimeter_side(
                boundary,
                building,
            )
        )

        if (
            perimeter_side is not None

            and perimeter_side
            == boundary["source_side"]

            and boundary["source_side"] in sides

            and boundary["shared_length"] >= minimum
        ):

            perimeter_boundaries.append({
                **boundary,

                "building_side": perimeter_side,

                "shared_length_ft":
                    solver_units_to_feet(
                        boundary["shared_length"]
                    ),
            })

    violations = []

    if not indoor_report["success"]:

        violations.append(
            "indoor_containment_failed"
        )

    if not outdoor_report["success"]:

        violations.append(
            "outdoor_exclusion_failed"
        )

    if not contact_report["satisfied"]:

        violations.append(
            "shared_boundary_requirement_failed"
        )

    if not perimeter_boundaries:

        violations.append(
            "valid_perimeter_contact_missing"
        )

    return {
        "version": PERIMETER_VERIFICATION_VERSION,

        "success": not violations,

        "indoor_contained":
            indoor_report["success"],

        "outdoor_excluded":
            outdoor_report["success"],

        "shared_boundary_satisfied":
            contact_report["satisfied"],

        "perimeter_contact_satisfied":
            bool(perimeter_boundaries),

        "minimum_required": minimum,

        "allowed_sides": sides,

        "perimeter_boundary_count":
            len(perimeter_boundaries),

        "perimeter_boundaries":
            perimeter_boundaries,

        "violation_count": len(violations),

        "violations": violations,

        "indoor_report": indoor_report,

        "outdoor_report": outdoor_report,

        "contact_report": contact_report,

        "doors_verified": False,

        "unit": SOLVER_UNIT,
    }
def verify_spatial_perimeter_requirement(
    context,
    requirement,
    rectangles,
    building,
):
    """
    Verify an indoor-outdoor semantic requirement
    while preserving its original direction.
    """

    source = requirement["source"]
    target = requirement["target"]

    classification = classify_spatial_connectivity(
        context,
        source,
        target,
    )

    if (
        classification["connectivity_type"]
        != "indoor_outdoor"
    ):
        raise ValueError(
            "Expected an indoor-outdoor requirement."
        )

    indoor_id = classification["indoor_room"]
    outdoor_id = classification["outdoor_room"]

    if (
        indoor_id not in rectangles
        or outdoor_id not in rectangles
    ):
        raise ValueError(
            "Required room geometry is missing."
        )

    original_sides = normalize_contact_sides(
        requirement["allowed_sides"]
    )

    if source == outdoor_id:

        indoor_sides = [
            OPPOSITE_CONTACT_SIDES[side]
            for side in original_sides
        ]

    else:

        indoor_sides = original_sides

    report = verify_indoor_outdoor_perimeter_contact(
        rectangles[indoor_id],

        rectangles[outdoor_id],

        building,

        minimum=requirement["minimum_required"],

        allowed_sides=indoor_sides,
    )

    return {
        **report,

        "source": source,

        "target": target,

        "relationship_type": requirement["type"],

        "contact_id": requirement["contact_id"],

        "indoor_room": indoor_id,

        "outdoor_room": outdoor_id,

        "original_allowed_sides": original_sides,

        "requires_direct_access":
            requirement["requires_direct_access"],
    }
# ============================================================
# COMBINED SPATIAL CONNECTIVITY VERIFICATION
# Stage 4 - Milestone 6 - Step 6.7.3
# ============================================================

SPATIAL_CONNECTIVITY_VERIFICATION_VERSION = "1.0"


def verify_spatial_connectivity_geometry(
    context,
    rectangles,
    building,
):
    """
    Independently verify all mandatory
    indoor-outdoor connectivity requirements.
    """

    if "spatial_connectivity_information" not in context:

        raise ValueError(
            "Spatial connectivity is not initialized."
        )

    # Rebuild classification from applied requirements
    # rather than trusting cached classification.

    information = (
        prepare_spatial_connectivity_information(
            context
        )
    )

    requirements = information["groups"][
        "indoor_outdoor"
    ]

    reports = []
    violations = []

    for requirement in requirements:

        report = verify_spatial_perimeter_requirement(
            context,
            requirement,
            rectangles,
            building,
        )

        reports.append(report)

        if not report["success"]:

            violations.append({
                "source": requirement["source"],

                "target": requirement["target"],

                "relationship_type": requirement["type"],

                "contact_id": requirement["contact_id"],

                "reasons": report["violations"],
            })

    unique_contacts = {
        requirement["contact_id"]
        for requirement in requirements
    }

    failed_contacts = {
        violation["contact_id"]
        for violation in violations
    }

    total = len(requirements)
    failed = len(violations)
    passed = total - failed

    return {
        "version":
            SPATIAL_CONNECTIVITY_VERIFICATION_VERSION,

        "success": failed == 0,

        "verification_performed": True,

        "total_perimeter_requirements": total,

        "passed_perimeter_requirements": passed,

        "failed_perimeter_requirements": failed,

        "unique_perimeter_contacts":
            len(unique_contacts),

        "verified_unique_perimeter_contacts":
            len(unique_contacts - failed_contacts),

        "failed_unique_perimeter_contacts":
            len(failed_contacts),

        "perimeter_satisfaction_percentage": (
            passed / total * 100
            if total else 100.0
        ),

        "violation_count": failed,

        "violations": violations,

        "reports": reports,

        "doors_verified": False,

        "unit": SOLVER_UNIT,
    }
def verify_solved_spatial_connectivity(
    context,
    solver,
):
    """
    Extract actual solved geometry and verify
    mandatory indoor-outdoor connectivity.
    """

    status_name = solver.status_name(
        solver.response_proto.status
    )

    if status_name not in SOLUTION_AVAILABLE_STATUSES:

        raise ValueError(
            "Spatial connectivity verification "
            "requires a feasible solver solution."
        )

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    report = verify_spatial_connectivity_geometry(
        context,

        geometry["rectangles"],

        geometry["building"],
    )

    return {
        **report,

        "solver_status": status_name,

        "geometry_source": "cp_sat_solution",
    }
def verify_geometry_with_spatial_connectivity(
    context,
    solver,
):
    """
    Combine fundamental, directional and
    indoor-outdoor perimeter verification.
    """

    previous_report = (
        verify_fundamental_and_directional_geometry(
            context,
            solver,
        )
    )

    perimeter_report = (
        verify_solved_spatial_connectivity(
            context,
            solver,
        )
    )

    success = (
        previous_report["success"]
        and perimeter_report["success"]
    )

    return {
        "version":
            SPATIAL_CONNECTIVITY_VERIFICATION_VERSION,

        "success": success,

        "solver_status":
            perimeter_report["solver_status"],

        "fundamental_verified":
            previous_report["fundamental_verified"],

        "directional_verified":
            previous_report["directional_verified"],

        "perimeter_connectivity_verified":
            perimeter_report["success"],

        "total_perimeter_requirements":
            perimeter_report[
                "total_perimeter_requirements"
            ],

        "passed_perimeter_requirements":
            perimeter_report[
                "passed_perimeter_requirements"
            ],

        "perimeter_violation_count":
            perimeter_report["violation_count"],

        "all_connectivity_verified": False,

        "doors_verified": False,

        "previous_geometry_report":
            previous_report,

        "perimeter_report":
            perimeter_report,
    }
# ============================================================
# INDIVIDUAL CONNECTIVITY VERIFICATION
# Stage 4 - Milestone 6 - Step 6.8.1
# ============================================================

CONNECTIVITY_VERIFICATION_VERSION = "1.0"

VERIFIABLE_CONNECTIVITY_TYPES = {
    "adjacent_to",
    "connected",
    "access",
    "attachment",
    "attached_to",
}

CONNECTIVITY_DIRECT_ACCESS_TYPES = {
    "connected",
    "access",
    "attachment",
    "attached_to",
}
def validate_connectivity_verification_requirement(
    context,
    requirement,
    rectangles,
):
    """
    Validate an individual connectivity requirement
    before evaluating its actual geometry.
    """

    if not isinstance(requirement, dict):
        raise ValueError(
            "Connectivity requirement must be a dictionary."
        )

    relationship_type = requirement.get("type")

    if relationship_type not in VERIFIABLE_CONNECTIVITY_TYPES:
        raise ValueError(
            "Unsupported connectivity verification type."
        )

    source = requirement.get("source")
    target = requirement.get("target")

    if source not in context["room_ids"]:
        raise ValueError(
            f"Unknown connectivity source: {source}"
        )

    if target not in context["room_ids"]:
        raise ValueError(
            f"Unknown connectivity target: {target}"
        )

    if source == target:
        raise ValueError(
            "Self-connectivity is not permitted."
        )

    priority = requirement.get("priority")

    if priority not in ("hard", "soft"):
        raise ValueError(
            "Invalid connectivity priority."
        )

    if not isinstance(rectangles, dict):
        raise ValueError(
            "Rectangles must be a dictionary."
        )

    if source not in rectangles or target not in rectangles:
        raise ValueError(
            "Required connectivity geometry is missing."
        )

    minimum = requirement.get(
        "minimum_required",
        requirement.get(
            "min_shared_boundary",
            MIN_SHARED_BOUNDARY_INCHES,
        ),
    )

    validate_minimum_shared_boundary(minimum)

    allowed_sides = normalize_contact_sides(
        requirement.get("allowed_sides")
    )

    requires_direct_access = (
        relationship_type
        in CONNECTIVITY_DIRECT_ACCESS_TYPES
    )

    if (
        "requires_direct_access" in requirement
        and requirement["requires_direct_access"]
        != requires_direct_access
    ):
        raise ValueError(
            "Incorrect direct access semantics."
        )

    if requirement.get(
        "requires_shared_boundary", True
    ) is not True:
        raise ValueError(
            "Connectivity requires a shared boundary."
        )

    if relationship_type in (
        "attachment",
        "attached_to",
    ):

        if priority != "hard":
            raise ValueError(
                "Attachments must be mandatory."
            )

        valid_attachment = any(
            attachment["source"] == source
            and attachment["target"] == target
            for attachment in
            context["prepared_inputs"]["attachments"]
        )

        if not valid_attachment:
            raise ValueError(
                "Attachment does not match the specified parent."
            )

    return {
        "type": relationship_type,
        "source": source,
        "target": target,
        "priority": priority,
        "minimum_required": minimum,
        "allowed_sides": allowed_sides,
        "requires_shared_boundary": True,
        "requires_direct_access": requires_direct_access,
    }
def verify_individual_connectivity_requirement(
    context,
    requirement,
    rectangles,
    building=None,
):
    """
    Independently verify one connectivity requirement.

    Supports indoor-indoor, indoor-outdoor
    and outdoor-outdoor relationships.
    """

    normalized = (
        validate_connectivity_verification_requirement(
            context,
            requirement,
            rectangles,
        )
    )

    source = normalized["source"]
    target = normalized["target"]

    classification = classify_spatial_connectivity(
        context,
        source,
        target,
    )

    contact_report = (
        evaluate_shared_boundary_requirement(
            rectangles[source],
            rectangles[target],
            minimum=normalized["minimum_required"],
            allowed_sides=normalized["allowed_sides"],
        )
    )

    perimeter_required = classification[
        "requires_perimeter_contact"
    ]

    perimeter_report = None
    perimeter_satisfied = None

    violations = []

    if not contact_report["satisfied"]:

        violations.append(
            "shared_boundary_requirement_failed"
        )

    if perimeter_required:

        if building is None:
            raise ValueError(
                "Building geometry is required "
                "for indoor-outdoor verification."
            )

        perimeter_requirement = {
            **requirement,
            **normalized,
            "contact_id": requirement.get("contact_id"),
        }

        perimeter_report = (
            verify_spatial_perimeter_requirement(
                context,
                perimeter_requirement,
                rectangles,
                building,
            )
        )

        perimeter_satisfied = perimeter_report[
            "success"
        ]

        if not perimeter_satisfied:

            violations.append(
                "building_perimeter_requirement_failed"
            )

    satisfied = not violations

    requires_direct_access = normalized[
        "requires_direct_access"
    ]

    return {
        "version": CONNECTIVITY_VERIFICATION_VERSION,

        "success": satisfied,

        "geometry_satisfied": satisfied,

        "source": source,

        "target": target,

        "relationship_type": normalized["type"],

        "priority": normalized["priority"],

        "contact_id": requirement.get("contact_id"),

        "connectivity_type": classification[
            "connectivity_type"
        ],

        "source_zone": classification["source_zone"],

        "target_zone": classification["target_zone"],

        "minimum_required": normalized[
            "minimum_required"
        ],

        "allowed_sides": normalized["allowed_sides"],

        "requires_shared_boundary": True,

        "shared_boundary_satisfied":
            contact_report["satisfied"],

        "matching_boundary_count":
            contact_report["matching_boundary_count"],

        "matching_boundaries":
            contact_report["matching_boundaries"],

        "requires_perimeter_contact":
            perimeter_required,

        "perimeter_contact_satisfied":
            perimeter_satisfied,

        "requires_direct_access":
            requires_direct_access,

        "direct_access_geometry_ready": (
            satisfied if requires_direct_access
            else None
        ),

        "door_planning_pending":
            requires_direct_access,

        "doors_verified": False,

        "violation_count": len(violations),

        "violations": violations,

        "contact_report": contact_report,

        "perimeter_report": perimeter_report,

        "unit": SOLVER_UNIT,
    }
def verify_solved_connectivity_requirement(
    context,
    solver,
    requirement,
):
    """
    Verify an individual connectivity requirement
    using actual CP-SAT solution coordinates.
    """

    status_name = solver.status_name(
        solver.response_proto.status
    )

    if status_name not in SOLUTION_AVAILABLE_STATUSES:

        raise ValueError(
            "Connectivity verification requires "
            "a feasible solver solution."
        )

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    report = verify_individual_connectivity_requirement(
        context,
        requirement,
        geometry["rectangles"],
        geometry["building"],
    )

    return {
        **report,

        "solver_status": status_name,

        "geometry_source": "cp_sat_solution",
    }
# ============================================================
# MANDATORY CONNECTIVITY VERIFICATION
# Stage 4 - Milestone 6 - Step 6.8.2
# ============================================================

MANDATORY_CONNECTIVITY_VERIFICATION_VERSION = "1.0"

MANDATORY_CONNECTIVITY_CATEGORIES = (
    "adjacency",
    "connection",
    "access",
    "attachment",
)

MANDATORY_CONNECTIVITY_TYPE_MAPPING = {
    "adjacent_to": "adjacency",
    "connected": "connection",
    "access": "access",
    "attachment": "attachment",
    "attached_to": "attachment",
}
def collect_mandatory_connectivity_requirements(context):
    """
    Collect mandatory connectivity requirements
    directly from prepared architectural inputs.

    Do not depend on applied constraint records.
    """

    information = prepare_connectivity_relationships(
        context
    )

    requirements = []

    for category in (
        "adjacency",
        "connection",
        "access",
    ):

        for relationship in information["hard"][category]:

            requirements.append({
                **deepcopy(relationship),

                "verification_category": category,

                "minimum_required":
                    relationship["min_shared_boundary"],
            })

    for attachment in information["attachments"]:

        requirements.append({
            **deepcopy(attachment),

            "type": "attachment",

            "verification_category": "attachment",

            "minimum_required":
                attachment["min_shared_boundary"],
        })

    return requirements
def get_verification_contact_key(requirement):
    """
    Generate a direction-independent key for
    equivalent geometric contact requirements.
    """

    source = requirement["source"]
    target = requirement["target"]

    if source == target:
        raise ValueError(
            "Self-contact is not permitted."
        )

    minimum = requirement.get(
        "minimum_required",
        requirement.get(
            "min_shared_boundary",
            MIN_SHARED_BOUNDARY_INCHES,
        ),
    )

    validate_minimum_shared_boundary(minimum)

    sides = normalize_contact_sides(
        requirement.get("allowed_sides")
    )

    if source > target:

        source, target = target, source

        sides = [
            OPPOSITE_CONTACT_SIDES[side]
            for side in sides
        ]

    return (
        source,
        target,
        minimum,
        tuple(sorted(sides)),
    )
def summarize_mandatory_connectivity_reports(reports):
    """
    Summarize verification results by
    connectivity relationship category.
    """

    categories = {
        category: {
            "total": 0,
            "passed": 0,
            "failed": 0,
            "satisfaction_percentage": 100.0,
        }

        for category in
        MANDATORY_CONNECTIVITY_CATEGORIES
    }

    for report in reports:

        category = MANDATORY_CONNECTIVITY_TYPE_MAPPING[
            report["relationship_type"]
        ]

        summary = categories[category]

        summary["total"] += 1

        if report["geometry_satisfied"]:

            summary["passed"] += 1

        else:

            summary["failed"] += 1

    for summary in categories.values():

        total = summary["total"]

        summary["satisfaction_percentage"] = (
            summary["passed"] / total * 100
            if total else 100.0
        )

    return categories
def verify_mandatory_connectivity_geometry(
    context,
    rectangles,
    building=None,
):
    """
    Independently verify every mandatory
    connectivity requirement and attachment.
    """

    requirements = (
        collect_mandatory_connectivity_requirements(
            context
        )
    )

    reports = []
    violations = []

    unique_contacts = set()
    failed_contacts = set()

    direct_access_requirements = 0
    direct_access_geometry_ready = 0

    spatial_counts = {
        "indoor_indoor": 0,
        "indoor_outdoor": 0,
        "outdoor_outdoor": 0,
    }

    for requirement in requirements:

        report = (
            verify_individual_connectivity_requirement(
                context,
                requirement,
                rectangles,
                building,
            )
        )

        reports.append(report)

        contact_key = get_verification_contact_key(
            requirement
        )

        unique_contacts.add(contact_key)

        spatial_counts[
            report["connectivity_type"]
        ] += 1

        if report["requires_direct_access"]:

            direct_access_requirements += 1

            if report["direct_access_geometry_ready"]:

                direct_access_geometry_ready += 1

        if not report["geometry_satisfied"]:

            failed_contacts.add(contact_key)

            violations.append({
                "source": report["source"],

                "target": report["target"],

                "relationship_type":
                    report["relationship_type"],

                "connectivity_type":
                    report["connectivity_type"],

                "priority": report["priority"],

                "reasons": report["violations"],
            })

    total = len(requirements)
    failed = len(violations)
    passed = total - failed

    return {
        "version":
            MANDATORY_CONNECTIVITY_VERIFICATION_VERSION,

        "success": failed == 0,

        "verification_performed": True,

        "mandatory_geometry_satisfied":
            failed == 0,

        "total_mandatory_requirements": total,

        "passed_mandatory_requirements": passed,

        "failed_mandatory_requirements": failed,

        "mandatory_satisfaction_percentage": (
            passed / total * 100
            if total else 100.0
        ),

        "unique_geometric_contacts":
            len(unique_contacts),

        "verified_unique_contacts":
            len(unique_contacts - failed_contacts),

        "failed_unique_contacts":
            len(failed_contacts),

        "category_summary":
            summarize_mandatory_connectivity_reports(
                reports
            ),

        "spatial_counts": spatial_counts,

        "direct_access_requirements":
            direct_access_requirements,

        "direct_access_geometry_ready":
            direct_access_geometry_ready,

        "direct_access_geometry_not_ready": (
            direct_access_requirements
            - direct_access_geometry_ready
        ),

        "door_requirements_pending":
            direct_access_requirements,

        "constraint_coverage_verified": False,

        "doors_verified": False,

        "violation_count": failed,

        "violations": violations,

        "reports": reports,

        "unit": SOLVER_UNIT,
    }
def verify_solved_mandatory_connectivity(
    context,
    solver,
):
    """
    Verify all mandatory connectivity requirements
    using actual CP-SAT solution coordinates.
    """

    status_name = solver.status_name(
        solver.response_proto.status
    )

    if status_name not in SOLUTION_AVAILABLE_STATUSES:

        raise ValueError(
            "Mandatory connectivity verification "
            "requires a feasible solver solution."
        )

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    report = verify_mandatory_connectivity_geometry(
        context,

        geometry["rectangles"],

        geometry["building"],
    )

    return {
        **report,

        "solver_status": status_name,

        "geometry_source": "cp_sat_solution",
    }
# ============================================================
# SOFT CONNECTIVITY EVALUATION
# Stage 4 - Milestone 6 - Step 6.8.3
# ============================================================

SOFT_CONNECTIVITY_EVALUATION_VERSION = "1.0"

SOFT_CONNECTIVITY_CATEGORIES = (
    "adjacency",
    "connection",
    "access",
)

DEFAULT_CONNECTIVITY_WEIGHT = 5

MIN_CONNECTIVITY_WEIGHT = 1

MAX_CONNECTIVITY_WEIGHT = 10
def validate_soft_connectivity_weight(weight):
    """
    Validate a soft connectivity preference weight.
    """

    if isinstance(weight, bool) or not isinstance(
        weight, int
    ):
        raise ValueError(
            "Soft connectivity weight must be an integer."
        )

    if not (
        MIN_CONNECTIVITY_WEIGHT
        <= weight
        <= MAX_CONNECTIVITY_WEIGHT
    ):
        raise ValueError(
            "Soft connectivity weight must be "
            "between 1 and 10."
        )

    return weight
def collect_soft_connectivity_requirements(context):
    """
    Collect soft connectivity preferences directly
    from prepared architectural inputs.
    """

    information = prepare_connectivity_relationships(
        context
    )

    requirements = []

    for category in SOFT_CONNECTIVITY_CATEGORIES:

        for relationship in information["soft"][category]:

            weight = validate_soft_connectivity_weight(
                relationship.get(
                    "weight",
                    DEFAULT_CONNECTIVITY_WEIGHT,
                )
            )

            requirements.append({
                **deepcopy(relationship),

                "verification_category": category,

                "minimum_required":
                    relationship["min_shared_boundary"],

                "weight": weight,
            })

    return requirements
def calculate_connectivity_satisfaction(
    satisfied,
    total,
):
    """
    Calculate a satisfaction percentage.

    Empty preference sets are considered satisfied.
    """

    for value in (satisfied, total):

        if isinstance(value, bool) or not isinstance(
            value, int
        ):
            raise ValueError(
                "Satisfaction values must be integers."
            )

    if total < 0 or satisfied < 0 or satisfied > total:

        raise ValueError(
            "Invalid satisfaction values."
        )

    if total == 0:
        return 100.0

    return satisfied / total * 100
def summarize_soft_connectivity_reports(reports):
    """
    Summarize soft connectivity satisfaction
    by relationship category.
    """

    categories = {
        category: {
            "total": 0,
            "satisfied": 0,
            "unsatisfied": 0,
            "total_weight": 0,
            "satisfied_weight": 0,
            "unsatisfied_weight": 0,
            "satisfaction_percentage": 100.0,
            "weighted_satisfaction_percentage": 100.0,
        }

        for category in SOFT_CONNECTIVITY_CATEGORIES
    }

    for report in reports:

        category = MANDATORY_CONNECTIVITY_TYPE_MAPPING[
            report["relationship_type"]
        ]

        summary = categories[category]

        weight = validate_soft_connectivity_weight(
            report["weight"]
        )

        summary["total"] += 1

        summary["total_weight"] += weight

        if report["geometry_satisfied"]:

            summary["satisfied"] += 1

            summary["satisfied_weight"] += weight

        else:

            summary["unsatisfied"] += 1

            summary["unsatisfied_weight"] += weight

    for summary in categories.values():

        summary["satisfaction_percentage"] = (
            calculate_connectivity_satisfaction(
                summary["satisfied"],
                summary["total"],
            )
        )

        summary["weighted_satisfaction_percentage"] = (
            calculate_connectivity_satisfaction(
                summary["satisfied_weight"],
                summary["total_weight"],
            )
        )

    return categories
def evaluate_soft_connectivity_geometry(
    context,
    rectangles,
    building=None,
):
    """
    Evaluate soft connectivity preferences without
    treating unsatisfied preferences as hard failures.
    """

    requirements = collect_soft_connectivity_requirements(
        context
    )

    reports = []

    unsatisfied_preferences = []

    total_weight = 0

    satisfied_weight = 0

    unique_contacts = set()

    unsatisfied_contacts = set()

    for requirement in requirements:

        report = verify_individual_connectivity_requirement(
            context,
            requirement,
            rectangles,
            building,
        )

        weight = requirement["weight"]

        contact_key = get_verification_contact_key(
            requirement
        )

        unique_contacts.add(contact_key)

        total_weight += weight

        satisfied = report["geometry_satisfied"]

        report = {
            **report,

            "weight": weight,

            "earned_weight": (
                weight if satisfied else 0
            ),

            "lost_weight": (
                0 if satisfied else weight
            ),

            "is_mandatory": False,

            "affects_mandatory_validity": False,
        }

        reports.append(report)

        if satisfied:

            satisfied_weight += weight

        else:

            unsatisfied_contacts.add(contact_key)

            unsatisfied_preferences.append({
                "source": report["source"],

                "target": report["target"],

                "relationship_type":
                    report["relationship_type"],

                "connectivity_type":
                    report["connectivity_type"],

                "weight": weight,

                "reasons": report["violations"],
            })

    total = len(requirements)

    unsatisfied = len(unsatisfied_preferences)

    satisfied = total - unsatisfied

    return {
        "version":
            SOFT_CONNECTIVITY_EVALUATION_VERSION,

        "success": True,

        "evaluation_performed": True,

        "all_preferences_satisfied":
            unsatisfied == 0,

        "total_soft_requirements": total,

        "satisfied_soft_requirements": satisfied,

        "unsatisfied_soft_requirements": unsatisfied,

        "satisfaction_percentage":
            calculate_connectivity_satisfaction(
                satisfied,
                total,
            ),

        "total_weight": total_weight,

        "satisfied_weight": satisfied_weight,

        "unsatisfied_weight": (
            total_weight - satisfied_weight
        ),

        "weighted_satisfaction_percentage":
            calculate_connectivity_satisfaction(
                satisfied_weight,
                total_weight,
            ),

        "unique_geometric_contacts":
            len(unique_contacts),

        "satisfied_unique_contacts":
            len(unique_contacts - unsatisfied_contacts),

        "unsatisfied_unique_contacts":
            len(unsatisfied_contacts),

        "category_summary":
            summarize_soft_connectivity_reports(
                reports
            ),

        "unsatisfied_preferences":
            unsatisfied_preferences,

        "affects_mandatory_validity": False,

        "soft_optimization_implemented": False,

        "doors_verified": False,

        "reports": reports,

        "unit": SOLVER_UNIT,
    }
def evaluate_solved_soft_connectivity(
    context,
    solver,
):
    """
    Evaluate soft preferences using actual
    CP-SAT solution coordinates.
    """

    status_name = solver.status_name(
        solver.response_proto.status
    )

    if status_name not in SOLUTION_AVAILABLE_STATUSES:

        raise ValueError(
            "Soft connectivity evaluation requires "
            "a feasible solver solution."
        )

    geometry = extract_solved_directional_geometry(
        context,
        solver,
    )

    report = evaluate_soft_connectivity_geometry(
        context,
        geometry["rectangles"],
        geometry["building"],
    )

    return {
        **report,

        "solver_status": status_name,

        "geometry_source": "cp_sat_solution",
    }
# ============================================================
# CONNECTIVITY CONSTRAINT COVERAGE VERIFICATION
# Stage 4 - Milestone 6 - Step 6.8.4
# ============================================================

from collections import Counter

CONNECTIVITY_COVERAGE_VERSION = "1.0"

CONNECTIVITY_REGISTRY_CATEGORIES = {
    "adjacency_relationship",
    "connection_relationship",
    "access_relationship",
    "attachment_relationship",
}

CONNECTIVITY_INITIALIZATION_FLAGS = (
    "adjacency_constraints_initialized",
    "direct_access_constraints_initialized",
    "attachment_constraints_initialized",
)
def get_connectivity_semantic_key(requirement):
    """
    Preserve relationship meaning and original direction
    when comparing expected and applied requirements.
    """

    relationship_type = requirement["type"]

    if relationship_type == "attached_to":
        relationship_type = "attachment"

    if relationship_type not in (
        "adjacent_to",
        "connected",
        "access",
        "attachment",
    ):
        raise ValueError(
            "Unsupported connectivity relationship."
        )

    minimum = requirement.get(
        "minimum_required",
        requirement.get(
            "min_shared_boundary",
            MIN_SHARED_BOUNDARY_INCHES,
        ),
    )

    validate_minimum_shared_boundary(minimum)

    sides = normalize_contact_sides(
        requirement.get("allowed_sides")
    )

    return (
        relationship_type,
        requirement["source"],
        requirement["target"],
        requirement["priority"],
        minimum,
        tuple(sorted(sides)),
    )
def collect_applied_connectivity_constraints(context):
    """
    Collect applied semantic connectivity constraints
    from the constraint registry.
    """

    return [
        deepcopy(record)

        for record in context["constraint_registry"]

        if record.get("category")
        in CONNECTIVITY_REGISTRY_CATEGORIES
    ]
def serialize_connectivity_semantic_key(key):
    """
    Convert a semantic key into JSON-compatible data.
    """

    return {
        "type": key[0],
        "source": key[1],
        "target": key[2],
        "priority": key[3],
        "minimum_required": key[4],
        "allowed_sides": list(key[5]),
    }


def compare_connectivity_requirement_coverage(
    expected,
    applied,
):
    """
    Detect missing, duplicate and unexpected
    semantic connectivity requirements.
    """

    expected_counts = Counter(
        get_connectivity_semantic_key(item)
        for item in expected
    )

    applied_counts = Counter(
        get_connectivity_semantic_key(item)
        for item in applied
    )

    missing = []
    duplicates = []
    unexpected = []

    for key, count in expected_counts.items():

        actual = applied_counts.get(key, 0)

        if actual < count:

            missing.append({
                **serialize_connectivity_semantic_key(key),

                "expected_count": count,

                "applied_count": actual,

                "missing_count": count - actual,
            })

        elif actual > count:

            duplicates.append({
                **serialize_connectivity_semantic_key(key),

                "expected_count": count,

                "applied_count": actual,

                "duplicate_count": actual - count,
            })

    for key, count in applied_counts.items():

        if key not in expected_counts:

            unexpected.append({
                **serialize_connectivity_semantic_key(key),

                "unexpected_count": count,
            })

    return {
        "success": not (
            missing or duplicates or unexpected
        ),

        "expected_requirements": len(expected),

        "applied_requirements": len(applied),

        "missing_count": sum(
            item["missing_count"]
            for item in missing
        ),

        "duplicate_count": sum(
            item["duplicate_count"]
            for item in duplicates
        ),

        "unexpected_count": sum(
            item["unexpected_count"]
            for item in unexpected
        ),

        "missing_requirements": missing,

        "duplicate_requirements": duplicates,

        "unexpected_requirements": unexpected,
    }
def build_connectivity_contact_lookup(context):
    """
    Index existing reified geometric contacts
    using their unique contact IDs.
    """

    lookup = {}

    contacts = context.get(
        "reified_contact_variables",
        {},
    )

    for contact in contacts.values():

        contact_id = contact["contact_id"]

        if contact_id in lookup:

            raise ValueError(
                f"Duplicate geometric contact ID: "
                f"{contact_id}"
            )

        lookup[contact_id] = contact

    return lookup
def verify_applied_connectivity_constraint(
    record,
    contact_lookup,
):
    """
    Verify semantic consistency and geometric
    contact references for an applied requirement.
    """

    violations = []

    relationship_type = record["type"]

    expected_categories = {
        "adjacent_to": "adjacency_relationship",
        "connected": "connection_relationship",
        "access": "access_relationship",
        "attachment": "attachment_relationship",
    }

    expected_direct_access = relationship_type in (
        "connected",
        "access",
        "attachment",
    )

    if record.get("category") != expected_categories.get(
        relationship_type
    ):

        violations.append(
            "incorrect_registry_category"
        )

    if record.get("priority") != "hard":

        violations.append(
            "non_mandatory_applied_requirement"
        )

    if record.get("requires_shared_boundary") is not True:

        violations.append(
            "missing_shared_boundary_semantics"
        )

    if record.get("requires_direct_access") is not (
        expected_direct_access
    ):

        violations.append(
            "incorrect_direct_access_semantics"
        )

    if expected_direct_access:

        if record.get("door_planning_pending") is not True:

            violations.append(
                "missing_pending_door_requirement"
            )

    elif record.get("door_planning_pending", False):

        violations.append(
            "unexpected_pending_door_requirement"
        )

    if relationship_type == "attachment":

        if record.get("attached_room") != record["source"]:

            violations.append(
                "incorrect_attached_room"
            )

        if record.get("parent_room") != record["target"]:

            violations.append(
                "incorrect_attachment_parent"
            )

    contact_id = record.get("contact_id")

    contact = contact_lookup.get(contact_id)

    if contact is None:

        violations.append(
            "missing_geometric_contact"
        )

    else:

        if contact.get("mandatory") is not True:

            violations.append(
                "contact_not_mandatory"
            )

        expected_key = get_verification_contact_key(
            record
        )

        actual_key = get_verification_contact_key(
            contact
        )

        if expected_key != actual_key:

            violations.append(
                "geometric_contact_mismatch"
            )

    return {
        "success": not violations,

        "source": record["source"],

        "target": record["target"],

        "relationship_type": relationship_type,

        "contact_id": contact_id,

        "violation_count": len(violations),

        "violations": violations,
    }
def verify_connectivity_contact_activations(
    context,
    applied,
    contact_lookup,
):
    """
    Verify registered mandatory contact activations.

    This checks registry consistency rather than
    independently proving CP-SAT constraint semantics.
    """

    required_ids = {
        record["contact_id"]

        for record in applied

        if record.get("contact_id") is not None
    }

    activation_counts = Counter(

        record.get("contact_id")

        for record in context["constraint_registry"]

        if record.get("category")
        == REIFIED_CONTACT_CATEGORY

        and record.get("type")
        == "mandatory_contact_activation"
    )

    missing = []
    duplicates = []
    unexpected = []

    for contact_id in sorted(required_ids):

        count = activation_counts.get(contact_id, 0)

        if count == 0:
            missing.append(contact_id)

        elif count > 1:
            duplicates.append(contact_id)

    for contact_id in activation_counts:

        if contact_id not in required_ids:

            unexpected.append(contact_id)

    unregistered_contacts = [

        contact_id

        for contact_id, contact in contact_lookup.items()

        if contact.get("mandatory") is True

        and contact_id not in required_ids
    ]

    return {
        "success": not (
            missing
            or duplicates
            or unexpected
            or unregistered_contacts
        ),

        "required_contacts": len(required_ids),

        "registered_activations": sum(
            activation_counts.values()
        ),

        "missing_activation_ids": missing,

        "duplicate_activation_ids": duplicates,

        "unexpected_activation_ids": unexpected,

        "unreferenced_mandatory_contact_ids":
            unregistered_contacts,
    }
def verify_connectivity_constraint_coverage(context):
    """
    Audit mandatory connectivity constraint coverage
    against prepared architectural requirements.
    """

    expected = collect_mandatory_connectivity_requirements(
        context
    )

    applied = collect_applied_connectivity_constraints(
        context
    )

    missing_layers = [

        flag

        for flag in CONNECTIVITY_INITIALIZATION_FLAGS

        if context.get(flag) is not True
    ]

    requirement_report = (
        compare_connectivity_requirement_coverage(
            expected,
            applied,
        )
    )

    contact_lookup = build_connectivity_contact_lookup(
        context
    )

    record_reports = [

        verify_applied_connectivity_constraint(
            record,
            contact_lookup,
        )

        for record in applied
    ]

    invalid_records = [

        report

        for report in record_reports

        if not report["success"]
    ]

    activation_report = (
        verify_connectivity_contact_activations(
            context,
            applied,
            contact_lookup,
        )
    )

    expected_contacts = {

        get_verification_contact_key(requirement)

        for requirement in expected
    }

    model_validation_error = context["model"].validate()

    success = (
        not missing_layers

        and requirement_report["success"]

        and not invalid_records

        and activation_report["success"]

        and not model_validation_error
    )

    return {
        "version": CONNECTIVITY_COVERAGE_VERSION,

        "success": success,

        "verification_performed": True,

        "constraint_coverage_verified": success,

        "expected_mandatory_requirements": len(expected),

        "applied_mandatory_requirements": len(applied),

        "expected_unique_contacts":
            len(expected_contacts),

        "registered_geometric_contacts":
            len(contact_lookup),

        "all_layers_initialized":
            not missing_layers,

        "missing_initialization_flags":
            missing_layers,

        "semantic_coverage_verified":
            requirement_report["success"],

        "contact_references_verified":
            not invalid_records,

        "mandatory_activation_coverage_verified":
            activation_report["success"],

        "invalid_applied_record_count":
            len(invalid_records),

        "invalid_applied_records":
            invalid_records,

        "requirement_coverage":
            requirement_report,

        "activation_coverage":
            activation_report,

        "model_valid":
            not model_validation_error,

        "model_validation_error":
            model_validation_error,

        "mathematical_encoding_independently_verified":
            False,

        "geometry_verified": False,

        "doors_verified": False,

        "record_reports": record_reports,
    }
# ============================================================
# COMBINED CONNECTIVITY VERIFICATION
# Stage 4 - Milestone 6 - Step 6.8.5
# ============================================================

COMBINED_CONNECTIVITY_VERIFICATION_VERSION = "1.0"

MANDATORY_VERIFICATION_LAYERS = (
    "fundamental_geometry",
    "directional_geometry",
    "mandatory_connectivity",
    "constraint_coverage",
)

OPTIONAL_VERIFICATION_LAYERS = (
    "soft_connectivity",
)
def summarize_combined_verification_layers(
    fundamental_report,
    directional_report,
    mandatory_report,
    coverage_report,
    soft_report,
):
    """
    Summarize mandatory and optional verification
    layers independently.
    """

    layers = {
        "fundamental_geometry": {
            "mandatory": True,
            "success": fundamental_report["success"],
        },

        "directional_geometry": {
            "mandatory": True,
            "success": directional_report["success"],
        },

        "mandatory_connectivity": {
            "mandatory": True,
            "success": mandatory_report["success"],
        },

        "constraint_coverage": {
            "mandatory": True,
            "success": coverage_report["success"],
        },

        "soft_connectivity": {
            "mandatory": False,
            "success": soft_report["success"],

            "all_preferences_satisfied":
                soft_report["all_preferences_satisfied"],

            "weighted_satisfaction_percentage":
                soft_report[
                    "weighted_satisfaction_percentage"
                ],
        },
    }

    passed_mandatory = [
        name
        for name in MANDATORY_VERIFICATION_LAYERS
        if layers[name]["success"]
    ]

    failed_mandatory = [
        name
        for name in MANDATORY_VERIFICATION_LAYERS
        if not layers[name]["success"]
    ]

    failed_optional = [
        name
        for name in OPTIONAL_VERIFICATION_LAYERS
        if not layers[name]["success"]
    ]

    return {
        "success": not (
            failed_mandatory or failed_optional
        ),

        "mandatory_requirements_satisfied":
            not failed_mandatory,

        "total_mandatory_layers":
            len(MANDATORY_VERIFICATION_LAYERS),

        "passed_mandatory_layers":
            passed_mandatory,

        "failed_mandatory_layers":
            failed_mandatory,

        "failed_optional_evaluations":
            failed_optional,

        "mandatory_layer_satisfaction_percentage":
            calculate_connectivity_satisfaction(
                len(passed_mandatory),
                len(MANDATORY_VERIFICATION_LAYERS),
            ),

        "layers": layers,
    }
def summarize_pending_connectivity_requirements(
    context,
    mandatory_report,
    soft_report,
):
    """
    Identify requirements not yet fully implemented
    by the current solver.
    """

    information = prepare_connectivity_relationships(
        context
    )

    deferred_hard = information["deferred"]["hard"]

    deferred_soft = information["deferred"]["soft"]

    return {
        "deferred_hard_advanced_relationships":
            len(deferred_hard),

        "deferred_soft_advanced_relationships":
            len(deferred_soft),

        "deferred_hard_details":
            deepcopy(deferred_hard),

        "deferred_soft_details":
            deepcopy(deferred_soft),

        "pending_semantic_door_requirements":
            mandatory_report[
                "door_requirements_pending"
            ],

        "soft_connectivity_preferences":
            soft_report["total_soft_requirements"],

        "soft_optimization_pending": True,

        "door_planning_implemented": False,

        "circulation_verification_implemented": False,

        "advanced_spatial_constraints_implemented":
            False,
    }
def build_combined_connectivity_verification_report(
    context,
    fundamental_report,
    directional_report,
    mandatory_report,
    coverage_report,
    soft_report,
    solver_status=None,
):
    """
    Combine all implemented verification layers
    into one JSON-compatible report.
    """

    layer_summary = (
        summarize_combined_verification_layers(
            fundamental_report,
            directional_report,
            mandatory_report,
            coverage_report,
            soft_report,
        )
    )

    pending = summarize_pending_connectivity_requirements(
        context,
        mandatory_report,
        soft_report,
    )

    implemented_mandatory_verified = (
        layer_summary[
            "mandatory_requirements_satisfied"
        ]
    )

    geometry_verified = (
        fundamental_report["success"]

        and directional_report["success"]

        and mandatory_report["success"]
    )

    all_hard_spatial_relationships_verified = (
        implemented_mandatory_verified

        and pending[
            "deferred_hard_advanced_relationships"
        ] == 0
    )

    all_mandatory_requirements_verified = (
        all_hard_spatial_relationships_verified

        and pending[
            "pending_semantic_door_requirements"
        ] == 0
    )

    return {
        "version":
            COMBINED_CONNECTIVITY_VERIFICATION_VERSION,

        "stage":
            "combined_connectivity_verification",

        "success":
            layer_summary["success"],

        "verification_performed": True,

        "solver_status": solver_status,

        "total_rooms":
            len(context["room_ids"]),

        "geometry_verified":
            geometry_verified,

        "fundamental_verified":
            fundamental_report["success"],

        "directional_verified":
            directional_report["success"],

        "mandatory_connectivity_verified":
            mandatory_report["success"],

        "constraint_coverage_verified":
            coverage_report["success"],

        "soft_connectivity_evaluated":
            soft_report["success"],

        "implemented_mandatory_requirements_verified":
            implemented_mandatory_verified,

        "all_hard_spatial_relationships_verified":
            all_hard_spatial_relationships_verified,

        "all_mandatory_requirements_verified":
            all_mandatory_requirements_verified,

        "mandatory_connectivity_satisfaction":
            mandatory_report[
                "mandatory_satisfaction_percentage"
            ],

        "soft_connectivity_satisfaction":
            soft_report["satisfaction_percentage"],

        "weighted_soft_connectivity_satisfaction":
            soft_report[
                "weighted_satisfaction_percentage"
            ],

        "all_soft_connectivity_preferences_satisfied":
            soft_report[
                "all_preferences_satisfied"
            ],

        "unique_mandatory_contacts":
            mandatory_report[
                "unique_geometric_contacts"
            ],

        "verified_unique_mandatory_contacts":
            mandatory_report[
                "verified_unique_contacts"
            ],

        "direct_access_geometry_ready":
            mandatory_report[
                "direct_access_geometry_ready"
            ],

        "door_requirements_pending":
            mandatory_report[
                "door_requirements_pending"
            ],

        "doors_verified": False,

        "circulation_verified": False,

        "mathematical_encoding_independently_verified":
            False,

        "layer_summary":
            layer_summary,

        "pending_requirements":
            pending,

        "fundamental_report":
            fundamental_report,

        "directional_report":
            directional_report,

        "mandatory_connectivity_report":
            mandatory_report,

        "constraint_coverage_report":
            coverage_report,

        "soft_connectivity_report":
            soft_report,

        "unit": SOLVER_UNIT,
    }
def verify_combined_connectivity_solution(
    context,
    solver,
):
    """
    Verify an actual CP-SAT solution using all
    currently implemented verification layers.
    """

    status_name = solver.status_name(
        solver.response_proto.status
    )

    if status_name not in SOLUTION_AVAILABLE_STATUSES:

        raise ValueError(
            "Combined verification requires "
            "a feasible solver solution."
        )

    fundamental_report = verify_fundamental_geometry(
        context,
        solver,
    )

    directional_report = verify_solved_directional_geometry(
        context,
        solver,
    )

    mandatory_report = (
        verify_solved_mandatory_connectivity(
            context,
            solver,
        )
    )

    coverage_report = (
        verify_connectivity_constraint_coverage(
            context
        )
    )

    soft_report = evaluate_solved_soft_connectivity(
        context,
        solver,
    )

    report = (
        build_combined_connectivity_verification_report(
            context,
            fundamental_report,
            directional_report,
            mandatory_report,
            coverage_report,
            soft_report,
            solver_status=status_name,
        )
    )

    return {
        **report,

        "geometry_source": "cp_sat_solution",
    }
def get_combined_connectivity_verification_summary(
    report,
):
    """
    Extract a compact summary without removing
    information from the original report.
    """

    keys = (
        "version",
        "stage",
        "success",
        "verification_performed",
        "solver_status",
        "total_rooms",
        "geometry_verified",
        "fundamental_verified",
        "directional_verified",
        "mandatory_connectivity_verified",
        "constraint_coverage_verified",
        "soft_connectivity_evaluated",
        "implemented_mandatory_requirements_verified",
        "all_hard_spatial_relationships_verified",
        "all_mandatory_requirements_verified",
        "mandatory_connectivity_satisfaction",
        "soft_connectivity_satisfaction",
        "weighted_soft_connectivity_satisfaction",
        "all_soft_connectivity_preferences_satisfied",
        "unique_mandatory_contacts",
        "verified_unique_mandatory_contacts",
        "direct_access_geometry_ready",
        "door_requirements_pending",
        "doors_verified",
        "circulation_verified",
        "mathematical_encoding_independently_verified",
        "unit",
    )

    return {
        key: deepcopy(report[key])
        for key in keys
    }
# ============================================================
# CONNECTIVITY MODEL INTEGRATION
# Stage 4 - Milestone 6 - Step 6.9.1
# ============================================================

CONNECTIVITY_MODEL_VERSION = "1.0"

CONNECTIVITY_MODEL_STAGE = "connectivity_geometry"

CONNECTIVITY_MODEL_BUILD_STEPS = (
    "directional_geometry",
    "connectivity_information",
    "adjacency_constraints",
    "direct_access_constraints",
    "attachment_constraints",
    "spatial_connectivity_information",
    "constraint_coverage",
    "model_validation",
)
def initialize_complete_connectivity_constraints(
    context,
):
    """
    Initialize all implemented connectivity layers
    on an existing directional geometry model.
    """

    validate_connectivity_prerequisites(context)

    if "connectivity_information" in context:

        raise ValueError(
            "Connectivity information is already initialized."
        )

    if "connectivity_model" in context:

        raise ValueError(
            "Connectivity model is already initialized."
        )

    # Reject partially initialized contexts.

    for flag in CONNECTIVITY_INITIALIZATION_FLAGS:

        if context.get(flag):

            raise ValueError(
                f"Connectivity layer already initialized: "
                f"{flag}"
            )

    # Step 1: Prepare connectivity requirements.

    initialize_connectivity_information(context)

    # Step 2: Apply mandatory adjacency constraints.

    add_all_adjacency_constraints(context)

    # Step 3: Apply connection and access constraints.

    add_all_direct_access_constraints(context)

    # Step 4: Apply attachment constraints.

    add_all_attachment_constraints(context)

    # Step 5: Classify indoor/outdoor connectivity.

    initialize_spatial_connectivity_information(context)

    return context
def validate_completed_connectivity_model(context):
    """
    Validate the completed connectivity model before
    allowing CP-SAT execution.
    """

    validate_connectivity_prerequisites(context)

    if "connectivity_information" not in context:

        raise ValueError(
            "Connectivity information is missing."
        )

    if "spatial_connectivity_information" not in context:

        raise ValueError(
            "Spatial connectivity information is missing."
        )

    missing_layers = [

        flag

        for flag in CONNECTIVITY_INITIALIZATION_FLAGS

        if context.get(flag) is not True
    ]

    if missing_layers:

        raise ValueError(
            "Connectivity layers are incomplete: "
            f"{missing_layers}"
        )

    coverage = verify_connectivity_constraint_coverage(
        context
    )

    if not coverage["success"]:

        raise ValueError(
            "Connectivity constraint coverage "
            "verification failed."
        )

    model_error = context["model"].validate()

    if model_error:

        raise ValueError(
            f"Invalid connectivity CP-SAT model: "
            f"{model_error}"
        )

    return coverage
def build_connectivity_geometry_model(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):
    """
    Build the complete unsolved connectivity geometry
    model from a raw architectural specification.
    """

    # Build all previously implemented geometry layers.

    context = build_directional_geometry_model(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    # Initialize connectivity constraints.

    initialize_complete_connectivity_constraints(
        context
    )

    # Verify constraint coverage and model validity.

    coverage = validate_completed_connectivity_model(
        context
    )

    # Store model initialization metadata.

    context["connectivity_model"] = {
        "version": CONNECTIVITY_MODEL_VERSION,

        "stage": CONNECTIVITY_MODEL_STAGE,

        "initialized": True,

        "build_completed": True,

        "build_steps": list(
            CONNECTIVITY_MODEL_BUILD_STEPS
        ),

        "constraint_coverage_verified":
            coverage["success"],

        "coverage": coverage,

        "model_valid": True,

        "solver_executed": False,

        "geometry_verified": False,

        "doors_implemented": False,

        "soft_optimization_implemented": False,

        "advanced_spatial_constraints_implemented":
            False,
    }

    return context
def get_connectivity_model_build_summary(context):
    """
    Return a JSON-compatible summary of the completed
    connectivity model initialization.
    """

    metadata = context.get("connectivity_model")

    if not metadata or not metadata.get("initialized"):

        raise ValueError(
            "Connectivity model is not initialized."
        )

    coverage = metadata["coverage"]

    connectivity = get_connectivity_relationship_summary(
        context
    )

    spatial = get_spatial_connectivity_summary(
        context
    )

    return {
        "version": metadata["version"],

        "stage": metadata["stage"],

        "initialized": metadata["initialized"],

        "build_completed": metadata["build_completed"],

        "total_build_steps": len(
            metadata["build_steps"]
        ),

        "build_steps": deepcopy(
            metadata["build_steps"]
        ),

        "total_rooms": len(
            context["room_ids"]
        ),

        "mandatory_connectivity_requirements":
            coverage["expected_mandatory_requirements"],

        "applied_connectivity_requirements":
            coverage["applied_mandatory_requirements"],

        "unique_geometric_contacts":
            coverage["expected_unique_contacts"],

        "soft_connectivity_requirements":
            connectivity["total_soft_connectivity"],

        "perimeter_contact_requirements":
            spatial["perimeter_contact_requirements"],

        "direct_access_requirements":
            spatial["direct_access_requirements"],

        "constraint_coverage_verified":
            metadata["constraint_coverage_verified"],

        "model_valid": metadata["model_valid"],

        "solver_executed": metadata["solver_executed"],

        "geometry_verified": metadata["geometry_verified"],

        "doors_implemented": metadata["doors_implemented"],

        "soft_optimization_implemented":
            metadata["soft_optimization_implemented"],

        "advanced_spatial_constraints_implemented":
            metadata[
                "advanced_spatial_constraints_implemented"
            ],

        "unit": SOLVER_UNIT,
    }
# ============================================================
# CONNECTIVITY MODEL VALIDATION AND STATISTICS
# Stage 4 - Milestone 6 - Step 6.9.2
# ============================================================

CONNECTIVITY_MODEL_STATISTICS_VERSION = "1.0"

CONNECTIVITY_MODEL_READINESS_VERSION = "1.0"
def validate_connectivity_solver_readiness(context):
    """
    Perform fresh validation before connectivity
    solver execution.
    """

    metadata = context.get("connectivity_model")

    if not isinstance(metadata, dict):

        raise ValueError(
            "Connectivity model metadata is missing."
        )

    if metadata.get("initialized") is not True:

        raise ValueError(
            "Connectivity model is not initialized."
        )

    if metadata.get("build_completed") is not True:

        raise ValueError(
            "Connectivity model building is incomplete."
        )

    if metadata.get("stage") != CONNECTIVITY_MODEL_STAGE:

        raise ValueError(
            "Incorrect connectivity model stage."
        )

    # Perform fresh validation rather than relying
    # on cached initialization metadata.

    coverage = validate_completed_connectivity_model(
        context
    )

    config = normalize_solver_config(
        context["config"]
    )

    return {
        "version": CONNECTIVITY_MODEL_READINESS_VERSION,

        "success": True,

        "ready_for_execution": True,

        "model_initialized": True,

        "model_build_completed": True,

        "model_valid": True,

        "constraint_coverage_verified":
            coverage["success"],

        "solver_config_valid": True,

        "solver_config": config,

        "solver_executed":
            metadata["solver_executed"],

        "feasibility_proven": False,

        "geometry_verified": False,

        "coverage": coverage,
    }
def get_connectivity_constraint_registry_statistics(
    context,
):
    """
    Count registered constraints by category.

    Registry records describe logical requirements
    and definitions. They are not necessarily equal
    to individual CP-SAT mathematical constraints.
    """

    registry = context["constraint_registry"]

    if not isinstance(registry, list):

        raise ValueError(
            "Constraint registry must be a list."
        )

    category_counts = {}

    for record in registry:

        if not isinstance(record, dict):

            raise ValueError(
                "Invalid constraint registry record."
            )

        category = record.get("category")

        if not isinstance(category, str) or not category:

            raise ValueError(
                "Constraint category is missing."
            )

        category_counts[category] = (
            category_counts.get(category, 0) + 1
        )

    semantic_count = sum(
        category_counts.get(category, 0)
        for category in CONNECTIVITY_REGISTRY_CATEGORIES
    )

    return {
        "total_registered_constraints": len(registry),

        "total_constraint_categories":
            len(category_counts),

        "category_counts": dict(
            sorted(category_counts.items())
        ),

        "semantic_connectivity_records":
            semantic_count,

        "reified_contact_records":
            category_counts.get(
                REIFIED_CONTACT_CATEGORY,
                0,
            ),

        "registry_is_mathematical_constraint_count":
            False,
    }
def get_connectivity_model_statistics(context):
    """
    Return complete connectivity model statistics
    without executing CP-SAT.
    """

    readiness = validate_connectivity_solver_readiness(
        context
    )

    coverage = readiness["coverage"]

    geometry = get_geometry_model_statistics(
        context
    )

    contact = get_reified_contact_summary(
        context
    )

    connectivity = get_connectivity_relationship_summary(
        context
    )

    spatial = get_spatial_connectivity_summary(
        context
    )

    registry = (
        get_connectivity_constraint_registry_statistics(
            context
        )
    )

    model = context["model"]

    room_count = len(context["room_ids"])

    room_geometry_variables = geometry[
        "total_geometry_variables"
    ]

    building_geometry_variables = sum(
        key in context["building_variables"]
        for key in BUILDING_GEOMETRY_KEYS
    )

    room_intervals = (
        len(context["x_intervals"])
        + len(context["y_intervals"])
    )

    building_intervals = 2

    contact_boolean_variables = contact[
        "total_boolean_variables"
    ]

    explicit_scalar_variables = (
        room_geometry_variables
        + building_geometry_variables
        + contact_boolean_variables
    )

    actual_variables = len(
        model.proto.variables
    )

    actual_constraints = len(
        model.proto.constraints
    )

    return {
        "version":
            CONNECTIVITY_MODEL_STATISTICS_VERSION,

        "stage": CONNECTIVITY_MODEL_STAGE,

        "model_valid": readiness["model_valid"],

        "ready_for_execution":
            readiness["ready_for_execution"],

        "constraint_coverage_verified":
            readiness["constraint_coverage_verified"],

        "total_rooms": room_count,

        "variables": {
            "room_geometry_variables":
                room_geometry_variables,

            "building_geometry_variables":
                building_geometry_variables,

            "contact_side_boolean_variables":
                contact["side_boolean_variables"],

            "contact_activation_boolean_variables":
                contact["activation_boolean_variables"],

            "total_contact_boolean_variables":
                contact_boolean_variables,

            "explicit_scalar_variables":
                explicit_scalar_variables,

            "actual_cp_sat_variables":
                actual_variables,
        },

        "intervals": {
            "room_intervals": room_intervals,

            "building_intervals": building_intervals,

            "total_intervals":
                room_intervals + building_intervals,
        },

        "constraints": {
            "actual_cp_sat_constraints":
                actual_constraints,

            "contact_conditional_constraints":
                contact["conditional_constraints"],

            "contact_selection_constraints":
                contact["selection_constraints"],

            "contact_activation_constraints":
                contact["activation_constraints"],

            "total_contact_constraints":
                contact["total_contact_constraints"],

            "registry": registry,
        },

        "connectivity": {
            "mandatory_requirements":
                coverage["expected_mandatory_requirements"],

            "applied_mandatory_requirements":
                coverage["applied_mandatory_requirements"],

            "unique_geometric_contacts":
                coverage["expected_unique_contacts"],

            "mandatory_contacts":
                contact["mandatory_contacts"],

            "optional_contacts":
                contact["optional_contacts"],

            "reused_contact_requirements": (
                coverage["expected_mandatory_requirements"]
                - coverage["expected_unique_contacts"]
            ),

            "soft_preferences":
                connectivity["total_soft_connectivity"],

            "perimeter_requirements":
                spatial["perimeter_contact_requirements"],

            "direct_access_requirements":
                spatial["direct_access_requirements"],
        },

        "pending": {
            "deferred_hard_advanced_relationships":
                connectivity["deferred_hard_relationships"],

            "deferred_soft_advanced_relationships":
                connectivity["deferred_soft_relationships"],

            "soft_optimization_pending": True,

            "door_planning_pending": True,

            "circulation_verification_pending": True,
        },

        "solver_executed":
            readiness["solver_executed"],

        "feasibility_proven": False,

        "geometry_verified": False,

        "unit": SOLVER_UNIT,
    }
def compare_directional_and_connectivity_models(
    directional_context,
    connectivity_context,
):
    """
    Compare a directional model with its
    connectivity-extended counterpart.
    """

    validate_connectivity_solver_readiness(
        connectivity_context
    )

    if not directional_context.get(
        "directional_model", {}
    ).get("initialized"):

        raise ValueError(
            "Directional model is not initialized."
        )

    if directional_context.get("connectivity_information"):

        raise ValueError(
            "Baseline must not contain connectivity layers."
        )

    if (
        directional_context["prepared_inputs"]
        != connectivity_context["prepared_inputs"]
    ):

        raise ValueError(
            "Models must use identical prepared inputs."
        )

    directional_model = directional_context["model"]

    connectivity_model = connectivity_context["model"]

    directional_error = directional_model.validate()

    if directional_error:

        raise ValueError(
            f"Invalid directional model: "
            f"{directional_error}"
        )

    directional_variables = len(
        directional_model.proto.variables
    )

    connectivity_variables = len(
        connectivity_model.proto.variables
    )

    directional_constraints = len(
        directional_model.proto.constraints
    )

    connectivity_constraints = len(
        connectivity_model.proto.constraints
    )

    added_variables = (
        connectivity_variables
        - directional_variables
    )

    added_constraints = (
        connectivity_constraints
        - directional_constraints
    )

    return {
        "success": True,

        "identical_prepared_inputs": True,

        "directional_model": {
            "variables": directional_variables,

            "constraints": directional_constraints,
        },

        "connectivity_model": {
            "variables": connectivity_variables,

            "constraints": connectivity_constraints,
        },

        "additional_variables": added_variables,

        "additional_constraints": added_constraints,

        "variable_growth_percentage": (
            added_variables
            / directional_variables * 100
            if directional_variables else 0.0
        ),

        "constraint_growth_percentage": (
            added_constraints
            / directional_constraints * 100
            if directional_constraints else 0.0
        ),

        "solver_executed": False,
    }
# ============================================================
# CONNECTIVITY SOLVER EXECUTION
# Stage 4 - Milestone 6 - Step 6.9.3
# ============================================================

CONNECTIVITY_EXECUTION_VERSION = "1.0"

CONNECTIVITY_EXECUTION_STATUSES = {
    "OPTIMAL",
    "FEASIBLE",
    "INFEASIBLE",
    "UNKNOWN",
    "MODEL_INVALID",
}
def interpret_connectivity_solver_status(status_name):
    """
    Interpret CP-SAT execution status without
    making unsupported feasibility claims.
    """

    if status_name not in CONNECTIVITY_EXECUTION_STATUSES:

        raise ValueError(
            f"Unsupported solver status: {status_name}"
        )

    solution_available = status_name in {
        "OPTIMAL",
        "FEASIBLE",
    }

    messages = {
        "OPTIMAL": (
            "CP-SAT returned an optimal solution "
            "for the current model."
        ),

        "FEASIBLE": (
            "CP-SAT found a feasible solution."
        ),

        "INFEASIBLE": (
            "CP-SAT proved that the current "
            "mathematical constraints are infeasible."
        ),

        "UNKNOWN": (
            "CP-SAT could not establish feasibility "
            "or infeasibility within its execution limits."
        ),

        "MODEL_INVALID": (
            "CP-SAT rejected the mathematical model."
        ),
    }

    return {
        "solver_status": status_name,

        "solution_available": solution_available,

        "feasibility_proven": solution_available,

        "optimality_proven": status_name == "OPTIMAL",

        "infeasibility_proven":
            status_name == "INFEASIBLE",

        "feasibility_undetermined":
            status_name == "UNKNOWN",

        "model_invalid":
            status_name == "MODEL_INVALID",

        "verification_required": solution_available,

        "message": messages[status_name],
    }
def verify_connectivity_execution_solution(
    context,
    solver,
):
    """
    Verify an available CP-SAT solution using
    the combined connectivity verification system.
    """

    status_name = solver.status_name(
        solver.response_proto.status
    )

    status_information = (
        interpret_connectivity_solver_status(
            status_name
        )
    )

    if not status_information["solution_available"]:

        raise ValueError(
            "Connectivity verification requires "
            "an available solver solution."
        )

    verification = (
        verify_combined_connectivity_solution(
            context,
            solver,
        )
    )

    return verification
def execute_connectivity_solver(context):
    """
    Execute a complete connectivity geometry model.

    Performs:
        1. Fresh readiness validation
        2. Pre-execution statistics
        3. CP-SAT execution
        4. Solver status interpretation
        5. Independent geometry verification
        6. Execution metadata generation
    """

    # --------------------------------------------------------
    # 1. Validate model readiness
    # --------------------------------------------------------

    readiness = validate_connectivity_solver_readiness(
        context
    )

    # --------------------------------------------------------
    # 2. Collect pre-execution statistics
    # --------------------------------------------------------

    model_statistics = get_connectivity_model_statistics(
        context
    )

    # --------------------------------------------------------
    # 3. Create CP-SAT solver
    # --------------------------------------------------------

    solver = create_cp_sat_solver(
        readiness["solver_config"]
    )

    # Reset execution metadata before a new solve.

    metadata = context["connectivity_model"]

    metadata["solver_executed"] = False

    metadata["geometry_verified"] = False

    context.pop("connectivity_execution", None)

    # --------------------------------------------------------
    # 4. Execute mathematical model
    # --------------------------------------------------------

    status = solver.solve(
        context["model"]
    )

    status_name = solver.status_name(status)

    metadata["solver_executed"] = True

    status_information = (
        interpret_connectivity_solver_status(
            status_name
        )
    )

    execution_statistics = (
        get_solver_execution_statistics(solver)
    )

    # --------------------------------------------------------
    # 5. Independently verify available geometry
    # --------------------------------------------------------

    verification = None

    verification_performed = False

    geometry_verified = False

    implemented_mandatory_verified = False

    if status_information["solution_available"]:

        verification = (
            verify_connectivity_execution_solution(
                context,
                solver,
            )
        )

        verification_performed = True

        geometry_verified = verification[
            "geometry_verified"
        ]

        implemented_mandatory_verified = verification[
            "implemented_mandatory_requirements_verified"
        ]

    # --------------------------------------------------------
    # 6. Determine execution outcome
    # --------------------------------------------------------

    success = (
        status_information["solution_available"]
        and verification_performed
        and geometry_verified
        and implemented_mandatory_verified
    )

    if success:

        message = (
            "Connectivity solver execution completed "
            "and all implemented mandatory requirements "
            "were verified."
        )

    elif status_information["solution_available"]:

        message = (
            "CP-SAT returned a solution, but independent "
            "verification rejected the implemented "
            "mandatory requirements."
        )

    else:

        message = status_information["message"]

    # --------------------------------------------------------
    # 7. Construct execution result
    # --------------------------------------------------------

    result = {
        "version": CONNECTIVITY_EXECUTION_VERSION,

        "stage": CONNECTIVITY_MODEL_STAGE,

        "success": success,

        "solver_executed": True,

        "solver_status": status_name,

        "solution_available":
            status_information["solution_available"],

        "feasibility_proven":
            status_information["feasibility_proven"],

        "optimality_proven":
            status_information["optimality_proven"],

        "infeasibility_proven":
            status_information["infeasibility_proven"],

        "feasibility_undetermined":
            status_information["feasibility_undetermined"],

        "model_invalid":
            status_information["model_invalid"],

        "verification_performed":
            verification_performed,

        "geometry_verified":
            geometry_verified,

        "implemented_mandatory_requirements_verified":
            implemented_mandatory_verified,

        "all_mandatory_requirements_verified": (
            verification[
                "all_mandatory_requirements_verified"
            ]
            if verification is not None
            else False
        ),

        "total_rooms": len(context["room_ids"]),

        "status_information": status_information,

        "verification": verification,

        "model_statistics": model_statistics,

        "execution_statistics": execution_statistics,

        "message": message,

        "warnings": deepcopy(
            context.get("warnings", [])
        ),

        "doors_verified": False,

        "circulation_verified": False,

        "soft_optimization_implemented": False,

        "unit": SOLVER_UNIT,
    }

    # --------------------------------------------------------
    # 8. Update execution metadata
    # --------------------------------------------------------

    metadata["geometry_verified"] = geometry_verified

    context["connectivity_execution"] = {
        "version": CONNECTIVITY_EXECUTION_VERSION,

        "solver_executed": True,

        "solver_status": status_name,

        "success": success,

        "solution_available":
            result["solution_available"],

        "verification_performed":
            verification_performed,

        "geometry_verified":
            geometry_verified,

        "implemented_mandatory_requirements_verified":
            implemented_mandatory_verified,
    }

    return {
        "solver": solver,
        "result": result,
    }
def solve_connectivity_geometry(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):
    """
    Build, execute and verify a complete
    connectivity geometry model.
    """

    context = build_connectivity_geometry_model(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    execution = execute_connectivity_solver(
        context
    )

    return {
        "context": context,

        "solver": execution["solver"],

        "result": execution["result"],
    }
# ============================================================
# CONNECTIVITY STRUCTURED RESULT GENERATION
# Stage 4 - Milestone 6 - Step 6.9.4
# ============================================================

CONNECTIVITY_RESULT_VERSION = "1.0"

CONNECTIVITY_RESULT_STATUSES = {
    "SUCCESS",
    "INFEASIBLE",
    "UNKNOWN",
    "MODEL_INVALID",
    "VERIFICATION_FAILED",
}
def determine_connectivity_result_status(result):
    """
    Convert the internal solver execution outcome
    into a standardized application status.
    """

    solver_status = result["solver_status"]

    status_information = (
        interpret_connectivity_solver_status(
            solver_status
        )
    )

    if result["success"]:

        if not (
            status_information["solution_available"]
            and result["solution_available"]
            and result["verification_performed"]
            and result["geometry_verified"]
            and result[
                "implemented_mandatory_requirements_verified"
            ]
        ):

            raise ValueError(
                "Inconsistent successful execution result."
            )

        return "SUCCESS"

    if solver_status == "INFEASIBLE":

        return "INFEASIBLE"

    if solver_status == "UNKNOWN":

        return "UNKNOWN"

    if solver_status == "MODEL_INVALID":

        return "MODEL_INVALID"

    if status_information["solution_available"]:

        return "VERIFICATION_FAILED"

    raise ValueError(
        "Unable to determine connectivity result status."
    )
def serialize_connectivity_rectangle(rectangle):
    """
    Convert a solved rectangle into a JSON-compatible
    representation with inch and foot measurements.
    """

    geometry = normalize_contact_rectangle(
        rectangle
    )

    x = geometry["x"]

    y = geometry["y"]

    width = geometry["width"]

    length = geometry["length"]

    area = width * length

    return {
        "room_id": geometry.get("room_id"),

        "geometry_inches": {
            "x": x,
            "y": y,
            "width": width,
            "length": length,
            "x_end": x + width,
            "y_end": y + length,
            "area": area,
        },

        "geometry_feet": {
            "x": solver_units_to_feet(x),

            "y": solver_units_to_feet(y),

            "width": solver_units_to_feet(width),

            "length": solver_units_to_feet(length),

            "x_end": solver_units_to_feet(
                x + width
            ),

            "y_end": solver_units_to_feet(
                y + length
            ),

            "area_sqft": solver_area_to_sqft(
                area
            ),
        },

        "coordinate_system": deepcopy(
            COORDINATE_SYSTEM
        ),
    }
def extract_verified_connectivity_geometry(
    context,
    solver,
    result,
):
    """
    Extract geometry only from a successfully
    verified connectivity solution.
    """

    if not (
        result["success"]
        and result["solution_available"]
        and result["geometry_verified"]
        and result[
            "implemented_mandatory_requirements_verified"
        ]
    ):

        raise ValueError(
            "Verified connectivity geometry is unavailable."
        )

    actual_status = solver.status_name(
        solver.response_proto.status
    )

    if actual_status != result["solver_status"]:

        raise ValueError(
            "Solver status does not match execution result."
        )

    if actual_status not in {
        "OPTIMAL",
        "FEASIBLE",
    }:

        raise ValueError(
            "Solver does not contain an available solution."
        )

    solved_geometry = (
        extract_solved_directional_geometry(
            context,
            solver,
        )
    )

    rectangles = solved_geometry["rectangles"]

    building = solved_geometry["building"]

    rooms = []

    indoor_area = 0

    outdoor_area = 0

    for room_id in context["room_ids"]:

        room = context["room_lookup"][room_id]

        rectangle = rectangles[room_id]

        serialized = serialize_connectivity_rectangle(
            {
                **rectangle,
                "room_id": room_id,
            }
        )

        area = serialized[
            "geometry_inches"
        ]["area"]

        is_outdoor = room["is_outdoor_space"]

        if is_outdoor:

            outdoor_area += area

        else:

            indoor_area += area

        rooms.append({
            "room_id": room_id,

            "room_type": room["type"],

            "size": room.get("size"),

            "is_outdoor_space": is_outdoor,

            "is_learned_room":
                room["is_learned_room"],

            "is_architectural_space":
                room["is_architectural_space"],

            "attached_to": room.get("attached_to"),

            "geometry_inches":
                serialized["geometry_inches"],

            "geometry_feet":
                serialized["geometry_feet"],
        })

    building_geometry = (
        serialize_connectivity_rectangle(
            building
        )
    )

    plot_area = context["plot"]["area"]

    building_area = building_geometry[
        "geometry_inches"
    ]["area"]

    return {
        "geometry_available": True,

        "geometry_verified": True,

        "coordinate_system": deepcopy(
            COORDINATE_SYSTEM
        ),

        "plot": deepcopy(
            context["plot"]
        ),

        "building": building_geometry,

        "rooms": rooms,

        "area_summary": {
            "plot_area_sqft":
                solver_area_to_sqft(plot_area),

            "building_footprint_area_sqft":
                solver_area_to_sqft(building_area),

            "indoor_room_area_sqft":
                solver_area_to_sqft(indoor_area),

            "outdoor_space_area_sqft":
                solver_area_to_sqft(outdoor_area),

            "unallocated_building_area_sqft":
                solver_area_to_sqft(
                    building_area - indoor_area
                ),

            "unallocated_plot_area_sqft":
                solver_area_to_sqft(
                    plot_area
                    - building_area
                    - outdoor_area
                ),

            "building_coverage_percentage": (
                building_area / plot_area * 100
            ),

            "allocated_room_percentage": (
                (indoor_area + outdoor_area)
                / plot_area * 100
            ),
        },

        "geometry_source": "cp_sat_solution",

        "unit": SOLVER_UNIT,
    }
def extract_structured_connectivity_contacts(
    context,
    solver,
):
    """
    Export selected contact sides and independently
    measured shared boundaries.
    """

    solved_geometry = (
        extract_solved_directional_geometry(
            context,
            solver,
        )
    )

    rectangles = solved_geometry["rectangles"]

    contacts = extract_solved_reified_contacts(
        context,
        solver,
    )

    structured_contacts = []

    for contact in contacts:

        if not contact["active"]:

            continue

        source = contact["source"]

        target = contact["target"]

        report = evaluate_shared_boundary_requirement(
            rectangles[source],

            rectangles[target],

            minimum=contact["minimum_required"],

            allowed_sides=contact["selected_sides"],
        )

        if not report["success"]:

            raise ValueError(
                f"Selected contact geometry is invalid: "
                f"{source} -> {target}"
            )

        classification = classify_spatial_connectivity(
            context,
            source,
            target,
        )

        structured_contacts.append({
            "contact_id": contact["contact_id"],

            "source": source,

            "target": target,

            "mandatory": contact["mandatory"],

            "selected_sides": deepcopy(
                contact["selected_sides"]
            ),

            "minimum_shared_boundary_inches":
                contact["minimum_required"],

            "minimum_shared_boundary_ft":
                solver_units_to_feet(
                    contact["minimum_required"]
                ),

            "shared_boundaries": deepcopy(
                report["matching_boundaries"]
            ),

            "connectivity_type":
                classification["connectivity_type"],

            "crosses_building_boundary":
                classification[
                    "crosses_building_boundary"
                ],

            "geometry_verified": True,

            "doors_verified": False,

            "unit": SOLVER_UNIT,
        })

    return structured_contacts
def build_connectivity_structured_result(
    execution,
    include_detailed_verification=False,
):
    """
    Convert a complete connectivity execution into
    a JSON-compatible application response.
    """

    if not isinstance(execution, dict):

        raise ValueError(
            "Execution must be a dictionary."
        )

    for key in ("context", "solver", "result"):

        if key not in execution:

            raise ValueError(
                f"Missing execution component: {key}"
            )

    if not isinstance(
        include_detailed_verification,
        bool,
    ):

        raise ValueError(
            "Detailed verification option must be Boolean."
        )

    context = execution["context"]

    solver = execution["solver"]

    result = execution["result"]

    status = determine_connectivity_result_status(
        result
    )

    success = status == "SUCCESS"

    geometry = None

    contacts = []

    verification = result.get("verification")

    # --------------------------------------------------------
    # 1. Export verified geometry
    # --------------------------------------------------------

    if success:

        geometry = (
            extract_verified_connectivity_geometry(
                context,
                solver,
                result,
            )
        )

        contacts = (
            extract_structured_connectivity_contacts(
                context,
                solver,
            )
        )

    # --------------------------------------------------------
    # 2. Create compact verification information
    # --------------------------------------------------------

    verification_summary = None

    if verification is not None:

        verification_summary = {
            "geometry_verified":
                verification["geometry_verified"],

            "fundamental_verified":
                verification["fundamental_verified"],

            "directional_verified":
                verification["directional_verified"],

            "mandatory_connectivity_verified":
                verification[
                    "mandatory_connectivity_verified"
                ],

            "constraint_coverage_verified":
                verification[
                    "constraint_coverage_verified"
                ],

            "soft_connectivity_evaluated":
                verification[
                    "soft_connectivity_evaluated"
                ],

            "mandatory_connectivity_satisfaction":
                verification[
                    "mandatory_connectivity_satisfaction"
                ],

            "weighted_soft_connectivity_satisfaction":
                verification[
                    "weighted_soft_connectivity_satisfaction"
                ],

            "unique_mandatory_contacts":
                verification[
                    "unique_mandatory_contacts"
                ],

            "verified_unique_mandatory_contacts":
                verification[
                    "verified_unique_mandatory_contacts"
                ],

            "direct_access_geometry_ready":
                verification[
                    "direct_access_geometry_ready"
                ],

            "door_requirements_pending":
                verification[
                    "door_requirements_pending"
                ],
        }

    connectivity = get_connectivity_relationship_summary(
        context
    )

    spatial = get_spatial_connectivity_summary(
        context
    )

    # --------------------------------------------------------
    # 3. Construct application response
    # --------------------------------------------------------

    response = {
        "version": CONNECTIVITY_RESULT_VERSION,

        "stage": CONNECTIVITY_MODEL_STAGE,

        "status": status,

        "success": success,

        "message": result["message"],

        "solver": {
            "status": result["solver_status"],

            "executed": result["solver_executed"],

            "solution_available":
                result["solution_available"],

            "feasibility_proven":
                result["feasibility_proven"],

            "optimality_proven":
                result["optimality_proven"],

            "infeasibility_proven":
                result["infeasibility_proven"],

            "feasibility_undetermined":
                result["feasibility_undetermined"],

            "model_invalid":
                result["model_invalid"],
        },

        "geometry_available": geometry is not None,

        "geometry": geometry,

        "connectivity": {
            "mandatory_requirements":
                connectivity[
                    "total_mandatory_connectivity"
                ],

            "soft_preferences":
                connectivity[
                    "total_soft_connectivity"
                ],

            "perimeter_requirements":
                spatial[
                    "perimeter_contact_requirements"
                ],

            "direct_access_requirements":
                spatial[
                    "direct_access_requirements"
                ],

            "exported_contacts": len(contacts),

            "contacts": contacts,
        },

        "verification": verification_summary,

        "diagnostics": {
            "model_statistics": deepcopy(
                result["model_statistics"]
            ),

            "execution_statistics": deepcopy(
                result["execution_statistics"]
            ),
        },

        "pending": {
            "deferred_hard_advanced_relationships":
                connectivity[
                    "deferred_hard_relationships"
                ],

            "deferred_soft_advanced_relationships":
                connectivity[
                    "deferred_soft_relationships"
                ],

            "door_requirements_pending":
                spatial[
                    "direct_access_requirements"
                ],

            "soft_optimization_pending": True,

            "door_planning_pending": True,

            "circulation_verification_pending": True,
        },

        "implementation_status": {
            "implemented_mandatory_requirements_verified":
                result[
                    "implemented_mandatory_requirements_verified"
                ],

            "all_mandatory_requirements_verified":
                result[
                    "all_mandatory_requirements_verified"
                ],

            "doors_verified": False,

            "circulation_verified": False,

            "soft_optimization_implemented": False,

            "architectural_plan_complete": False,
        },

        "warnings": deepcopy(
            result.get("warnings", [])
        ),

        "unit": SOLVER_UNIT,
    }

    if include_detailed_verification:

        response["detailed_verification"] = deepcopy(
            verification
        )

    return response
def solve_connectivity_structured(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
    include_detailed_verification=False,
):
    """
    Build, solve, verify and serialize the complete
    connectivity geometry model.
    """

    execution = solve_connectivity_geometry(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    return build_connectivity_structured_result(
        execution,

        include_detailed_verification=(
            include_detailed_verification
        ),
    )
# ============================================================
# SAFE CONNECTIVITY SOLVER EXECUTION
# Stage 4 - Milestone 6 - Step 6.9.5
# ============================================================

import logging

CONNECTIVITY_SAFE_EXECUTION_VERSION = "1.0"

CONNECTIVITY_SAFE_ERROR_STATUSES = {
    "INVALID_REQUEST",
    "MODEL_BUILD_REJECTED",
    "EXECUTION_ERROR",
    "SERIALIZATION_ERROR",
    "INTERNAL_ERROR",
}

CONNECTIVITY_SAFE_RESULT_STATUSES = (
    CONNECTIVITY_RESULT_STATUSES
    | CONNECTIVITY_SAFE_ERROR_STATUSES
)

CONNECTIVITY_LOGGER = logging.getLogger(__name__)
def validate_safe_connectivity_request(
    raw_spec,
    config=None,
    include_detailed_verification=False,
    include_error_details=False,
):
    """
    Validate request-level inputs before
    constructing the mathematical model.
    """

    if not isinstance(raw_spec, dict):
        raise ValueError(
            "Architectural specification must be a dictionary."
        )

    if not raw_spec:
        raise ValueError(
            "Architectural specification cannot be empty."
        )

    if not isinstance(
        include_detailed_verification,
        bool,
    ):
        raise ValueError(
            "Detailed verification option must be Boolean."
        )

    if not isinstance(
        include_error_details,
        bool,
    ):
        raise ValueError(
            "Error details option must be Boolean."
        )

    normalized_config = normalize_solver_config(
        config
    )

    return normalized_config
def get_safe_connectivity_error_message(status):
    """
    Return a safe application-level error message.
    """

    messages = {
        "INVALID_REQUEST": (
            "The solver request is invalid. "
            "Please check the supplied inputs."
        ),

        "MODEL_BUILD_REJECTED": (
            "The architectural specification could "
            "not be converted into a valid spatial model. "
            "Please review the room and plot requirements."
        ),

        "EXECUTION_ERROR": (
            "An error occurred while solving or "
            "verifying the spatial model."
        ),

        "SERIALIZATION_ERROR": (
            "The solver result could not be converted "
            "into a structured geometry response."
        ),

        "INTERNAL_ERROR": (
            "An unexpected internal error occurred "
            "while preparing the spatial model."
        ),
    }

    if status not in messages:
        raise ValueError(
            f"Unsupported safe error status: {status}"
        )

    return messages[status]
def build_safe_connectivity_error_response(
    status,
    failed_stage,
    error=None,
    execution_result=None,
    include_error_details=False,
):
    """
    Generate a JSON-compatible failure response.

    Preserve known solver facts without inventing
    feasibility or verification results.
    """

    if status not in CONNECTIVITY_SAFE_ERROR_STATUSES:
        raise ValueError(
            f"Unsupported error status: {status}"
        )

    if not isinstance(include_error_details, bool):
        raise ValueError(
            "Error details option must be Boolean."
        )

    known_result = (
        execution_result
        if isinstance(execution_result, dict)
        else {}
    )

    response = {
        "version": CONNECTIVITY_RESULT_VERSION,

        "stage": CONNECTIVITY_MODEL_STAGE,

        "status": status,

        "success": False,

        "message": get_safe_connectivity_error_message(
            status
        ),

        "solver": {
            "status": known_result.get(
                "solver_status"
            ),

            "executed": known_result.get(
                "solver_executed"
            ),

            "solution_available": known_result.get(
                "solution_available"
            ),

            "feasibility_proven": known_result.get(
                "feasibility_proven"
            ),

            "optimality_proven": known_result.get(
                "optimality_proven"
            ),

            "infeasibility_proven": known_result.get(
                "infeasibility_proven"
            ),

            "feasibility_undetermined": known_result.get(
                "feasibility_undetermined"
            ),

            "model_invalid": known_result.get(
                "model_invalid"
            ),
        },

        "geometry_available": False,

        "geometry": None,

        "connectivity": {
            "mandatory_requirements": None,
            "soft_preferences": None,
            "perimeter_requirements": None,
            "direct_access_requirements": None,
            "exported_contacts": 0,
            "contacts": [],
        },

        "verification": None,

        "diagnostics": {
            "model_statistics": deepcopy(
                known_result.get("model_statistics")
            ),

            "execution_statistics": deepcopy(
                known_result.get("execution_statistics")
            ),
        },

        "pending": {
            "deferred_hard_advanced_relationships": None,
            "deferred_soft_advanced_relationships": None,
            "door_requirements_pending": None,
            "soft_optimization_pending": True,
            "door_planning_pending": True,
            "circulation_verification_pending": True,
        },

        "implementation_status": {
            "implemented_mandatory_requirements_verified":
                known_result.get(
                    "implemented_mandatory_requirements_verified",
                    False,
                ),

            "all_mandatory_requirements_verified": False,

            "doors_verified": False,

            "circulation_verified": False,

            "soft_optimization_implemented": False,

            "architectural_plan_complete": False,
        },

        "error": {
            "code": status,

            "failed_stage": failed_stage,

            "details_available": (
                include_error_details
                and error is not None
            ),
        },

        "warnings": deepcopy(
            known_result.get("warnings", [])
        ),

        "unit": SOLVER_UNIT,
    }

    # Execution definitely has not started during
    # request validation or model construction.

    if failed_stage in {
        "request_validation",
        "model_construction",
    }:
        response["solver"]["executed"] = False

        response["solver"]["solution_available"] = False

    # Expose internal details only when explicitly
    # enabled for local development.

    if include_error_details and error is not None:

        response["error"]["exception_type"] = (
            type(error).__name__
        )

        response["error"]["details"] = str(error)

    return response
def safely_solve_connectivity_geometry(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
    include_detailed_verification=False,
    include_error_details=False,
):
    """
    Safely build, execute, verify and serialize
    a connectivity geometry model.

    Returns a JSON-compatible response for
    both successful and unsuccessful outcomes.
    """

    # ========================================================
    # 1. REQUEST VALIDATION
    # ========================================================

    try:

        normalized_config = (
            validate_safe_connectivity_request(
                raw_spec,
                config=config,
                include_detailed_verification=(
                    include_detailed_verification
                ),
                include_error_details=(
                    include_error_details
                ),
            )
        )

    except (ValueError, TypeError) as error:

        return build_safe_connectivity_error_response(
            status="INVALID_REQUEST",

            failed_stage="request_validation",

            error=error,

            include_error_details=(
                include_error_details is True
            ),
        )

    except Exception as error:

        CONNECTIVITY_LOGGER.exception(
            "Unexpected connectivity request validation error"
        )

        return build_safe_connectivity_error_response(
            status="INTERNAL_ERROR",

            failed_stage="request_validation",

            error=error,

            include_error_details=(
                include_error_details is True
            ),
        )

    # ========================================================
    # 2. MODEL CONSTRUCTION
    # ========================================================

    try:

        context = build_connectivity_geometry_model(
            raw_spec,

            config=normalized_config,

            geometry_priors=geometry_priors,

            physical_priors=physical_priors,
        )

    except ValueError as error:

        return build_safe_connectivity_error_response(
            status="MODEL_BUILD_REJECTED",

            failed_stage="model_construction",

            error=error,

            include_error_details=include_error_details,
        )

    except Exception as error:

        CONNECTIVITY_LOGGER.exception(
            "Unexpected connectivity model construction error"
        )

        return build_safe_connectivity_error_response(
            status="INTERNAL_ERROR",

            failed_stage="model_construction",

            error=error,

            include_error_details=include_error_details,
        )

    # ========================================================
    # 3. SOLVER EXECUTION
    # ========================================================

    try:

        execution = execute_connectivity_solver(
            context
        )

    except Exception as error:

        CONNECTIVITY_LOGGER.exception(
            "Connectivity solver execution error"
        )

        return build_safe_connectivity_error_response(
            status="EXECUTION_ERROR",

            failed_stage="solver_execution",

            error=error,

            include_error_details=include_error_details,
        )

    # ========================================================
    # 4. STRUCTURED RESULT GENERATION
    # ========================================================

    try:

        complete_execution = {
            "context": context,

            "solver": execution["solver"],

            "result": execution["result"],
        }

        response = build_connectivity_structured_result(
            complete_execution,

            include_detailed_verification=(
                include_detailed_verification
            ),
        )

        return response

    except Exception as error:

        CONNECTIVITY_LOGGER.exception(
            "Connectivity result serialization error"
        )

        return build_safe_connectivity_error_response(
            status="SERIALIZATION_ERROR",

            failed_stage="structured_result_generation",

            error=error,

            execution_result=(
                execution.get("result")
                if isinstance(execution, dict)
                else None
            ),

            include_error_details=include_error_details,
        )


# ============================================================
# ADVANCED SPATIAL RELATIONSHIP FOUNDATIONS
# Stage 4 - Milestone 7 - Step 7.1.1
# ============================================================

ADVANCED_SPATIAL_VERSION = "1.0"

ADVANCED_RELATIONSHIP_TYPES = {
    "near",
    "far_from",
    "between",
    "ordered_sequence",
}

ADVANCED_RELATIONSHIP_CATEGORIES = (
    "proximity",
    "intermediate_placement",
    "ordered_placement",
)

ADVANCED_RELATIONSHIP_TYPE_MAPPING = {
    "near": "proximity",
    "far_from": "proximity",
    "between": "intermediate_placement",
    "ordered_sequence": "ordered_placement",
}


# ============================================================
# DISTANCE CONFIGURATION
# ============================================================

ADVANCED_DISTANCE_METRIC = "manhattan_boundary"

ADVANCED_DISTANCE_UNIT = "inch"

DEFAULT_NEAR_DISTANCE_FT = 5.0

DEFAULT_FAR_DISTANCE_FT = 10.0

DEFAULT_NEAR_DISTANCE_INCHES = 60

DEFAULT_FAR_DISTANCE_INCHES = 120


# ============================================================
# BETWEEN RELATIONSHIP CONFIGURATION
# ============================================================

SUPPORTED_BETWEEN_AXES = {
    "horizontal",
    "vertical",
    "either",
}

DEFAULT_BETWEEN_AXIS = "either"

BETWEEN_PLACEMENT_MODE = "boundary_ordering"

MIN_BETWEEN_PROJECTION_OVERLAP_INCHES = 1


# ============================================================
# ORDERED SEQUENCE CONFIGURATION
# ============================================================

SUPPORTED_SEQUENCE_DIRECTIONS = {
    "left_to_right",
    "right_to_left",
    "front_to_rear",
    "rear_to_front",
}

SEQUENCE_DIRECTION_MAPPING = {

    "left_to_right": {
        "axis": "horizontal",
        "relationship": "left_of",
    },

    "right_to_left": {
        "axis": "horizontal",
        "relationship": "right_of",
    },

    "front_to_rear": {
        "axis": "vertical",
        "relationship": "in_front_of",
    },

    "rear_to_front": {
        "axis": "vertical",
        "relationship": "behind",
    },
}

MIN_SEQUENCE_ROOM_COUNT = 2


# ============================================================
# REGIONAL SEQUENCE CONFIGURATION
# ============================================================

SUPPORTED_SEQUENCE_LOCATIONS = {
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


# ============================================================
# CLASSIFY ADVANCED RELATIONSHIP
# ============================================================

def classify_advanced_relationship(relationship_type):
    """
    Classify a supported advanced relationship.

    Returns:
        proximity
        intermediate_placement
        ordered_placement
    """

    if not isinstance(relationship_type, str):

        raise ValueError(
            "Relationship type must be a string."
        )

    if relationship_type not in ADVANCED_RELATIONSHIP_TYPES:

        raise ValueError(
            f"Unsupported advanced relationship: "
            f"{relationship_type}"
        )

    return ADVANCED_RELATIONSHIP_TYPE_MAPPING[
        relationship_type
    ]


# ============================================================
# CHECK WHETHER RELATIONSHIP IS ADVANCED
# ============================================================

def is_advanced_relationship(relationship_type):
    """
    Return True only for supported advanced relationship types.
    """

    return (
        isinstance(relationship_type, str)

        and relationship_type
        in ADVANCED_RELATIONSHIP_TYPES
    )


# ============================================================
# GET SEQUENCE DIRECTION INFORMATION
# ============================================================

def get_sequence_direction_information(direction):
    """
    Return the axis and equivalent binary directional
    relationship for an ordered sequence.
    """

    if not isinstance(direction, str):

        raise ValueError(
            "Sequence direction must be a string."
        )

    if direction not in SUPPORTED_SEQUENCE_DIRECTIONS:

        raise ValueError(
            f"Unsupported sequence direction: {direction}"
        )

    return deepcopy(
        SEQUENCE_DIRECTION_MAPPING[direction]
    )


# ============================================================
# GET DEFAULT PROXIMITY DISTANCE
# ============================================================

def get_default_proximity_distance(relationship_type):
    """
    Return the default proximity threshold in solver units.
    """

    category = classify_advanced_relationship(
        relationship_type
    )

    if category != "proximity":

        raise ValueError(
            f"{relationship_type} does not use "
            "a proximity distance."
        )

    if relationship_type == "near":

        return DEFAULT_NEAR_DISTANCE_INCHES

    return DEFAULT_FAR_DISTANCE_INCHES


# ============================================================
# ADVANCED SPATIAL FOUNDATION SUMMARY
# ============================================================

def get_advanced_spatial_foundation_summary():
    """
    Return the configuration of advanced spatial relationships.

    This function does not create mathematical constraints.
    """

    return {

        "version": ADVANCED_SPATIAL_VERSION,

        "supported_relationship_types": sorted(
            ADVANCED_RELATIONSHIP_TYPES
        ),

        "relationship_categories": list(
            ADVANCED_RELATIONSHIP_CATEGORIES
        ),

        "relationship_type_mapping": deepcopy(
            ADVANCED_RELATIONSHIP_TYPE_MAPPING
        ),

        "distance_metric": ADVANCED_DISTANCE_METRIC,

        "distance_unit": ADVANCED_DISTANCE_UNIT,

        "default_near_distance_ft":
            DEFAULT_NEAR_DISTANCE_FT,

        "default_near_distance_inches":
            DEFAULT_NEAR_DISTANCE_INCHES,

        "default_far_distance_ft":
            DEFAULT_FAR_DISTANCE_FT,

        "default_far_distance_inches":
            DEFAULT_FAR_DISTANCE_INCHES,

        "supported_between_axes": sorted(
            SUPPORTED_BETWEEN_AXES
        ),

        "default_between_axis":
            DEFAULT_BETWEEN_AXIS,

        "between_placement_mode":
            BETWEEN_PLACEMENT_MODE,

        "minimum_between_projection_overlap_inches":
            MIN_BETWEEN_PROJECTION_OVERLAP_INCHES,

        "supported_sequence_directions": sorted(
            SUPPORTED_SEQUENCE_DIRECTIONS
        ),

        "sequence_direction_mapping": deepcopy(
            SEQUENCE_DIRECTION_MAPPING
        ),

        "minimum_sequence_room_count":
            MIN_SEQUENCE_ROOM_COUNT,

        "supported_sequence_locations": sorted(
            SUPPORTED_SEQUENCE_LOCATIONS
        ),

        "mathematical_constraints_implemented": False,

        "soft_optimization_implemented": False,
    }


# ============================================================
# ADVANCED RELATIONSHIP VALIDATION AND NORMALIZATION
# Stage 4 - Milestone 7 - Step 7.1.2
# ============================================================

ADVANCED_RELATIONSHIP_VALIDATION_VERSION = "1.0"

ADVANCED_SUPPORTED_PRIORITIES = {
    "hard",
    "soft",
}

ADVANCED_DEFAULT_SOFT_WEIGHT = 5

ADVANCED_MIN_SOFT_WEIGHT = 1

ADVANCED_MAX_SOFT_WEIGHT = 10


# ============================================================
# 1. VALIDATE AVAILABLE ROOM IDENTITIES
# ============================================================

def validate_advanced_room_ids(room_ids):
    """
    Validate the collection of available room identities.
    """

    if not isinstance(
        room_ids,
        (list, tuple, set, frozenset),
    ):

        raise ValueError(
            "Room IDs must be a collection."
        )

    if not room_ids:

        raise ValueError(
            "At least one room ID is required."
        )

    for room_id in room_ids:

        if (
            not isinstance(room_id, str)
            or not room_id.strip()
        ):

            raise ValueError(
                "Every room ID must be a nonempty string."
            )

    if len(room_ids) != len(set(room_ids)):

        raise ValueError(
            "Available room IDs contain duplicates."
        )

    return set(room_ids)


# ============================================================
# 2. VALIDATE INDIVIDUAL ROOM REFERENCE
# ============================================================

def validate_advanced_room_reference(
    room_id,
    available_room_ids,
    field_name="room",
):

    if (
        not isinstance(room_id, str)
        or not room_id.strip()
    ):

        raise ValueError(
            f"{field_name} must be a nonempty room ID."
        )

    if room_id not in available_room_ids:

        raise ValueError(
            f"Unknown room in {field_name}: {room_id}"
        )

    return room_id


# ============================================================
# 3. VALIDATE RELATIONSHIP PRIORITY
# ============================================================

def normalize_advanced_relationship_priority(record):

    priority = record.get("priority")

    if (
        not isinstance(priority, str)
        or priority not in ADVANCED_SUPPORTED_PRIORITIES
    ):

        raise ValueError(
            "Advanced relationship priority "
            "must be hard or soft."
        )

    result = {
        "priority": priority,
    }

    if priority == "hard":

    # Existing solver preparation may represent
    # an unused hard relationship weight as None.

        if record.get("weight") is not None:

            raise ValueError(
                "Hard relationships must not "
                "contain a non-null weight."
            )

        return result

    weight = record.get(
        "weight",
        ADVANCED_DEFAULT_SOFT_WEIGHT,
    )

    if (
        isinstance(weight, bool)
        or not isinstance(weight, int)
        or not (
            ADVANCED_MIN_SOFT_WEIGHT
            <= weight
            <= ADVANCED_MAX_SOFT_WEIGHT
        )
    ):

        raise ValueError(
            "Soft relationship weight must "
            "be an integer from 1 to 10."
        )

    result["weight"] = weight

    return result


# ============================================================
# 4. VALIDATE PROXIMITY DISTANCE
# ============================================================

def normalize_advanced_proximity_distance(record):
    """
    Consume a solver-prepared distance in integer inches.

    Do not convert the distance from feet a second time.
    """

    relationship_type = record.get("type")

    if relationship_type not in {"near", "far_from"}:

        raise ValueError(
            "Distance normalization requires "
            "near or far_from."
        )

    if "distance" in record:

        distance = record["distance"]

        if (
            isinstance(distance, bool)
            or not isinstance(distance, int)
            or distance < 0
        ):

            raise ValueError(
                "Prepared distance must be a "
                "nonnegative integer."
            )

        if record.get("distance_unit") != "inch":

            raise ValueError(
                "Prepared distance must use inches."
            )

        distance_source = "explicit"

    else:

        # Reject incomplete distance preparation rather
        # than silently replacing an explicit requirement.

        if (
            "distance_ft" in record
            or "distance_unit" in record
        ):

            raise ValueError(
                "Explicit distance has not been "
                "fully prepared in solver units."
            )

        distance = get_default_proximity_distance(
            relationship_type
        )

        distance_source = "default"

    return {

        "distance": distance,

        "distance_unit": ADVANCED_DISTANCE_UNIT,

        "distance_metric": ADVANCED_DISTANCE_METRIC,

        "distance_operator": (
            "<=" if relationship_type == "near" else ">="
        ),

        "distance_source": distance_source,
    }


# ============================================================
# 5. NORMALIZE PROXIMITY RELATIONSHIP
# ============================================================

def normalize_advanced_proximity_relationship(
    record,
    available_room_ids,
):

    source = validate_advanced_room_reference(

        record.get("source"),

        available_room_ids,

        "source",
    )

    target = validate_advanced_room_reference(

        record.get("target"),

        available_room_ids,

        "target",
    )

    if source == target:

        raise ValueError(
            "Proximity source and target "
            "must be different rooms."
        )

    result = {

        "source": source,

        "target": target,
    }

    result.update(
        normalize_advanced_proximity_distance(record)
    )

    return result


# ============================================================
# 6. NORMALIZE BETWEEN RELATIONSHIP
# ============================================================

def normalize_advanced_between_relationship(
    record,
    available_room_ids,
):

    source = validate_advanced_room_reference(

        record.get("source"),

        available_room_ids,

        "source",
    )

    targets = record.get("targets")

    if (
        not isinstance(targets, list)
        or len(targets) != 2
    ):

        raise ValueError(
            "Between requires exactly two target rooms."
        )

    normalized_targets = [

        validate_advanced_room_reference(

            target,

            available_room_ids,

            "between target",
        )

        for target in targets
    ]

    if len(set([source] + normalized_targets)) != 3:

        raise ValueError(
            "Between requires three distinct rooms."
        )

    axis = record.get(
        "axis",
        DEFAULT_BETWEEN_AXIS,
    )

    if (
        not isinstance(axis, str)
        or axis not in SUPPORTED_BETWEEN_AXES
    ):

        raise ValueError(
            f"Unsupported between axis: {axis}"
        )

    return {

        "source": source,

        "targets": normalized_targets,

        "axis": axis,

        "placement_mode": BETWEEN_PLACEMENT_MODE,

        "minimum_projection_overlap":
            MIN_BETWEEN_PROJECTION_OVERLAP_INCHES,

        "projection_overlap_unit": SOLVER_UNIT,
    }


# ============================================================
# 7. NORMALIZE ORDERED SEQUENCE
# ============================================================

def normalize_advanced_sequence_relationship(
    record,
    available_room_ids,
):

    rooms = record.get("rooms")

    if (
        not isinstance(rooms, list)
        or len(rooms) < MIN_SEQUENCE_ROOM_COUNT
    ):

        raise ValueError(
            "Ordered sequence requires "
            "at least two rooms."
        )

    normalized_rooms = [

        validate_advanced_room_reference(

            room_id,

            available_room_ids,

            "sequence room",
        )

        for room_id in rooms
    ]

    if len(normalized_rooms) != len(set(normalized_rooms)):

        raise ValueError(
            "Ordered sequence contains duplicate rooms."
        )

    direction = record.get("direction")

    direction_info = (
        get_sequence_direction_information(direction)
    )

    location = record.get("location")

    if location is not None:

        if (
            not isinstance(location, str)
            or location not in SUPPORTED_SEQUENCE_LOCATIONS
        ):

            raise ValueError(
                f"Unsupported sequence location: {location}"
            )

    adjacent_pairs = [

        {
            "source": first,
            "target": second,
            "relationship": direction_info["relationship"],
        }

        for first, second in zip(

            normalized_rooms,

            normalized_rooms[1:],
        )
    ]

    result = {

        "rooms": normalized_rooms,

        "direction": direction,

        "axis": direction_info["axis"],

        "binary_relationship":
            direction_info["relationship"],

        "room_count": len(normalized_rooms),

        "ordered_pairs": adjacent_pairs,

        "pair_count": len(adjacent_pairs),

        "requires_regional_placement":
            location is not None,
    }

    if location is not None:

        result["location"] = location

    return result


# ============================================================
# 8. COMPLETE INDIVIDUAL RELATIONSHIP PREPARATION
# ============================================================

def prepare_advanced_relationship(
    record,
    room_ids,
):
    """
    Validate and enrich one solver-prepared advanced
    relationship without modifying the original record.
    """

    if not isinstance(record, dict):

        raise ValueError(
            "Advanced relationship must be a dictionary."
        )

    available_room_ids = validate_advanced_room_ids(
        room_ids
    )

    relationship_type = record.get("type")

    category = classify_advanced_relationship(
        relationship_type
    )

    priority_information = (
        normalize_advanced_relationship_priority(record)
    )

    if category == "proximity":

        normalized_information = (
            normalize_advanced_proximity_relationship(

                record,

                available_room_ids,
            )
        )

    elif category == "intermediate_placement":

        normalized_information = (
            normalize_advanced_between_relationship(

                record,

                available_room_ids,
            )
        )

    else:

        normalized_information = (
            normalize_advanced_sequence_relationship(

                record,

                available_room_ids,
            )
        )

    result = deepcopy(record)

    result.update(priority_information)

    result.update(normalized_information)

    # Remove unused weight placeholders from
    # normalized hard relationships.

    if result["priority"] == "hard":

        result.pop("weight", None)

    result["category"] = category

    result["advanced_relationship_version"] = (
        ADVANCED_RELATIONSHIP_VALIDATION_VERSION
    )

    return result

# ============================================================
# ADVANCED RELATIONSHIP PREPARATION AND CONTEXT INITIALIZATION
# Stage 4 - Milestone 7 - Step 7.1.3
# ============================================================

ADVANCED_PREPARATION_VERSION = "1.0"

ADVANCED_RELATIONSHIP_PRIORITIES = (
    "hard",
    "soft",
)


# ============================================================
# 1. VALIDATE ADVANCED PREPARATION PREREQUISITES
# ============================================================

def validate_advanced_preparation_prerequisites(context):
    """
    Ensure that the existing connectivity geometry model
    is initialized before preparing advanced relationships.
    """

    if not isinstance(context, dict):

        raise ValueError(
            "Solver context must be a dictionary."
        )

    required_keys = (

        "model",

        "plot",

        "room_ids",

        "room_lookup",

        "room_variables",

        "prepared_inputs",

        "connectivity_model",

        "connectivity_information",
    )

    for key in required_keys:

        if key not in context:

            raise ValueError(
                f"Missing advanced preparation prerequisite: {key}"
            )

    connectivity_model = context["connectivity_model"]

    if (
        not isinstance(connectivity_model, dict)
        or connectivity_model.get("initialized") is not True
        or connectivity_model.get("build_completed") is not True
    ):

        raise ValueError(
            "Connectivity geometry model must be completed."
        )

    validate_completed_connectivity_model(context)

    available_room_ids = validate_advanced_room_ids(
        context["room_ids"]
    )

    prepared_inputs = context["prepared_inputs"]

    if not isinstance(prepared_inputs, dict):

        raise ValueError(
            "Prepared inputs must be a dictionary."
        )

    relationships = prepared_inputs.get("relationships")

    if not isinstance(relationships, dict):

        raise ValueError(
            "Prepared relationships must be a dictionary."
        )

    for priority in ADVANCED_RELATIONSHIP_PRIORITIES:

        records = relationships.get(priority)

        if not isinstance(records, list):

            raise ValueError(
                f"Prepared {priority} relationships "
                "must be a list."
            )

        for record in records:

            if not isinstance(record, dict):

                raise ValueError(
                    "Every prepared relationship "
                    "must be a dictionary."
                )

            if record.get("priority") != priority:

                raise ValueError(
                    "Relationship priority does not "
                    "match its prepared group."
                )

            relationship_type = record.get("type")

            if (
                not isinstance(relationship_type, str)
                or not relationship_type.strip()
            ):

                raise ValueError(
                    "Prepared relationship type "
                    "must be a nonempty string."
                )

    return available_room_ids


# ============================================================
# 2. CREATE EMPTY ADVANCED RELATIONSHIP GROUPS
# ============================================================

def create_empty_advanced_relationship_groups():
    """
    Create independent hard and soft relationship groups.
    """

    return {

        priority: {

            category: []

            for category
            in ADVANCED_RELATIONSHIP_CATEGORIES
        }

        for priority
        in ADVANCED_RELATIONSHIP_PRIORITIES
    }


# ============================================================
# 3. PREPARE ALL ADVANCED RELATIONSHIPS
# ============================================================

def prepare_advanced_relationships(context):
    """
    Collect and normalize every advanced relationship.

    This function does not modify the context or create
    CP-SAT variables or mathematical constraints.
    """

    available_room_ids = (
        validate_advanced_preparation_prerequisites(
            context
        )
    )

    prepared_relationships = (
        context["prepared_inputs"]["relationships"]
    )

    groups = create_empty_advanced_relationship_groups()

    non_advanced = {

        "hard": [],

        "soft": [],
    }

    for priority in ADVANCED_RELATIONSHIP_PRIORITIES:

        for record in prepared_relationships[priority]:

            relationship_type = record["type"]

            if not is_advanced_relationship(
                relationship_type
            ):

                non_advanced[priority].append(
                    deepcopy(record)
                )

                continue

            normalized = prepare_advanced_relationship(

                record,

                available_room_ids,
            )

            category = normalized["category"]

            groups[priority][category].append(
                normalized
            )

    return {

        "version": ADVANCED_PREPARATION_VERSION,

        "hard": groups["hard"],

        "soft": groups["soft"],

        "non_advanced": non_advanced,

        "distance_metric": ADVANCED_DISTANCE_METRIC,

        "unit": SOLVER_UNIT,

        "mathematical_constraints_implemented": False,

        "soft_optimization_implemented": False,
    }


# ============================================================
# 4. COLLECT ADVANCED RELATIONSHIPS
# ============================================================

def collect_advanced_relationship_records(
    information,
    priority=None,
):
    """
    Return a flat list of prepared advanced relationships.

    priority=None returns both hard and soft relationships.
    """

    if priority is None:

        priorities = ADVANCED_RELATIONSHIP_PRIORITIES

    elif (
        isinstance(priority, str)
        and priority in ADVANCED_RELATIONSHIP_PRIORITIES
    ):

        priorities = (priority,)

    else:

        raise ValueError(
            "Priority must be hard, soft or None."
        )

    records = []

    for current_priority in priorities:

        for category in ADVANCED_RELATIONSHIP_CATEGORIES:

            records.extend(

                deepcopy(

                    information[current_priority][category]
                )
            )

    return records


# ============================================================
# 5. CALCULATE ADVANCED RELATIONSHIP STATISTICS
# ============================================================

def summarize_advanced_relationship_information(
    information,
):
    """
    Calculate preparation statistics without solving
    the geometry model.
    """

    hard_records = collect_advanced_relationship_records(

        information,

        priority="hard",
    )

    soft_records = collect_advanced_relationship_records(

        information,

        priority="soft",
    )

    all_records = hard_records + soft_records

    hard_counts = {

        category: len(information["hard"][category])

        for category
        in ADVANCED_RELATIONSHIP_CATEGORIES
    }

    soft_counts = {

        category: len(information["soft"][category])

        for category
        in ADVANCED_RELATIONSHIP_CATEGORIES
    }

    relationship_type_counts = {

        relationship_type: sum(

            record["type"] == relationship_type

            for record in all_records
        )

        for relationship_type
        in sorted(ADVANCED_RELATIONSHIP_TYPES)
    }

    hard_sequences = [

        record for record in hard_records

        if record["type"] == "ordered_sequence"
    ]

    soft_sequences = [

        record for record in soft_records

        if record["type"] == "ordered_sequence"
    ]

    proximity_records = [

        record for record in all_records

        if record["category"] == "proximity"
    ]

    return {

        "version": ADVANCED_PREPARATION_VERSION,

        "hard_counts": hard_counts,

        "soft_counts": soft_counts,

        "relationship_type_counts":
            relationship_type_counts,

        "total_hard_advanced": len(hard_records),

        "total_soft_advanced": len(soft_records),

        "total_advanced_relationships": len(all_records),

        "total_non_advanced_hard":
            len(information["non_advanced"]["hard"]),

        "total_non_advanced_soft":
            len(information["non_advanced"]["soft"]),

        "total_soft_weight": sum(

            record["weight"]

            for record in soft_records
        ),

        "explicit_proximity_distances": sum(

            record["distance_source"] == "explicit"

            for record in proximity_records
        ),

        "default_proximity_distances": sum(

            record["distance_source"] == "default"

            for record in proximity_records
        ),

        "hard_ordered_pairs": sum(

            record["pair_count"]

            for record in hard_sequences
        ),

        "soft_ordered_pairs": sum(

            record["pair_count"]

            for record in soft_sequences
        ),

        "hard_regional_sequences": sum(

            record["requires_regional_placement"]

            for record in hard_sequences
        ),

        "soft_regional_sequences": sum(

            record["requires_regional_placement"]

            for record in soft_sequences
        ),

        "distance_metric": information["distance_metric"],

        "unit": information["unit"],

        "mathematical_constraints_implemented":
            information["mathematical_constraints_implemented"],

        "soft_optimization_implemented":
            information["soft_optimization_implemented"],
    }


# ============================================================
# 6. INITIALIZE ADVANCED RELATIONSHIP INFORMATION
# ============================================================

def initialize_advanced_relationship_information(context):
    """
    Initialize advanced relationship information once.

    No mathematical constraints are added in this step.
    """

    if not isinstance(context, dict):

        raise ValueError(
            "Solver context must be a dictionary."
        )

    if "advanced_relationship_information" in context:

        raise ValueError(
            "Advanced relationship information "
            "has already been initialized."
        )

    information = prepare_advanced_relationships(
        context
    )

    context["advanced_relationship_information"] = (
        information
    )

    return information


# ============================================================
# 7. GET ADVANCED RELATIONSHIP SUMMARY
# ============================================================

def get_advanced_relationship_summary(context):
    """
    Return the current advanced preparation summary.
    """

    if "advanced_relationship_information" not in context:

        raise ValueError(
            "Advanced relationship information "
            "has not been initialized."
        )

    information = context[
        "advanced_relationship_information"
    ]

    summary = (
        summarize_advanced_relationship_information(
            information
        )
    )

    summary["initialized"] = True

    return summary

# ============================================================
# ADVANCED SPATIAL CONSTRAINTS
# Stage 4 - Milestone 7 - Step 7.2.1
# Independent Rectangle Distance Geometry
# ============================================================


# ============================================================
# 1. RECTANGLE DISTANCE INPUT VALIDATION
# ============================================================

def normalize_distance_rectangle(rectangle):

    """
    Validate a rectangle and independently calculate
    its ending coordinates.

    All geometry values must be integer inches.
    """

    if not isinstance(rectangle, dict):
        raise ValueError(
            "Rectangle must be a dictionary."
        )

    required_keys = (
        "x",
        "y",
        "width",
        "length",
    )

    for key in required_keys:

        if key not in rectangle:
            raise ValueError(
                f"Missing rectangle geometry: {key}"
            )

        value = rectangle[key]

        if (
            not isinstance(value, int)
            or isinstance(value, bool)
        ):
            raise ValueError(
                f"{key} must be an integer."
            )

    x = rectangle["x"]
    y = rectangle["y"]

    width = rectangle["width"]
    length = rectangle["length"]

    if x < 0 or y < 0:
        raise ValueError(
            "Rectangle positions must be non-negative."
        )

    if width <= 0 or length <= 0:
        raise ValueError(
            "Rectangle dimensions must be positive."
        )

    if rectangle.get("unit", "inch") != "inch":
        raise ValueError(
            "Rectangle geometry must use inches."
        )

    return {
        "room_id": rectangle.get("room_id"),
        "x": x,
        "y": y,
        "width": width,
        "length": length,
        "x_end": x + width,
        "y_end": y + length,
        "unit": "inch",
    }


# ============================================================
# 2. ONE-DIMENSIONAL INTERVAL GAP
# ============================================================

def calculate_interval_gap(
    start_a,
    end_a,
    start_b,
    end_b,
):

    """
    Calculate the minimum separation between
    two one-dimensional intervals.

    Touching or overlapping intervals have zero gap.
    """

    values = (
        start_a,
        end_a,
        start_b,
        end_b,
    )

    for value in values:

        if (
            not isinstance(value, int)
            or isinstance(value, bool)
        ):
            raise ValueError(
                "Interval coordinates must be integers."
            )

    if end_a < start_a:
        raise ValueError(
            "Invalid first interval."
        )

    if end_b < start_b:
        raise ValueError(
            "Invalid second interval."
        )

    return max(
        0,
        start_a - end_b,
        start_b - end_a,
    )


# ============================================================
# 3. MANHATTAN RECTANGLE BOUNDARY DISTANCE
# ============================================================

def calculate_manhattan_boundary_distance(
    rectangle_a,
    rectangle_b,
):

    """
    Independently calculate the minimum Manhattan
    separation between two rectangular spaces.

    This function does not depend on CP-SAT.
    """

    a = normalize_distance_rectangle(
        rectangle_a
    )

    b = normalize_distance_rectangle(
        rectangle_b
    )

    horizontal_gap = calculate_interval_gap(
        a["x"],
        a["x_end"],
        b["x"],
        b["x_end"],
    )

    vertical_gap = calculate_interval_gap(
        a["y"],
        a["y_end"],
        b["y"],
        b["y_end"],
    )

    distance = (
        horizontal_gap + vertical_gap
    )

    horizontal_overlap = max(
        0,
        min(a["x_end"], b["x_end"])
        - max(a["x"], b["x"]),
    )

    vertical_overlap = max(
        0,
        min(a["y_end"], b["y_end"])
        - max(a["y"], b["y"]),
    )

    overlap_area = (
        horizontal_overlap
        * vertical_overlap
    )

    has_interior_overlap = (
        overlap_area > 0
    )

    return {
        "source_room_id": a["room_id"],
        "target_room_id": b["room_id"],

        "distance_metric":
            "manhattan_boundary",

        "horizontal_gap":
            horizontal_gap,

        "vertical_gap":
            vertical_gap,

        "distance":
            distance,

        "horizontal_gap_ft":
            horizontal_gap / 12.0,

        "vertical_gap_ft":
            vertical_gap / 12.0,

        "distance_ft":
            distance / 12.0,

        "horizontal_overlap":
            horizontal_overlap,

        "vertical_overlap":
            vertical_overlap,

        "overlap_area":
            overlap_area,

        "has_interior_overlap":
            has_interior_overlap,

        "has_zero_distance":
            distance == 0,

        "unit":
            "inch",

        "area_unit":
            "square_inch",
    }


# ============================================================
# 4. INDEPENDENT PROXIMITY REQUIREMENT EVALUATION
# ============================================================

def evaluate_proximity_distance_requirement(
    rectangle_a,
    rectangle_b,
    relationship_type,
    distance_threshold,
):

    """
    Evaluate a near or far_from requirement
    using independently calculated geometry.

    Interior overlap is reported as invalid geometry,
    even if the numerical distance threshold is met.
    """

    if relationship_type not in (
        "near",
        "far_from",
    ):
        raise ValueError(
            "Unsupported proximity relationship."
        )

    if (
        not isinstance(distance_threshold, int)
        or isinstance(distance_threshold, bool)
        or distance_threshold < 0
    ):
        raise ValueError(
            "Distance threshold must be a "
            "non-negative integer."
        )

    geometry = (
        calculate_manhattan_boundary_distance(
            rectangle_a,
            rectangle_b,
        )
    )

    actual_distance = geometry["distance"]

    if relationship_type == "near":

        operator = "<="

        threshold_satisfied = (
            actual_distance <= distance_threshold
        )

        violation_distance = max(
            0,
            actual_distance - distance_threshold,
        )

    else:

        operator = ">="

        threshold_satisfied = (
            actual_distance >= distance_threshold
        )

        violation_distance = max(
            0,
            distance_threshold - actual_distance,
        )

    geometry_valid = (
        not geometry["has_interior_overlap"]
    )

    satisfied = (
        threshold_satisfied
        and geometry_valid
    )

    return {
        "relationship_type":
            relationship_type,

        "source_room_id":
            geometry["source_room_id"],

        "target_room_id":
            geometry["target_room_id"],

        "distance_metric":
            "manhattan_boundary",

        "distance_operator":
            operator,

        "distance_threshold":
            distance_threshold,

        "distance_threshold_ft":
            distance_threshold / 12.0,

        "actual_distance":
            actual_distance,

        "actual_distance_ft":
            actual_distance / 12.0,

        "threshold_satisfied":
            threshold_satisfied,

        "geometry_valid":
            geometry_valid,

        "satisfied":
            satisfied,

        "success":
            satisfied,

        "violation_distance":
            violation_distance,

        "violation_distance_ft":
            violation_distance / 12.0,

        "geometry":
            geometry,

        "unit":
            "inch",
    }

# ============================================================
# ADVANCED SPATIAL CONSTRAINTS
# Stage 4 - Milestone 7 - Step 7.2.2
# CP-SAT Distance Variables and Mathematical Encoding
# ============================================================


# ============================================================
# 1. DISTANCE VARIABLE PREREQUISITES
# ============================================================

def validate_distance_variable_prerequisites(
    context,
):

    """
    Validate the existing solver context before
    creating dynamic room-pair distance variables.
    """

    if not isinstance(context, dict):
        raise ValueError(
            "Solver context must be a dictionary."
        )

    required_keys = (
        "model",
        "plot",
        "room_ids",
        "room_variables",
        "constraint_registry",
    )

    for key in required_keys:

        if key not in context:
            raise ValueError(
                f"Missing distance prerequisite: {key}"
            )

    if not isinstance(
        context["model"],
        cp_model.CpModel,
    ):
        raise ValueError(
            "Invalid CP-SAT model."
        )

    plot = context["plot"]

    if not isinstance(plot, dict):
        raise ValueError(
            "Invalid solver plot."
        )

    for key in ("width", "length"):

        value = plot.get(key)

        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or value <= 0
        ):
            raise ValueError(
                f"Invalid plot dimension: {key}"
            )

    if plot.get("unit", "inch") != "inch":
        raise ValueError(
            "Solver plot must use inches."
        )

    room_ids = context["room_ids"]

    if (
        not isinstance(room_ids, list)
        or not room_ids
    ):
        raise ValueError(
            "Room identities are unavailable."
        )

    if any(
        not isinstance(room_id, str)
        or not room_id.strip()
        for room_id in room_ids
    ):
        raise ValueError(
            "Invalid room identity."
        )

    if len(set(room_ids)) != len(room_ids):
        raise ValueError(
            "Duplicate room identities."
        )

    if not isinstance(
        context["room_variables"], dict
    ):
        raise ValueError(
            "Room geometry variables are unavailable."
        )

    if not isinstance(
        context["constraint_registry"], list
    ):
        raise ValueError(
            "Invalid constraint registry."
        )

    required_geometry = (
        "x",
        "y",
        "width",
        "length",
        "x_end",
        "y_end",
    )

    for room_id in room_ids:

        variables = context[
            "room_variables"
        ].get(room_id)

        if not isinstance(variables, dict):
            raise ValueError(
                f"Missing room variables: {room_id}"
            )

        for key in required_geometry:

            if key not in variables:
                raise ValueError(
                    f"Missing geometry variable: "
                    f"{room_id}/{key}"
                )

            if not isinstance(
                variables[key],
                cp_model.IntVar,
            ):
                raise ValueError(
                    f"Invalid geometry variable: "
                    f"{room_id}/{key}"
                )

    # Distance bounds assume that all rooms
    # are contained within the plot.

    fundamental = context.get(
        "fundamental_model"
    )

    if (
        not isinstance(fundamental, dict)
        or fundamental.get("initialized")
        is not True
    ):
        raise ValueError(
            "Fundamental geometry constraints "
            "must be initialized first."
        )

    return True


# ============================================================
# 2. CANONICAL DISTANCE ROOM PAIR
# ============================================================

def canonicalize_distance_pair(
    source,
    target,
):

    """
    Manhattan distance is symmetric.

    A -> B and B -> A must use the same
    canonical room-pair identity.
    """

    for room_id in (source, target):

        if (
            not isinstance(room_id, str)
            or not room_id.strip()
        ):
            raise ValueError(
                "Room identities must be "
                "non-empty strings."
            )

    if source == target:
        raise ValueError(
            "Distance requires two distinct rooms."
        )

    return tuple(
        sorted((source, target))
    )


# ============================================================
# 3. DISTANCE VARIABLE DOMAINS
# ============================================================

def calculate_distance_variable_domains(
    context,
    source,
    target,
):

    """
    Calculate safe integer domains for horizontal,
    vertical and total Manhattan separation.

    These bounds use the plot dimensions and the
    mandatory minimum room dimensions.
    """

    validate_distance_variable_prerequisites(
        context
    )

    source, target = canonicalize_distance_pair(
        source,
        target,
    )

    room_variables = context["room_variables"]

    if source not in context["room_ids"]:
        raise ValueError(
            f"Unknown source room: {source}"
        )

    if target not in context["room_ids"]:
        raise ValueError(
            f"Unknown target room: {target}"
        )

    a = room_variables[source]
    b = room_variables[target]

    plot_width = context["plot"]["width"]
    plot_length = context["plot"]["length"]

    # Read the lower bounds of the existing
    # CP-SAT dimension variables.

    min_width_a = list(
        a["width"].proto.domain
    )[0]

    min_width_b = list(
        b["width"].proto.domain
    )[0]

    min_length_a = list(
        a["length"].proto.domain
    )[0]

    min_length_b = list(
        b["length"].proto.domain
    )[0]

    maximum_horizontal_gap = max(
        0,
        plot_width
        - min_width_a
        - min_width_b,
    )

    maximum_vertical_gap = max(
        0,
        plot_length
        - min_length_a
        - min_length_b,
    )

    maximum_distance = (
        maximum_horizontal_gap
        + maximum_vertical_gap
    )

    return {
        "horizontal_gap": [
            0,
            maximum_horizontal_gap,
        ],

        "vertical_gap": [
            0,
            maximum_vertical_gap,
        ],

        "distance": [
            0,
            maximum_distance,
        ],
    }


# ============================================================
# 4. CREATE REUSABLE CP-SAT DISTANCE VARIABLES
# ============================================================

def create_room_pair_distance_variables(
    context,
    source,
    target,
):

    """
    Create exact Manhattan boundary distance
    variables for a canonical room pair.

    Repeated or reversed requests reuse the
    existing variables.
    """

    validate_distance_variable_prerequisites(
        context
    )

    pair = canonicalize_distance_pair(
        source,
        target,
    )

    source, target = pair

    if source not in context["room_ids"]:
        raise ValueError(
            f"Unknown room: {source}"
        )

    if target not in context["room_ids"]:
        raise ValueError(
            f"Unknown room: {target}"
        )

    distance_registry = context.setdefault(
        "room_pair_distance_variables",
        {},
    )

    if not isinstance(distance_registry, dict):
        raise ValueError(
            "Invalid room-pair distance registry."
        )

    # Reuse an existing mathematical encoding.

    if pair in distance_registry:
        return distance_registry[pair]

    domains = calculate_distance_variable_domains(
        context,
        source,
        target,
    )

    model = context["model"]

    a = context["room_variables"][source]
    b = context["room_variables"][target]

    distance_id = (
        f"distance_pair_{len(distance_registry) + 1}"
    )

    horizontal_gap = model.new_int_var(
        *domains["horizontal_gap"],
        f"{distance_id}_horizontal_gap",
    )

    vertical_gap = model.new_int_var(
        *domains["vertical_gap"],
        f"{distance_id}_vertical_gap",
    )

    distance = model.new_int_var(
        *domains["distance"],
        f"{distance_id}_distance",
    )

    # --------------------------------------------------------
    # A. EXACT HORIZONTAL GAP
    # --------------------------------------------------------

    model.add_max_equality(
        horizontal_gap,
        [
            0,

            a["x"] - b["x_end"],

            b["x"] - a["x_end"],
        ],
    )

    # --------------------------------------------------------
    # B. EXACT VERTICAL GAP
    # --------------------------------------------------------

    model.add_max_equality(
        vertical_gap,
        [
            0,

            a["y"] - b["y_end"],

            b["y"] - a["y_end"],
        ],
    )

    # --------------------------------------------------------
    # C. EXACT MANHATTAN DISTANCE
    # --------------------------------------------------------

    model.add(
        distance
        == horizontal_gap + vertical_gap
    )

    # --------------------------------------------------------
    # D. STORE THE REUSABLE VARIABLES
    # --------------------------------------------------------

    record = {
        "distance_id": distance_id,

        "source": source,

        "target": target,

        "canonical_pair": pair,

        "horizontal_gap": horizontal_gap,

        "vertical_gap": vertical_gap,

        "distance": distance,

        "domains": domains,

        "distance_metric":
            "manhattan_boundary",

        "unit": "inch",

        "definition_constraints": 3,

        "threshold_constraints_added": False,
    }

    distance_registry[pair] = record

    # --------------------------------------------------------
    # E. REGISTER MATHEMATICAL DEFINITIONS
    # --------------------------------------------------------

    for constraint_type in (
        "horizontal_gap_definition",
        "vertical_gap_definition",
        "manhattan_distance_definition",
    ):

        context["constraint_registry"].append(
            {
                "category":
                    "distance_definition",

                "type":
                    constraint_type,

                "distance_id":
                    distance_id,

                "source":
                    source,

                "target":
                    target,

                "distance_metric":
                    "manhattan_boundary",

                "unit":
                    "inch",
            }
        )

    return record


# ============================================================
# 5. DISTANCE VARIABLE SUMMARY
# ============================================================

def get_room_pair_distance_summary(
    context,
):

    """
    Return JSON-compatible statistics without
    exposing raw CP-SAT variable objects.
    """

    validate_distance_variable_prerequisites(
        context
    )

    registry = context.get(
        "room_pair_distance_variables",
        {},
    )

    if not isinstance(registry, dict):
        raise ValueError(
            "Invalid room-pair distance registry."
        )

    pairs = []

    for record in registry.values():

        pairs.append(
            {
                "distance_id":
                    record["distance_id"],

                "source":
                    record["source"],

                "target":
                    record["target"],

                "domains":
                    deepcopy(record["domains"]),

                "definition_constraints":
                    record["definition_constraints"],

                "distance_metric":
                    record["distance_metric"],

                "unit":
                    record["unit"],
            }
        )

    total_pairs = len(pairs)

    return {
        "version": "1.0",

        "distance_metric":
            "manhattan_boundary",

        "unit":
            "inch",

        "total_unique_pairs":
            total_pairs,

        "total_horizontal_gap_variables":
            total_pairs,

        "total_vertical_gap_variables":
            total_pairs,

        "total_distance_variables":
            total_pairs,

        "total_cp_sat_variables":
            total_pairs * 3,

        "total_definition_constraints":
            sum(
                pair["definition_constraints"]
                for pair in pairs
            ),

        "pair_reuse_enabled":
            True,

        "distance_definitions_implemented":
            True,

        "proximity_thresholds_implemented":
            False,

        "soft_optimization_implemented":
            False,

        "pairs":
            pairs,
    }

# ============================================================
# ADVANCED SPATIAL CONSTRAINTS
# Stage 4 - Milestone 7 - Step 7.2.3
# Independent and Solver Distance Comparison
# ============================================================


DISTANCE_COMPARISON_KEYS = (
    "horizontal_gap",
    "vertical_gap",
    "distance",
)


# ============================================================
# 1. VALIDATE SOLVED DISTANCE CONTEXT
# ============================================================

def validate_solved_distance_context(
    context,
    solver,
):

    validate_distance_variable_prerequisites(
        context
    )

    if not isinstance(
        solver,
        cp_model.CpSolver,
    ):
        raise ValueError(
            "Invalid CP-SAT solver."
        )

    try:

        status = solver.response_proto.status

    except RuntimeError as error:

        raise ValueError(
            "Solver has not been executed."
        ) from error

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE,
    ):
        raise ValueError(
            "Distance extraction requires "
            "a feasible solver solution."
        )

    registry = context.get(
        "room_pair_distance_variables",
        {},
    )

    if not isinstance(registry, dict):
        raise ValueError(
            "Invalid distance variable registry."
        )

    return True


# ============================================================
# 2. EXTRACT SOLVED ROOM RECTANGLE
# ============================================================

def extract_distance_verification_rectangle(
    context,
    solver,
    room_id,
):

    validate_solved_distance_context(
        context,
        solver,
    )

    if room_id not in context["room_ids"]:
        raise ValueError(
            f"Unknown room: {room_id}"
        )

    variables = context[
        "room_variables"
    ][room_id]

    rectangle = {
        "room_id": room_id,

        "x": solver.value(
            variables["x"]
        ),

        "y": solver.value(
            variables["y"]
        ),

        "width": solver.value(
            variables["width"]
        ),

        "length": solver.value(
            variables["length"]
        ),

        "unit": "inch",
    }

    return normalize_distance_rectangle(
        rectangle
    )


# ============================================================
# 3. EXTRACT SOLVED ROOM-PAIR DISTANCE
# ============================================================

def extract_solved_room_pair_distance(
    context,
    solver,
    source,
    target,
):

    validate_solved_distance_context(
        context,
        solver,
    )

    pair = canonicalize_distance_pair(
        source,
        target,
    )

    registry = context.get(
        "room_pair_distance_variables",
        {},
    )

    if pair not in registry:
        raise ValueError(
            f"Distance variables unavailable: {pair}"
        )

    record = registry[pair]

    return {
        "distance_id":
            record["distance_id"],

        "source":
            record["source"],

        "target":
            record["target"],

        "horizontal_gap":
            solver.value(
                record["horizontal_gap"]
            ),

        "vertical_gap":
            solver.value(
                record["vertical_gap"]
            ),

        "distance":
            solver.value(
                record["distance"]
            ),

        "distance_metric":
            "manhattan_boundary",

        "unit":
            "inch",
    }


# ============================================================
# 4. VALIDATE EXTRACTED DISTANCE VALUES
# ============================================================

def validate_extracted_distance_values(
    values,
):

    if not isinstance(values, dict):
        raise ValueError(
            "Distance values must be a dictionary."
        )

    for key in DISTANCE_COMPARISON_KEYS:

        if key not in values:
            raise ValueError(
                f"Missing distance value: {key}"
            )

        value = values[key]

        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or value < 0
        ):
            raise ValueError(
                f"Invalid distance value: {key}"
            )

    if values.get("unit") != "inch":
        raise ValueError(
            "Distance values must use inches."
        )

    if (
        values.get("distance_metric")
        != "manhattan_boundary"
    ):
        raise ValueError(
            "Incorrect distance metric."
        )

    return True


# ============================================================
# 5. INDEPENDENT DISTANCE COMPARISON
# ============================================================

def compare_room_pair_distance_geometry(
    rectangle_a,
    rectangle_b,
    solver_values,
):

    """
    Compare extracted solver values against
    independently calculated rectangle geometry.

    This function can also detect deliberately
    corrupted distance values without CP-SAT.
    """

    validate_extracted_distance_values(
        solver_values
    )

    independent = (
        calculate_manhattan_boundary_distance(
            rectangle_a,
            rectangle_b,
        )
    )

    comparisons = {}

    violations = []

    for key in DISTANCE_COMPARISON_KEYS:

        solver_value = solver_values[key]

        expected_value = independent[key]

        difference = (
            solver_value - expected_value
        )

        matches = (
            difference == 0
        )

        comparisons[key] = {
            "solver_value":
                solver_value,

            "independent_value":
                expected_value,

            "difference":
                difference,

            "absolute_difference":
                abs(difference),

            "matches":
                matches,
        }

        if not matches:

            violations.append(
                {
                    "type":
                        "distance_value_mismatch",

                    "quantity":
                        key,

                    "solver_value":
                        solver_value,

                    "expected_value":
                        expected_value,

                    "difference":
                        difference,
                }
            )

    identity_valid = (
        solver_values["distance"]
        ==
        solver_values["horizontal_gap"]
        + solver_values["vertical_gap"]
    )

    if not identity_valid:

        violations.append(
            {
                "type":
                    "distance_identity_mismatch",

                "message":
                    "Total distance does not equal "
                    "horizontal plus vertical gap.",
            }
        )

    geometry_valid = (
        not independent[
            "has_interior_overlap"
        ]
    )

    if not geometry_valid:

        violations.append(
            {
                "type":
                    "interior_overlap",

                "overlap_area":
                    independent["overlap_area"],

                "area_unit":
                    "square_inch",
            }
        )

    all_values_match = all(
        item["matches"]
        for item in comparisons.values()
    )

    success = (
        all_values_match
        and identity_valid
        and geometry_valid
    )

    return {
        "success":
            success,

        "source_room_id":
            independent["source_room_id"],

        "target_room_id":
            independent["target_room_id"],

        "distance_metric":
            "manhattan_boundary",

        "all_values_match":
            all_values_match,

        "distance_identity_valid":
            identity_valid,

        "geometry_valid":
            geometry_valid,

        "horizontal_gap_matches":
            comparisons[
                "horizontal_gap"
            ]["matches"],

        "vertical_gap_matches":
            comparisons[
                "vertical_gap"
            ]["matches"],

        "distance_matches":
            comparisons[
                "distance"
            ]["matches"],

        "maximum_absolute_difference":
            max(
                item["absolute_difference"]
                for item in comparisons.values()
            ),

        "comparisons":
            comparisons,

        "violation_count":
            len(violations),

        "violations":
            violations,

        "independent_geometry":
            independent,

        "unit":
            "inch",
    }


# ============================================================
# 6. VERIFY ONE SOLVED DISTANCE PAIR
# ============================================================

def verify_solved_room_pair_distance(
    context,
    solver,
    source,
    target,
):

    values = extract_solved_room_pair_distance(
        context,
        solver,
        source,
        target,
    )

    # Use canonical room identities so that
    # reversed requests produce the same report.

    rectangle_a = (
        extract_distance_verification_rectangle(
            context,
            solver,
            values["source"],
        )
    )

    rectangle_b = (
        extract_distance_verification_rectangle(
            context,
            solver,
            values["target"],
        )
    )

    report = compare_room_pair_distance_geometry(
        rectangle_a,
        rectangle_b,
        values,
    )

    report["distance_id"] = (
        values["distance_id"]
    )

    report["solver_values"] = values

    return report


# ============================================================
# 7. SUMMARIZE DISTANCE VERIFICATION REPORTS
# ============================================================

def summarize_distance_verification_reports(
    reports,
):

    if not isinstance(reports, list):
        raise ValueError(
            "Distance reports must be a list."
        )

    for report in reports:

        if (
            not isinstance(report, dict)
            or not isinstance(
                report.get("success"),
                bool,
            )
        ):
            raise ValueError(
                "Invalid distance verification report."
            )

    total_pairs = len(reports)

    verified_pairs = sum(
        report["success"]
        for report in reports
    )

    failed_pairs = (
        total_pairs - verified_pairs
    )

    maximum_difference = max(
        (
            report[
                "maximum_absolute_difference"
            ]
            for report in reports
        ),
        default=0,
    )

    total_violations = sum(
        report["violation_count"]
        for report in reports
    )

    verification_percentage = (
        verified_pairs / total_pairs * 100.0
        if total_pairs
        else None
    )

    return {
        "success":
            failed_pairs == 0,

        "verification_performed":
            total_pairs > 0,

        "total_pairs":
            total_pairs,

        "verified_pairs":
            verified_pairs,

        "failed_pairs":
            failed_pairs,

        "verification_percentage":
            verification_percentage,

        "maximum_absolute_difference":
            maximum_difference,

        "total_violations":
            total_violations,

        "distance_metric":
            "manhattan_boundary",

        "unit":
            "inch",

        "reports":
            deepcopy(reports),
    }


# ============================================================
# 8. VERIFY ALL SOLVED DISTANCE PAIRS
# ============================================================

def verify_all_solved_room_pair_distances(
    context,
    solver,
):

    validate_solved_distance_context(
        context,
        solver,
    )

    registry = context.get(
        "room_pair_distance_variables",
        {},
    )

    reports = []

    for source, target in registry:

        report = verify_solved_room_pair_distance(
            context,
            solver,
            source,
            target,
        )

        reports.append(report)

    summary = (
        summarize_distance_verification_reports(
            reports
        )
    )

    summary["version"] = "1.0"

    summary["solver_status"] = (
        solver.status_name(
            solver.response_proto.status
        )
    )

    summary["all_registered_pairs_checked"] = (
        len(reports) == len(registry)
    )

    summary["proximity_thresholds_verified"] = (
        False
    )

    summary["soft_optimization_implemented"] = (
        False
    )

    return summary

# ============================================================
# ADVANCED SPATIAL CONSTRAINTS
# Stage 4 - Milestone 7 - Step 7.3.1
# Individual Hard Near Constraint Implementation
# ============================================================


NEAR_CONSTRAINT_CATEGORY = "near_relationship"

NEAR_CONSTRAINT_TYPE = "near"

NEAR_DISTANCE_OPERATOR = "<="

NEAR_DEFAULT_DISTANCE_INCHES = 60


# ============================================================
# 1. VALIDATE NEAR CONSTRAINT PREREQUISITES
# ============================================================

def validate_near_constraint_prerequisites(
    context,
):

    """
    Ensure the solver has the required geometry
    and distance variable infrastructure.
    """

    validate_distance_variable_prerequisites(
        context
    )

    registry = context.get(
        "room_pair_distance_variables",
        {},
    )

    if not isinstance(registry, dict):

        raise ValueError(
            "Invalid room-pair distance registry."
        )

    return True


# ============================================================
# 2. VALIDATE PREPARED HARD NEAR RELATIONSHIP
# ============================================================

def validate_hard_near_relationship(
    context,
    relationship,
):

    """
    Validate an already prepared advanced
    spatial relationship.

    Distances must already be converted
    into integer inches.
    """

    validate_near_constraint_prerequisites(
        context
    )

    if not isinstance(relationship, dict):

        raise ValueError(
            "Near relationship must be a dictionary."
        )

    if relationship.get("type") != "near":

        raise ValueError(
            "Expected a near relationship."
        )

    if relationship.get("priority") != "hard":

        raise ValueError(
            "Only hard near relationships "
            "can be enforced at this stage."
        )

    if relationship.get("weight") is not None:

        raise ValueError(
            "Hard near relationships "
            "must not contain a soft weight."
        )

    source = relationship.get("source")

    target = relationship.get("target")

    canonicalize_distance_pair(
        source,
        target,
    )

    if source not in context["room_ids"]:

        raise ValueError(
            f"Unknown source room: {source}"
        )

    if target not in context["room_ids"]:

        raise ValueError(
            f"Unknown target room: {target}"
        )

    distance = relationship.get("distance")

    if (
        not isinstance(distance, int)
        or isinstance(distance, bool)
        or distance < 0
    ):

        raise ValueError(
            "Near distance must be a "
            "non-negative integer."
        )

    if relationship.get("distance_unit") != "inch":

        raise ValueError(
            "Near distance must use inches."
        )

    if (
        relationship.get("distance_metric")
        != "manhattan_boundary"
    ):

        raise ValueError(
            "Unsupported near distance metric."
        )

    if (
        relationship.get("distance_operator")
        != NEAR_DISTANCE_OPERATOR
    ):

        raise ValueError(
            "Near relationship requires "
            "the <= distance operator."
        )

    distance_source = relationship.get(
        "distance_source"
    )

    if distance_source not in (
        "explicit",
        "default",
    ):

        raise ValueError(
            "Invalid near distance source."
        )

    if (
        distance_source == "default"
        and distance
        != NEAR_DEFAULT_DISTANCE_INCHES
    ):

        raise ValueError(
            "Default near distance must be "
            "60 inches."
        )

    return True


# ============================================================
# 3. ADD INDIVIDUAL HARD NEAR CONSTRAINT
# ============================================================

def add_hard_near_constraint(
    context,
    relationship,
):
    if context.get("near_batch_initialized", False):
        raise ValueError(
                "Individual near constraints cannot be "
                "added after batch initialization."
            )

    """
    Enforce the maximum Manhattan boundary
    distance between two rooms.

    Mathematical definition:

        distance(source, target) <= threshold
    """

    validate_hard_near_relationship(
        context,
        relationship,
    )

    source = relationship["source"]

    target = relationship["target"]

    maximum_distance = relationship["distance"]

    model = context["model"]

    # --------------------------------------------------------
    # A. CREATE OR REUSE EXACT DISTANCE VARIABLES
    # --------------------------------------------------------

    distance_record = (
        create_room_pair_distance_variables(
            context,
            source,
            target,
        )
    )

    distance_variable = distance_record[
        "distance"
    ]

    # --------------------------------------------------------
    # B. ADD MANDATORY MAXIMUM DISTANCE
    # --------------------------------------------------------

    model.add(
        distance_variable <= maximum_distance
    )

    # --------------------------------------------------------
    # C. UPDATE DISTANCE VARIABLE METADATA
    # --------------------------------------------------------

    distance_record[
        "threshold_constraints_added"
    ] = True

    # --------------------------------------------------------
    # D. REGISTER THE SEMANTIC REQUIREMENT
    # --------------------------------------------------------

    record = {

        "category":
            NEAR_CONSTRAINT_CATEGORY,

        "type":
            NEAR_CONSTRAINT_TYPE,

        "source":
            source,

        "target":
            target,

        "priority":
            "hard",

        "distance_id":
            distance_record["distance_id"],

        "canonical_pair":
            list(
                distance_record["canonical_pair"]
            ),

        "maximum_distance":
            maximum_distance,

        "maximum_distance_ft":
            maximum_distance / 12.0,

        "distance_operator":
            NEAR_DISTANCE_OPERATOR,

        "distance_metric":
            "manhattan_boundary",

        "distance_source":
            relationship["distance_source"],

        "distance_unit":
            "inch",

        "constraint_added":
            True,

        "mandatory":
            True,

        "requires_shared_boundary":
            False,

        "requires_direct_access":
            False,

        "soft_optimization_implemented":
            False,

        "unit":
            "inch",
    }

    context["constraint_registry"].append(
        record
    )

    return deepcopy(record)


# ============================================================
# 4. EXTRACT INDIVIDUAL NEAR CONSTRAINT RECORDS
# ============================================================

def get_applied_hard_near_constraints(
    context,
):

    """
    Retrieve all currently registered hard
    near constraint records.
    """

    validate_near_constraint_prerequisites(
        context
    )

    records = [

        deepcopy(record)

        for record in context[
            "constraint_registry"
        ]

        if record.get("category")
        == NEAR_CONSTRAINT_CATEGORY
    ]

    return records


# ============================================================
# 5. HARD NEAR CONSTRAINT SUMMARY
# ============================================================

def get_hard_near_constraint_summary(
    context,
):

    """
    Return JSON-compatible statistics about
    currently applied hard near constraints.
    """

    records = (
        get_applied_hard_near_constraints(
            context
        )
    )

    unique_pairs = {

        tuple(record["canonical_pair"])

        for record in records
    }

    explicit_constraints = sum(

        record["distance_source"] == "explicit"

        for record in records
    )

    default_constraints = sum(

        record["distance_source"] == "default"

        for record in records
    )

    zero_distance_constraints = sum(

        record["maximum_distance"] == 0

        for record in records
    )

    return {

        "version":
            "1.0",

        "total_hard_near_constraints":
            len(records),

        "total_unique_near_pairs":
            len(unique_pairs),

        "explicit_distance_constraints":
            explicit_constraints,

        "default_distance_constraints":
            default_constraints,

        "zero_distance_constraints":
            zero_distance_constraints,

        "default_near_distance_inches":
            NEAR_DEFAULT_DISTANCE_INCHES,

        "default_near_distance_ft":
            NEAR_DEFAULT_DISTANCE_INCHES / 12.0,

        "distance_operator":
            NEAR_DISTANCE_OPERATOR,

        "distance_metric":
            "manhattan_boundary",

        "unit":
            "inch",

        "individual_near_enforcement_implemented":
            True,

        "batch_near_enforcement_implemented":
            False,

        "independent_near_verification_implemented":
            False,

        "soft_optimization_implemented":
            False,

        "constraints":
            records,
    }

# ============================================================
# ADVANCED SPATIAL CONSTRAINTS
# Stage 4 - Milestone 7 - Step 7.3.2
# Multiple Near Constraints and Registry Management
# ============================================================


NEAR_BATCH_VERSION = "1.0"

NEAR_BATCH_CONSTRAINT_CATEGORY = (
    "near_batch_threshold"
)


# ============================================================
# 1. VALIDATE HARD NEAR BATCH
# ============================================================

def validate_hard_near_batch(
    context,
    relationships,
):

    validate_near_constraint_prerequisites(
        context
    )

    if not isinstance(relationships, list):

        raise ValueError(
            "Near relationships must be a list."
        )

    # Validate every relationship before
    # modifying the CP-SAT model.

    for relationship in relationships:

        validate_hard_near_relationship(
            context,
            relationship,
        )

    return True


# ============================================================
# 2. GROUP HARD NEAR RELATIONSHIPS
# ============================================================

def group_hard_near_relationships(
    context,
    relationships,
):

    validate_hard_near_batch(
        context,
        relationships,
    )

    groups = {}

    for index, relationship in enumerate(
        relationships
    ):

        pair = canonicalize_distance_pair(
            relationship["source"],
            relationship["target"],
        )

        if pair not in groups:

            groups[pair] = {

                "canonical_pair":
                    list(pair),

                "source":
                    pair[0],

                "target":
                    pair[1],

                "effective_maximum_distance":
                    relationship["distance"],

                "requirements":
                    [],

                "requirement_indices":
                    [],
            }

        group = groups[pair]

        group["requirements"].append(
            deepcopy(relationship)
        )

        group["requirement_indices"].append(
            index
        )

        group["effective_maximum_distance"] = min(

            group["effective_maximum_distance"],

            relationship["distance"],
        )

    result = []

    for pair in sorted(groups):

        group = groups[pair]

        threshold = group[
            "effective_maximum_distance"
        ]

        group["requirement_count"] = len(
            group["requirements"]
        )

        group["effective_maximum_distance_ft"] = (
            threshold / 12.0
        )

        group["strictest_requirement_count"] = sum(

            relationship["distance"] == threshold

            for relationship
            in group["requirements"]
        )

        group["redundant_threshold_count"] = (
            group["requirement_count"] - 1
        )

        group["distance_metric"] = (
            "manhattan_boundary"
        )

        group["distance_operator"] = "<="

        group["unit"] = "inch"

        result.append(group)

    return result


# ============================================================
# 3. PREPARE BATCH INITIALIZATION
# ============================================================

def validate_near_batch_initialization(
    context,
):

    validate_near_constraint_prerequisites(
        context
    )

    if context.get(
        "near_batch_initialized",
        False,
    ):

        raise ValueError(
            "Hard near batch is already initialized."
        )

    if get_applied_hard_near_constraints(
        context
    ):

        raise ValueError(
            "Individual hard near constraints "
            "already exist. Initialize the batch "
            "before applying near constraints."
        )

    if any(

        record.get("category")
        == NEAR_BATCH_CONSTRAINT_CATEGORY

        for record in context[
            "constraint_registry"
        ]
    ):

        raise ValueError(
            "Existing near batch thresholds detected."
        )

    return True


# ============================================================
# 4. BUILD SEMANTIC NEAR REGISTRY RECORD
# ============================================================

def create_batch_near_semantic_record(
    relationship,
    group,
    distance_record,
    requirement_index,
):

    maximum_distance = relationship[
        "distance"
    ]

    effective_distance = group[
        "effective_maximum_distance"
    ]

    return {

        "category":
            NEAR_CONSTRAINT_CATEGORY,

        "type":
            "near",

        "source":
            relationship["source"],

        "target":
            relationship["target"],

        "priority":
            "hard",

        "requirement_index":
            requirement_index,

        "distance_id":
            distance_record["distance_id"],

        "canonical_pair":
            list(group["canonical_pair"]),

        "maximum_distance":
            maximum_distance,

        "maximum_distance_ft":
            maximum_distance / 12.0,

        "effective_maximum_distance":
            effective_distance,

        "effective_maximum_distance_ft":
            effective_distance / 12.0,

        "distance_operator":
            "<=",

        "distance_metric":
            "manhattan_boundary",

        "distance_source":
            relationship["distance_source"],

        "distance_unit":
            "inch",

        "constraint_added":
            True,

        "enforcement_mode":
            "grouped_threshold",

        "individual_threshold_added":
            False,

        "is_strictest_requirement":
            maximum_distance == effective_distance,

        "mandatory":
            True,

        "requires_shared_boundary":
            False,

        "requires_direct_access":
            False,

        "soft_optimization_implemented":
            False,

        "unit":
            "inch",
    }


# ============================================================
# 5. APPLY ONE GROUPED NEAR THRESHOLD
# ============================================================

def apply_grouped_near_threshold(
    context,
    group,
):

    distance_record = (
        create_room_pair_distance_variables(
            context,
            group["source"],
            group["target"],
        )
    )

    maximum_distance = group[
        "effective_maximum_distance"
    ]

    context["model"].add(

        distance_record["distance"]
        <= maximum_distance
    )

    distance_record[
        "threshold_constraints_added"
    ] = True

    threshold_record = {

        "category":
            NEAR_BATCH_CONSTRAINT_CATEGORY,

        "type":
            "near_grouped_threshold",

        "source":
            group["source"],

        "target":
            group["target"],

        "canonical_pair":
            list(group["canonical_pair"]),

        "distance_id":
            distance_record["distance_id"],

        "effective_maximum_distance":
            maximum_distance,

        "effective_maximum_distance_ft":
            maximum_distance / 12.0,

        "requirement_count":
            group["requirement_count"],

        "requirement_indices":
            list(group["requirement_indices"]),

        "distance_operator":
            "<=",

        "distance_metric":
            "manhattan_boundary",

        "constraint_added":
            True,

        "mandatory":
            True,

        "unit":
            "inch",
    }

    context["constraint_registry"].append(
        threshold_record
    )

    semantic_records = []

    for relationship, index in zip(

        group["requirements"],

        group["requirement_indices"],
    ):

        record = (
            create_batch_near_semantic_record(
                relationship,
                group,
                distance_record,
                index,
            )
        )

        context["constraint_registry"].append(
            record
        )

        semantic_records.append(record)

    return {

        "threshold":
            deepcopy(threshold_record),

        "requirements":
            deepcopy(semantic_records),
    }


# ============================================================
# 6. APPLY ALL HARD NEAR CONSTRAINTS
# ============================================================

def add_all_hard_near_constraints(
    context,
    relationships,
):

    validate_near_batch_initialization(
        context
    )

    # All input validation and grouping
    # are completed before model mutation.

    groups = group_hard_near_relationships(
        context,
        relationships,
    )

    applied_groups = []

    for group in groups:

        applied = apply_grouped_near_threshold(
            context,
            group,
        )

        applied_groups.append(applied)

    context["near_batch_initialized"] = True

    context["near_batch_information"] = {

        "version":
            NEAR_BATCH_VERSION,

        "original_requirements":
            deepcopy(relationships),

        "groups":
            deepcopy(groups),

        "applied_groups":
            deepcopy(applied_groups),

        "total_requirements":
            len(relationships),

        "total_unique_pairs":
            len(groups),

        "total_threshold_constraints":
            len(applied_groups),

        "redundant_thresholds_avoided":
            len(relationships) - len(groups),

        "initialized":
            True,
    }

    return deepcopy(
        context["near_batch_information"]
    )


# ============================================================
# 7. RETRIEVE GROUPED THRESHOLD RECORDS
# ============================================================

def get_applied_near_batch_thresholds(
    context,
):

    validate_near_constraint_prerequisites(
        context
    )

    return [

        deepcopy(record)

        for record in context[
            "constraint_registry"
        ]

        if record.get("category")
        == NEAR_BATCH_CONSTRAINT_CATEGORY
    ]


# ============================================================
# 8. BATCH NEAR CONSTRAINT SUMMARY
# ============================================================

def get_near_batch_constraint_summary(
    context,
):

    validate_near_constraint_prerequisites(
        context
    )

    initialized = context.get(
        "near_batch_initialized",
        False,
    )

    thresholds = (
        get_applied_near_batch_thresholds(
            context
        )
    )

    semantic_records = [

        record

        for record
        in get_applied_hard_near_constraints(
            context
        )

        if record.get("enforcement_mode")
        == "grouped_threshold"
    ]

    total_requirements = len(
        semantic_records
    )

    total_thresholds = len(
        thresholds
    )

    unique_pairs = {

        tuple(record["canonical_pair"])

        for record in thresholds
    }

    return {

        "version":
            NEAR_BATCH_VERSION,

        "initialized":
            initialized,

        "total_hard_near_requirements":
            total_requirements,

        "total_unique_near_pairs":
            len(unique_pairs),

        "total_mathematical_thresholds":
            total_thresholds,

        "redundant_thresholds_avoided":
            total_requirements - total_thresholds,

        "explicit_distance_requirements":
            sum(
                record["distance_source"]
                == "explicit"

                for record in semantic_records
            ),

        "default_distance_requirements":
            sum(
                record["distance_source"]
                == "default"

                for record in semantic_records
            ),

        "zero_distance_requirements":
            sum(
                record["maximum_distance"] == 0

                for record in semantic_records
            ),

        "strictest_threshold_grouping":
            True,

        "distance_variable_reuse_enabled":
            True,

        "batch_near_enforcement_implemented":
            True,

        "independent_near_verification_implemented":
            False,

        "soft_optimization_implemented":
            False,

        "distance_metric":
            "manhattan_boundary",

        "unit":
            "inch",

        "thresholds":
            thresholds,

        "requirements":
            semantic_records,
    }

# ============================================================
# ADVANCED SPATIAL CONSTRAINTS
# Stage 4 - Milestone 7 - Step 7.3.3
# Independent Near Constraint Verification
# ============================================================


NEAR_VERIFICATION_VERSION = "1.0"


# ============================================================
# 1. VERIFY INDIVIDUAL NEAR REQUIREMENT
# ============================================================

def verify_individual_near_geometry(
    context,
    relationship,
    rectangles,
):

    """
    Independently verify a hard near requirement
    using actual rectangle geometry.

    Does not read CP-SAT distance variables.
    """

    validate_hard_near_relationship(
        context,
        relationship,
    )

    if not isinstance(rectangles, dict):

        raise ValueError(
            "Rectangles must be a dictionary "
            "keyed by room ID."
        )

    source = relationship["source"]

    target = relationship["target"]

    maximum_distance = relationship["distance"]

    missing_rooms = [

        room_id

        for room_id in (source, target)

        if room_id not in rectangles
    ]

    if missing_rooms:

        return {

            "success": False,

            "satisfied": False,

            "geometry_valid": False,

            "relationship_type": "near",

            "source": source,

            "target": target,

            "maximum_distance": maximum_distance,

            "actual_distance": None,

            "violation_distance": None,

            "violations": [

                f"Missing rectangle: {room_id}"

                for room_id in missing_rooms
            ],

            "unit": "inch",
        }

    source_rectangle = deepcopy(
        rectangles[source]
    )

    target_rectangle = deepcopy(
        rectangles[target]
    )

    violations = []

    try:

        for room_id, rectangle in (

            (source, source_rectangle),

            (target, target_rectangle),
        ):

            if not isinstance(rectangle, dict):

                raise ValueError(
                    f"Invalid rectangle: {room_id}"
                )

            if rectangle.get(
                "room_id", room_id
            ) != room_id:

                raise ValueError(
                    f"Rectangle identity mismatch: {room_id}"
                )

            rectangle["room_id"] = room_id

        report = (
            evaluate_proximity_distance_requirement(

                source_rectangle,

                target_rectangle,

                "near",

                maximum_distance,
            )
        )

    except ValueError as error:

        return {

            "success": False,

            "satisfied": False,

            "geometry_valid": False,

            "relationship_type": "near",

            "source": source,

            "target": target,

            "maximum_distance": maximum_distance,

            "actual_distance": None,

            "violation_distance": None,

            "violations": [str(error)],

            "unit": "inch",
        }

    if not report["geometry_valid"]:

        violations.append(
            "Room interiors overlap."
        )

    if not report["threshold_satisfied"]:

        violations.append(

            "Maximum near distance exceeded by "

            f"{report['violation_distance']} inches."
        )

    return {

        "success":
            report["satisfied"],

        "satisfied":
            report["satisfied"],

        "geometry_valid":
            report["geometry_valid"],

        "threshold_satisfied":
            report["threshold_satisfied"],

        "relationship_type":
            "near",

        "source":
            source,

        "target":
            target,

        "priority":
            "hard",

        "canonical_pair":
            list(
                canonicalize_distance_pair(
                    source,
                    target,
                )
            ),

        "maximum_distance":
            maximum_distance,

        "maximum_distance_ft":
            maximum_distance / 12.0,

        "actual_distance":
            report["actual_distance"],

        "actual_distance_ft":
            report["actual_distance_ft"],

        "violation_distance":
            report["violation_distance"],

        "violation_distance_ft":
            report["violation_distance_ft"],

        "distance_source":
            relationship["distance_source"],

        "distance_metric":
            "manhattan_boundary",

        "distance_operator":
            "<=",

        "independent_geometry_calculation":
            True,

        "solver_distance_variables_used":
            False,

        "violation_count":
            len(violations),

        "violations":
            violations,

        "geometry":
            report["geometry"],

        "unit":
            "inch",
    }


# ============================================================
# 2. VERIFY ALL ORIGINAL NEAR REQUIREMENTS
# ============================================================

def verify_hard_near_geometry(
    context,
    relationships,
    rectangles,
):

    """
    Verify every original requirement separately,
    including duplicate and reversed room pairs.
    """

    validate_hard_near_batch(
        context,
        relationships,
    )

    if not isinstance(rectangles, dict):

        raise ValueError(
            "Rectangles must be a dictionary."
        )

    evaluations = []

    for index, relationship in enumerate(
        relationships
    ):

        report = verify_individual_near_geometry(

            context,

            relationship,

            rectangles,
        )

        report["requirement_index"] = index

        evaluations.append(report)

    satisfied = [

        report

        for report in evaluations

        if report["satisfied"]
    ]

    unsatisfied = [

        report

        for report in evaluations

        if not report["satisfied"]
    ]

    total = len(evaluations)

    distances = [

        report["violation_distance"]

        for report in evaluations

        if report["violation_distance"] is not None
    ]

    unique_pairs = {

        canonicalize_distance_pair(

            relationship["source"],

            relationship["target"],
        )

        for relationship in relationships
    }

    return {

        "version":
            NEAR_VERIFICATION_VERSION,

        "success":
            len(unsatisfied) == 0,

        "verification_performed":
            True,

        "total_requirements":
            total,

        "satisfied_requirements":
            len(satisfied),

        "unsatisfied_requirements":
            len(unsatisfied),

        "total_unique_pairs":
            len(unique_pairs),

        "invalid_geometry_requirements":
            sum(

                not report["geometry_valid"]

                for report in evaluations
            ),

        "satisfaction_percentage":
            (
                len(satisfied) / total * 100.0

                if total else 100.0
            ),

        "maximum_violation_distance":
            max(distances, default=0),

        "maximum_violation_distance_ft":
            max(distances, default=0) / 12.0,

        "total_violation_distance":
            sum(distances),

        "unknown_distance_requirements":
            sum(

                report["actual_distance"] is None

                for report in evaluations
            ),

        "independent_geometry_calculation":
            True,

        "solver_distance_variables_used":
            False,

        "evaluations":
            evaluations,

        "violations":
            unsatisfied,

        "unit":
            "inch",
    }


# ============================================================
# 3. VERIFY NEAR BATCH REGISTRY COVERAGE
# ============================================================

def verify_near_batch_constraint_coverage(
    context,
    relationships,
):

    """
    Compare expected original requirements with
    the applied semantic and threshold registry.

    This verifies registry consistency, not the
    CP-SAT mathematical encoding itself.
    """

    validate_hard_near_batch(
        context,
        relationships,
    )

    expected_groups = (
        group_hard_near_relationships(
            context,
            relationships,
        )
    )

    semantic_records = (
        get_applied_hard_near_constraints(
            context
        )
    )

    threshold_records = (
        get_applied_near_batch_thresholds(
            context
        )
    )

    violations = []

    if not context.get(
        "near_batch_initialized", False
    ):

        violations.append(
            "Near batch has not been initialized."
        )

    if len(semantic_records) != len(relationships):

        violations.append(
            "Semantic requirement count mismatch."
        )

    if len(threshold_records) != len(expected_groups):

        violations.append(
            "Grouped threshold count mismatch."
        )

    semantic_lookup = {}

    for record in semantic_records:

        index = record.get("requirement_index")

        if (
            type(index) is not int
            or not 0 <= index < len(relationships)
        ):

            violations.append(
                "Invalid semantic requirement index."
            )

            continue

        if index in semantic_lookup:

            violations.append(
                f"Duplicate semantic index: {index}"
            )

        semantic_lookup[index] = record

    threshold_lookup = {}

    for record in threshold_records:

        pair = tuple(
            record.get("canonical_pair", [])
        )

        if pair in threshold_lookup:

            violations.append(
                f"Duplicate threshold pair: {pair}"
            )

        threshold_lookup[pair] = record

    distance_registry = context.get(
        "room_pair_distance_variables",
        {},
    )

    verified_groups = 0

    verified_requirements = 0

    for group in expected_groups:

        pair = tuple(group["canonical_pair"])

        effective = group[
            "effective_maximum_distance"
        ]

        threshold = threshold_lookup.get(pair)

        distance_record = distance_registry.get(pair)

        group_valid = True

        if threshold is None:

            violations.append(
                f"Missing grouped threshold: {pair}"
            )

            group_valid = False

        else:

            expected_fields = {

                "source": pair[0],

                "target": pair[1],

                "type": "near_grouped_threshold",

                "effective_maximum_distance": effective,

                "requirement_count":
                    group["requirement_count"],

                "requirement_indices":
                    group["requirement_indices"],

                "distance_operator": "<=",

                "distance_metric": "manhattan_boundary",

                "constraint_added": True,

                "mandatory": True,

                "unit": "inch",
            }

            for key, expected in expected_fields.items():

                if threshold.get(key) != expected:

                    violations.append(

                        f"Threshold {pair}: "

                        f"incorrect {key}."
                    )

                    group_valid = False

        if distance_record is None:

            violations.append(
                f"Missing distance variables: {pair}"
            )

            group_valid = False

        elif (

            not distance_record.get(
                "threshold_constraints_added",
                False,
            )

            or threshold is None

            or threshold.get("distance_id")

            != distance_record.get("distance_id")
        ):

            violations.append(
                f"Invalid distance reference: {pair}"
            )

            group_valid = False

        if group_valid:

            verified_groups += 1

        for index in group["requirement_indices"]:

            relationship = relationships[index]

            record = semantic_lookup.get(index)

            if record is None:

                violations.append(
                    f"Missing semantic requirement: {index}"
                )

                continue

            expected_fields = {

                "type": "near",

                "source": relationship["source"],

                "target": relationship["target"],

                "priority": "hard",

                "canonical_pair": list(pair),

                "maximum_distance":
                    relationship["distance"],

                "effective_maximum_distance":
                    effective,

                "distance_source":
                    relationship["distance_source"],

                "distance_operator": "<=",

                "distance_metric":
                    "manhattan_boundary",

                "distance_unit": "inch",

                "enforcement_mode":
                    "grouped_threshold",

                "individual_threshold_added": False,

                "constraint_added": True,

                "mandatory": True,
            }

            requirement_valid = group_valid

            for key, expected in expected_fields.items():

                if record.get(key) != expected:

                    violations.append(

                        f"Requirement {index}: "

                        f"incorrect {key}."
                    )

                    requirement_valid = False

            if (

                distance_record is None

                or record.get("distance_id")

                != distance_record.get("distance_id")
            ):

                violations.append(

                    f"Requirement {index}: "

                    "invalid distance reference."
                )

                requirement_valid = False

            if requirement_valid:

                verified_requirements += 1

    return {

        "success":
            len(violations) == 0,

        "expected_requirements":
            len(relationships),

        "registered_requirements":
            len(semantic_records),

        "verified_requirements":
            verified_requirements,

        "expected_unique_pairs":
            len(expected_groups),

        "registered_thresholds":
            len(threshold_records),

        "verified_unique_pairs":
            verified_groups,

        "registry_coverage_verified":
            len(violations) == 0,

        "mathematical_encoding_independently_verified":
            False,

        "violation_count":
            len(violations),

        "violations":
            violations,

        "unit":
            "inch",
    }


# ============================================================
# 4. EXTRACT ACTUAL SOLVED ROOM GEOMETRY
# ============================================================

def extract_near_verification_rectangles(
    context,
    solver,
):

    validate_near_constraint_prerequisites(
        context
    )

    status = solver.response_proto.status

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE,
    ):

        raise ValueError(
            "Solver does not have a feasible solution."
        )

    rectangles = {}

    for room_id in context["room_ids"]:

        variables = context[
            "room_variables"
        ][room_id]

        rectangles[room_id] = {

            "room_id": room_id,

            "x":
                solver.value(variables["x"]),

            "y":
                solver.value(variables["y"]),

            "width":
                solver.value(variables["width"]),

            "length":
                solver.value(variables["length"]),

            "unit": "inch",
        }

    return rectangles


# ============================================================
# 5. COMBINED SOLVED NEAR VERIFICATION
# ============================================================

def verify_solved_hard_near_constraints(
    context,
    solver,
    relationships,
):

    """
    Verify actual solved geometry, distance
    consistency and batch registry coverage.
    """

    validate_hard_near_batch(
        context,
        relationships,
    )

    rectangles = (
        extract_near_verification_rectangles(
            context,
            solver,
        )
    )

    geometry_report = verify_hard_near_geometry(

        context,

        relationships,

        rectangles,
    )

    coverage_report = (
        verify_near_batch_constraint_coverage(

            context,

            relationships,
        )
    )

    distance_report = (
        verify_all_solved_room_pair_distances(

            context,

            solver,
        )
    )

    success = (

        geometry_report["success"]

        and coverage_report["success"]

        and distance_report["success"]
    )

    return {

        "version":
            NEAR_VERIFICATION_VERSION,

        "success":
            success,

        "verification_performed":
            True,

        "solver_status":
            solver.status_name(
                solver.response_proto.status
            ),

        "near_geometry_verified":
            geometry_report["success"],

        "registry_coverage_verified":
            coverage_report["success"],

        "distance_consistency_verified":
            distance_report["success"],

        "total_requirements":
            geometry_report["total_requirements"],

        "satisfied_requirements":
            geometry_report["satisfied_requirements"],

        "unsatisfied_requirements":
            geometry_report["unsatisfied_requirements"],

        "satisfaction_percentage":
            geometry_report["satisfaction_percentage"],

        "maximum_violation_distance":
            geometry_report["maximum_violation_distance"],

        "independent_near_verification_implemented":
            True,

        "soft_optimization_implemented":
            False,

        "geometry_report":
            geometry_report,

        "coverage_report":
            coverage_report,

        "distance_report":
            distance_report,

        "unit":
            "inch",
    }

# ============================================================
# HARD FAR-FROM CONSTRAINTS
# Stage 4 - Milestone 7 - Step 7.4
# ============================================================

FAR_FROM_VERSION = "1.0"

FAR_FROM_CONSTRAINT_CATEGORY = "far_from_relationship"

FAR_FROM_BATCH_CATEGORY = "far_from_batch_threshold"

FAR_FROM_DEFAULT_DISTANCE_INCHES = 120

FAR_FROM_DISTANCE_OPERATOR = ">="


def validate_hard_far_from_relationship(
    context,
    relationship,
):

    validate_distance_variable_prerequisites(context)

    if not isinstance(relationship, dict):
        raise ValueError(
            "Far-from relationship must be a dictionary."
        )

    if relationship.get("type") != "far_from":
        raise ValueError(
            "Expected a far_from relationship."
        )

    if relationship.get("priority") != "hard":
        raise ValueError(
            "Only hard far-from constraints are supported."
        )

    if relationship.get("weight") is not None:
        raise ValueError(
            "Hard constraints cannot contain weights."
        )

    source = relationship.get("source")
    target = relationship.get("target")

    canonicalize_distance_pair(source, target)

    if source not in context["room_ids"]:
        raise ValueError(f"Unknown source room: {source}")

    if target not in context["room_ids"]:
        raise ValueError(f"Unknown target room: {target}")

    distance = relationship.get("distance")

    if type(distance) is not int or distance < 0:
        raise ValueError(
            "Minimum distance must be a non-negative integer."
        )

    if relationship.get("distance_unit") != "inch":
        raise ValueError(
            "Far-from distance must use inches."
        )

    if relationship.get("distance_metric") != "manhattan_boundary":
        raise ValueError(
            "Unsupported distance metric."
        )

    if relationship.get("distance_operator") != ">=":
        raise ValueError(
            "Far-from operator must be >=."
        )

    distance_source = relationship.get("distance_source")

    if distance_source not in ("explicit", "default"):
        raise ValueError(
            "Invalid distance source."
        )

    if (
        distance_source == "default"
        and distance != FAR_FROM_DEFAULT_DISTANCE_INCHES
    ):
        raise ValueError(
            "Default far-from distance must be 120 inches."
        )

    return True


def create_far_from_semantic_record(
    relationship,
    distance_record,
    effective_minimum,
    enforcement_mode,
    requirement_index,
):

    minimum = relationship["distance"]

    return {

        "category": FAR_FROM_CONSTRAINT_CATEGORY,

        "type": "far_from",

        "source": relationship["source"],

        "target": relationship["target"],

        "priority": "hard",

        "canonical_pair": list(
            canonicalize_distance_pair(
                relationship["source"],
                relationship["target"],
            )
        ),

        "distance_id": distance_record["distance_id"],

        "minimum_distance": minimum,

        "minimum_distance_ft": minimum / 12,

        "effective_minimum_distance": effective_minimum,

        "distance_operator": ">=",

        "distance_metric": "manhattan_boundary",

        "distance_source": relationship["distance_source"],

        "requirement_index": requirement_index,

        "enforcement_mode": enforcement_mode,

        "mandatory": True,

        "constraint_added": True,

        "requires_shared_boundary": False,

        "requires_direct_access": False,

        "unit": "inch",
    }


def add_hard_far_from_constraint(
    context,
    relationship,
):

    validate_hard_far_from_relationship(
        context,
        relationship,
    )

    if context.get("far_from_batch_initialized"):
        raise ValueError(
            "Far-from batch already initialized."
        )

    source = relationship["source"]
    target = relationship["target"]

    minimum = relationship["distance"]

    distance_record = create_room_pair_distance_variables(
        context,
        source,
        target,
    )

    # Enforce minimum geometric separation.

    context["model"].add(
        distance_record["distance"] >= minimum
    )

    distance_record["threshold_constraints_added"] = True

    original_requirements = context.setdefault(
        "individual_far_from_requirements",
        [],
    )

    record = create_far_from_semantic_record(

        relationship,

        distance_record,

        effective_minimum=minimum,

        enforcement_mode="individual",

        requirement_index=len(original_requirements),
    )

    context["constraint_registry"].append(record)

    original_requirements.append(
        deepcopy(relationship)
    )

    return deepcopy(record)

# ============================================================
# BATCH FAR-FROM CONSTRAINTS
# ============================================================

def get_applied_far_from_constraints(context):

    return deepcopy([

        record

        for record in context["constraint_registry"]

        if record.get("category")
        == FAR_FROM_CONSTRAINT_CATEGORY
    ])


def get_applied_far_from_batch_thresholds(context):

    return deepcopy([

        record

        for record in context["constraint_registry"]

        if record.get("category")
        == FAR_FROM_BATCH_CATEGORY
    ])


def group_hard_far_from_relationships(
    context,
    relationships,
):

    validate_distance_variable_prerequisites(context)

    if not isinstance(relationships, list):
        raise ValueError(
            "Far-from relationships must be a list."
        )

    # Validate everything before modifying the model.

    for relationship in relationships:

        validate_hard_far_from_relationship(
            context,
            relationship,
        )

    grouped = {}

    for index, relationship in enumerate(relationships):

        pair = canonicalize_distance_pair(

            relationship["source"],

            relationship["target"],
        )

        if pair not in grouped:

            grouped[pair] = {

                "canonical_pair": list(pair),

                "source": pair[0],

                "target": pair[1],

                "requirements": [],

                "requirement_indices": [],

                "effective_minimum_distance": 0,
            }

        group = grouped[pair]

        group["requirements"].append(
            deepcopy(relationship)
        )

        group["requirement_indices"].append(index)

        group["effective_minimum_distance"] = max(

            group["effective_minimum_distance"],

            relationship["distance"],
        )

    groups = []

    for pair in sorted(grouped):

        group = grouped[pair]

        group["requirement_count"] = len(
            group["requirements"]
        )

        group["redundant_threshold_count"] = (
            group["requirement_count"] - 1
        )

        groups.append(group)

    return groups


def add_all_hard_far_from_constraints(
    context,
    relationships,
):

    if context.get("far_from_batch_initialized"):
        raise ValueError(
            "Far-from batch already initialized."
        )

    if (
        context.get("individual_far_from_requirements")
        or get_applied_far_from_constraints(context)
        or get_applied_far_from_batch_thresholds(context)
    ):
        raise ValueError(
            "Existing far-from constraints detected."
        )

    groups = group_hard_far_from_relationships(
        context,
        relationships,
    )

    for group in groups:

        distance_record = create_room_pair_distance_variables(

            context,

            group["source"],

            group["target"],
        )

        minimum = group["effective_minimum_distance"]

        context["model"].add(
            distance_record["distance"] >= minimum
        )

        distance_record["threshold_constraints_added"] = True

        threshold_record = {

            "category": FAR_FROM_BATCH_CATEGORY,

            "type": "far_from_grouped_threshold",

            "source": group["source"],

            "target": group["target"],

            "canonical_pair": group["canonical_pair"],

            "distance_id": distance_record["distance_id"],

            "effective_minimum_distance": minimum,

            "requirement_count": group["requirement_count"],

            "requirement_indices": group["requirement_indices"],

            "distance_operator": ">=",

            "distance_metric": "manhattan_boundary",

            "constraint_added": True,

            "mandatory": True,

            "unit": "inch",
        }

        context["constraint_registry"].append(
            threshold_record
        )

        for relationship, index in zip(

            group["requirements"],

            group["requirement_indices"],
        ):

            record = create_far_from_semantic_record(

                relationship,

                distance_record,

                effective_minimum=minimum,

                enforcement_mode="grouped_threshold",

                requirement_index=index,
            )

            context["constraint_registry"].append(record)

    information = {

        "version": FAR_FROM_VERSION,

        "initialized": True,

        "original_requirements": deepcopy(relationships),

        "groups": deepcopy(groups),

        "total_requirements": len(relationships),

        "total_unique_pairs": len(groups),

        "total_threshold_constraints": len(groups),

        "redundant_thresholds_avoided":
            len(relationships) - len(groups),
    }

    context["far_from_batch_initialized"] = True

    context["far_from_batch_information"] = information

    return deepcopy(information)


def get_far_from_constraint_summary(context):

    requirements = get_applied_far_from_constraints(
        context
    )

    thresholds = get_applied_far_from_batch_thresholds(
        context
    )

    pairs = {

        tuple(record["canonical_pair"])

        for record in requirements
    }

    individual_count = sum(

        record["enforcement_mode"] == "individual"

        for record in requirements
    )

    mathematical_thresholds = (
        individual_count + len(thresholds)
    )

    return {

        "version": FAR_FROM_VERSION,

        "total_hard_far_from_requirements": len(requirements),

        "total_unique_far_from_pairs": len(pairs),

        "total_mathematical_thresholds": mathematical_thresholds,

        "redundant_thresholds_avoided":
            len(requirements) - mathematical_thresholds,

        "default_far_from_distance_inches": 120,

        "default_far_from_distance_ft": 10,

        "distance_operator": ">=",

        "distance_metric": "manhattan_boundary",

        "unit": "inch",

        "batch_initialized":
            context.get("far_from_batch_initialized", False),

        "soft_optimization_implemented": False,

        "requirements": requirements,

        "thresholds": thresholds,
    }

# ============================================================
# INDEPENDENT FAR-FROM VERIFICATION
# ============================================================

def get_expected_far_from_requirements(context):

    if context.get("far_from_batch_initialized"):

        return deepcopy(

            context["far_from_batch_information"][
                "original_requirements"
            ]
        )

    return deepcopy(
        context.get("individual_far_from_requirements", [])
    )


def verify_far_from_constraint_coverage(
    context,
    relationships,
):

    groups = group_hard_far_from_relationships(
        context,
        relationships,
    )

    records = get_applied_far_from_constraints(context)

    thresholds = get_applied_far_from_batch_thresholds(
        context
    )

    batch_mode = context.get(
        "far_from_batch_initialized",
        False,
    )

    violations = []

    if len(records) != len(relationships):
        violations.append(
            "Incorrect semantic requirement count."
        )

    effective_lookup = {

        tuple(group["canonical_pair"]):
            group["effective_minimum_distance"]

        for group in groups
    }

    for index, relationship in enumerate(relationships):

        matches = [

            record

            for record in records

            if record.get("requirement_index") == index
        ]

        if len(matches) != 1:

            violations.append(
                f"Missing or duplicate requirement: {index}"
            )

            continue

        record = matches[0]

        pair = canonicalize_distance_pair(

            relationship["source"],

            relationship["target"],
        )

        effective = (

            effective_lookup[pair]

            if batch_mode

            else relationship["distance"]
        )

        distance_record = context.get(
            "room_pair_distance_variables", {}
        ).get(pair)

        expected_fields = {

            "source": relationship["source"],

            "target": relationship["target"],

            "type": "far_from",

            "priority": "hard",

            "canonical_pair": list(pair),

            "minimum_distance": relationship["distance"],

            "effective_minimum_distance": effective,

            "distance_source": relationship["distance_source"],

            "distance_operator": ">=",

            "distance_metric": "manhattan_boundary",

            "mandatory": True,

            "constraint_added": True,

            "unit": "inch",

            "enforcement_mode": (
                "grouped_threshold"
                if batch_mode
                else "individual"
            ),
        }

        for key, expected in expected_fields.items():

            if record.get(key) != expected:

                violations.append(
                    f"Requirement {index}: incorrect {key}"
                )

        if (
            distance_record is None
            or record.get("distance_id")
            != distance_record["distance_id"]
        ):

            violations.append(
                f"Requirement {index}: invalid distance reference."
            )

    if batch_mode:

        if len(thresholds) != len(groups):

            violations.append(
                "Incorrect grouped threshold count."
            )

        for group in groups:

            pair = tuple(group["canonical_pair"])

            matches = [

                record

                for record in thresholds

                if record.get("canonical_pair") == list(pair)
            ]

            if len(matches) != 1:

                violations.append(
                    f"Missing or duplicate threshold: {pair}"
                )

                continue

            record = matches[0]

            distance_record = context.get(
                "room_pair_distance_variables", {}
            ).get(pair)

            expected_fields = {

                "source": group["source"],

                "target": group["target"],

                "effective_minimum_distance":
                    group["effective_minimum_distance"],

                "requirement_count":
                    group["requirement_count"],

                "requirement_indices":
                    group["requirement_indices"],

                "distance_operator": ">=",

                "distance_metric": "manhattan_boundary",

                "mandatory": True,

                "constraint_added": True,

                "unit": "inch",
            }

            for key, expected in expected_fields.items():

                if record.get(key) != expected:

                    violations.append(
                        f"Threshold {pair}: incorrect {key}"
                    )

            if (
                distance_record is None
                or record.get("distance_id")
                != distance_record["distance_id"]
            ):

                violations.append(
                    f"Threshold {pair}: invalid distance reference."
                )

    elif thresholds:

        violations.append(
            "Unexpected grouped thresholds in individual mode."
        )

    return {

        "success": not violations,

        "expected_requirements": len(relationships),

        "registered_requirements": len(records),

        "violation_count": len(violations),

        "violations": violations,
    }


def verify_far_from_geometry(
    rectangles,
    relationships,
):

    evaluations = []

    for relationship in relationships:

        source = relationship["source"]

        target = relationship["target"]

        try:

            evaluation = evaluate_proximity_distance_requirement(

                rectangles[source],

                rectangles[target],

                "far_from",

                relationship["distance"],
            )

        except (KeyError, ValueError, TypeError) as error:

            evaluation = {

                "success": False,

                "satisfied": False,

                "geometry_valid": False,

                "violation_distance": None,

                "error": str(error),
            }

        evaluation["source_room_id"] = source

        evaluation["target_room_id"] = target

        evaluations.append(evaluation)

    total = len(evaluations)

    satisfied = sum(

        evaluation["satisfied"] is True

        for evaluation in evaluations
    )

    measured_violations = [

        evaluation["violation_distance"]

        for evaluation in evaluations

        if evaluation.get("violation_distance") is not None
    ]

    return {

        "success": satisfied == total,

        "verification_performed": total > 0,

        "total_requirements": total,

        "satisfied_requirements": satisfied,

        "violated_requirements": total - satisfied,

        "satisfaction_percentage": (
            100.0 * satisfied / total
            if total
            else 100.0
        ),

        "maximum_violation_distance": max(
            measured_violations,
            default=0,
        ),

        "evaluations": evaluations,

        "unit": "inch",
    }


def verify_solved_hard_far_from_constraints(
    context,
    solver,
    relationships=None,
):

    validate_solved_distance_context(
        context,
        solver,
    )

    stored_requirements = get_expected_far_from_requirements(
        context
    )

    if relationships is None:

        relationships = stored_requirements

    requirements_match = (
        relationships == stored_requirements
    )

    coverage = verify_far_from_constraint_coverage(

        context,

        relationships,
    )

    rectangles = {

        room_id: extract_distance_verification_rectangle(

            context,

            solver,

            room_id,
        )

        for room_id in context["room_ids"]
    }

    geometry = verify_far_from_geometry(

        rectangles,

        relationships,
    )

    distance_report = verify_all_solved_room_pair_distances(

        context,

        solver,
    )

    return {

        "success": (

            requirements_match

            and coverage["success"]

            and geometry["success"]

            and distance_report["success"]
        ),

        "original_requirements_match": requirements_match,

        "constraint_coverage_verified": coverage["success"],

        "geometry_verified": geometry["success"],

        "distance_variables_verified": distance_report["success"],

        "total_requirements": geometry["total_requirements"],

        "satisfied_requirements": geometry["satisfied_requirements"],

        "violated_requirements": geometry["violated_requirements"],

        "satisfaction_percentage":
            geometry["satisfaction_percentage"],

        "maximum_violation_distance":
            geometry["maximum_violation_distance"],

        "geometry_report": geometry,

        "coverage_report": coverage,

        "distance_report": distance_report,

        "unit": "inch",
    }

# ============================================================
# COMBINED NEAR AND FAR-FROM COMPATIBILITY
# ============================================================

def analyze_hard_proximity_compatibility(
    context,
    near_relationships,
    far_from_relationships,
):

    validate_hard_near_batch(
        context,
        near_relationships,
    )

    far_groups = group_hard_far_from_relationships(

        context,

        far_from_relationships,
    )

    near_groups = group_hard_near_relationships(

        context,

        near_relationships,
    )

    bounds = {}

    for group in near_groups:

        pair = tuple(group["canonical_pair"])

        bounds[pair] = {

            "canonical_pair": list(pair),

            "minimum_distance": 0,

            "maximum_distance":
                group["effective_maximum_distance"],
        }

    for group in far_groups:

        pair = tuple(group["canonical_pair"])

        if pair not in bounds:

            bounds[pair] = {

                "canonical_pair": list(pair),

                "minimum_distance": 0,

                "maximum_distance": None,
            }

        bounds[pair]["minimum_distance"] = (
            group["effective_minimum_distance"]
        )

    results = []

    conflicts = []

    for pair in sorted(bounds):

        record = bounds[pair]

        minimum = record["minimum_distance"]

        maximum = record["maximum_distance"]

        compatible = (
            maximum is None
            or minimum <= maximum
        )

        record["compatible"] = compatible

        record["conflict_distance"] = (

            max(0, minimum - maximum)

            if maximum is not None

            else 0
        )

        results.append(record)

        if not compatible:

            conflicts.append(
                deepcopy(record)
            )

    return {

        "success": not conflicts,

        "compatible": not conflicts,

        "total_unique_pairs": len(results),

        "conflict_count": len(conflicts),

        "conflicts": conflicts,

        "pair_bounds": results,

        "unit": "inch",

        "full_spatial_feasibility_proven": False,
    }


def add_all_hard_proximity_constraints(
    context,
    near_relationships,
    far_from_relationships,
):

    compatibility = analyze_hard_proximity_compatibility(

        context,

        near_relationships,

        far_from_relationships,
    )

    if not compatibility["compatible"]:

        raise ValueError(

            "Contradictory hard proximity requirements: "

            + str(compatibility["conflicts"])
        )

    # Preflight initialization before adding either batch.

    validate_near_batch_initialization(context)

    if (
        context.get("far_from_batch_initialized")
        or context.get("individual_far_from_requirements")
        or get_applied_far_from_constraints(context)
        or get_applied_far_from_batch_thresholds(context)
    ):

        raise ValueError(
            "Far-from constraints already initialized."
        )

    near_information = add_all_hard_near_constraints(

        context,

        near_relationships,
    )

    far_information = add_all_hard_far_from_constraints(

        context,

        far_from_relationships,
    )

    return {

        "success": True,

        "compatibility": compatibility,

        "near_information": near_information,

        "far_from_information": far_information,
    }

# ============================================================
# BETWEEN CONSTRAINTS
# Stage 4 - Milestone 7 - Step 7.5
# ============================================================

BETWEEN_VERSION = "1.0"

BETWEEN_CONSTRAINT_CATEGORY = "between_relationship"

BETWEEN_MINIMUM_PROJECTION_OVERLAP = 1

BETWEEN_SUPPORTED_AXES = {
    "horizontal",
    "vertical",
    "either",
}


def validate_hard_between_relationship(
    context,
    relationship,
):

    validate_distance_variable_prerequisites(context)

    if not isinstance(relationship, dict):
        raise ValueError(
            "Between relationship must be a dictionary."
        )

    if relationship.get("type") != "between":
        raise ValueError(
            "Expected a between relationship."
        )

    if relationship.get("priority") != "hard":
        raise ValueError(
            "Only hard between constraints are supported."
        )

    if relationship.get("weight") is not None:
        raise ValueError(
            "Hard constraints cannot contain weights."
        )

    source = relationship.get("source")

    targets = relationship.get("targets")

    if not isinstance(targets, list) or len(targets) != 2:
        raise ValueError(
            "Between requires exactly two target rooms."
        )

    room_ids = [source, *targets]

    for room_id in room_ids:

        if not isinstance(room_id, str):
            raise ValueError("Invalid room ID.")

        if room_id not in context["room_ids"]:
            raise ValueError(
                f"Unknown room: {room_id}"
            )

    if len(set(room_ids)) != 3:
        raise ValueError(
            "Between requires three distinct rooms."
        )

    axis = relationship.get("axis", "either")

    if axis not in BETWEEN_SUPPORTED_AXES:
        raise ValueError(
            f"Unsupported between axis: {axis}"
        )

    return True


def get_between_placement_alternatives(
    relationship,
):

    target_a, target_b = relationship["targets"]

    source = relationship["source"]

    axis = relationship.get("axis", "either")

    alternatives = []

    if axis in ("horizontal", "either"):

        alternatives.extend([

            {
                "name": "horizontal_forward",
                "axis": "horizontal",
                "first": target_a,
                "middle": source,
                "last": target_b,
            },

            {
                "name": "horizontal_reverse",
                "axis": "horizontal",
                "first": target_b,
                "middle": source,
                "last": target_a,
            },
        ])

    if axis in ("vertical", "either"):

        alternatives.extend([

            {
                "name": "vertical_forward",
                "axis": "vertical",
                "first": target_a,
                "middle": source,
                "last": target_b,
            },

            {
                "name": "vertical_reverse",
                "axis": "vertical",
                "first": target_b,
                "middle": source,
                "last": target_a,
            },
        ])

    return alternatives

# ============================================================
# BETWEEN MATHEMATICAL ENFORCEMENT
# ============================================================

def add_between_projection_constraints(
    model,
    room_a,
    room_b,
    axis,
    indicator,
):

    minimum = BETWEEN_MINIMUM_PROJECTION_OVERLAP

    if axis == "horizontal":

        # Require vertical projection overlap.

        start = "y"
        end = "y_end"

    elif axis == "vertical":

        # Require horizontal projection overlap.

        start = "x"
        end = "x_end"

    else:

        raise ValueError(
            f"Invalid projection axis: {axis}"
        )

    model.add(

        room_a[end] >= room_b[start] + minimum

    ).only_enforce_if(indicator)

    model.add(

        room_b[end] >= room_a[start] + minimum

    ).only_enforce_if(indicator)

    return 2


def add_between_alternative_constraints(
    context,
    alternative,
    indicator,
):

    model = context["model"]

    variables = context["room_variables"]

    first = variables[alternative["first"]]

    middle = variables[alternative["middle"]]

    last = variables[alternative["last"]]

    axis = alternative["axis"]

    if axis == "horizontal":

        start = "x"
        end = "x_end"

    elif axis == "vertical":

        start = "y"
        end = "y_end"

    else:

        raise ValueError(
            f"Invalid between axis: {axis}"
        )

    # Entire middle room must lie between targets.

    model.add(

        first[end] <= middle[start]

    ).only_enforce_if(indicator)

    model.add(

        middle[end] <= last[start]

    ).only_enforce_if(indicator)

    # Middle room must align with the first target.

    first_projection_count = (
        add_between_projection_constraints(

            model,

            first,

            middle,

            axis,

            indicator,
        )
    )

    # Middle room must align with the last target.

    last_projection_count = (
        add_between_projection_constraints(

            model,

            middle,

            last,

            axis,

            indicator,
        )
    )

    return (
        2
        + first_projection_count
        + last_projection_count
    )


def get_applied_between_constraints(context):

    return deepcopy([

        record

        for record in context["constraint_registry"]

        if record.get("category")
        == BETWEEN_CONSTRAINT_CATEGORY
    ])


def _apply_hard_between_constraint(
    context,
    relationship,
    requirement_index,
):

    model = context["model"]

    registry = context.setdefault(
        "between_constraint_variables",
        {},
    )

    constraint_id = (
        f"between_{len(registry) + 1}"
    )

    alternatives = (
        get_between_placement_alternatives(
            relationship
        )
    )

    indicators = {}

    conditional_constraints = 0

    for alternative in alternatives:

        name = alternative["name"]

        indicator = model.new_bool_var(
            f"{constraint_id}_{name}"
        )

        indicators[name] = indicator

        conditional_constraints += (
            add_between_alternative_constraints(

                context,

                alternative,

                indicator,
            )
        )

    # Exactly one valid arrangement must be selected.

    model.add_exactly_one(
        list(indicators.values())
    )

    registry[constraint_id] = {

        "constraint_id": constraint_id,

        "relationship": deepcopy(relationship),

        "alternatives": deepcopy(alternatives),

        "indicators": indicators,
    }

    record = {

        "category": BETWEEN_CONSTRAINT_CATEGORY,

        "type": "between",

        "constraint_id": constraint_id,

        "requirement_index": requirement_index,

        "source": relationship["source"],

        "targets": deepcopy(
            relationship["targets"]
        ),

        "priority": "hard",

        "axis": relationship.get("axis", "either"),

        "placement_mode": "boundary_ordering",

        "minimum_projection_overlap_inches":
            BETWEEN_MINIMUM_PROJECTION_OVERLAP,

        "alternative_count": len(alternatives),

        "alternatives": deepcopy(alternatives),

        "boolean_variables": len(indicators),

        "conditional_constraints":
            conditional_constraints,

        "selection_constraints": 1,

        "mandatory": True,

        "constraint_added": True,

        "requires_adjacency": False,

        "requires_direct_access": False,

        "unit": "inch",
    }

    context["constraint_registry"].append(record)

    return deepcopy(record)


def add_hard_between_constraint(
    context,
    relationship,
):

    validate_hard_between_relationship(

        context,

        relationship,
    )

    if context.get("between_batch_initialized"):
        raise ValueError(
            "Between batch already initialized."
        )

    requirements = context.setdefault(
        "individual_between_requirements",
        [],
    )

    record = _apply_hard_between_constraint(

        context,

        relationship,

        requirement_index=len(requirements),
    )

    requirements.append(
        deepcopy(relationship)
    )

    return record


def add_all_hard_between_constraints(
    context,
    relationships,
):

    validate_distance_variable_prerequisites(context)

    if not isinstance(relationships, list):
        raise ValueError(
            "Between relationships must be a list."
        )

    if (
        context.get("between_batch_initialized")
        or context.get("individual_between_requirements")
        or get_applied_between_constraints(context)
        or context.get("between_constraint_variables")
    ):

        raise ValueError(
            "Between constraints already initialized."
        )

    # Validate the complete batch before modifying the model.

    for relationship in relationships:

        validate_hard_between_relationship(

            context,

            relationship,
        )

    records = []

    for index, relationship in enumerate(relationships):

        records.append(

            _apply_hard_between_constraint(

                context,

                relationship,

                requirement_index=index,
            )
        )

    information = {

        "version": BETWEEN_VERSION,

        "initialized": True,

        "original_requirements": deepcopy(relationships),

        "total_requirements": len(relationships),

        "total_boolean_variables": sum(

            record["boolean_variables"]

            for record in records
        ),

        "total_mathematical_constraints": sum(

            record["conditional_constraints"]
            + record["selection_constraints"]

            for record in records
        ),

        "records": deepcopy(records),
    }

    context["between_batch_initialized"] = True

    context["between_batch_information"] = information

    return deepcopy(information)

# ============================================================
# INDEPENDENT BETWEEN GEOMETRY VERIFICATION
# ============================================================

def calculate_between_projection_overlap(
    rectangle_a,
    rectangle_b,
    axis,
):

    if axis == "horizontal":

        start = "y"
        end = "y_end"

    elif axis == "vertical":

        start = "x"
        end = "x_end"

    else:

        raise ValueError(
            f"Invalid projection axis: {axis}"
        )

    return max(

        0,

        min(
            rectangle_a[end],
            rectangle_b[end],
        )

        - max(
            rectangle_a[start],
            rectangle_b[start],
        ),
    )


def evaluate_between_alternative(
    rectangles,
    alternative,
):

    first = normalize_distance_rectangle(
        rectangles[alternative["first"]]
    )

    middle = normalize_distance_rectangle(
        rectangles[alternative["middle"]]
    )

    last = normalize_distance_rectangle(
        rectangles[alternative["last"]]
    )

    axis = alternative["axis"]

    if axis == "horizontal":

        start = "x"
        end = "x_end"

    elif axis == "vertical":

        start = "y"
        end = "y_end"

    else:

        raise ValueError(
            f"Invalid between axis: {axis}"
        )

    first_gap = middle[start] - first[end]

    last_gap = last[start] - middle[end]

    first_overlap = (
        calculate_between_projection_overlap(

            first,

            middle,

            axis,
        )
    )

    last_overlap = (
        calculate_between_projection_overlap(

            middle,

            last,

            axis,
        )
    )

    minimum = BETWEEN_MINIMUM_PROJECTION_OVERLAP

    ordering_valid = (
        first_gap >= 0
        and last_gap >= 0
    )

    projection_valid = (
        first_overlap >= minimum
        and last_overlap >= minimum
    )

    return {

        "name": alternative["name"],

        "axis": axis,

        "first": alternative["first"],

        "middle": alternative["middle"],

        "last": alternative["last"],

        "first_gap": first_gap,

        "last_gap": last_gap,

        "first_projection_overlap": first_overlap,

        "last_projection_overlap": last_overlap,

        "minimum_projection_overlap": minimum,

        "ordering_valid": ordering_valid,

        "projection_valid": projection_valid,

        "satisfied": (
            ordering_valid and projection_valid
        ),

        "unit": "inch",
    }


def evaluate_between_requirement(
    rectangles,
    relationship,
):

    alternatives = (
        get_between_placement_alternatives(
            relationship
        )
    )

    evaluations = []

    try:

        for alternative in alternatives:

            evaluations.append(

                evaluate_between_alternative(

                    rectangles,

                    alternative,
                )
            )

    except (KeyError, ValueError, TypeError) as error:

        return {

            "success": False,

            "satisfied": False,

            "geometry_valid": False,

            "source": relationship["source"],

            "targets": deepcopy(
                relationship["targets"]
            ),

            "valid_alternatives": [],

            "evaluations": [],

            "error": str(error),

            "unit": "inch",
        }

    valid_alternatives = [

        evaluation["name"]

        for evaluation in evaluations

        if evaluation["satisfied"]
    ]

    return {

        "success": bool(valid_alternatives),

        "satisfied": bool(valid_alternatives),

        "geometry_valid": True,

        "source": relationship["source"],

        "targets": deepcopy(
            relationship["targets"]
        ),

        "requested_axis":
            relationship.get("axis", "either"),

        "valid_alternatives": valid_alternatives,

        "evaluations": evaluations,

        "unit": "inch",
    }


def verify_between_geometry(
    rectangles,
    relationships,
):

    evaluations = [

        evaluate_between_requirement(

            rectangles,

            relationship,
        )

        for relationship in relationships
    ]

    total = len(evaluations)

    satisfied = sum(

        evaluation["satisfied"]

        for evaluation in evaluations
    )

    return {

        "success": satisfied == total,

        "verification_performed": total > 0,

        "total_requirements": total,

        "satisfied_requirements": satisfied,

        "violated_requirements": total - satisfied,

        "satisfaction_percentage": (

            100.0 * satisfied / total

            if total

            else 100.0
        ),

        "evaluations": evaluations,

        "unit": "inch",
    }

# ============================================================
# BETWEEN COVERAGE AND SOLVED MODEL VERIFICATION
# ============================================================

def get_expected_between_requirements(context):

    if context.get("between_batch_initialized"):

        return deepcopy(

            context["between_batch_information"][
                "original_requirements"
            ]
        )

    return deepcopy(

        context.get(
            "individual_between_requirements",
            [],
        )
    )


def verify_between_constraint_coverage(
    context,
    relationships,
):

    records = get_applied_between_constraints(
        context
    )

    variables = context.get(
        "between_constraint_variables",
        {},
    )

    violations = []

    if len(records) != len(relationships):

        violations.append(
            "Incorrect between requirement count."
        )

    if len(variables) != len(relationships):

        violations.append(
            "Incorrect between variable group count."
        )

    seen_constraint_ids = set()

    for index, relationship in enumerate(relationships):

        validate_hard_between_relationship(

            context,

            relationship,
        )

        matches = [

            record

            for record in records

            if record.get("requirement_index") == index
        ]

        if len(matches) != 1:

            violations.append(
                f"Missing or duplicate requirement {index}."
            )

            continue

        record = matches[0]

        constraint_id = record.get("constraint_id")

        if constraint_id in seen_constraint_ids:

            violations.append(
                f"Duplicate constraint ID: {constraint_id}"
            )

        seen_constraint_ids.add(constraint_id)

        alternatives = (
            get_between_placement_alternatives(
                relationship
            )
        )

        expected_fields = {

            "type": "between",

            "source": relationship["source"],

            "targets": relationship["targets"],

            "priority": "hard",

            "axis": relationship.get("axis", "either"),

            "placement_mode": "boundary_ordering",

            "minimum_projection_overlap_inches": 1,

            "alternative_count": len(alternatives),

            "alternatives": alternatives,

            "boolean_variables": len(alternatives),

            "conditional_constraints":
                6 * len(alternatives),

            "selection_constraints": 1,

            "mandatory": True,

            "constraint_added": True,

            "unit": "inch",
        }

        for key, expected in expected_fields.items():

            if record.get(key) != expected:

                violations.append(
                    f"Requirement {index}: incorrect {key}"
                )

        variable_record = variables.get(constraint_id)

        if variable_record is None:

            violations.append(
                f"Missing variables: {constraint_id}"
            )

            continue

        if variable_record["relationship"] != relationship:

            violations.append(
                f"Incorrect stored relationship: {constraint_id}"
            )

        if variable_record["alternatives"] != alternatives:

            violations.append(
                f"Incorrect alternatives: {constraint_id}"
            )

        expected_names = {

            alternative["name"]

            for alternative in alternatives
        }

        actual_names = set(
            variable_record["indicators"]
        )

        if actual_names != expected_names:

            violations.append(
                f"Incorrect indicators: {constraint_id}"
            )

    if seen_constraint_ids != set(variables):

        violations.append(
            "Registered constraint IDs do not match variables."
        )

    return {

        "success": not violations,

        "expected_requirements": len(relationships),

        "registered_requirements": len(records),

        "violation_count": len(violations),

        "violations": violations,
    }


def verify_solved_hard_between_constraints(
    context,
    solver,
    relationships=None,
):

    validate_solved_distance_context(
        context,
        solver,
    )

    stored_requirements = (
        get_expected_between_requirements(context)
    )

    if relationships is None:

        relationships = stored_requirements

    requirements_match = (
        relationships == stored_requirements
    )

    coverage = verify_between_constraint_coverage(

        context,

        relationships,
    )

    rectangles = {

        room_id: extract_distance_verification_rectangle(

            context,

            solver,

            room_id,
        )

        for room_id in context["room_ids"]
    }

    geometry = verify_between_geometry(

        rectangles,

        relationships,
    )

    selections = []

    selection_violations = []

    if coverage["success"]:

        records = get_applied_between_constraints(
            context
        )

        for record in records:

            constraint_id = record["constraint_id"]

            index = record["requirement_index"]

            variable_record = context[
                "between_constraint_variables"
            ][constraint_id]

            active_alternatives = [

                name

                for name, indicator in
                    variable_record["indicators"].items()

                if solver.value(indicator) == 1
            ]

            valid_alternatives = geometry[
                "evaluations"
            ][index]["valid_alternatives"]

            selection_valid = (

                len(active_alternatives) == 1

                and active_alternatives[0]
                in valid_alternatives
            )

            selections.append({

                "constraint_id": constraint_id,

                "active_alternatives":
                    active_alternatives,

                "geometry_valid_alternatives":
                    valid_alternatives,

                "selection_valid": selection_valid,
            })

            if not selection_valid:

                selection_violations.append(
                    f"Invalid selection: {constraint_id}"
                )

    else:

        selection_violations.append(
            "Selection verification blocked by coverage failure."
        )

    selections_verified = not selection_violations

    return {

        "success": (

            requirements_match

            and coverage["success"]

            and geometry["success"]

            and selections_verified
        ),

        "original_requirements_match":
            requirements_match,

        "constraint_coverage_verified":
            coverage["success"],

        "geometry_verified":
            geometry["success"],

        "selected_alternatives_verified":
            selections_verified,

        "total_requirements":
            geometry["total_requirements"],

        "satisfied_requirements":
            geometry["satisfied_requirements"],

        "violated_requirements":
            geometry["violated_requirements"],

        "satisfaction_percentage":
            geometry["satisfaction_percentage"],

        "geometry_report": geometry,

        "coverage_report": coverage,

        "selections": selections,

        "selection_violations": selection_violations,

        "unit": "inch",
    }


def get_between_constraint_summary(context):

    records = get_applied_between_constraints(
        context
    )

    return {

        "version": BETWEEN_VERSION,

        "total_hard_between_requirements": len(records),

        "horizontal_requirements": sum(

            record["axis"] == "horizontal"

            for record in records
        ),

        "vertical_requirements": sum(

            record["axis"] == "vertical"

            for record in records
        ),

        "either_axis_requirements": sum(

            record["axis"] == "either"

            for record in records
        ),

        "total_boolean_variables": sum(

            record["boolean_variables"]

            for record in records
        ),

        "total_mathematical_constraints": sum(

            record["conditional_constraints"]
            + record["selection_constraints"]

            for record in records
        ),

        "minimum_projection_overlap_inches": 1,

        "batch_initialized": context.get(
            "between_batch_initialized",
            False,
        ),

        "soft_optimization_implemented": False,

        "requirements": records,

        "unit": "inch",
    }

# ============================================================
# ORDERED AND REGIONAL SEQUENCE CONSTRAINTS
# Stage 4 - Milestone 7 - Steps 7.6 and 7.7
# ============================================================

SEQUENCE_VERSION = "1.0"

SEQUENCE_CONSTRAINT_CATEGORY = "ordered_sequence_relationship"

SEQUENCE_DIRECTION_RULES = {
    "left_to_right": ("x_end", "x", "<="),
    "right_to_left": ("x", "x_end", ">="),
    "rear_to_front": ("y_end", "y", "<="),
    "front_to_rear": ("y", "y_end", ">="),
}

# Region indices:
# 0 = first third
# 1 = middle third
# 2 = final third
# None = unrestricted axis

SEQUENCE_REGION_RULES = {
    "rear_left": (0, 0),
    "rear": (None, 0),
    "rear_right": (2, 0),
    "left": (0, None),
    "center": (1, 1),
    "right": (2, None),
    "front_left": (0, 2),
    "front": (None, 2),
    "front_right": (2, 2),
}


def validate_hard_sequence_relationship(
    context,
    relationship,
):

    validate_distance_variable_prerequisites(context)

    if not isinstance(relationship, dict):
        raise ValueError("Sequence must be a dictionary.")

    if relationship.get("type") != "ordered_sequence":
        raise ValueError("Expected ordered_sequence.")

    if relationship.get("priority") != "hard":
        raise ValueError("Only hard sequences are supported.")

    if relationship.get("weight") is not None:
        raise ValueError("Hard constraints cannot have weights.")

    rooms = relationship.get("rooms")

    if not isinstance(rooms, list) or len(rooms) < 2:
        raise ValueError(
            "A sequence requires at least two rooms."
        )

    for room_id in rooms:

        if not isinstance(room_id, str):
            raise ValueError("Invalid room ID.")

        if room_id not in context["room_ids"]:
            raise ValueError(f"Unknown room: {room_id}")

    if len(set(rooms)) != len(rooms):
        raise ValueError(
            "Sequence cannot contain repeated rooms."
        )

    direction = relationship.get("direction")

    if (
        not isinstance(direction, str)
        or direction not in SEQUENCE_DIRECTION_RULES
    ):
        raise ValueError("Unsupported sequence direction.")

    location = relationship.get("location")

    if location is not None:

        if (
            not isinstance(location, str)
            or location not in SEQUENCE_REGION_RULES
        ):
            raise ValueError("Unsupported sequence location.")

    return True


def get_sequence_ordered_pairs(relationship):

    rooms = relationship["rooms"]

    return [
        (rooms[index], rooms[index + 1])
        for index in range(len(rooms) - 1)
    ]


def get_applied_sequence_constraints(context):

    return deepcopy([
        record
        for record in context["constraint_registry"]
        if record.get("category")
        == SEQUENCE_CONSTRAINT_CATEGORY
    ])

# ============================================================
# SEQUENCE MATHEMATICAL ENFORCEMENT
# ============================================================

def add_sequence_pair_constraint(
    context,
    first_id,
    second_id,
    direction,
):

    model = context["model"]

    variables = context["room_variables"]

    first_key, second_key, operator = (
        SEQUENCE_DIRECTION_RULES[direction]
    )

    first_value = variables[first_id][first_key]

    second_value = variables[second_id][second_key]

    if operator == "<=":

        model.add(first_value <= second_value)

    else:

        model.add(first_value >= second_value)

    return 1


def add_sequence_axis_region_constraint(
    model,
    center2,
    dimension,
    region_index,
):

    if region_index is None:
        return 0

    if region_index == 0:

        model.add(
            3 * center2 <= 2 * dimension
        )

        return 1

    if region_index == 1:

        model.add(
            3 * center2 >= 2 * dimension
        )

        model.add(
            3 * center2 <= 4 * dimension
        )

        return 2

    if region_index == 2:

        model.add(
            3 * center2 >= 4 * dimension
        )

        return 1

    raise ValueError("Invalid region index.")


def add_sequence_room_region_constraints(
    context,
    room_id,
    location,
):

    model = context["model"]

    variables = context["room_variables"][room_id]

    plot = context["plot"]

    x_region, y_region = (
        SEQUENCE_REGION_RULES[location]
    )

    horizontal_count = (
        add_sequence_axis_region_constraint(
            model,
            variables["center_x2"],
            plot["width"],
            x_region,
        )
    )

    vertical_count = (
        add_sequence_axis_region_constraint(
            model,
            variables["center_y2"],
            plot["length"],
            y_region,
        )
    )

    return horizontal_count + vertical_count


def _apply_hard_sequence_constraint(
    context,
    relationship,
    requirement_index,
):

    pairs = get_sequence_ordered_pairs(
        relationship
    )

    direction = relationship["direction"]

    location = relationship.get("location")

    ordering_constraints = 0

    regional_constraints = 0

    for first_id, second_id in pairs:

        ordering_constraints += (
            add_sequence_pair_constraint(
                context,
                first_id,
                second_id,
                direction,
            )
        )

    if location is not None:

        for room_id in relationship["rooms"]:

            regional_constraints += (
                add_sequence_room_region_constraints(
                    context,
                    room_id,
                    location,
                )
            )

    record = {
        "category": SEQUENCE_CONSTRAINT_CATEGORY,
        "type": "ordered_sequence",
        "constraint_id": f"sequence_{requirement_index + 1}",
        "requirement_index": requirement_index,
        "rooms": deepcopy(relationship["rooms"]),
        "direction": direction,
        "location": location,
        "priority": "hard",
        "ordered_pairs": [
            list(pair) for pair in pairs
        ],
        "room_count": len(relationship["rooms"]),
        "ordering_constraints": ordering_constraints,
        "regional_constraints": regional_constraints,
        "total_mathematical_constraints": (
            ordering_constraints + regional_constraints
        ),
        "regional_placement_required": location is not None,
        "region_reference_frame": "plot",
        "region_placement_mode": "room_center",
        "mandatory": True,
        "constraint_added": True,
        "requires_adjacency": False,
        "requires_direct_access": False,
        "unit": "inch",
    }

    context["constraint_registry"].append(record)

    return deepcopy(record)


def add_hard_sequence_constraint(
    context,
    relationship,
):

    validate_hard_sequence_relationship(
        context,
        relationship,
    )

    if context.get("sequence_batch_initialized"):
        raise ValueError(
            "Sequence batch already initialized."
        )

    requirements = context.setdefault(
        "individual_sequence_requirements",
        [],
    )

    record = _apply_hard_sequence_constraint(
        context,
        relationship,
        requirement_index=len(requirements),
    )

    requirements.append(deepcopy(relationship))

    return record

# ============================================================
# SEQUENCE CONTRADICTION DETECTION
# ============================================================

def analyze_sequence_compatibility(
    context,
    relationships,
):

    if not isinstance(relationships, list):
        raise ValueError("Sequences must be a list.")

    graphs = {
        "horizontal": {},
        "vertical": {},
    }

    for relationship in relationships:

        validate_hard_sequence_relationship(
            context,
            relationship,
        )

        direction = relationship["direction"]

        axis = (
            "horizontal"
            if direction in (
                "left_to_right",
                "right_to_left",
            )
            else "vertical"
        )

        graph = graphs[axis]

        for first, second in get_sequence_ordered_pairs(
            relationship
        ):

            if direction in (
                "right_to_left",
                "front_to_rear",
            ):
                first, second = second, first

            graph.setdefault(first, set()).add(second)

            graph.setdefault(second, set())

    def find_cycle(graph):

        visiting = set()

        visited = set()

        path = []

        def dfs(node):

            if node in visiting:

                start = path.index(node)

                return path[start:] + [node]

            if node in visited:
                return None

            visiting.add(node)

            path.append(node)

            for neighbor in sorted(graph[node]):

                cycle = dfs(neighbor)

                if cycle is not None:
                    return cycle

            path.pop()

            visiting.remove(node)

            visited.add(node)

            return None

        for node in sorted(graph):

            cycle = dfs(node)

            if cycle is not None:
                return cycle

        return None

    conflicts = []

    for axis, graph in graphs.items():

        cycle = find_cycle(graph)

        if cycle is not None:

            conflicts.append({
                "type": "ordering_cycle",
                "axis": axis,
                "cycle": cycle,
            })

    return {
        "success": not conflicts,
        "compatible": not conflicts,
        "conflict_count": len(conflicts),
        "conflicts": conflicts,
        "full_spatial_feasibility_proven": False,
    }


# ============================================================
# BATCH SEQUENCE ENFORCEMENT
# ============================================================

def add_all_hard_sequence_constraints(
    context,
    relationships,
):

    validate_distance_variable_prerequisites(context)

    if (
        context.get("sequence_batch_initialized")
        or context.get("individual_sequence_requirements")
        or get_applied_sequence_constraints(context)
    ):
        raise ValueError(
            "Sequence constraints already initialized."
        )

    compatibility = analyze_sequence_compatibility(
        context,
        relationships,
    )

    if not compatibility["compatible"]:

        raise ValueError(
            "Contradictory sequence requirements: "
            + str(compatibility["conflicts"])
        )

    records = []

    for index, relationship in enumerate(relationships):

        records.append(
            _apply_hard_sequence_constraint(
                context,
                relationship,
                requirement_index=index,
            )
        )

    information = {
        "version": SEQUENCE_VERSION,
        "initialized": True,
        "original_requirements": deepcopy(relationships),
        "total_requirements": len(relationships),
        "total_ordering_constraints": sum(
            record["ordering_constraints"]
            for record in records
        ),
        "total_regional_constraints": sum(
            record["regional_constraints"]
            for record in records
        ),
        "total_mathematical_constraints": sum(
            record["total_mathematical_constraints"]
            for record in records
        ),
        "compatibility": compatibility,
        "records": deepcopy(records),
    }

    context["sequence_batch_initialized"] = True

    context["sequence_batch_information"] = information

    return deepcopy(information)


def get_expected_sequence_requirements(context):

    if context.get("sequence_batch_initialized"):

        return deepcopy(
            context["sequence_batch_information"][
                "original_requirements"
            ]
        )

    return deepcopy(
        context.get(
            "individual_sequence_requirements",
            [],
        )
    )


def get_sequence_constraint_summary(context):

    records = get_applied_sequence_constraints(
        context
    )

    return {
        "version": SEQUENCE_VERSION,
        "total_hard_sequence_requirements": len(records),
        "regional_sequence_requirements": sum(
            record["regional_placement_required"]
            for record in records
        ),
        "total_ordering_constraints": sum(
            record["ordering_constraints"]
            for record in records
        ),
        "total_regional_constraints": sum(
            record["regional_constraints"]
            for record in records
        ),
        "total_mathematical_constraints": sum(
            record["total_mathematical_constraints"]
            for record in records
        ),
        "batch_initialized": context.get(
            "sequence_batch_initialized",
            False,
        ),
        "soft_optimization_implemented": False,
        "requirements": records,
        "unit": "inch",
    }

# ============================================================
# INDEPENDENT SEQUENCE GEOMETRY VERIFICATION
# ============================================================

def evaluate_sequence_axis_region(
    center2,
    dimension,
    region_index,
):

    if region_index is None:
        return True

    scaled_center = 3 * center2

    if region_index == 0:
        return scaled_center <= 2 * dimension

    if region_index == 1:
        return (
            2 * dimension
            <= scaled_center
            <= 4 * dimension
        )

    if region_index == 2:
        return scaled_center >= 4 * dimension

    raise ValueError("Invalid region index.")


def evaluate_sequence_room_region(
    rectangle,
    plot,
    location,
):

    rectangle = normalize_distance_rectangle(
        rectangle
    )

    center_x2 = (
        2 * rectangle["x"] + rectangle["width"]
    )

    center_y2 = (
        2 * rectangle["y"] + rectangle["length"]
    )

    x_region, y_region = (
        SEQUENCE_REGION_RULES[location]
    )

    horizontal_valid = evaluate_sequence_axis_region(
        center_x2,
        plot["width"],
        x_region,
    )

    vertical_valid = evaluate_sequence_axis_region(
        center_y2,
        plot["length"],
        y_region,
    )

    return {
        "location": location,
        "center_x2": center_x2,
        "center_y2": center_y2,
        "horizontal_valid": horizontal_valid,
        "vertical_valid": vertical_valid,
        "satisfied": horizontal_valid and vertical_valid,
    }


def evaluate_sequence_requirement(
    rectangles,
    plot,
    relationship,
):

    pair_evaluations = []

    regional_evaluations = []

    direction = relationship["direction"]

    location = relationship.get("location")

    try:

        normalized = {
            room_id: normalize_distance_rectangle(
                rectangles[room_id]
            )
            for room_id in relationship["rooms"]
        }

        first_key, second_key, operator = (
            SEQUENCE_DIRECTION_RULES[direction]
        )

        for first_id, second_id in get_sequence_ordered_pairs(
            relationship
        ):

            first_value = normalized[first_id][first_key]

            second_value = normalized[second_id][second_key]

            gap = (
                second_value - first_value
                if operator == "<="
                else first_value - second_value
            )

            pair_evaluations.append({
                "first": first_id,
                "second": second_id,
                "direction": direction,
                "gap": gap,
                "violation_distance": max(0, -gap),
                "satisfied": gap >= 0,
                "unit": "inch",
            })

        if location is not None:

            for room_id in relationship["rooms"]:

                evaluation = evaluate_sequence_room_region(
                    normalized[room_id],
                    plot,
                    location,
                )

                evaluation["room_id"] = room_id

                regional_evaluations.append(evaluation)

    except (KeyError, ValueError, TypeError) as error:

        return {
            "success": False,
            "satisfied": False,
            "geometry_valid": False,
            "ordering_satisfied": False,
            "regional_placement_satisfied": False,
            "pair_evaluations": pair_evaluations,
            "regional_evaluations": regional_evaluations,
            "error": str(error),
        }

    ordering_satisfied = all(
        evaluation["satisfied"]
        for evaluation in pair_evaluations
    )

    regional_satisfied = all(
        evaluation["satisfied"]
        for evaluation in regional_evaluations
    )

    satisfied = ordering_satisfied and regional_satisfied

    return {
        "success": satisfied,
        "satisfied": satisfied,
        "geometry_valid": True,
        "rooms": deepcopy(relationship["rooms"]),
        "direction": direction,
        "location": location,
        "ordering_satisfied": ordering_satisfied,
        "regional_placement_satisfied": regional_satisfied,
        "pair_evaluations": pair_evaluations,
        "regional_evaluations": regional_evaluations,
        "maximum_ordering_violation": max(
            (
                evaluation["violation_distance"]
                for evaluation in pair_evaluations
            ),
            default=0,
        ),
        "unit": "inch",
    }


def verify_sequence_geometry(
    rectangles,
    plot,
    relationships,
):

    evaluations = [
        evaluate_sequence_requirement(
            rectangles,
            plot,
            relationship,
        )
        for relationship in relationships
    ]

    total = len(evaluations)

    satisfied = sum(
        evaluation["satisfied"]
        for evaluation in evaluations
    )

    return {
        "success": satisfied == total,
        "verification_performed": total > 0,
        "total_requirements": total,
        "satisfied_requirements": satisfied,
        "violated_requirements": total - satisfied,
        "satisfaction_percentage": (
            100.0 * satisfied / total
            if total else None
        ),
        "evaluations": evaluations,
        "unit": "inch",
    }


# ============================================================
# SEQUENCE REGISTRY COVERAGE
# ============================================================

def verify_sequence_constraint_coverage(
    context,
    relationships,
):

    records = get_applied_sequence_constraints(
        context
    )

    violations = []

    if len(records) != len(relationships):

        violations.append(
            "Incorrect sequence requirement count."
        )

    for index, relationship in enumerate(relationships):

        validate_hard_sequence_relationship(
            context,
            relationship,
        )

        matches = [
            record
            for record in records
            if record.get("requirement_index") == index
        ]

        if len(matches) != 1:

            violations.append(
                f"Missing or duplicate requirement {index}."
            )

            continue

        record = matches[0]

        rooms = relationship["rooms"]

        location = relationship.get("location")

        ordering_count = len(rooms) - 1

        regional_count = 0

        if location is not None:

            region_indices = SEQUENCE_REGION_RULES[
                location
            ]

            regional_count = len(rooms) * sum(
                0 if value is None
                else 2 if value == 1
                else 1
                for value in region_indices
            )

        expected_fields = {
            "constraint_id": f"sequence_{index + 1}",
            "type": "ordered_sequence",
            "rooms": rooms,
            "direction": relationship["direction"],
            "location": location,
            "priority": "hard",
            "ordered_pairs": [
                list(pair)
                for pair in get_sequence_ordered_pairs(
                    relationship
                )
            ],
            "room_count": len(rooms),
            "ordering_constraints": ordering_count,
            "regional_constraints": regional_count,
            "total_mathematical_constraints": (
                ordering_count + regional_count
            ),
            "regional_placement_required": location is not None,
            "region_reference_frame": "plot",
            "region_placement_mode": "room_center",
            "mandatory": True,
            "constraint_added": True,
            "requires_adjacency": False,
            "requires_direct_access": False,
            "unit": "inch",
        }

        for key, expected in expected_fields.items():

            if record.get(key) != expected:

                violations.append(
                    f"Requirement {index}: incorrect {key}"
                )

    return {
        "success": not violations,
        "expected_requirements": len(relationships),
        "registered_requirements": len(records),
        "violation_count": len(violations),
        "violations": violations,
    }


def verify_solved_hard_sequence_constraints(
    context,
    solver,
    relationships=None,
):

    validate_solved_distance_context(
        context,
        solver,
    )

    stored_requirements = (
        get_expected_sequence_requirements(context)
    )

    if relationships is None:
        relationships = stored_requirements

    requirements_match = (
        relationships == stored_requirements
    )

    coverage = verify_sequence_constraint_coverage(
        context,
        relationships,
    )

    rectangles = {
        room_id: extract_distance_verification_rectangle(
            context,
            solver,
            room_id,
        )
        for room_id in context["room_ids"]
    }

    geometry = verify_sequence_geometry(
        rectangles,
        context["plot"],
        relationships,
    )

    return {
        "success": (
            requirements_match
            and coverage["success"]
            and geometry["success"]
        ),
        "original_requirements_match": requirements_match,
        "constraint_coverage_verified": coverage["success"],
        "geometry_verified": geometry["success"],
        "total_requirements": geometry["total_requirements"],
        "satisfied_requirements": geometry[
            "satisfied_requirements"
        ],
        "violated_requirements": geometry[
            "violated_requirements"
        ],
        "satisfaction_percentage": geometry[
            "satisfaction_percentage"
        ],
        "geometry_report": geometry,
        "coverage_report": coverage,
        "unit": "inch",
    }

# ============================================================
# UNIFIED ADVANCED SPATIAL SOLVER
# Stage 4 - Milestone 7 - Integration
# ============================================================

ADVANCED_SOLVER_VERSION = "1.0"

ADVANCED_SOLVER_RELATIONSHIP_TYPES = (
    "near",
    "far_from",
    "between",
    "ordered_sequence",
)


def collect_advanced_solver_requirements(context):

    available_ids = set(context["room_ids"])

    prepared = context[
        "prepared_inputs"
    ]["relationships"]

    requirements = {
        "hard": {
            relationship_type: []
            for relationship_type
            in ADVANCED_SOLVER_RELATIONSHIP_TYPES
        },
        "soft": {
            relationship_type: []
            for relationship_type
            in ADVANCED_SOLVER_RELATIONSHIP_TYPES
        },
    }

    for priority in ("hard", "soft"):

        for relationship in prepared[priority]:

            relationship_type = relationship["type"]

            if (
                relationship_type
                not in ADVANCED_SOLVER_RELATIONSHIP_TYPES
            ):
                continue

            normalized = prepare_advanced_relationship(
                relationship,
                available_ids,
            )

            requirements[priority][
                relationship_type
            ].append(normalized)

    return requirements


def get_advanced_requirement_counts(requirements):

    hard_counts = {
        relationship_type: len(records)
        for relationship_type, records
        in requirements["hard"].items()
    }

    soft_counts = {
        relationship_type: len(records)
        for relationship_type, records
        in requirements["soft"].items()
    }

    return {
        "hard": hard_counts,
        "soft": soft_counts,
        "total_hard": sum(hard_counts.values()),
        "total_soft": sum(soft_counts.values()),
        "total_advanced": (
            sum(hard_counts.values())
            + sum(soft_counts.values())
        ),
    }

# ============================================================
# ADVANCED CONSTRAINT INITIALIZATION
# ============================================================

def initialize_advanced_solver_constraints(context):

    if context.get("advanced_solver_model"):
        raise ValueError(
            "Advanced solver already initialized."
        )

    if not context.get(
        "connectivity_model", {}
    ).get("initialized"):

        raise ValueError(
            "Connectivity model must be initialized first."
        )

    requirements = (
        collect_advanced_solver_requirements(context)
    )

    hard = requirements["hard"]

    counts = get_advanced_requirement_counts(
        requirements
    )

    # Preliminary sequence contradiction check.

    compatibility = analyze_sequence_compatibility(
        context,
        hard["ordered_sequence"],
    )

    if not compatibility["compatible"]:

        raise ValueError(
            "Contradictory ordered sequences: "
            + str(compatibility["conflicts"])
        )

    # Near and far-from share distance variables.

    add_all_hard_proximity_constraints(
        context,
        hard["near"],
        hard["far_from"],
    )

    # Intermediate room placement.

    add_all_hard_between_constraints(
        context,
        hard["between"],
    )

    # Ordered and regional placement.

    add_all_hard_sequence_constraints(
        context,
        hard["ordered_sequence"],
    )

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            "Invalid advanced CP-SAT model: "
            + validation_error
        )

    context["advanced_solver_requirements"] = deepcopy(
        requirements
    )

    context["advanced_solver_model"] = {
        "version": ADVANCED_SOLVER_VERSION,
        "initialized": True,
        "model_valid": True,
        "requirement_counts": counts,
        "fundamental_geometry_implemented": True,
        "directional_constraints_implemented": True,
        "connectivity_constraints_implemented": True,
        "near_constraints_implemented": True,
        "far_from_constraints_implemented": True,
        "between_constraints_implemented": True,
        "sequence_constraints_implemented": True,
        "soft_optimization_implemented": False,
        "doors_implemented": False,
        "circulation_implemented": False,
    }

    return context


def build_advanced_geometry_model(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
):

    context = build_connectivity_geometry_model(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    initialize_advanced_solver_constraints(
        context
    )

    return context

# ============================================================
# CONSOLIDATED ADVANCED GEOMETRY VERIFICATION
# ============================================================

def verify_advanced_geometry(context, solver):

    validate_solved_distance_context(
        context,
        solver,
    )

    if not context.get(
        "advanced_solver_model", {}
    ).get("initialized"):

        raise ValueError(
            "Advanced solver not initialized."
        )

    # Recollect requirements from the prepared specification.
    # Do not rely exclusively on constraint registry metadata.

    requirements = (
        collect_advanced_solver_requirements(context)
    )

    hard = requirements["hard"]

    requirements_match = (
        requirements
        == context["advanced_solver_requirements"]
    )

    connectivity = (
        verify_combined_connectivity_solution(
            context,
            solver,
        )
    )

    near_report = (
        verify_solved_hard_near_constraints(
            context,
            solver,
            hard["near"],
        )
    )

    far_report = (
        verify_solved_hard_far_from_constraints(
            context,
            solver,
            hard["far_from"],
        )
    )

    between_report = (
        verify_solved_hard_between_constraints(
            context,
            solver,
            hard["between"],
        )
    )

    sequence_report = (
        verify_solved_hard_sequence_constraints(
            context,
            solver,
            hard["ordered_sequence"],
        )
    )

    distance_report = (
        verify_all_solved_room_pair_distances(
            context,
            solver,
        )
    )

    layer_results = {
        "original_requirements_preserved":
            requirements_match,

        "fundamental_geometry":
            connectivity["fundamental_verified"],

        "directional_geometry":
            connectivity["directional_verified"],

        "mandatory_connectivity":
            connectivity["mandatory_connectivity_verified"],

        "connectivity_coverage":
            connectivity["constraint_coverage_verified"],

        "distance_geometry":
            distance_report["success"],

        "near":
            near_report["success"],

        "far_from":
            far_report["success"],

        "between":
            between_report["success"],

        "ordered_sequence":
            sequence_report["success"],
    }

    failed_layers = [
        layer
        for layer, passed in layer_results.items()
        if not passed
    ]

    counts = get_advanced_requirement_counts(
        requirements
    )

    all_hard_geometry_verified = not failed_layers

    return {
        "version": ADVANCED_SOLVER_VERSION,

        "success": all_hard_geometry_verified,

        "verification_performed": True,

        "all_supported_hard_geometry_verified":
            all_hard_geometry_verified,

        "total_verification_layers":
            len(layer_results),

        "passed_verification_layers":
            sum(layer_results.values()),

        "failed_verification_layers":
            failed_layers,

        "layer_results":
            layer_results,

        "requirement_counts":
            counts,

        "soft_optimization_implemented": False,

        "doors_verified": False,

        "circulation_verified": False,

        "complete_architectural_usability_verified":
            False,

        "reports": {
            "connectivity": connectivity,
            "distance": distance_report,
            "near": near_report,
            "far_from": far_report,
            "between": between_report,
            "ordered_sequence": sequence_report,
        },

        "unit": "inch",
    }

# ============================================================
# ADVANCED GEOMETRY EXPORT
# ============================================================

def export_advanced_room_geometry(context, solver):

    validate_solved_distance_context(
        context,
        solver,
    )

    rectangles = extract_solved_room_rectangles(
        context,
        solver,
    )

    exported_rooms = []

    for rectangle in rectangles:

        room_id = rectangle["room_id"]

        room = context["room_lookup"][room_id]

        x = rectangle["x"]

        y = rectangle["y"]

        width = rectangle["width"]

        length = rectangle["length"]

        area = width * length

        exported_rooms.append({
            "room_id": room_id,

            "room_type": rectangle["room_type"],

            "size": room.get("size"),

            "is_learned_room":
                room["is_learned_room"],

            "is_architectural_space":
                room["is_architectural_space"],

            "is_outdoor_space":
                room["is_outdoor_space"],

            "attached_to":
                room.get("attached_to"),

            "geometry_inches": {
                "x": x,
                "y": y,
                "width": width,
                "length": length,
                "x_end": x + width,
                "y_end": y + length,
                "area": area,
            },

            "geometry_feet": {
                "x": x / 12,
                "y": y / 12,
                "width": width / 12,
                "length": length / 12,
                "x_end": (x + width) / 12,
                "y_end": (y + length) / 12,
                "area_sqft": area / 144,
            },

            "geometry_normalized": {
                "center_x": (
                    x + width / 2
                ) / context["plot"]["width"],

                "center_y": (
                    y + length / 2
                ) / context["plot"]["length"],

                "width": (
                    width / context["plot"]["width"]
                ),

                "length": (
                    length / context["plot"]["length"]
                ),
            },
        })

    return exported_rooms


def export_advanced_geometry(context, solver):

    rooms = export_advanced_room_geometry(
        context,
        solver,
    )

    building = extract_solved_building_footprint(
        context,
        solver,
    )

    plot_area = context["plot"]["area"]

    indoor_area = sum(
        room["geometry_inches"]["area"]
        for room in rooms
        if not room["is_outdoor_space"]
    )

    outdoor_area = sum(
        room["geometry_inches"]["area"]
        for room in rooms
        if room["is_outdoor_space"]
    )

    total_room_area = indoor_area + outdoor_area

    return {
        "plot": deepcopy(context["plot"]),

        "building_footprint": building,

        "rooms": rooms,

        "coordinate_system": deepcopy(
            COORDINATE_SYSTEM
        ),

        "area_summary": {
            "plot_area_sqft": plot_area / 144,

            "indoor_room_area_sqft":
                indoor_area / 144,

            "outdoor_room_area_sqft":
                outdoor_area / 144,

            "total_room_area_sqft":
                total_room_area / 144,

            "building_footprint_area_sqft":
                building["area"] / 144,

            "unallocated_building_area_sqft": (
                building["area"] - indoor_area
            ) / 144,

            "unallocated_plot_area_sqft": (
                plot_area - total_room_area
            ) / 144,

            "room_utilization_percentage": (
                100.0 * total_room_area / plot_area
            ),
        },

        "unit": "inch",

        "area_unit": "square_inch",
    }

# ============================================================
# UNIFIED ADVANCED SOLVER EXECUTION
# ============================================================

def execute_advanced_geometry_solver(
    context,
    include_detailed_verification=False,
):

    if not context.get(
        "advanced_solver_model", {}
    ).get("initialized"):

        raise ValueError(
            "Advanced solver model not initialized."
        )

    solver = create_cp_sat_solver(
        context["config"]
    )

    status = solver.solve(
        context["model"]
    )

    status_name = solver.status_name(status)

    statistics = get_solver_execution_statistics(
        solver
    )

    response = {
        "version": ADVANCED_SOLVER_VERSION,

        "success": False,

        "status": status_name,

        "solver_status": status_name,

        "geometry": None,

        "verification": None,

        "statistics": statistics,

        "requirement_counts": deepcopy(
            context["advanced_solver_model"][
                "requirement_counts"
            ]
        ),

        "soft_optimization_implemented": False,

        "architectural_partition_implemented": False,

        "doors_implemented": False,

        "housetune_integrated": False,
    }

    if status == cp_model.INFEASIBLE:

        response["message"] = (
            "No geometry satisfies all mandatory "
            "requirements under the current model."
        )

        return response

    if status == cp_model.UNKNOWN:

        response["message"] = (
            "The solver did not establish feasibility "
            "or infeasibility within its search limits."
        )

        return response

    if status == cp_model.MODEL_INVALID:

        response["message"] = (
            "The mathematical model is invalid."
        )

        return response

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE,
    ):

        response["message"] = (
            "Unexpected solver status."
        )

        return response

    verification = verify_advanced_geometry(
        context,
        solver,
    )

    if include_detailed_verification:

        response["verification"] = verification

    else:

        response["verification"] = {
            key: deepcopy(value)
            for key, value in verification.items()
            if key != "reports"
        }

    if not verification["success"]:

        response["status"] = "VERIFICATION_FAILED"

        response["message"] = (
            "A solver solution was found but failed "
            "independent verification."
        )

        return response

    response["geometry"] = export_advanced_geometry(
        context,
        solver,
    )

    response["success"] = True

    response["status"] = "SUCCESS"

    response["message"] = (
        "Verified spatial geometry generated successfully."
    )

    return response


def solve_advanced_geometry(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
    include_detailed_verification=False,
):

    context = build_advanced_geometry_model(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    return execute_advanced_geometry_solver(
        context,
        include_detailed_verification=(
            include_detailed_verification
        ),
    )


def safely_solve_advanced_geometry(
    raw_spec,
    config=None,
    geometry_priors=None,
    physical_priors=None,
    include_detailed_verification=False,
    include_error_details=False,
):

    try:

        context = build_advanced_geometry_model(
            raw_spec,
            config=config,
            geometry_priors=geometry_priors,
            physical_priors=physical_priors,
        )

    except ValueError as error:

        response = {
            "success": False,
            "status": "MODEL_BUILD_REJECTED",
            "solver_status": None,
            "geometry": None,
            "verification": None,
            "message": str(error),
        }

        return response

    except Exception as error:

        response = {
            "success": False,
            "status": "INTERNAL_ERROR",
            "geometry": None,
            "verification": None,
            "message": "Advanced model construction failed.",
        }

        if include_error_details:

            response["error_details"] = repr(error)

        return response

    try:

        return execute_advanced_geometry_solver(
            context,
            include_detailed_verification=(
                include_detailed_verification
            ),
        )

    except Exception as error:

        response = {
            "success": False,
            "status": "EXECUTION_ERROR",
            "geometry": None,
            "verification": None,
            "message": "Advanced solver execution failed.",
        }

        if include_error_details:

            response["error_details"] = repr(error)

        return response

