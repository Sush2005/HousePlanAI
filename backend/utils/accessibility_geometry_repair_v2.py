
"""
HousePlan AI - Accessibility Geometry Repair V2

Dynamic privacy-aware geometry repair using CP-SAT.
Corridor generation is intentionally deferred.
"""

from copy import deepcopy

from utils.architectural_accessibility_v2 import (
    analyze_architectural_accessibility,
    DEFAULT_CIRCULATION_TYPES,
)

from utils.vastu_refinement_v1 import (
    is_vastu_enabled,
    build_vastu_gap_objective,
    prefer_accessibility_candidate,
    build_vastu_refinement_report,
)

from utils.dynamic_architectural_partition_v2 import (
    analyze_architectural_partition,
)

from utils.spatial_constraint_solver_v1 import (
    get_or_create_canonical_contact,
    create_cp_sat_solver,
    verify_advanced_geometry,
    export_advanced_geometry,
    get_solver_execution_statistics,
)

from utils.compact_geometry_optimizer_v2 import (
    prepare_reference_geometry,
    create_compactness_variables,
    add_geometry_preservation_penalties,
    add_room_proportion_penalties,
    get_existing_hybrid_objective,
    add_refinement_hints,
)


REPAIR_VERSION = "2.0"

MIN_DOOR_BOUNDARY = 36

DEFAULT_REPAIR_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 8,
    "random_seed": 42,
    "log_search_progress": False,
}


# ============================================================
# 1. CLASSIFY INDOOR ROOMS
# ============================================================

def classify_accessibility_rooms(context):

    indoor = {
        room_id: context["room_lookup"][room_id]
        for room_id in context["room_ids"]
        if not context["room_lookup"][room_id][
            "is_outdoor_space"
        ]
    }

    living = [
        room_id
        for room_id, room in indoor.items()
        if room["type"] == "LivingRoom"
    ]

    if len(living) != 1:
        raise ValueError(
            "Exactly one living room is required."
        )

    circulation = [
        room_id
        for room_id, room in indoor.items()
        if room["type"] in DEFAULT_CIRCULATION_TYPES
    ]

    attached_bathrooms = {
        room_id: room["attached_to"]
        for room_id, room in indoor.items()
        if room["type"] == "Bathroom"
        and room.get("attached_to") is not None
    }

    destinations = [
        room_id
        for room_id in indoor
        if room_id not in circulation
        and room_id not in attached_bathrooms
    ]

    return {
        "indoor": indoor,
        "living": living[0],
        "circulation": circulation,
        "destinations": destinations,
        "attached_bathrooms": attached_bathrooms,
    }


# ============================================================
# 2. REUSE EXISTING CONTACT VARIABLES
# ============================================================

def get_accessibility_contact(
    context,
    first,
    second,
    minimum=MIN_DOOR_BOUNDARY,
):

    record = get_or_create_canonical_contact(
        context,
        first,
        second,
        minimum=minimum,
    )

    return record["contact_active"]


# ============================================================
# 3. CONNECT COMMON CIRCULATION SPACES
# ============================================================

def add_common_space_connectivity(
    context,
    classification,
):

    model = context["model"]

    circulation = classification["circulation"]

    living = classification["living"]

    max_depth = len(circulation) - 1

    depths = {}

    for room_id in circulation:

        depths[room_id] = model.new_int_var(
            0,
            max_depth,
            f"access_depth_{room_id}",
        )

    model.add(depths[living] == 0)

    parent_connections = []

    for room_id in circulation:

        if room_id == living:
            continue

        model.add(depths[room_id] >= 1)

        possible_parents = []

        for parent_id in circulation:

            if parent_id == room_id:
                continue

            contact = get_accessibility_contact(
                context,
                room_id,
                parent_id,
            )

            selected = model.new_bool_var(
                f"access_parent_{room_id}_{parent_id}"
            )

            model.add(
                contact == 1
            ).only_enforce_if(selected)

            model.add(
                depths[parent_id] + 1
                <= depths[room_id]
            ).only_enforce_if(selected)

            possible_parents.append(selected)

            parent_connections.append({
                "room": room_id,
                "parent": parent_id,
                "selected": selected,
            })

        model.add(
            sum(possible_parents) == 1
        )

    return {
        "depths": depths,
        "parent_connections": parent_connections,
    }


# ============================================================
# 4. PROVIDE INDEPENDENT DESTINATION ACCESS
# ============================================================

def add_destination_accessibility(
    context,
    classification,
):

    model = context["model"]

    records = []

    for room_id in classification["destinations"]:

        possible_connections = []

        for common_id in classification["circulation"]:

            contact = get_accessibility_contact(
                context,
                room_id,
                common_id,
            )

            possible_connections.append(contact)

        model.add_bool_or(possible_connections)

        records.append({
            "room_id": room_id,
            "possible_common_spaces": list(
                classification["circulation"]
            ),
        })

    return records


# ============================================================
# 5. PRESERVE ATTACHED BATHROOM ACCESS
# ============================================================

def add_attached_bathroom_accessibility(
    context,
    classification,
):

    records = []

    for bathroom, owner in classification[
        "attached_bathrooms"
    ].items():

        if owner not in classification["indoor"]:

            raise ValueError(
                f"Invalid bathroom owner: {owner}"
            )

        owner_type = classification[
            "indoor"
        ][owner]["type"]

        if owner_type not in (
            "MasterRoom",
            "CommonRoom",
        ):

            raise ValueError(
                "Attached bathroom requires "
                "a bedroom owner."
            )

        contact = get_accessibility_contact(
            context,
            bathroom,
            owner,
        )

        context["model"].add(contact == 1)

        records.append({
            "bathroom": bathroom,
            "owner": owner,
        })

    return records


# ============================================================
# 6. REQUIRE AN EXTERIOR ENTRANCE BOUNDARY
# ============================================================

def add_main_entrance_constraints(
    context,
    living_id,
    minimum=MIN_DOOR_BOUNDARY,
    front_only=False,
):

    model = context["model"]

    living = context["room_variables"][living_id]

    building = context["building_variables"]

    definitions = [
        (
            "front",
            living["y_end"],
            building["y_end"],
            living["width"],
        ),
        (
            "rear",
            living["y"],
            building["y"],
            living["width"],
        ),
        (
            "left",
            living["x"],
            building["x"],
            living["length"],
        ),
        (
            "right",
            living["x_end"],
            building["x_end"],
            living["length"],
        ),
    ]

    candidates = {}

    for side, room_edge, building_edge, length in definitions:

        if front_only and side != "front":
            continue

        active = model.new_bool_var(
            f"main_entrance_{side}"
        )

        model.add(
            room_edge == building_edge
        ).only_enforce_if(active)

        model.add(
            length >= minimum
        ).only_enforce_if(active)

        candidates[side] = active

    model.add_bool_or(list(candidates.values()))

    return candidates


# ============================================================
# 7. COMPLETE ACCESSIBILITY CONSTRAINT MODEL
# ============================================================

def add_all_accessibility_constraints(
    context,
    front_only=False,
):

    classification = classify_accessibility_rooms(
        context
    )

    common_connections = (
        add_common_space_connectivity(
            context,
            classification,
        )
    )

    destination_connections = (
        add_destination_accessibility(
            context,
            classification,
        )
    )

    bathroom_connections = (
        add_attached_bathroom_accessibility(
            context,
            classification,
        )
    )

    entrances = add_main_entrance_constraints(
        context,
        classification["living"],
        front_only=front_only,
    )

    validation_error = context["model"].validate()

    if validation_error:
        raise ValueError(validation_error)

    return {
        "classification": classification,
        "common_connections": common_connections,
        "destination_connections": destination_connections,
        "bathroom_connections": bathroom_connections,
        "entrances": entrances,
    }


# ============================================================
# 8. VERIFY SOLVED ACCESSIBLE GEOMETRY
# ============================================================

def verify_accessibility_solution(
    context,
    solver,
    front_only=False,
):

    verification = verify_advanced_geometry(
        context,
        solver,
    )

    if not verification[
        "all_supported_hard_geometry_verified"
    ]:

        return None

    geometry = export_advanced_geometry(
        context,
        solver,
    )

    accessibility = (
        analyze_architectural_accessibility(
            geometry
        )
    )

    if not accessibility[
        "all_rooms_potentially_accessible"
    ]:

        return None

    if front_only:

        entrance = accessibility["preferred_entrance"]

        if entrance is None or entrance["side"] != "front":
            return None

    partition = analyze_architectural_partition(
        geometry
    )

    return {
        "geometry": geometry,
        "verification": verification,
        "accessibility": accessibility,
        "partition": partition,
    }


# ============================================================
# 9. BUILD REPAIR RESPONSE
# ============================================================

def build_accessibility_repair_response(
    original_response,
    original_accessibility,
    candidate,
    status,
    statistics=None,
    reason=None,
):

    geometry = candidate["geometry"]

    accessibility = candidate["accessibility"]

    before = analyze_architectural_partition(
        original_response["geometry"]
    )

    after = candidate["partition"]

    return {
        "version": REPAIR_VERSION,

        "success": accessibility[
            "all_rooms_potentially_accessible"
        ],

        "status": status,

        "geometry_modified": (
            geometry != original_response["geometry"]
        ),

        "geometry": deepcopy(geometry),

        "baseline_geometry": deepcopy(
            original_response["geometry"]
        ),

        "verification": candidate["verification"],

        "original_accessibility": original_accessibility,

        "accessibility": accessibility,

        "partition": after,

        "comparison": {
            "original_accessibility_percentage":
                original_accessibility[
                    "potential_accessibility_percentage"
                ],

            "final_accessibility_percentage":
                accessibility[
                    "potential_accessibility_percentage"
                ],

            "original_unallocated_sqft":
                before["area_summary"][
                    "unallocated_area_sqft"
                ],

            "final_unallocated_sqft":
                after["area_summary"][
                    "unallocated_area_sqft"
                ],

            "gap_free_geometry":
                after["gap_free_geometry"],
        },

        "statistics": statistics or {},

        "failure_reason": reason,

        "housetune_integrated":
            original_response.get(
                "housetune_integrated",
                False,
            ),

        "corridors_generated": False,

        "doors_implemented": False,

        "circulation_verified": False,

        "architectural_usability_verified": False,
    }


# ============================================================
# 10. MAIN ACCESSIBILITY REPAIR
# ============================================================

def repair_accessible_geometry(
    context,
    original_response,
    config=None,
    front_only=False,
):

    if not original_response.get("success"):
        raise ValueError(
            "Original geometry generation unsuccessful."
        )

    if not original_response["verification"][
        "all_supported_hard_geometry_verified"
    ]:

        raise ValueError(
            "Original geometry is not verified."
        )

    original_geometry = original_response["geometry"]

    before = analyze_architectural_accessibility(
        original_geometry
    )

    original_partition = analyze_architectural_partition(
        original_geometry
    )

    reference = prepare_reference_geometry(
        context,
        original_geometry,
    )

    statistics = {}

    solver_config = (
        DEFAULT_REPAIR_CONFIG
        if config is None
        else config
    )

    def preserve_original(status, reason=None):

        candidate = {
            "geometry": original_geometry,
            "verification": original_response["verification"],
            "accessibility": before,
            "partition": original_partition,
        }

        result = build_accessibility_repair_response(
            original_response,
            before,
            candidate,
            status,
            statistics,
            reason,
        )

        if reason is not None:
            result["success"] = False

        return result

    # Preserve already accessible layouts.
    # No unnecessary rearrangement.

    entrance = before["preferred_entrance"]

    entrance_acceptable = (
        not front_only
        or (
            entrance is not None
            and entrance["side"] == "front"
        )
    )

    if (
        before["all_rooms_potentially_accessible"]
        and entrance_acceptable
    ):

        return preserve_original(
            "ALREADY_POTENTIALLY_ACCESSIBLE"
        )

    # Add accessibility as mandatory constraints.

    add_all_accessibility_constraints(
        context,
        front_only=front_only,
    )

    model = context["model"]

    compactness = create_compactness_variables(
        context
    )

    gap = compactness["unallocated_area"]

    preservation = add_geometry_preservation_penalties(
        context,
        reference,
    )

    proportions = add_room_proportion_penalties(
        context,
        compactness,
    )

    quality_objective = (
        get_existing_hybrid_objective(context)
        + 5 * sum(preservation)
        + 30 * sum(proportions)
    )

    add_refinement_hints(
        context,
        reference,
        original_geometry["building_footprint"],
    )

    # --------------------------------------------------------
    # PHASE 1: ACCESSIBILITY AND COMPACTNESS
    # --------------------------------------------------------

    model.minimize(
        build_vastu_gap_objective(
            context,
            gap,
        )
    )

    validation_error = model.validate()

    if validation_error:
        raise ValueError(validation_error)

    solver = create_cp_sat_solver(solver_config)

    status = solver.solve(model)

    status_name = solver.status_name(status)

    statistics["accessibility_phase"] = (
        get_solver_execution_statistics(solver)
    )

    statistics["accessibility_solver_status"] = status_name

    if status_name not in ("OPTIMAL", "FEASIBLE"):

        return preserve_original(
            "ACCESSIBILITY_REPAIR_UNRESOLVED",
            status_name,
        )

    candidate = verify_accessibility_solution(
        context,
        solver,
        front_only=front_only,
    )

    if candidate is None:

        return preserve_original(
            "ACCESSIBILITY_VERIFICATION_FAILED",
            "Independent verification failed.",
        )

    best_gap = solver.value(gap)

    best_quality = solver.value(quality_objective)

    # --------------------------------------------------------
    # PHASE 2: PRESERVE ACCESSIBILITY AND IMPROVE QUALITY
    # --------------------------------------------------------

    model.add(gap <= best_gap)

    model.minimize(quality_objective)

    add_refinement_hints(
        context,
        prepare_reference_geometry(
            context,
            candidate["geometry"],
        ),
        candidate["geometry"]["building_footprint"],
    )

    quality_solver = create_cp_sat_solver(
        solver_config
    )

    quality_status = quality_solver.solve(model)

    quality_status_name = quality_solver.status_name(
        quality_status
    )

    statistics["quality_phase"] = (
        get_solver_execution_statistics(
            quality_solver
        )
    )

    statistics["quality_solver_status"] = (
        quality_status_name
    )

    selected_status = "ACCESSIBILITY_REPAIRED"

    if quality_status_name in ("OPTIMAL", "FEASIBLE"):

        improved = verify_accessibility_solution(
            context,
            quality_solver,
            front_only=front_only,
        )

        
        if improved is not None:

            candidate_acceptable = (
                prefer_accessibility_candidate(
                    context=context,

                    current_geometry=(
                        candidate["geometry"]
                    ),

                    candidate_geometry=(
                        improved["geometry"]
                    ),

                    current_quality=best_quality,

                    candidate_quality=(
                        quality_solver.value(
                            quality_objective
                        )
                    ),
                )
            )

            if candidate_acceptable:

                candidate = improved

                selected_status = (
                    "ACCESSIBILITY_AND_QUALITY_REFINED"
                )


    return build_accessibility_repair_response(
        original_response,
        before,
        candidate,
        selected_status,
        statistics,
    )
