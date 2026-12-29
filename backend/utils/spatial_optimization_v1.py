
"""
HousePlan AI - Spatial Optimization V1

Optimizes geometry while preserving all mandatory
spatial constraints.
"""

from copy import deepcopy

from ortools.sat.python import cp_model

from utils.spatial_constraint_solver_v1 import (
    build_advanced_geometry_model,
    create_cp_sat_solver,
    create_room_pair_distance_variables,
    create_reified_contact_variables,
    get_between_placement_alternatives,
    add_between_alternative_constraints,
    verify_advanced_geometry,
    export_advanced_geometry,
    get_solver_execution_statistics,
)


OPTIMIZATION_VERSION = "1.0"

PENALTY_SCALE = 1000

DEFAULT_OPTIMIZATION_WEIGHTS = {
    "preferred_dimensions": 3,
    "preferred_area": 2,
    "explicit_dimensions": 10,
    "explicit_area": 10,
    "directional": 8,
    "regional": 8,
    "proximity": 8,
    "connectivity": 8,
    "between": 8,
    "sequence": 8,
    "compactness": 3,
    "alignment": 1,
}


def initialize_optimization_context(
    context,
    weights=None,
):

    if context.get("optimization_initialized"):
        raise ValueError(
            "Optimization already initialized."
        )

    final_weights = deepcopy(
        DEFAULT_OPTIMIZATION_WEIGHTS
    )

    if weights is not None:

        for key, value in weights.items():

            if key not in final_weights:
                raise ValueError(
                    f"Unknown optimization weight: {key}"
                )

            if (
                type(value) is not int
                or not 0 <= value <= 100
            ):
                raise ValueError(
                    "Weights must be integers from 0 to 100."
                )

            final_weights[key] = value

    context["optimization_weights"] = final_weights

    context["optimization_penalties"] = []

    context["optimization_initialized"] = True

    return context


def create_positive_penalty(
    context,
    expression,
    upper_bound,
    name,
):

    model = context["model"]

    penalty = model.new_int_var(
        0,
        upper_bound,
        name,
    )

    model.add_max_equality(
        penalty,
        [0, expression],
    )

    return penalty


def create_absolute_penalty(
    context,
    expression,
    upper_bound,
    name,
):

    model = context["model"]

    penalty = model.new_int_var(
        0,
        upper_bound,
        name,
    )

    model.add_abs_equality(
        penalty,
        expression,
    )

    return penalty


def register_optimization_penalty(
    context,
    category,
    name,
    variable,
    upper_bound,
    importance=1,
    normalization_base=None,
):

    if upper_bound <= 0:
        return

    base = (
        normalization_base
        if normalization_base is not None
        else upper_bound
    )

    base = max(1, base)

    model = context["model"]

    scaled_upper = (
        upper_bound * PENALTY_SCALE // base
    )

    scaled = model.new_int_var(
        0,
        scaled_upper,
        f"{name}_scaled",
    )

    model.add_division_equality(
        scaled,
        variable * PENALTY_SCALE,
        base,
    )

    weight = (
        context["optimization_weights"][category]
        * importance
    )

    context["optimization_penalties"].append({
        "category": category,
        "name": name,
        "variable": variable,
        "scaled_variable": scaled,
        "upper_bound": upper_bound,
        "normalization_base": base,
        "weight": weight,
    })


def get_requirement_importance(relationship):

    weight = relationship.get("weight")

    return 5 if weight is None else weight

# ============================================================
# ROOM DIMENSION AND AREA OPTIMIZATION
# ============================================================

def add_quantity_preference(
    context,
    variable,
    target,
    mode,
    upper_bound,
    category,
    name,
    importance=1,
):

    penalty_bound = max(
        upper_bound,
        target,
        1,
    )

    if mode in ("exact", "preferred"):

        penalty = create_absolute_penalty(
            context,
            variable - target,
            penalty_bound,
            name,
        )

    elif mode == "minimum":

        penalty = create_positive_penalty(
            context,
            target - variable,
            penalty_bound,
            name,
        )

    elif mode == "maximum":

        penalty = create_positive_penalty(
            context,
            variable - target,
            penalty_bound,
            name,
        )

    else:

        raise ValueError(
            f"Unsupported preference mode: {mode}"
        )

    register_optimization_penalty(
        context,
        category,
        name,
        penalty,
        penalty_bound,
        importance=importance,
        normalization_base=max(target, 1),
    )


def add_room_size_optimization(context):

    plot = context["plot"]

    quantity_limits = {
        "width": plot["width"],
        "length": plot["length"],
        "area": plot["area"],
    }

    for room_id in context["room_ids"]:

        room = context["room_lookup"][room_id]

        bounds = room["bounds"]

        variables = context["room_variables"][room_id]

        explicit_preferences = bounds.get(
            "soft_constraints",
            [],
        )

        explicit_quantities = {
            preference["quantity"]
            for preference in explicit_preferences
        }

        # Default dimension and area preferences.

        for quantity in ("width", "length", "area"):

            # Explicit preferences take precedence.

            if quantity in explicit_quantities:
                continue

            target = bounds[
                f"preferred_{quantity}"
            ]

            category = (
                "preferred_area"
                if quantity == "area"
                else "preferred_dimensions"
            )

            add_quantity_preference(
                context,
                variables[quantity],
                target,
                "preferred",
                quantity_limits[quantity],
                category,
                f"{room_id}_{quantity}_preference",
            )

        # Explicit user-defined soft requirements.

        for index, preference in enumerate(
            explicit_preferences
        ):

            quantity = preference["quantity"]

            if quantity not in quantity_limits:

                raise ValueError(
                    f"Unknown quantity: {quantity}"
                )

            category = (
                "explicit_area"
                if quantity == "area"
                else "explicit_dimensions"
            )

            add_quantity_preference(
                context,
                variables[quantity],
                preference["target"],
                preference["mode"],
                quantity_limits[quantity],
                category,
                f"{room_id}_explicit_{index}",
                importance=(
                    preference.get("weight") or 5
                ),
            )

    return context

# ============================================================
# SOFT DIRECTIONAL AND REGIONAL RELATIONSHIPS
# ============================================================

DIRECTIONAL_RULES = {
    "left_of": ("x_end", "x"),
    "right_of": ("x", "x_end"),
    "behind": ("y_end", "y"),
    "in_front_of": ("y", "y_end"),
}


REGIONAL_RULES = {
    "left": (0, None),
    "right": (2, None),
    "rear": (None, 0),
    "front": (None, 2),
    "center": (1, 1),
    "rear_left": (0, 0),
    "rear_right": (2, 0),
    "front_left": (0, 2),
    "front_right": (2, 2),
}


def add_soft_directional_penalty(
    context,
    relationship,
    name,
    category="directional",
):

    relationship_type = relationship["type"]

    source = context["room_variables"][
        relationship["source"]
    ]

    target = context["room_variables"][
        relationship["target"]
    ]

    first_key, second_key = DIRECTIONAL_RULES[
        relationship_type
    ]

    if relationship_type in (
        "left_of",
        "behind",
    ):

        expression = (
            source[first_key]
            - target[second_key]
        )

    else:

        expression = (
            target[second_key]
            - source[first_key]
        )

    upper_bound = (
        context["plot"]["width"]
        if relationship_type in (
            "left_of", "right_of"
        )
        else context["plot"]["length"]
    )

    penalty = create_positive_penalty(
        context,
        expression,
        upper_bound,
        name,
    )

    register_optimization_penalty(
        context,
        category,
        name,
        penalty,
        upper_bound,
        importance=get_requirement_importance(
            relationship
        ),
    )


def add_soft_region_axis(
    context,
    center2,
    dimension,
    region,
    name,
    importance,
    category="regional",
    origin=0,
    maximum_dimension=None,
):

    if region is None:
        return

    limit = (
        maximum_dimension
        if maximum_dimension is not None
        else dimension
    )

    relative_center = 3 * center2 - 6 * origin

    expressions = []

    if region == 0:

        expressions.append(
            relative_center - 2 * dimension
        )

    elif region == 1:

        expressions.extend([
            2 * dimension - relative_center,
            relative_center - 4 * dimension,
        ])

    elif region == 2:

        expressions.append(
            4 * dimension - relative_center
        )

    for index, expression in enumerate(expressions):

        penalty_name = f"{name}_{index}"

        penalty = create_positive_penalty(
            context,
            expression,
            10 * limit,
            penalty_name,
        )

        register_optimization_penalty(
            context,
            category,
            penalty_name,
            penalty,
            10 * limit,
            importance=importance,
            normalization_base=6 * limit,
        )


def add_soft_room_region(
    context,
    room_id,
    location,
    name,
    importance,
    category="regional",
    building_relative=False,
):

    variables = context["room_variables"][room_id]

    x_region, y_region = REGIONAL_RULES[
        location
    ]

    plot = context["plot"]

    if building_relative:

        building = context["building_variables"]

        x_origin = building["x"]
        y_origin = building["y"]

        width = building["width"]
        length = building["length"]

    else:

        x_origin = 0
        y_origin = 0

        width = plot["width"]
        length = plot["length"]

    add_soft_region_axis(
        context,
        variables["center_x2"],
        width,
        x_region,
        f"{name}_x",
        importance,
        category=category,
        origin=x_origin,
        maximum_dimension=plot["width"],
    )

    add_soft_region_axis(
        context,
        variables["center_y2"],
        length,
        y_region,
        f"{name}_y",
        importance,
        category=category,
        origin=y_origin,
        maximum_dimension=plot["length"],
    )

# ============================================================
# ADVANCED SOFT SPATIAL RELATIONSHIPS
# ============================================================

def add_soft_proximity_penalty(
    context,
    relationship,
    name,
):

    record = create_room_pair_distance_variables(
        context,
        relationship["source"],
        relationship["target"],
    )

    distance = record["distance"]

    threshold = relationship.get("distance")

    if threshold is None:

        threshold = (
            60
            if relationship["type"] == "near"
            else 120
        )

    upper_bound = max(
        context["plot"]["width"]
        + context["plot"]["length"],
        threshold,
        1,
    )

    if relationship["type"] == "near":

        expression = distance - threshold

    else:

        expression = threshold - distance

    penalty = create_positive_penalty(
        context,
        expression,
        upper_bound,
        name,
    )

    register_optimization_penalty(
        context,
        "proximity",
        name,
        penalty,
        upper_bound,
        importance=get_requirement_importance(
            relationship
        ),
    )


def add_soft_connectivity_penalty(
    context,
    relationship,
    name,
):

    record = create_reified_contact_variables(
        context,
        relationship["source"],
        relationship["target"],
    )

    model = context["model"]

    penalty = model.new_bool_var(name)

    model.add(
        penalty + record["contact_active"] == 1
    )

    register_optimization_penalty(
        context,
        "connectivity",
        name,
        penalty,
        1,
        importance=get_requirement_importance(
            relationship
        ),
    )


def add_soft_between_penalty(
    context,
    relationship,
    name,
):

    model = context["model"]

    alternatives = get_between_placement_alternatives(
        relationship
    )

    indicators = []

    for index, alternative in enumerate(
        alternatives
    ):

        indicator = model.new_bool_var(
            f"{name}_alternative_{index}"
        )

        add_between_alternative_constraints(
            context,
            alternative,
            indicator,
        )

        indicators.append(indicator)

    penalty = model.new_bool_var(
        f"{name}_violation"
    )

    # Either select a valid placement or accept a penalty.

    model.add(
        sum(indicators) + penalty == 1
    )

    register_optimization_penalty(
        context,
        "between",
        name,
        penalty,
        1,
        importance=get_requirement_importance(
            relationship
        ),
    )


SEQUENCE_DIRECTION_MAPPING = {
    "left_to_right": "left_of",
    "right_to_left": "right_of",
    "rear_to_front": "behind",
    "front_to_rear": "in_front_of",
}


def add_soft_sequence_penalty(
    context,
    relationship,
    name,
):

    rooms = relationship["rooms"]

    relationship_type = SEQUENCE_DIRECTION_MAPPING[
        relationship["direction"]
    ]

    importance = get_requirement_importance(
        relationship
    )

    for index, (first, second) in enumerate(
        zip(rooms, rooms[1:])
    ):

        binary_relationship = {
            "type": relationship_type,
            "source": first,
            "target": second,
            "weight": importance,
        }

        add_soft_directional_penalty(
            context,
            binary_relationship,
            f"{name}_pair_{index}",
            category="sequence",
        )

    location = relationship.get("location")

    if location is not None:

        for index, room_id in enumerate(rooms):

            add_soft_room_region(
                context,
                room_id,
                location,
                f"{name}_region_{index}",
                importance,
                category="sequence",
            )


def add_all_soft_relationship_penalties(context):

    relationships = context[
        "prepared_inputs"
    ]["relationships"]["soft"]

    for index, relationship in enumerate(
        relationships
    ):

        relationship_type = relationship["type"]

        name = (
            f"soft_{index}_{relationship_type}"
        )

        if relationship_type in DIRECTIONAL_RULES:

            add_soft_directional_penalty(
                context,
                relationship,
                name,
            )

        elif relationship_type in (
            "located_in",
            "central",
        ):

            room_id = relationship["source"]

            building_relative = (
                relationship_type == "central"
                and not context["room_lookup"][
                    room_id
                ]["is_outdoor_space"]
            )

            add_soft_room_region(
                context,
                room_id,
                relationship.get("location", "center"),
                name,
                get_requirement_importance(
                    relationship
                ),
                building_relative=building_relative,
            )

        elif relationship_type in (
            "near",
            "far_from",
        ):

            add_soft_proximity_penalty(
                context,
                relationship,
                name,
            )

        elif relationship_type in (
            "adjacent_to",
            "connected",
            "access",
        ):

            add_soft_connectivity_penalty(
                context,
                relationship,
                name,
            )

        elif relationship_type == "between":

            add_soft_between_penalty(
                context,
                relationship,
                name,
            )

        elif relationship_type == "ordered_sequence":

            add_soft_sequence_penalty(
                context,
                relationship,
                name,
            )

        else:

            raise ValueError(
                "Unsupported soft relationship: "
                + relationship_type
            )

    return context

# ============================================================
# BUILDING COMPACTNESS AND ROOM ALIGNMENT
# ============================================================

def add_building_compactness_penalty(context):

    indoor_ids = [
        room_id
        for room_id in context["room_ids"]
        if not context["room_lookup"][
            room_id
        ]["is_outdoor_space"]
    ]

    indoor_area = sum(
        context["room_variables"][room_id]["area"]
        for room_id in indoor_ids
    )

    building_area = context[
        "building_variables"
    ]["area"]

    plot_area = context["plot"]["area"]

    penalty = context["model"].new_int_var(
        0,
        plot_area,
        "unallocated_building_area",
    )

    context["model"].add(
        penalty == building_area - indoor_area
    )

    register_optimization_penalty(
        context,
        "compactness",
        "unallocated_building_area",
        penalty,
        plot_area,
    )


def add_room_alignment_penalties(context):

    relationships = context[
        "prepared_inputs"
    ]["relationships"]

    processed = set()

    for priority in ("hard", "soft"):

        for relationship in relationships[priority]:

            if relationship["type"] != "ordered_sequence":
                continue

            rooms = relationship["rooms"]

            horizontal = relationship["direction"] in (
                "left_to_right",
                "right_to_left",
            )

            coordinate = (
                "y" if horizontal else "x"
            )

            upper_bound = (
                context["plot"]["length"]
                if horizontal
                else context["plot"]["width"]
            )

            for first, second in zip(
                rooms,
                rooms[1:],
            ):

                key = (
                    tuple(sorted([first, second])),
                    coordinate,
                )

                if key in processed:
                    continue

                processed.add(key)

                first_variables = context[
                    "room_variables"
                ][first]

                second_variables = context[
                    "room_variables"
                ][second]

                name = (
                    f"alignment_{first}_{second}"
                    f"_{coordinate}"
                )

                penalty = create_absolute_penalty(
                    context,
                    first_variables[coordinate]
                    - second_variables[coordinate],
                    upper_bound,
                    name,
                )

                register_optimization_penalty(
                    context,
                    "alignment",
                    name,
                    penalty,
                    upper_bound,
                )

    return context

# ============================================================
# OPTIMIZATION MODEL AND OBJECTIVE
# ============================================================

def build_optimized_geometry_model(
    raw_spec,
    config=None,
    weights=None,
    geometry_priors=None,
    physical_priors=None,
):

    context = build_advanced_geometry_model(
        raw_spec,
        config=config,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    initialize_optimization_context(
        context,
        weights,
    )

    add_room_size_optimization(context)

    add_all_soft_relationship_penalties(context)

    add_building_compactness_penalty(context)

    add_room_alignment_penalties(context)

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            "Invalid optimization model: "
            + validation_error
        )

    return context


def apply_optimization_objective(context):

    penalties = context[
        "optimization_penalties"
    ]

    objective = sum(
        record["scaled_variable"] * record["weight"]
        for record in penalties
    )

    context["model"].minimize(objective)

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            "Invalid optimization objective: "
            + validation_error
        )

    return context


def calculate_optimization_report(
    context,
    solver,
):

    categories = {}

    total_penalty = 0

    details = []

    for record in context[
        "optimization_penalties"
    ]:

        raw_value = solver.value(
            record["variable"]
        )

        scaled_value = solver.value(
            record["scaled_variable"]
        )

        weighted_value = (
            scaled_value * record["weight"]
        )

        category = record["category"]

        total_penalty += weighted_value

        categories[category] = (
            categories.get(category, 0)
            + weighted_value
        )

        details.append({
            "name": record["name"],
            "category": category,
            "raw_penalty": raw_value,
            "scaled_penalty": scaled_value,
            "weight": record["weight"],
            "weighted_penalty": weighted_value,
        })

    return {
        "total_penalty": total_penalty,
        "penalty_count": len(details),
        "category_penalties": categories,
        "details": details,
        "lower_is_better": True,
    }

# ============================================================
# OPTIMIZED SOLVER EXECUTION
# ============================================================

def add_baseline_geometry_hints(
    context,
    solver,
):

    model = context["model"]

    for room_id in context["room_ids"]:

        variables = context[
            "room_variables"
        ][room_id]

        for quantity in (
            "x",
            "y",
            "width",
            "length",
        ):

            variable = variables[quantity]

            model.add_hint(
                variable,
                solver.value(variable),
            )

    building = context["building_variables"]

    for quantity in (
        "x",
        "y",
        "width",
        "length",
    ):

        variable = building[quantity]

        model.add_hint(
            variable,
            solver.value(variable),
        )


def solve_optimized_geometry(
    raw_spec,
    config=None,
    weights=None,
    geometry_priors=None,
    physical_priors=None,
):

    context = build_optimized_geometry_model(
        raw_spec,
        config=config,
        weights=weights,
        geometry_priors=geometry_priors,
        physical_priors=physical_priors,
    )

    # Phase 1: Find a verified feasible baseline.

    baseline_solver = create_cp_sat_solver(
        context["config"]
    )

    baseline_status = baseline_solver.solve(
        context["model"]
    )

    if baseline_status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE,
    ):

        return {
            "success": False,
            "status": baseline_solver.status_name(
                baseline_status
            ),
            "geometry": None,
            "message": "No baseline solution available.",
        }

    baseline_verification = verify_advanced_geometry(
        context,
        baseline_solver,
    )

    if not baseline_verification["success"]:

        return {
            "success": False,
            "status": "VERIFICATION_FAILED",
            "geometry": None,
            "verification": baseline_verification,
        }

    baseline_geometry = export_advanced_geometry(
        context,
        baseline_solver,
    )

    baseline_report = calculate_optimization_report(
        context,
        baseline_solver,
    )

    baseline_statistics = (
        get_solver_execution_statistics(
            baseline_solver
        )
    )

    baseline_penalty = baseline_report[
        "total_penalty"
    ]

    # Phase 2: Optimize from the feasible baseline.

    add_baseline_geometry_hints(
        context,
        baseline_solver,
    )

    apply_optimization_objective(context)

    optimized_solver = create_cp_sat_solver(
        context["config"]
    )

    optimized_status = optimized_solver.solve(
        context["model"]
    )

    optimization_status_name = (
        optimized_solver.status_name(
            optimized_status
        )
    )

    selected_geometry = baseline_geometry

    selected_report = baseline_report

    selected_verification = baseline_verification

    selected_solution = "baseline"

    optimization_verified = False

    if optimized_status in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE,
    ):

        verification = verify_advanced_geometry(
            context,
            optimized_solver,
        )

        if verification["success"]:

            report = calculate_optimization_report(
                context,
                optimized_solver,
            )

            if (
                report["total_penalty"]
                <= baseline_penalty
            ):

                selected_geometry = (
                    export_advanced_geometry(
                        context,
                        optimized_solver,
                    )
                )

                selected_report = report

                selected_verification = verification

                selected_solution = "optimized"

                optimization_verified = True

    final_penalty = selected_report[
        "total_penalty"
    ]

    improvement = baseline_penalty - final_penalty

    improvement_percentage = (
        100.0 * improvement / baseline_penalty
        if baseline_penalty > 0
        else 0.0
    )

    return {
        "version": OPTIMIZATION_VERSION,

        "success": True,

        "status": "SUCCESS",

        "geometry": selected_geometry,

        "verification": selected_verification,

        "optimization": {
            "implemented": True,

            "solver_status": optimization_status_name,

            "selected_solution": selected_solution,

            "optimized_solution_verified":
                optimization_verified,

            "optimality_proven": (
                optimization_verified
                and optimized_status == cp_model.OPTIMAL
            ),

            "baseline_penalty": baseline_penalty,

            "final_penalty": final_penalty,

            "penalty_reduction": improvement,

            "improvement_percentage":
                improvement_percentage,

            "strict_improvement":
                improvement > 0,

            "weights": deepcopy(
                context["optimization_weights"]
            ),

            "baseline_report": baseline_report,

            "final_report": selected_report,
        },

        "baseline_geometry": baseline_geometry,

        "statistics": {
            "baseline": baseline_statistics,

            "optimization":
                get_solver_execution_statistics(
                    optimized_solver
                ),
        },

        "housetune_integrated": False,

        "doors_implemented": False,

        "circulation_verified": False,
    }


def safely_solve_optimized_geometry(
    raw_spec,
    config=None,
    weights=None,
):

    try:

        return solve_optimized_geometry(
            raw_spec,
            config=config,
            weights=weights,
        )

    except ValueError as error:

        return {
            "success": False,
            "status": "MODEL_BUILD_REJECTED",
            "geometry": None,
            "message": str(error),
        }

    except Exception as error:

        return {
            "success": False,
            "status": "INTERNAL_ERROR",
            "geometry": None,
            "message": repr(error),
        }
