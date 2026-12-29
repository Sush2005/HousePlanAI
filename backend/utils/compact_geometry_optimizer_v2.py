"""
HousePlan AI - Compact Geometry Optimizer V2

Step 8A.2:
Compactness refinement, proportion optimization,
geometry preservation and safe fallback.

All geometry calculations use integer inches.
"""

from copy import deepcopy

from utils.dynamic_architectural_partition_v2 import (
    analyze_architectural_partition,
)

from utils.vastu_refinement_v1 import (
    is_vastu_enabled,
    build_vastu_gap_objective,
    accept_compactness_candidate,
    build_vastu_refinement_report,
)

from utils.spatial_constraint_solver_v1 import (
    create_cp_sat_solver,
    verify_advanced_geometry,
    export_advanced_geometry,
    get_solver_execution_statistics,
)

from utils.spatial_optimization_v1 import (
    create_absolute_penalty,
    create_positive_penalty,
)


COMPACT_OPTIMIZER_VERSION = "2.0"

DEFAULT_REFINEMENT_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 8,
    "random_seed": 42,
    "log_search_progress": False,
}

# Experimental design preference.
# Not a mandatory architectural standard.

DEFAULT_LIVING_AREA_SHARE = 0.35


# ============================================================
# 1. PREPARE REFERENCE GEOMETRY
# ============================================================

def prepare_reference_geometry(context, geometry):

    reference = {}

    for room in geometry["rooms"]:

        room_id = room["room_id"]

        if room_id in reference:

            raise ValueError(
                f"Duplicate reference room: {room_id}"
            )

        reference[room_id] = deepcopy(
            room["geometry_inches"]
        )

    if set(reference) != set(context["room_ids"]):

        raise ValueError(
            "Reference rooms do not match solver rooms."
        )

    return reference


# ============================================================
# 2. IDENTIFY INDOOR ROOMS
# ============================================================

def get_indoor_room_ids(context):

    return [
        room_id
        for room_id in context["room_ids"]

        if not context["room_lookup"][
            room_id
        ]["is_outdoor_space"]
    ]


# ============================================================
# 3. CREATE COMPACTNESS VARIABLES
# ============================================================

def create_compactness_variables(context):

    model = context["model"]

    plot_area = context["plot"]["area"]

    indoor_ids = get_indoor_room_ids(context)

    indoor_area = model.new_int_var(
        0,
        plot_area,
        "refinement_indoor_area",
    )

    model.add(
        indoor_area == sum(
            context["room_variables"][
                room_id
            ]["area"]

            for room_id in indoor_ids
        )
    )

    building_area = context[
        "building_variables"
    ]["area"]

    unallocated_area = model.new_int_var(
        0,
        plot_area,
        "refinement_unallocated_area",
    )

    model.add(
        unallocated_area
        == building_area - indoor_area
    )

    return {
        "indoor_area": indoor_area,
        "building_area": building_area,
        "unallocated_area": unallocated_area,
        "indoor_room_ids": indoor_ids,
    }


# ============================================================
# 4. PREVENT UNNECESSARY AREA INFLATION
# ============================================================

def add_area_growth_limits(
    context,
    compactness,
    original_analysis,
):

    model = context["model"]

    reference_building_area = (
        original_analysis["building"]["area"]
    )

    reference_indoor_area = round(
        original_analysis["area_summary"][
            "occupied_area_sqft"
        ] * 144
    )

    # Refinement must not enlarge the building.

    model.add(
        compactness["building_area"]
        <= reference_building_area
    )

    # Prevent filling gaps simply by increasing
    # the total allocated indoor room area.

    model.add(
        compactness["indoor_area"]
        <= reference_indoor_area
    )

    return {
        "maximum_building_area": (
            reference_building_area
        ),

        "maximum_indoor_area": (
            reference_indoor_area
        ),
    }


# ============================================================
# 5. NORMALIZE REFINEMENT PENALTIES
# ============================================================

def scale_refinement_penalty(
    context,
    variable,
    upper_bound,
    normalization_base,
    name,
):

    normalization_base = max(
        1, normalization_base
    )

    scaled_upper_bound = (
        upper_bound * 1000
        // normalization_base
    )

    scaled = context["model"].new_int_var(
        0,
        scaled_upper_bound,
        name,
    )

    context["model"].add_division_equality(
        scaled,
        variable * 1000,
        normalization_base,
    )

    return scaled


# ============================================================
# 6. PRESERVE EXISTING ROOM GEOMETRY
# ============================================================

def add_geometry_preservation_penalties(
    context,
    reference,
):

    penalties = []

    plot_width = context["plot"]["width"]

    plot_length = context["plot"]["length"]

    for room_id in context["room_ids"]:

        variables = context[
            "room_variables"
        ][room_id]

        original = reference[room_id]

        for quantity, bound in (
            ("x", plot_width),
            ("y", plot_length),
            ("width", plot_width),
            ("length", plot_length),
        ):

            name = (
                f"refinement_preserve_"
                f"{room_id}_{quantity}"
            )

            deviation = create_absolute_penalty(
                context,
                variables[quantity]
                - original[quantity],
                bound,
                name,
            )

            scaled = scale_refinement_penalty(
                context,
                deviation,
                bound,
                bound,
                name + "_scaled",
            )

            penalties.append(scaled)

    return penalties


# ============================================================
# 7. ROOM PROPORTION OPTIMIZATION
# ============================================================

def add_room_proportion_penalties(
    context,
    compactness,
    living_area_share=DEFAULT_LIVING_AREA_SHARE,
):

    if not 0 < living_area_share <= 1:

        raise ValueError(
            "Living area share must be between 0 and 1."
        )

    penalties = []

    plot_area = context["plot"]["area"]

    share_percentage = round(
        living_area_share * 100
    )

    for room_id in compactness[
        "indoor_room_ids"
    ]:

        room = context["room_lookup"][room_id]

        if room["type"] != "LivingRoom":

            continue

        variables = context[
            "room_variables"
        ][room_id]

        # Penalize only the portion above the
        # preferred share of total indoor area.
        #
        # This is a soft preference, not a
        # mandatory maximum living room size.

        expression = (
            variables["area"] * 100

            - compactness["indoor_area"]
            * share_percentage
        )

        penalty = create_positive_penalty(
            context,
            expression,
            plot_area * 100,
            f"refinement_proportion_{room_id}",
        )

        scaled = scale_refinement_penalty(
            context,
            penalty,
            plot_area * 100,
            plot_area * 100,
            f"refinement_proportion_scaled_{room_id}",
        )

        penalties.append(scaled)

    return penalties


# ============================================================
# 8. PRESERVE EXISTING HYBRID OBJECTIVE
# ============================================================

def get_existing_hybrid_objective(context):

    return sum(
        penalty["scaled_variable"]
        * penalty["weight"]

        for penalty in context[
            "optimization_penalties"
        ]
    )


# ============================================================
# 9. ADD REFERENCE SOLUTION HINTS
# ============================================================

def add_refinement_hints(
    context,
    reference,
    building,
):

    model = context["model"]

    model.clear_hints()

    for room_id, original in reference.items():

        variables = context[
            "room_variables"
        ][room_id]

        for quantity in (
            "x",
            "y",
            "width",
            "length",
        ):

            model.add_hint(
                variables[quantity],
                original[quantity],
            )

    for quantity in (
        "x",
        "y",
        "width",
        "length",
    ):

        model.add_hint(
            context["building_variables"][
                quantity
            ],
            building[quantity],
        )


# ============================================================
# 10. PREPARE REFINEMENT MODEL
# ============================================================

def prepare_compact_refinement(
    context,
    original_geometry,
    original_analysis,
):

    reference = prepare_reference_geometry(
        context,
        original_geometry,
    )

    compactness = create_compactness_variables(
        context
    )

    limits = add_area_growth_limits(
        context,
        compactness,
        original_analysis,
    )

    preservation_penalties = (
        add_geometry_preservation_penalties(
            context,
            reference,
        )
    )

    proportion_penalties = (
        add_room_proportion_penalties(
            context,
            compactness,
        )
    )

    hybrid_objective = (
        get_existing_hybrid_objective(context)
    )

    secondary_objective = (
        hybrid_objective

        + 5 * sum(preservation_penalties)

        + 30 * sum(proportion_penalties)
    )

    add_refinement_hints(
        context,
        reference,
        original_analysis["building"],
    )

    validation_error = context[
        "model"
    ].validate()

    if validation_error:

        raise ValueError(validation_error)

    return {
        "compactness": compactness,
        "limits": limits,
        "reference": reference,
        "secondary_objective": (
            secondary_objective
        ),
        "preservation_penalty_count": len(
            preservation_penalties
        ),
        "proportion_penalty_count": len(
            proportion_penalties
        ),
    }


# ============================================================
# 11. COMPARE REFINEMENT RESULTS
# ============================================================

def compare_partition_results(before, after):

    original_gap = before["area_summary"][
        "unallocated_area_sqft"
    ]

    refined_gap = after["area_summary"][
        "unallocated_area_sqft"
    ]

    reduction = original_gap - refined_gap

    return {
        "original_unallocated_sqft": original_gap,

        "refined_unallocated_sqft": refined_gap,

        "gap_reduction_sqft": reduction,

        "gap_reduction_percentage": (
            reduction / original_gap * 100
            if original_gap > 0
            else 0.0
        ),

        "compactness_improved": reduction > 0,

        "original_building_utilization": (
            before["area_summary"][
                "building_utilization_percentage"
            ]
        ),

        "refined_building_utilization": (
            after["area_summary"][
                "building_utilization_percentage"
            ]
        ),

        "original_region_count": before[
            "unallocated_region_count"
        ],

        "refined_region_count": after[
            "unallocated_region_count"
        ],

        "gap_free_geometry": after[
            "gap_free_geometry"
        ],
    }


# ============================================================
# 12. BUILD FINAL RESPONSE
# ============================================================

def build_refinement_response(
    original_response,
    geometry,
    verification,
    before,
    after,
    selected_solution,
    status,
    statistics=None,
    fallback_reason=None,
):

    return {
        "version": COMPACT_OPTIMIZER_VERSION,

        "success": True,

        "status": status,

        "selected_solution": selected_solution,

        "geometry_modified": (
            geometry != original_response["geometry"]
        ),

        "geometry": deepcopy(geometry),

        "verification": deepcopy(verification),

        "baseline_geometry": deepcopy(
            original_response["geometry"]
        ),

        "original_partition_analysis": before,

        "refined_partition_analysis": after,

        "comparison": compare_partition_results(
            before,
            after,
        ),

        "statistics": statistics or {},

        "fallback_reason": fallback_reason,

        "housetune_integrated": (
            original_response.get(
                "housetune_integrated",
                False,
            )
        ),

        "doors_implemented": False,

        "circulation_verified": False,

        "architectural_usability_verified": False,
    }


# ============================================================
# 13. MAIN COMPACT REFINEMENT
# ============================================================

def refine_compact_geometry(
    context,
    original_response,
    config=None,
):

    if not original_response.get("success"):

        raise ValueError(
            "Original hybrid response unsuccessful."
        )

    if not original_response["verification"][
        "all_supported_hard_geometry_verified"
    ]:

        raise ValueError(
            "Original geometry is not verified."
        )

    original_geometry = original_response[
        "geometry"
    ]

    original_verification = original_response[
        "verification"
    ]

    before = analyze_architectural_partition(
        original_geometry
    )

    def preserve_original(
        status,
        reason=None,
        statistics=None,
    ):

        return build_refinement_response(
            original_response,
            original_geometry,
            original_verification,
            before,
            before,
            "original",
            status,
            statistics,
            reason,
        )

    # Already compact geometry does not require
    # gap-removal optimization.

    if before["gap_free_geometry"]:

        return preserve_original(
            "ALREADY_COMPACT"
        )

    prepared = prepare_compact_refinement(
        context,
        original_geometry,
        before,
    )

    model = context["model"]

    compactness = prepared["compactness"]

    gap_variable = compactness[
        "unallocated_area"
    ]

    solver_config = (
        DEFAULT_REFINEMENT_CONFIG
        if config is None
        else config
    )

    statistics = {}

    # --------------------------------------------------------
    # PHASE 1: MINIMIZE UNALLOCATED AREA
    # --------------------------------------------------------

    model.minimize(
        build_vastu_gap_objective(
            context,
            gap_variable,
        )
    )

    solver = create_cp_sat_solver(
        solver_config
    )

    status = solver.solve(model)

    status_name = solver.status_name(status)

    statistics["compactness_phase"] = (
        get_solver_execution_statistics(solver)
    )

    if status_name not in (
        "OPTIMAL",
        "FEASIBLE",
    ):

        return preserve_original(
            "REFINEMENT_FALLBACK",
            status_name,
            statistics,
        )

    first_verification = verify_advanced_geometry(
        context,
        solver,
    )

    if not first_verification[
        "all_supported_hard_geometry_verified"
    ]:

        return preserve_original(
            "REFINEMENT_FALLBACK",
            "Compactness verification failed.",
            statistics,
        )

    first_geometry = export_advanced_geometry(
        context,
        solver,
    )

    best_gap = solver.value(gap_variable)

    original_gap = round(
        before["area_summary"][
            "unallocated_area_sqft"
        ] * 144
    )

    if best_gap >= original_gap:

        return preserve_original(
            "NO_COMPACTNESS_IMPROVEMENT",
            statistics=statistics,
        )

    # --------------------------------------------------------
    # PHASE 2: PRESERVE COMPACTNESS AND OPTIMIZE QUALITY
    # --------------------------------------------------------

    model.add(gap_variable <= best_gap)

    model.minimize(
        prepared["secondary_objective"]
    )

    add_refinement_hints(
        context,
        prepare_reference_geometry(
            context,
            first_geometry,
        ),
        first_geometry["building_footprint"],
    )

    quality_solver = create_cp_sat_solver(
        solver_config
    )

    quality_status = quality_solver.solve(model)

    quality_status_name = (
        quality_solver.status_name(
            quality_status
        )
    )

    statistics["quality_phase"] = (
        get_solver_execution_statistics(
            quality_solver
        )
    )

    selected_geometry = first_geometry

    selected_verification = first_verification

    selected_status = "COMPACTNESS_REFINED"

    if quality_status_name in (
        "OPTIMAL",
        "FEASIBLE",
    ):

        quality_verification = (
            verify_advanced_geometry(
                context,
                quality_solver,
            )
        )

        
        if quality_verification[
            "all_supported_hard_geometry_verified"
        ]:

            quality_geometry = (
                export_advanced_geometry(
                    context,
                    quality_solver,
                )
            )

            quality_acceptable = (
                accept_compactness_candidate(
                    context,
                    original_geometry,
                    quality_geometry,
                )
            )

            if quality_acceptable:

                selected_geometry = quality_geometry

                selected_verification = (
                    quality_verification
                )

                selected_status = (
                    "COMPACTNESS_AND_QUALITY_REFINED"
                )


    # Optional Vastu preservation check.

    if is_vastu_enabled(context):

        if not accept_compactness_candidate(
            context,
            original_geometry,
            selected_geometry,
        ):

            statistics["vastu_refinement"] = (
                build_vastu_refinement_report(
                    context,
                    original_geometry,
                    original_geometry,
                )
            )

            return preserve_original(
                "VASTU_PRESERVATION_FALLBACK",
                "Compactness refinement exceeded "
                "the permitted Vastu score loss.",
                statistics,
            )



    # --------------------------------------------------------
    # FINAL INDEPENDENT PARTITION ANALYSIS
    # --------------------------------------------------------

    after = analyze_architectural_partition(
        selected_geometry
    )

    comparison = compare_partition_results(
        before,
        after,
    )

    if not comparison["compactness_improved"]:

        return preserve_original(
            "REFINEMENT_FALLBACK",
            "Final compactness did not improve.",
            statistics,
        )
    if is_vastu_enabled(context):

            statistics["vastu_refinement"] = (
                build_vastu_refinement_report(
                    context,
                    original_geometry,
                    selected_geometry,
                )
            )

    return build_refinement_response(
        original_response,
        selected_geometry,
        selected_verification,
        before,
        after,
        "refined",
        selected_status,
        statistics,
    )