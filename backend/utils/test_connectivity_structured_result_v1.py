
"""
Connectivity Structured Result Tests
====================================

Stage 4 - Milestone 6 - Step 6.9.4
"""

import json
import math

from copy import deepcopy

from utils.spatial_constraint_solver_v1 import (
    build_connectivity_geometry_model,
    execute_connectivity_solver,
    solve_connectivity_geometry,
    determine_connectivity_result_status,
    serialize_connectivity_rectangle,
    extract_verified_connectivity_geometry,
    build_connectivity_structured_result,
    solve_connectivity_structured,
)

from utils.test_connectivity_model_builder_v1 import (
    create_raw_spec,
    LIVING,
)

from utils.test_horizontal_constraints_v1 import (
    TEST_CONFIG,
)

from utils.test_reified_contact_constraints_v1 import (
    raises_value_error,
)


def main():

    print(
        "\n===== CONNECTIVITY STRUCTURED RESULT TESTS ====="
    )

    passed = 0

    def check(name, condition):

        nonlocal passed

        assert condition, name

        passed += 1

        print(f"Test {passed}: {name} - PASS")

    # ========================================================
    # 1. RECTANGLE SERIALIZATION
    # ========================================================

    print("\n--- Rectangle serialization ---")

    rectangle = {
        "room_id": "sample_room",
        "x": 48,
        "y": 36,
        "width": 120,
        "length": 132,
    }

    serialized = serialize_connectivity_rectangle(
        rectangle
    )

    inches = serialized["geometry_inches"]

    feet = serialized["geometry_feet"]

    check(
        "Room identity preserved",
        serialized["room_id"] == "sample_room",
    )

    check(
        "Original width preserved",
        inches["width"] == 120,
    )

    check(
        "Original length preserved",
        inches["length"] == 132,
    )

    check(
        "Horizontal endpoint correct",
        inches["x_end"] == 168,
    )

    check(
        "Vertical endpoint correct",
        inches["y_end"] == 168,
    )

    check(
        "Area in square inches correct",
        inches["area"] == 15840,
    )

    check(
        "Horizontal position converted",
        feet["x"] == 4,
    )

    check(
        "Vertical position converted",
        feet["y"] == 3,
    )

    check(
        "Width converted to feet",
        feet["width"] == 10,
    )

    check(
        "Length converted to feet",
        feet["length"] == 11,
    )

    check(
        "Area converted to square feet",
        feet["area_sqft"] == 110,
    )

    check(
        "Invalid rectangle rejected",
        raises_value_error(
            lambda: serialize_connectivity_rectangle({
                **rectangle,
                "width": 0,
            })
        ),
    )

    # ========================================================
    # 2. ACTUAL SOLVER EXECUTION
    # ========================================================

    print("\n--- Actual solver execution ---")

    raw_spec = create_raw_spec()

    original_spec = deepcopy(raw_spec)

    execution = solve_connectivity_geometry(
        raw_spec,
        config=TEST_CONFIG,
    )

    original_result = deepcopy(
        execution["result"]
    )

    original_registry = deepcopy(
        execution["context"]["constraint_registry"]
    )

    original_inputs = deepcopy(
        execution["context"]["prepared_inputs"]
    )

    check(
        "Baseline execution successful",
        execution["result"]["success"],
    )

    check(
        "Successful status determined",
        determine_connectivity_result_status(
            execution["result"]
        ) == "SUCCESS",
    )

    # ========================================================
    # 3. STRUCTURED SUCCESS RESPONSE
    # ========================================================

    print("\n--- Structured success response ---")

    response = build_connectivity_structured_result(
        execution
    )

    check(
        "Structured response successful",
        response["success"],
    )

    check(
        "Correct application status",
        response["status"] == "SUCCESS",
    )

    check(
        "Original solver status preserved",
        response["solver"]["status"]
        == execution["result"]["solver_status"],
    )

    check(
        "Solution availability preserved",
        response["solver"]["solution_available"],
    )

    check(
        "Feasibility preserved",
        response["solver"]["feasibility_proven"],
    )

    check(
        "Verified geometry available",
        response["geometry_available"],
    )

    check(
        "Raw solver object excluded",
        not hasattr(
            response["solver"],
            "solve",
        ),
    )

    check(
        "Raw context excluded",
        "context" not in response,
    )

    # ========================================================
    # 4. VERIFIED GEOMETRY
    # ========================================================

    print("\n--- Verified geometry ---")

    geometry = response["geometry"]

    rooms = geometry["rooms"]

    check(
        "Geometry independently verified",
        geometry["geometry_verified"],
    )

    check(
        "Six rooms exported",
        len(rooms) == 6,
    )

    check(
        "Four indoor rooms",
        sum(
            not room["is_outdoor_space"]
            for room in rooms
        ) == 4,
    )

    check(
        "Two outdoor spaces",
        sum(
            room["is_outdoor_space"]
            for room in rooms
        ) == 2,
    )

    check(
        "Four learned rooms",
        sum(
            room["is_learned_room"]
            for room in rooms
        ) == 4,
    )

    check(
        "Two architectural spaces",
        sum(
            room["is_architectural_space"]
            for room in rooms
        ) == 2,
    )

    check(
        "Two attachments preserved",
        sum(
            room["attached_to"] is not None
            for room in rooms
        ) == 2,
    )

    check(
        "All room identifiers unique",
        len({
            room["room_id"]
            for room in rooms
        }) == 6,
    )

    check(
        "All room types preserved",
        all(
            room["room_type"]
            == execution["context"]["room_lookup"][
                room["room_id"]
            ]["type"]
            for room in rooms
        ),
    )

    check(
        "All rooms contain inch measurements",
        all(
            "geometry_inches" in room
            for room in rooms
        ),
    )

    check(
        "All rooms contain foot measurements",
        all(
            "geometry_feet" in room
            for room in rooms
        ),
    )

    check(
        "All physical areas consistent",
        all(
            math.isclose(
                room["geometry_feet"]["area_sqft"],
                room["geometry_inches"]["area"] / 144,
            )
            for room in rooms
        ),
    )

    check(
        "Building footprint exported",
        geometry["building"] is not None,
    )

    check(
        "Coordinate system preserved",
        geometry["coordinate_system"]["origin"]
        == "top_left",
    )

    # ========================================================
    # 5. AREA SUMMARY
    # ========================================================

    print("\n--- Area summary ---")

    areas = geometry["area_summary"]

    check(
        "Plot area correct",
        areas["plot_area_sqft"] == 8100,
    )

    check(
        "Indoor room area positive",
        areas["indoor_room_area_sqft"] > 0,
    )

    check(
        "Outdoor space area positive",
        areas["outdoor_space_area_sqft"] > 0,
    )

    check(
        "Indoor rooms fit building area",
        areas["indoor_room_area_sqft"]
        <= areas["building_footprint_area_sqft"],
    )

    check(
        "Unallocated building area nonnegative",
        areas["unallocated_building_area_sqft"] >= 0,
    )

    check(
        "Unallocated plot area nonnegative",
        areas["unallocated_plot_area_sqft"] >= 0,
    )

    check(
        "Building coverage valid",
        0 < areas["building_coverage_percentage"] <= 100,
    )

    check(
        "Allocated room percentage valid",
        0 < areas["allocated_room_percentage"] <= 100,
    )

    # ========================================================
    # 6. CONNECTIVITY EXPORT
    # ========================================================

    print("\n--- Connectivity export ---")

    connectivity = response["connectivity"]

    contacts = connectivity["contacts"]

    check(
        "Six mandatory requirements preserved",
        connectivity["mandatory_requirements"] == 6,
    )

    check(
        "Five unique contacts exported",
        connectivity["exported_contacts"] == 5,
    )

    check(
        "All contact geometries verified",
        all(
            contact["geometry_verified"]
            for contact in contacts
        ),
    )

    check(
        "All contacts mandatory",
        all(
            contact["mandatory"]
            for contact in contacts
        ),
    )

    check(
        "Shared boundaries exported",
        all(
            contact["shared_boundaries"]
            for contact in contacts
        ),
    )

    check(
        "Shared boundaries meet minimum",
        all(
            boundary["shared_length"]
            >= contact["minimum_shared_boundary_inches"]
            for contact in contacts
            for boundary in contact["shared_boundaries"]
        ),
    )

    check(
        "Two unique perimeter contacts",
        sum(
            contact["crosses_building_boundary"]
            for contact in contacts
        ) == 2,
    )

    check(
        "Contact doors not falsely verified",
        all(
            not contact["doors_verified"]
            for contact in contacts
        ),
    )

    # ========================================================
    # 7. VERIFICATION SUMMARY
    # ========================================================

    print("\n--- Verification summary ---")

    verification = response["verification"]

    check(
        "Fundamental geometry verified",
        verification["fundamental_verified"],
    )

    check(
        "Directional geometry verified",
        verification["directional_verified"],
    )

    check(
        "Mandatory connectivity verified",
        verification["mandatory_connectivity_verified"],
    )

    check(
        "Constraint coverage verified",
        verification["constraint_coverage_verified"],
    )

    check(
        "Mandatory satisfaction preserved",
        verification[
            "mandatory_connectivity_satisfaction"
        ] == 100,
    )

    check(
        "Weighted soft satisfaction preserved",
        verification[
            "weighted_soft_connectivity_satisfaction"
        ] == execution["result"]["verification"][
            "weighted_soft_connectivity_satisfaction"
        ],
    )

    check(
        "Four semantic door requirements pending",
        verification["door_requirements_pending"] == 4,
    )

    # ========================================================
    # 8. DETAILED VERIFICATION OPTION
    # ========================================================

    print("\n--- Detailed verification option ---")

    detailed = build_connectivity_structured_result(
        execution,
        include_detailed_verification=True,
    )

    check(
        "Compact response excludes detailed verification",
        "detailed_verification" not in response,
    )

    check(
        "Detailed response includes verification",
        "detailed_verification" in detailed,
    )

    check(
        "Detailed verification preserved",
        detailed["detailed_verification"]
        == execution["result"]["verification"],
    )

    # ========================================================
    # 9. INFEASIBLE RESPONSE
    # ========================================================

    print("\n--- Infeasible response ---")

    infeasible_context = (
        build_connectivity_geometry_model(
            raw_spec,
            config=TEST_CONFIG,
        )
    )

    living_x = infeasible_context[
        "room_variables"
    ][LIVING]["x"]

    infeasible_context["model"].add(
        living_x == 0
    )

    infeasible_context["model"].add(
        living_x == 1
    )

    failed_execution = execute_connectivity_solver(
        infeasible_context
    )

    failed_execution["context"] = infeasible_context

    failed_response = (
        build_connectivity_structured_result(
            failed_execution
        )
    )

    check(
        "Infeasible response unsuccessful",
        not failed_response["success"],
    )

    check(
        "Correct infeasible application status",
        failed_response["status"] == "INFEASIBLE",
    )

    check(
        "Infeasibility proven",
        failed_response["solver"][
            "infeasibility_proven"
        ],
    )

    check(
        "No geometry available",
        not failed_response["geometry_available"],
    )

    check(
        "Infeasible geometry excluded",
        failed_response["geometry"] is None,
    )

    check(
        "Infeasible contacts excluded",
        failed_response["connectivity"]["contacts"] == [],
    )

    check(
        "Infeasible verification absent",
        failed_response["verification"] is None,
    )

    check(
        "Direct geometry extraction rejected",
        raises_value_error(
            lambda: extract_verified_connectivity_geometry(
                infeasible_context,
                failed_execution["solver"],
                failed_execution["result"],
            )
        ),
    )

    # ========================================================
    # 10. VERIFICATION FAILURE RESPONSE
    # ========================================================

    print("\n--- Verification failure response ---")

    rejected_result = deepcopy(
        execution["result"]
    )

    rejected_result["success"] = False

    rejected_result["geometry_verified"] = False

    rejected_result[
        "implemented_mandatory_requirements_verified"
    ] = False

    rejected_result["verification"][
        "geometry_verified"
    ] = False

    rejected_result["verification"][
        "mandatory_connectivity_verified"
    ] = False

    rejected_result["verification"][
        "implemented_mandatory_requirements_verified"
    ] = False

    rejected_result["message"] = (
        "Independent verification rejected the solution."
    )

    rejected_execution = {
        "context": execution["context"],
        "solver": execution["solver"],
        "result": rejected_result,
    }

    rejected_response = (
        build_connectivity_structured_result(
            rejected_execution
        )
    )

    check(
        "Verification failure status correct",
        rejected_response["status"]
        == "VERIFICATION_FAILED",
    )

    check(
        "Rejected response unsuccessful",
        not rejected_response["success"],
    )

    check(
        "Solver solution still available",
        rejected_response["solver"][
            "solution_available"
        ],
    )

    check(
        "Rejected geometry not exported",
        rejected_response["geometry"] is None,
    )

    check(
        "Rejected contacts not exported",
        rejected_response["connectivity"][
            "exported_contacts"
        ] == 0,
    )

    # ========================================================
    # 11. ADDITIONAL STATUS MAPPING
    # ========================================================

    print("\n--- Additional status mapping ---")

    for status in ("UNKNOWN", "MODEL_INVALID"):

        simulated = deepcopy(
            failed_execution["result"]
        )

        simulated["solver_status"] = status

        check(
            f"{status} correctly mapped",
            determine_connectivity_result_status(
                simulated
            ) == status,
        )

    inconsistent = deepcopy(
        execution["result"]
    )

    inconsistent["geometry_verified"] = False

    check(
        "Inconsistent success rejected",
        raises_value_error(
            lambda: determine_connectivity_result_status(
                inconsistent
            )
        ),
    )

    # ========================================================
    # 12. EMPTY CONNECTIVITY CONFIGURATION
    # ========================================================

    print("\n--- Empty connectivity configuration ---")

    empty = solve_connectivity_structured(
        create_raw_spec(
            include_requirements=False
        ),
        config=TEST_CONFIG,
    )

    check(
        "Empty connectivity response successful",
        empty["success"],
    )

    check(
        "Empty connectivity geometry available",
        empty["geometry_available"],
    )

    check(
        "Zero mandatory requirements",
        empty["connectivity"][
            "mandatory_requirements"
        ] == 0,
    )

    check(
        "Zero exported contacts",
        empty["connectivity"][
            "exported_contacts"
        ] == 0,
    )

    # ========================================================
    # 13. IMPLEMENTATION STATUS
    # ========================================================

    print("\n--- Implementation status ---")

    implementation = response[
        "implementation_status"
    ]

    check(
        "Implemented mandatory requirements verified",
        implementation[
            "implemented_mandatory_requirements_verified"
        ],
    )

    check(
        "Architectural plan not falsely completed",
        not implementation[
            "architectural_plan_complete"
        ],
    )

    check(
        "Doors remain unverified",
        not implementation["doors_verified"],
    )

    check(
        "Circulation remains unverified",
        not implementation["circulation_verified"],
    )

    check(
        "Soft optimization remains pending",
        response["pending"][
            "soft_optimization_pending"
        ],
    )

    # ========================================================
    # 14. INPUT PRESERVATION AND SERIALIZATION
    # ========================================================

    print("\n--- Input preservation and serialization ---")

    check(
        "Original raw specification unchanged",
        raw_spec == original_spec,
    )

    check(
        "Original execution result unchanged",
        execution["result"] == original_result,
    )

    check(
        "Original prepared inputs unchanged",
        execution["context"]["prepared_inputs"]
        == original_inputs,
    )

    check(
        "Original constraint registry unchanged",
        execution["context"]["constraint_registry"]
        == original_registry,
    )

    check(
        "Success response JSON serializable",
        json.loads(json.dumps(response)) == response,
    )

    check(
        "Detailed response JSON serializable",
        json.loads(json.dumps(detailed)) == detailed,
    )

    check(
        "Infeasible response JSON serializable",
        json.loads(json.dumps(failed_response))
        == failed_response,
    )

    check(
        "Rejected response JSON serializable",
        json.loads(json.dumps(rejected_response))
        == rejected_response,
    )

    check(
        "Incomplete execution rejected",
        raises_value_error(
            lambda: build_connectivity_structured_result({})
        ),
    )

    # ========================================================
    # FINAL SUMMARY
    # ========================================================

    summary = {
        "status": response["status"],

        "success": response["success"],

        "solver_status":
            response["solver"]["status"],

        "geometry_available":
            response["geometry_available"],

        "total_rooms": len(rooms),

        "exported_contacts":
            connectivity["exported_contacts"],

        "mandatory_connectivity_satisfaction":
            verification[
                "mandatory_connectivity_satisfaction"
            ],

        "weighted_soft_connectivity_satisfaction":
            verification[
                "weighted_soft_connectivity_satisfaction"
            ],

        "area_summary": areas,

        "infeasible_response_status":
            failed_response["status"],

        "verification_failure_status":
            rejected_response["status"],

        "doors_verified": False,

        "architectural_plan_complete": False,

        "tests_passed": passed,
    }

    print(
        "\n===== CONNECTIVITY STRUCTURED RESULT SUMMARY ====="
    )

    print(json.dumps(summary, indent=4))

    print("\n===== TEST SUMMARY =====")

    print("Tests passed:", passed)

    print(
        "\nAll connectivity structured result tests passed!"
    )


if __name__ == "__main__":

    main()
