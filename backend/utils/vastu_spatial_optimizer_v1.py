
"""
HousePlan AI - Optional Vastu Spatial Optimizer V1
"""

from copy import deepcopy

from utils.vastu_schema_v1 import (
    validate_vastu_preferences,
)

from utils.vastu_knowledge_base_v1 import (
    load_vastu_knowledge_base,
    get_vastu_rule_by_room,
)

from utils.vastu_direction_mapper_v1 import (
    get_direction_matrix,
)

from utils.spatial_optimization_v1 import (
    register_optimization_penalty,
)


OPTIMIZER_VERSION = "1.0"

VASTU_CATEGORY = "vastu_direction"

VASTU_MODE_WEIGHTS = {
    "flexible": 3,
    "balanced": 8,
    "strict": 15,
}

STRICT_ROOM_TYPES = {
    "MasterRoom",
    "Kitchen",
    "PoojaRoom",
}


# =========================================================
# 1. Prepare optional preferences
# =========================================================

def prepare_vastu_specification(
    raw_spec,
    vastu_preferences=None,
):

    preferences = validate_vastu_preferences(
        vastu_preferences or {}
    )

    if not preferences["enabled"]:
        return raw_spec, preferences

    specification = deepcopy(raw_spec)

    existing_facing = specification["plot"].get(
        "facing"
    )

    selected_facing = preferences["plot_facing"]

    if existing_facing is not None:

        if (
            str(existing_facing).strip().lower()
            != selected_facing
        ):
            raise ValueError(
                "Vastu facing conflicts with "
                "the architectural plot facing."
            )

    specification["plot"]["facing"] = (
        selected_facing
    )

    return specification, preferences


# =========================================================
# 2. Direction penalties
# =========================================================

def get_direction_penalty(direction, rule):

    if direction in rule["preferred_directions"]:
        return 0

    if direction in rule["alternative_directions"]:
        return 3

    if direction in rule["discouraged_directions"]:
        return 10

    return 6


# =========================================================
# 3. Grid axis constraints
# =========================================================

def add_axis_zone_constraints(
    model,
    center2,
    origin,
    dimension,
    zone_index,
    indicator,
):

    relative_center = (
        3 * center2 - 6 * origin
    )

    lower = 2 * zone_index * dimension

    upper = (
        2 * (zone_index + 1) * dimension
    )

    model.add(
        relative_center >= lower
    ).only_enforce_if(indicator)

    if zone_index == 2:

        model.add(
            relative_center <= upper
        ).only_enforce_if(indicator)

    else:

        model.add(
            relative_center <= upper - 1
        ).only_enforce_if(indicator)


# =========================================================
# 4. Reference rectangle
# =========================================================

def get_room_reference(context, room_id):

    room = context["room_lookup"][room_id]

    if room["is_outdoor_space"]:

        return {
            "x": 0,
            "y": 0,
            "width": context["plot"]["width"],
            "length": context["plot"]["length"],
        }

    return context["building_variables"]


# =========================================================
# 5. Create nine directional indicators
# =========================================================

def create_room_direction_indicators(
    context,
    room_id,
    plot_facing,
):

    model = context["model"]

    variables = context["room_variables"][room_id]

    reference = get_room_reference(
        context,
        room_id,
    )

    matrix = get_direction_matrix(plot_facing)

    indicators = {}

    for row in range(3):

        for column in range(3):

            direction = matrix[row][column]

            indicator = model.new_bool_var(
                f"vastu_{room_id}_{direction}"
            )

            add_axis_zone_constraints(
                model=model,
                center2=variables["center_x2"],
                origin=reference["x"],
                dimension=reference["width"],
                zone_index=column,
                indicator=indicator,
            )

            add_axis_zone_constraints(
                model=model,
                center2=variables["center_y2"],
                origin=reference["y"],
                dimension=reference["length"],
                zone_index=row,
                indicator=indicator,
            )

            indicators[direction] = indicator

    model.add_exactly_one(
        list(indicators.values())
    )

    return indicators


# =========================================================
# 6. Register individual room penalty
# =========================================================

def add_room_vastu_penalty(
    context,
    room_id,
    rule,
    preferences,
):

    model = context["model"]

    indicators = create_room_direction_indicators(
        context,
        room_id,
        preferences["plot_facing"],
    )

    penalty_name = f"vastu_{room_id}_penalty"

    penalty = model.new_int_var(
        0,
        10,
        penalty_name,
    )

    model.add(
        penalty == sum(
            indicator * get_direction_penalty(
                direction,
                rule,
            )
            for direction, indicator
            in indicators.items()
        )
    )

    register_optimization_penalty(
        context=context,
        category=VASTU_CATEGORY,
        name=penalty_name,
        variable=penalty,
        upper_bound=10,
        importance=rule["weight"],
        normalization_base=10,
    )

    strict_applied = False

    if (
        preferences["mode"] == "strict"
        and rule["room_type"] in STRICT_ROOM_TYPES
    ):

        model.add(
            sum(
                indicators[direction]
                for direction
                in rule["preferred_directions"]
            ) == 1
        )

        strict_applied = True

    return {
        "room_id": room_id,
        "room_type": rule["room_type"],
        "rule_id": rule["id"],
        "indicators": indicators,
        "penalty": penalty,
        "strict_applied": strict_applied,
        "preferred_directions": (
            rule["preferred_directions"]
        ),
    }


# =========================================================
# 7. Main optional integration
# =========================================================

def add_vastu_optimization(
    context,
    vastu_preferences=None,
):

    preferences = validate_vastu_preferences(
        vastu_preferences or {}
    )

    # Critical: do not modify the existing model
    # when the user has not enabled Vastu.

    if not preferences["enabled"]:
        return context

    if context.get("vastu_initialized"):
        raise ValueError(
            "Vastu optimization already initialized."
        )

    if not context.get("optimization_initialized"):
        raise ValueError(
            "Initialize spatial optimization first."
        )

    if (
        context["plot"].get("facing")
        != preferences["plot_facing"]
    ):
        raise ValueError(
            "Solver plot facing does not match "
            "the selected Vastu orientation."
        )

    knowledge_base = load_vastu_knowledge_base()

    context["optimization_weights"][
        VASTU_CATEGORY
    ] = VASTU_MODE_WEIGHTS[
        preferences["mode"]
    ]

    records = []

    for room_id in context["room_ids"]:

        room = context["room_lookup"][room_id]

        rule = get_vastu_rule_by_room(
            knowledge_base,
            room["type"],
        )

        if rule is None:
            continue

        record = add_room_vastu_penalty(
            context=context,
            room_id=room_id,
            rule=rule,
            preferences=preferences,
        )

        records.append(record)

    context["vastu_initialized"] = True

    context["vastu_preferences"] = deepcopy(
        preferences
    )

    context["vastu_records"] = records

    validation_error = context["model"].validate()

    if validation_error:
        raise ValueError(
            "Invalid Vastu optimization model: "
            + validation_error
        )

    return context
