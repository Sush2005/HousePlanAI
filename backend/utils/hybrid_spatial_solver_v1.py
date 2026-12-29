"""
HousePlan AI - Hybrid Spatial Solver V1

Integrates HouseTune V2.1 learned geometry targets
with the existing OR-Tools spatial optimization model.

HouseTune predictions remain soft preferences.
All existing mandatory constraints remain unchanged.
"""

from copy import deepcopy

from utils.housetune_geometry_adapter_v1 import (
    prepare_housetune_targets,
)

from utils.spatial_constraint_solver_v1 import (
    create_cp_sat_solver,
    verify_advanced_geometry,
    export_advanced_geometry,
    get_solver_execution_statistics,
)

from utils.vastu_spatial_optimizer_v1 import (
    prepare_vastu_specification,
    add_vastu_optimization,
)

from utils.spatial_optimization_v1 import (
    build_optimized_geometry_model,
    create_absolute_penalty,
    register_optimization_penalty,
    apply_optimization_objective,
    calculate_optimization_report,
    add_baseline_geometry_hints,
)


# ============================================================
# 1. CONFIGURATION
# ============================================================

HYBRID_SOLVER_VERSION = "1.0"

DEFAULT_HOUSETUNE_POSITION_WEIGHT = 1

DEFAULT_HOUSETUNE_SIZE_WEIGHT = 3

HOUSETUNE_POSITION_CATEGORY = "housetune_position"

HOUSETUNE_SIZE_CATEGORY = "housetune_size"


# ============================================================
# 2. INITIALIZE HYBRID OPTIMIZATION
# ============================================================

def initialize_hybrid_optimization(
    context,
    target_response,
):

    if target_response.get("success") is not True:

        raise ValueError(
            "HouseTune target preparation failed."
        )

    if context.get("hybrid_initialized"):

        raise ValueError(
            "Hybrid optimization already initialized."
        )

    context["optimization_weights"][
        HOUSETUNE_POSITION_CATEGORY
    ] = target_response["position_weight"]

    context["optimization_weights"][
        HOUSETUNE_SIZE_CATEGORY
    ] = target_response["size_weight"]

    context["housetune_targets"] = deepcopy(
        target_response
    )

    context["housetune_penalty_count"] = 0

    context["hybrid_initialized"] = True

    return context


# ============================================================
# 3. REGISTER INDIVIDUAL GEOMETRY PENALTY
# ============================================================

def add_housetune_geometry_penalty(
    context,
    room_id,
    parameter,
    target,
    normalization_base,
    category,
):

    room_variables = context["room_variables"]

    if room_id not in room_variables:

        raise ValueError(
            f"Unknown solver room: {room_id}"
        )

    variable = room_variables[room_id][parameter]

    if not 0 <= target <= normalization_base:

        raise ValueError(
            f"Invalid HouseTune target: "
            f"{room_id}.{parameter}"
        )

    name = f"housetune_{room_id}_{parameter}"

    # Maximum possible deviation across the
    # corresponding plot axis.

    upper_bound = normalization_base

    penalty = create_absolute_penalty(
        context,
        variable - target,
        upper_bound,
        name,
    )

    register_optimization_penalty(
        context=context,
        category=category,
        name=name,
        variable=penalty,
        upper_bound=upper_bound,
        importance=1,
        normalization_base=normalization_base,
    )

    context["housetune_penalty_count"] += 1


# ============================================================
# 4. REGISTER ALL HOUSETUNE PENALTIES
# ============================================================

def add_all_housetune_penalties(context):

    if not context.get("hybrid_initialized"):

        raise ValueError(
            "Hybrid optimization not initialized."
        )

    if context["housetune_penalty_count"] != 0:

        raise ValueError(
            "HouseTune penalties already registered."
        )

    plot = context["plot"]

    plot_width = plot["width"]

    plot_length = plot["length"]

    for room in context["housetune_targets"]["targets"]:

        room_id = room["room_id"]

        targets = room["targets"]

        parameter_definitions = (
            (
                "center_x2",
                2 * plot_width,
                HOUSETUNE_POSITION_CATEGORY,
            ),
            (
                "center_y2",
                2 * plot_length,
                HOUSETUNE_POSITION_CATEGORY,
            ),
            (
                "width",
                plot_width,
                HOUSETUNE_SIZE_CATEGORY,
            ),
            (
                "length",
                plot_length,
                HOUSETUNE_SIZE_CATEGORY,
            ),
        )

        for parameter, base, category in (
            parameter_definitions
        ):

            add_housetune_geometry_penalty(
                context=context,
                room_id=room_id,
                parameter=parameter,
                target=targets[parameter],
                normalization_base=base,
                category=category,
            )

    expected_count = context[
        "housetune_targets"
    ]["target_parameter_count"]

    if (
        context["housetune_penalty_count"]
        != expected_count
    ):

        raise ValueError(
            "HouseTune penalty count mismatch."
        )

    return context


# ============================================================
# 5. BUILD HYBRID GEOMETRY MODEL
# ============================================================


def build_hybrid_geometry_model(
    raw_spec,
    inference_response,
    config=None,
    weights=None,
    position_weight=DEFAULT_HOUSETUNE_POSITION_WEIGHT,
    size_weight=DEFAULT_HOUSETUNE_SIZE_WEIGHT,
    vastu_preferences=None,
):

    raw_spec, preferences = (
        prepare_vastu_specification(
            raw_spec,
            vastu_preferences,
        )
    )

    target_response = prepare_housetune_targets(
        inference_response=inference_response,
        raw_spec=raw_spec,
        position_weight=position_weight,
        size_weight=size_weight,
    )

    context = build_optimized_geometry_model(
        raw_spec,
        config=config,
        weights=weights,
    )

    initialize_hybrid_optimization(
        context,
        target_response,
    )

    add_all_housetune_penalties(context)

    # Optional Vastu optimization.

    if preferences["enabled"]:

        add_vastu_optimization(
            context,
            preferences,
        )

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            f"Invalid hybrid CP-SAT model: "
            f"{validation_error}"
        )

    return context


# ============================================================
# 6. INDEPENDENT HOUSETUNE DEVIATION REPORT
# ============================================================

def calculate_housetune_deviation(
    geometry,
    target_response,
):

    room_lookup = {
        room["room_id"]: room
        for room in geometry["rooms"]
    }

    plot = target_response["plot"]

    plot_width = plot["width"]

    plot_length = plot["length"]

    details = []

    position_errors = []

    size_errors = []

    for target_room in target_response["targets"]:

        room_id = target_room["room_id"]

        if room_id not in room_lookup:

            raise ValueError(
                f"Solved geometry missing room: {room_id}"
            )

        rectangle = room_lookup[
            room_id
        ]["geometry_inches"]

        actual = {
            "center_x2": (
                2 * rectangle["x"]
                + rectangle["width"]
            ),
            "center_y2": (
                2 * rectangle["y"]
                + rectangle["length"]
            ),
            "width": rectangle["width"],
            "length": rectangle["length"],
        }

        target = target_room["targets"]

        normalized_errors = {
            "center_x": (
                abs(
                    actual["center_x2"]
                    - target["center_x2"]
                ) / (2 * plot_width)
            ),
            "center_y": (
                abs(
                    actual["center_y2"]
                    - target["center_y2"]
                ) / (2 * plot_length)
            ),
            "width": (
                abs(
                    actual["width"]
                    - target["width"]
                ) / plot_width
            ),
            "length": (
                abs(
                    actual["length"]
                    - target["length"]
                ) / plot_length
            ),
        }

        position_errors.extend([
            normalized_errors["center_x"],
            normalized_errors["center_y"],
        ])

        size_errors.extend([
            normalized_errors["width"],
            normalized_errors["length"],
        ])

        details.append({
            "room_id": room_id,

            "target_geometry": deepcopy(target),

            "actual_geometry": actual,

            "normalized_errors": normalized_errors,

            "mean_absolute_error": (
                sum(normalized_errors.values()) / 4
            ),
        })

    if not details:

        raise ValueError(
            "No learned room targets available."
        )

    all_errors = position_errors + size_errors

    return {
        "room_count": len(details),

        "mean_position_error": (
            sum(position_errors)
            / len(position_errors)
        ),

        "mean_size_error": (
            sum(size_errors)
            / len(size_errors)
        ),

        "mean_absolute_geometry_error": (
            sum(all_errors) / len(all_errors)
        ),

        "lower_is_better": True,

        "details": details,
    }


# ============================================================
# 7. SOLVER STATUS HELPERS
# ============================================================

def get_hybrid_solver_status(solver):

    return solver.status_name(
        solver.response_proto.status
    )


def is_feasible_solver_status(status):

    return status in {
        "FEASIBLE",
        "OPTIMAL",
    }


# ============================================================
# 8. SOLVE HYBRID GEOMETRY
# ============================================================


def solve_hybrid_geometry(
    raw_spec,
    inference_response,
    config=None,
    weights=None,
    position_weight=DEFAULT_HOUSETUNE_POSITION_WEIGHT,
    size_weight=DEFAULT_HOUSETUNE_SIZE_WEIGHT,
    vastu_preferences=None,
):

    context = build_hybrid_geometry_model(
        raw_spec=raw_spec,
        inference_response=inference_response,
        config=config,
        weights=weights,
        position_weight=position_weight,
        size_weight=size_weight,
        vastu_preferences=vastu_preferences,
    )

    target_response = context["housetune_targets"]


    # --------------------------------------------------------
    # PHASE 1: FEASIBILITY BASELINE
    # --------------------------------------------------------

    baseline_solver = create_cp_sat_solver(
        context["config"]
    )

    baseline_solver.solve(context["model"])

    baseline_status = get_hybrid_solver_status(
        baseline_solver
    )

    baseline_statistics = (
        get_solver_execution_statistics(
            baseline_solver
        )
    )

    if not is_feasible_solver_status(
        baseline_status
    ):

        return {
            "version": HYBRID_SOLVER_VERSION,
            "success": False,
            "status": baseline_status,
            "message": (
                "No feasible baseline solution found."
            ),
            "housetune_integrated": False,
            "statistics": {
                "baseline": baseline_statistics,
            },
        }

    baseline_verification = verify_advanced_geometry(
        context,
        baseline_solver,
    )

    if not baseline_verification["success"]:

        return {
            "version": HYBRID_SOLVER_VERSION,
            "success": False,
            "status": "BASELINE_VERIFICATION_FAILED",
            "verification": baseline_verification,
            "housetune_integrated": False,
        }

    baseline_geometry = export_advanced_geometry(
        context,
        baseline_solver,
    )

    baseline_report = calculate_optimization_report(
        context,
        baseline_solver,
    )

    baseline_deviation = (
        calculate_housetune_deviation(
            baseline_geometry,
            target_response,
        )
    )

    # --------------------------------------------------------
    # PHASE 2: APPLY COMBINED OBJECTIVE
    # --------------------------------------------------------

    add_baseline_geometry_hints(
        context,
        baseline_solver,
    )

    apply_optimization_objective(context)

    validation_error = context["model"].validate()

    if validation_error:

        raise ValueError(
            f"Invalid hybrid objective: "
            f"{validation_error}"
        )

    hybrid_solver = create_cp_sat_solver(
        context["config"]
    )

    hybrid_solver.solve(context["model"])

    hybrid_status = get_hybrid_solver_status(
        hybrid_solver
    )

    hybrid_statistics = (
        get_solver_execution_statistics(
            hybrid_solver
        )
    )

    # --------------------------------------------------------
    # PHASE 3: DEFAULT TO VERIFIED BASELINE
    # --------------------------------------------------------

    selected_solution = "baseline"

    selected_geometry = baseline_geometry

    selected_verification = baseline_verification

    selected_report = baseline_report

    selected_deviation = baseline_deviation

    optimized_solution_verified = False

    fallback_reason = (
        "Hybrid optimization did not return "
        "an acceptable solution."
    )

    # --------------------------------------------------------
    # PHASE 4: VERIFY HYBRID SOLUTION
    # --------------------------------------------------------

    if is_feasible_solver_status(hybrid_status):

        hybrid_verification = (
            verify_advanced_geometry(
                context,
                hybrid_solver,
            )
        )

        optimized_solution_verified = (
            hybrid_verification["success"]
        )

        if optimized_solution_verified:

            hybrid_geometry = export_advanced_geometry(
                context,
                hybrid_solver,
            )

            hybrid_report = calculate_optimization_report(
                context,
                hybrid_solver,
            )

            hybrid_deviation = (
                calculate_housetune_deviation(
                    hybrid_geometry,
                    target_response,
                )
            )

            if (
                hybrid_report["total_penalty"]
                <= baseline_report["total_penalty"]
            ):

                selected_solution = "hybrid"

                selected_geometry = hybrid_geometry

                selected_verification = (
                    hybrid_verification
                )

                selected_report = hybrid_report

                selected_deviation = hybrid_deviation

                fallback_reason = None

            else:

                fallback_reason = (
                    "Hybrid objective is worse than "
                    "the feasible baseline."
                )

        else:

            fallback_reason = (
                "Hybrid geometry failed verification."
            )

    # --------------------------------------------------------
    # PHASE 5: FINAL METRICS
    # --------------------------------------------------------

    baseline_penalty = baseline_report[
        "total_penalty"
    ]

    final_penalty = selected_report[
        "total_penalty"
    ]

    penalty_reduction = (
        baseline_penalty - final_penalty
    )

    improvement_percentage = (
        100 * penalty_reduction / baseline_penalty
        if baseline_penalty > 0
        else 0.0
    )

    model_objective_active = (
        position_weight > 0
        or size_weight > 0
    )

    housetune_integrated = (
        selected_solution == "hybrid"
        and model_objective_active
    )

    return {
        "version": HYBRID_SOLVER_VERSION,

        "success": True,

        "status": "SUCCESS",

        "geometry": selected_geometry,

        "verification": selected_verification,

        "baseline_geometry": baseline_geometry,

        "optimization": {
            "implemented": True,

            "solver_status": hybrid_status,

            "selected_solution": selected_solution,

            "optimized_solution_verified": (
                optimized_solution_verified
            ),

            "optimality_proven": (
                selected_solution == "hybrid"
                and hybrid_status == "OPTIMAL"
            ),

            "baseline_penalty": baseline_penalty,

            "final_penalty": final_penalty,

            "penalty_reduction": penalty_reduction,

            "improvement_percentage": (
                improvement_percentage
            ),

            "strict_improvement": (
                penalty_reduction > 0
            ),

            "weights": deepcopy(
                context["optimization_weights"]
            ),

            "baseline_report": baseline_report,

            "final_report": selected_report,
        },

        "housetune": {
            "targets_prepared": True,

            "objective_integrated": True,

            "objective_active": model_objective_active,

            "learned_room_count": (
                target_response["target_count"]
            ),

            "penalty_count": context[
                "housetune_penalty_count"
            ],

            "position_weight": position_weight,

            "size_weight": size_weight,

            "reference_frame": target_response[
                "reference_frame"
            ],

            "reference_frame_confirmed": (
                target_response[
                    "reference_frame_confirmed"
                ]
            ),

            "baseline_deviation": baseline_deviation,

            "final_deviation": selected_deviation,

            "fallback_reason": fallback_reason,

            "architectural_room_ids": (
                target_response["excluded_room_ids"]
            ),
        },

        "statistics": {
            "baseline": baseline_statistics,

            "optimization": hybrid_statistics,
        },

        "warnings": target_response["warnings"],

        "housetune_integrated": housetune_integrated,

        "doors_implemented": False,

        "circulation_verified": False,
    }


# ============================================================
# 9. SAFE SOLVER INTERFACE
# ============================================================

def safely_solve_hybrid_geometry(
    raw_spec,
    inference_response,
    config=None,
    weights=None,
    position_weight=DEFAULT_HOUSETUNE_POSITION_WEIGHT,
    size_weight=DEFAULT_HOUSETUNE_SIZE_WEIGHT,
):

    try:

        return solve_hybrid_geometry(
            raw_spec=raw_spec,
            inference_response=inference_response,
            config=config,
            weights=weights,
            position_weight=position_weight,
            size_weight=size_weight,
        )

    except ValueError as error:

        return {
            "version": HYBRID_SOLVER_VERSION,
            "success": False,
            "status": "INVALID_INPUT",
            "message": str(error),
            "housetune_integrated": False,
        }

    except Exception as error:

        return {
            "version": HYBRID_SOLVER_VERSION,
            "success": False,
            "status": "ERROR",
            "message": str(error),
            "housetune_integrated": False,
        }