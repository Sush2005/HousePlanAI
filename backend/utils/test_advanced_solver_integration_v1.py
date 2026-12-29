
"""
Unified Advanced Spatial Solver Integration Tests
"""

import json

from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from utils.spatial_constraint_solver_v1 import (
    build_advanced_geometry_model,
    collect_advanced_solver_requirements,
    get_advanced_requirement_counts,
    initialize_advanced_solver_constraints,
    execute_advanced_geometry_solver,
    solve_advanced_geometry,
    safely_solve_advanced_geometry,
)


TEST_CONFIG = {
    "timeout_seconds": 60.0,
    "num_search_workers": 1,
    "random_seed": 42,
    "log_search_progress": False,
}


def make_room(room_id, room_type, attached_to=None):

    room = {
        "id": room_id,
        "type": room_type,
        "size": "medium",
    }

    if attached_to is not None:
        room["attached_to"] = attached_to

    return room


def make_spec(width, length, rooms, relationships):

    return {
        "plot": {
            "width": width,
            "length": length,
            "unit": "ft",
        },
        "building": {
            "total_floors": 1,
            "floor_level": 0,
        },
        "house_type": "custom",
        "rooms": deepcopy(rooms),
        "relationships": deepcopy(relationships),
    }


def make_binary(
    relationship_type,
    source,
    target,
    distance=None,
    priority="hard",
):

    relationship = {
        "type": relationship_type,
        "source": source,
        "target": target,
        "priority": priority,
    }

    if distance is not None:

        relationship["distance"] = distance

        relationship["unit"] = "ft"

    if priority == "soft":
        relationship["weight"] = 7

    return relationship


def make_sequence(
    rooms,
    direction,
    location=None,
    priority="hard",
):

    relationship = {
        "type": "ordered_sequence",
        "rooms": rooms,
        "direction": direction,
        "priority": priority,
    }

    if location is not None:
        relationship["location"] = location

    if priority == "soft":
        relationship["weight"] = 7

    return relationship


def make_basic_spec():

    return make_spec(
        30,
        40,
        [
            make_room("living_1", "LivingRoom"),
            make_room("master_1", "MasterRoom"),
            make_room("kitchen_1", "Kitchen"),
            make_room("bath_1", "Bathroom"),
        ],
        [],
    )


def make_original_houseplan_spec():

    rooms = [
        make_room("living_1", "LivingRoom"),
        make_room("master_1", "MasterRoom"),
        make_room("common_1", "CommonRoom"),
        make_room("bath_1", "Bathroom"),
        make_room("pooja_1", "PoojaRoom"),
        make_room("kitchen_1", "Kitchen"),
        make_room("dining_1", "DiningRoom"),

        make_room(
            "attached_bath",
            "Bathroom",
            attached_to="master_1",
        ),

        make_room("garden_1", "Garden"),
        make_room("parking_1", "Parking"),
    ]

    relationships = [
        make_sequence(
            [
                "bath_1",
                "pooja_1",
                "kitchen_1",
                "dining_1",
            ],
            "left_to_right",
            "rear",
        ),

        make_binary(
            "near",
            "kitchen_1",
            "dining_1",
            distance=3,
        ),

        make_binary(
            "far_from",
            "master_1",
            "kitchen_1",
            distance=5,
        ),

        {
            "type": "between",
            "source": "pooja_1",
            "targets": [
                "bath_1",
                "kitchen_1",
            ],
            "axis": "horizontal",
            "priority": "hard",
        },

        {
            "type": "located_in",
            "source": "parking_1",
            "location": "front",
            "priority": "hard",
        },

        make_sequence(
            ["living_1", "master_1"],
            "left_to_right",
            priority="soft",
        ),
    ]

    return make_spec(
        60,
        70,
        rooms,
        relationships,
    )


def main():

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. MODEL CONSTRUCTION
    # ========================================================

    print("\n===== MODEL CONSTRUCTION =====")

    raw_spec = make_original_houseplan_spec()

    original = deepcopy(raw_spec)

    context = build_advanced_geometry_model(
        raw_spec,
        config=TEST_CONFIG,
    )

    check(
        "Advanced model initialized",
        context["advanced_solver_model"]["initialized"],
    )

    check(
        "Fundamental model initialized",
        context["fundamental_model"]["initialized"],
    )

    check(
        "Directional model initialized",
        context["directional_model"]["initialized"],
    )

    check(
        "Connectivity model initialized",
        context["connectivity_model"]["initialized"],
    )

    check(
        "CP-SAT model valid",
        context["model"].validate() == "",
    )

    check(
        "Original specification unchanged",
        raw_spec == original,
    )

    requirements = collect_advanced_solver_requirements(
        context
    )

    counts = get_advanced_requirement_counts(
        requirements
    )

    check(
        "Four hard advanced requirements preserved",
        counts["total_hard"] == 4,
    )

    check(
        "One soft advanced requirement preserved",
        counts["total_soft"] == 1,
    )

    for relationship_type in (
        "near",
        "far_from",
        "between",
        "ordered_sequence",
    ):

        check(
            f"{relationship_type}: correct hard count",
            counts["hard"][relationship_type] == 1,
        )

    check(
        "Soft sequence preserved separately",
        counts["soft"]["ordered_sequence"] == 1,
    )

    before = (
        len(context["model"].proto.variables),
        len(context["model"].proto.constraints),
    )

    rejected = False

    try:

        initialize_advanced_solver_constraints(
            context
        )

    except ValueError:

        rejected = True

    check(
        "Repeated initialization rejected",
        rejected,
    )

    check(
        "Repeated initialization leaves model unchanged",
        before == (
            len(context["model"].proto.variables),
            len(context["model"].proto.constraints),
        ),
    )

    # ========================================================
    # 2. ORIGINAL HOUSEPLAN REQUIREMENT
    # ========================================================

    print("\n===== ORIGINAL HOUSEPLAN REQUIREMENT =====")

    response = execute_advanced_geometry_solver(
        context,
        include_detailed_verification=True,
    )

    check(
        "Unified solver succeeds",
        response["success"],
    )

    check(
        "Successful response status",
        response["status"] == "SUCCESS",
    )

    verification = response["verification"]

    check(
        "Independent verification succeeds",
        verification["success"],
    )

    for layer, result in verification[
        "layer_results"
    ].items():

        check(
            f"Verification layer: {layer}",
            result,
        )

    check(
        "No failed verification layers",
        not verification["failed_verification_layers"],
    )

    check(
        "All ten rooms exported",
        len(response["geometry"]["rooms"]) == 10,
    )

    rooms = {
        room["room_id"]: room
        for room in response["geometry"]["rooms"]
    }

    ordered_ids = [
        "bath_1",
        "pooja_1",
        "kitchen_1",
        "dining_1",
    ]

    for first, second in zip(
        ordered_ids,
        ordered_ids[1:],
    ):

        first_geometry = rooms[first][
            "geometry_inches"
        ]

        second_geometry = rooms[second][
            "geometry_inches"
        ]

        check(
            f"{first} appears before {second}",
            first_geometry["x_end"]
            <= second_geometry["x"],
        )

    plot_length = response["geometry"][
        "plot"
    ]["length"]

    for room_id in ordered_ids:

        geometry = rooms[room_id][
            "geometry_inches"
        ]

        center_y2 = (
            2 * geometry["y"]
            + geometry["length"]
        )

        check(
            f"{room_id} located at rear",
            3 * center_y2 <= 2 * plot_length,
        )

    check(
        "Garden exported as outdoor space",
        rooms["garden_1"]["is_outdoor_space"],
    )

    check(
        "Parking exported as outdoor space",
        rooms["parking_1"]["is_outdoor_space"],
    )

    check(
        "Pooja room exported as indoor space",
        not rooms["pooja_1"]["is_outdoor_space"],
    )

    check(
        "Attached bathroom parent preserved",
        rooms["attached_bath"]["attached_to"]
        == "master_1",
    )

    check(
        "Soft optimization not falsely reported",
        not response["soft_optimization_implemented"],
    )

    check(
        "Doors not falsely reported as verified",
        not verification["doors_verified"],
    )

    # ========================================================
    # 3. GEOMETRY EXPORT
    # ========================================================

    print("\n===== GEOMETRY EXPORT =====")

    for room in rooms.values():

        inches = room["geometry_inches"]

        feet = room["geometry_feet"]

        normalized = room["geometry_normalized"]

        check(
            f"{room['room_id']}: correct area",
            inches["area"]
            == inches["width"] * inches["length"],
        )

        check(
            f"{room['room_id']}: correct feet conversion",
            abs(
                feet["width"] * 12
                - inches["width"]
            ) < 1e-8,
        )

        check(
            f"{room['room_id']}: normalized coordinates",
            all(
                0 <= value <= 1
                for value in normalized.values()
            ),
        )

    area_summary = response["geometry"][
        "area_summary"
    ]

    check(
        "Indoor and outdoor area totals consistent",
        abs(
            area_summary["indoor_room_area_sqft"]
            + area_summary["outdoor_room_area_sqft"]
            - area_summary["total_room_area_sqft"]
        ) < 1e-8,
    )

    check(
        "Room utilization is valid",
        0 < area_summary[
            "room_utilization_percentage"
        ] <= 100,
    )

    check(
        "Full response is JSON serializable",
        isinstance(
            json.dumps(response),
            str,
        ),
    )

    # Save verified geometry for visualization stage.

    output_directory = (
        Path(__file__).resolve().parents[1]
        / "generated"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        output_directory
        / "advanced_solver_original_houseplan_v1.json"
    )

    output_path.write_text(
        json.dumps(response, indent=4),
        encoding="utf-8",
    )

    print("\nSaved verified geometry:", output_path)

    # ========================================================
    # 4. BASIC HOUSE WITHOUT ADVANCED REQUIREMENTS
    # ========================================================

    print("\n===== BASIC HOUSE =====")

    basic_response = solve_advanced_geometry(
        make_basic_spec(),
        config=TEST_CONFIG,
    )

    check(
        "Basic house solved successfully",
        basic_response["success"],
    )

    check(
        "No hard advanced relationships required",
        basic_response["requirement_counts"][
            "total_hard"
        ] == 0,
    )

    check(
        "Four basic rooms exported",
        len(basic_response["geometry"]["rooms"]) == 4,
    )

    check(
        "Empty advanced constraints verify successfully",
        basic_response["verification"]["success"],
    )

    check(
        "Compact verification excludes detailed reports",
        "reports" not in basic_response["verification"],
    )

    # ========================================================
    # 5. SOFT-ONLY ADVANCED REQUIREMENTS
    # ========================================================

    print("\n===== SOFT-ONLY REQUIREMENTS =====")

    soft_spec = make_basic_spec()

    soft_spec["relationships"] = [
        make_binary(
            "far_from",
            "living_1",
            "kitchen_1",
            distance=100,
            priority="soft",
        ),

        make_sequence(
            ["kitchen_1", "living_1"],
            "left_to_right",
            priority="soft",
        ),
    ]

    soft_response = solve_advanced_geometry(
        soft_spec,
        config=TEST_CONFIG,
    )

    check(
        "Impossible soft preference does not block solution",
        soft_response["success"],
    )

    check(
        "Two soft requirements preserved",
        soft_response["requirement_counts"][
            "total_soft"
        ] == 2,
    )

    check(
        "No soft relationships enforced as hard",
        soft_response["requirement_counts"][
            "total_hard"
        ] == 0,
    )

    # ========================================================
    # 6. CONTRADICTORY REQUIREMENTS
    # ========================================================

    print("\n===== CONTRADICTORY REQUIREMENTS =====")

    contradictory = make_basic_spec()

    contradictory["relationships"] = [
        make_binary(
            "near",
            "living_1",
            "kitchen_1",
            distance=3,
        ),

        make_binary(
            "far_from",
            "living_1",
            "kitchen_1",
            distance=10,
        ),
    ]

    rejected = safely_solve_advanced_geometry(
        contradictory,
        config=TEST_CONFIG,
        include_error_details=True,
    )

    check(
        "Contradictory proximity rejected",
        not rejected["success"],
    )

    check(
        "Correct contradiction status",
        rejected["status"] in (
            "MODEL_BUILD_REJECTED",
            "INFEASIBLE",
        ),
    )

    check(
        "No invalid geometry returned",
        rejected["geometry"] is None,
    )

    contradictory = make_basic_spec()

    contradictory["relationships"] = [
        make_sequence(
            ["living_1", "kitchen_1"],
            "left_to_right",
        ),

        make_sequence(
            ["kitchen_1", "living_1"],
            "left_to_right",
        ),
    ]

    rejected = safely_solve_advanced_geometry(
        contradictory,
        config=TEST_CONFIG,
    )

    check(
        "Contradictory sequence rejected",
        not rejected["success"],
    )

    check(
        "No geometry for contradictory sequence",
        rejected["geometry"] is None,
    )

    # ========================================================
    # 7. SOLVER-PROVEN INFEASIBILITY
    # ========================================================

    print("\n===== INFEASIBLE GEOMETRY =====")

    impossible = make_basic_spec()

    impossible["relationships"] = [
        make_binary(
            "far_from",
            "living_1",
            "kitchen_1",
            distance=100,
        ),
    ]

    rejected = safely_solve_advanced_geometry(
        impossible,
        config=TEST_CONFIG,
        include_error_details=True,
    )

    check(
        "Impossible mandatory distance rejected",
        not rejected["success"],
    )

    check(
        "Impossible distance not reported as success",
        rejected["status"] in (
            "MODEL_BUILD_REJECTED",
            "INFEASIBLE",
        ),
    )

    check(
        "No infeasible geometry exported",
        rejected["geometry"] is None,
    )

    # ========================================================
    # 8. VERIFICATION FAILURE HANDLING
    # ========================================================

    print("\n===== VERIFICATION FAILURE HANDLING =====")

    context = build_advanced_geometry_model(
        make_basic_spec(),
        config=TEST_CONFIG,
    )

    with patch(
        "utils.spatial_constraint_solver_v1."
        "verify_advanced_geometry",

        return_value={
            "success": False,
            "failed_verification_layers": [
                "near"
            ],
        },
    ):

        failed = execute_advanced_geometry_solver(
            context
        )

    check(
        "Verification failure reported",
        failed["status"] == "VERIFICATION_FAILED",
    )

    check(
        "Failed verification not reported as success",
        not failed["success"],
    )

    check(
        "Unverified geometry not exported",
        failed["geometry"] is None,
    )

    # ========================================================
    # 9. INVALID SPECIFICATION HANDLING
    # ========================================================

    print("\n===== INVALID SPECIFICATIONS =====")

    invalid_specs = [
        None,
        {},
        {
            "plot": {
                "width": -30,
                "length": 40,
                "unit": "ft",
            },
            "rooms": [],
        },
    ]

    for index, invalid in enumerate(
        invalid_specs,
        1,
    ):

        rejected = safely_solve_advanced_geometry(
            invalid,
            config=TEST_CONFIG,
            include_error_details=True,
        )

        check(
            f"Invalid specification {index} rejected",
            not rejected["success"],
        )

        check(
            f"Invalid specification {index}: no geometry",
            rejected["geometry"] is None,
        )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    print("\n===== ADVANCED SOLVER INTEGRATION SUMMARY =====")

    print(json.dumps({
        "version": "1.0",
        "unified_model_builder_verified": True,
        "all_hard_constraint_layers_integrated": True,
        "original_houseplan_requirement_verified": True,
        "independent_verification_verified": True,
        "geometry_export_verified": True,
        "soft_requirement_deferment_verified": True,
        "contradiction_handling_verified": True,
        "infeasibility_handling_verified": True,
        "verification_failure_handling_verified": True,
        "soft_optimization_implemented": False,
        "housetune_integrated": False,
        "tests_passed": passed,
        "geometry_output": str(output_path),
    }, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print("\nAll advanced solver integration tests passed!")


if __name__ == "__main__":

    main()
